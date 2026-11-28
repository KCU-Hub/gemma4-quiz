import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from streamlit.testing.v1 import AppTest

import quiz_generator


ROOT = Path(__file__).resolve().parents[1]


def quiz_payload(answer="스택"):
    return {
        "topic": "자료구조",
        "questions": [{
            "type": "객관식",
            "question": "이 자료에서 스택으로 부르는 구조는 무엇인가요?",
            "choices": ["스택", "콜 스택", "큐", "트리"],
            "answer": answer,
            "explanation": "자료의 정의를 확인하세요.",
        }],
    }


def model_payload(answer_number=1):
    choice = quiz_payload()["questions"][0]
    return {
        "topic": "자료구조",
        "multiple_choice": [
            {
                "question": choice["question"],
                "choices": choice["choices"],
                "answer_number": answer_number,
                "explanation": choice["explanation"],
            }
            for _ in range(quiz_generator.NUM_MCQ)
        ],
        "short_answer": [
            {
                "question": "스택은 어떤 순서로 값을 꺼내나요?",
                "answer": "후입선출",
                "explanation": "가장 최근에 넣은 값부터 꺼냅니다.",
            }
            for _ in range(quiz_generator.NUM_SHORT)
        ],
    }


def write_test_pdf(path, text=None):
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=300)
    if text:
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
        })
        content = DecodedStreamObject()
        content.set_data(f"BT /F1 12 Tf 20 20 Td ({text}) Tj ET".encode("ascii"))
        page.replace_contents(content)
    writer.write(path)


class QuizGeneratorTest(unittest.TestCase):
    def test_cli_saves_quiz_next_to_pdf_txt_and_markdown(self):
        payload = model_payload(answer_number=2)
        response = {"message": {"content": json.dumps(payload, ensure_ascii=False)}}
        with tempfile.TemporaryDirectory() as directory:
            for suffix in (".pdf", ".txt", ".md"):
                with self.subTest(suffix=suffix):
                    path = Path(directory) / f"lecture{suffix}"
                    if suffix == ".pdf":
                        write_test_pdf(path, text="Stacks use last in first out")
                    else:
                        path.write_text("Stacks use last in first out", encoding="utf-8")
                    with (
                        patch.object(quiz_generator.ollama, "chat", return_value=response) as chat,
                        patch.object(sys, "argv", ["quiz_generator.py", str(path)]),
                        redirect_stdout(io.StringIO()),
                    ):
                        self.assertEqual(quiz_generator.main(), 0)
                    output = path.with_suffix(".quiz.json")
                    saved = json.loads(output.read_text(encoding="utf-8"))
                    self.assertEqual(saved["topic"], payload["topic"])
                    self.assertEqual(saved["questions"][:5], quiz_payload("콜 스택")["questions"] * 5)
                    self.assertEqual(
                        saved["questions"][5:],
                        [{"type": "단답형", **question} for question in payload["short_answer"]],
                    )
                    prompt = chat.call_args.kwargs["messages"][1]["content"]
                    self.assertIn("Stacks use last in first out", prompt)
                    output.unlink()

    def test_no_text_pdf_explains_error_without_calling_model(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scan.pdf"
            write_test_pdf(path)
            with (
                patch.object(quiz_generator.ollama, "chat") as chat,
                patch.object(sys, "argv", ["quiz_generator.py", str(path)]),
                redirect_stderr(io.StringIO()) as stderr,
            ):
                self.assertEqual(quiz_generator.main(), 1)
            chat.assert_not_called()
            self.assertIn("추출할 텍스트가 없습니다", stderr.getvalue())
            self.assertFalse(path.with_suffix(".quiz.json").exists())

    def test_pdf_reader_accepts_upload_stream(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "lecture.pdf"
            write_test_pdf(path, text="Read from memory")
            with io.BytesIO(path.read_bytes()) as upload:
                text, pages = quiz_generator.read_pdf(upload)
            self.assertIn("Read from memory", text)
            self.assertEqual(pages, 1)

    def test_invalid_model_outputs_are_rejected(self):
        missing_choices = model_payload()
        del missing_choices["multiple_choice"][0]["choices"]
        missing_question = model_payload()
        missing_question["short_answer"].pop()
        for payload in [missing_choices, missing_question, model_payload(5), model_payload(True)]:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                quiz_generator.parse_model_quiz(json.dumps(payload))

    def test_invalid_saved_outputs_are_rejected(self):
        invalid = [
            "",
            '{"topic":"자료구조","questions":[]}',
            '{"topic":"자료구조","questions":[1]}',
            json.dumps(quiz_payload("")),
            json.dumps(quiz_payload("보기에 없는 답")),
        ]
        for raw in invalid:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                quiz_generator.parse_quiz(raw)


class QuizAppTest(unittest.TestCase):
    def create_app(self):
        app = AppTest.from_file(str(ROOT / "app.py")).run()
        self.assertFalse(app.exception)
        next(radio for radio in app.radio if radio.label == "입력 방식").set_value("paste").run()
        app.text_area[0].input("스택은 나중에 넣은 값을 먼저 꺼냅니다.").run()
        return app

    def test_exact_grading_and_json_download(self):
        app = self.create_app()
        with patch.object(
            quiz_generator, "generate_quiz_stream", return_value=iter([json.dumps(model_payload())])
        ):
            app.button[0].click().run()
        self.assertFalse(app.exception)
        download = app.get("download_button")[0]
        self.assertEqual(download.proto.label, "퀴즈 JSON 다운로드")
        self.assertTrue(download.proto.url)
        answer = next(radio for radio in app.radio if radio.label == "답을 선택하세요")
        answer.set_value("콜 스택").run()
        self.assertEqual(app.error[0].value, "✗ 오답 — 정답: 스택")
        self.assertFalse(app.success)
        answer.set_value("스택").run()
        self.assertEqual(app.success[0].value, "✓ 정답!")

    def test_malformed_model_response_renders_error_without_download(self):
        app = self.create_app()
        with patch.object(
            quiz_generator, "generate_quiz_stream", return_value=iter([json.dumps(model_payload(5))])
        ):
            app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertIn("정답", app.error[0].value)
        self.assertFalse(app.get("download_button"))

    def test_offline_ollama_is_reported_in_the_web_app(self):
        app = self.create_app()
        with patch.object(quiz_generator, "generate_quiz_stream", side_effect=ConnectionError):
            app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertIn("ollama serve", app.error[0].value)
        self.assertFalse(app.get("download_button"))


if __name__ == "__main__":
    unittest.main()
