"""CLI 진입점 회귀 테스트.

main()은 존재하지 않는 변수 pdf_path를 참조해, 퀴즈 생성이 성공한 뒤
저장 단계에서 NameError로 죽었습니다. 정상 경로가 끝까지 통과하는지를
고정합니다. 모델 호출은 대체하므로 Ollama가 없어도 실행됩니다.
"""

import json

import pytest

import quiz_generator

FAKE_QUIZ = {
    "topic": "테스트 주제",
    "questions": [
        {
            "type": "단답형",
            "question": "질문",
            "answer": "정답",
            "explanation": "해설",
        }
    ],
}


@pytest.fixture
def stub_model(monkeypatch):
    """ollama 호출을 고정 응답으로 대체합니다."""
    monkeypatch.setattr(quiz_generator, "generate_quiz", lambda _text: FAKE_QUIZ)


def test_main_writes_quiz_json_next_to_input(tmp_path, monkeypatch, stub_model, capsys):
    lecture = tmp_path / "lecture.txt"
    lecture.write_text("운영체제는 자원을 관리한다.", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["quiz_generator.py", str(lecture)])

    quiz_generator.main()

    out = tmp_path / "lecture.quiz.json"
    assert out.exists(), "정상 경로에서 결과 JSON이 저장되어야 합니다"
    assert json.loads(out.read_text(encoding="utf-8"))["topic"] == "테스트 주제"
    assert "JSON 저장" in capsys.readouterr().out


def test_main_exits_when_file_missing(tmp_path, monkeypatch):
    monkeypatch.setattr("sys.argv", ["quiz_generator.py", str(tmp_path / "없는파일.pdf")])

    with pytest.raises(SystemExit) as exc:
        quiz_generator.main()

    assert exc.value.code == 1


def test_main_reads_markdown_as_text(tmp_path, monkeypatch, stub_model):
    """.md는 PDF 파서로 보내지 않고 텍스트로 읽어야 합니다."""
    lecture = tmp_path / "note.md"
    lecture.write_text("# 제목\n내용", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["quiz_generator.py", str(lecture)])

    def _fail(*_args, **_kwargs):
        raise AssertionError("텍스트 입력에 PDF 파서를 사용했습니다")

    monkeypatch.setattr(quiz_generator, "extract_text_from_pdf", _fail)

    quiz_generator.main()

    assert (tmp_path / "note.quiz.json").exists()
