"""
Gemma 4 로컬 LLM 강의 복습 퀴즈 생성기
=========================================
PDF·TXT·MD 강의자료를 읽고 복습용 자가 점검 퀴즈를 자동 생성합니다.

사용법:
    python quiz_generator.py <강의자료 경로>
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import BinaryIO

import httpx
import ollama
from pypdf import PdfReader
from pypdf.errors import PyPdfError


# ============================================================
# 설정
# ============================================================

MODEL = "gemma4:e2b"

NUM_MCQ = 5
NUM_SHORT = 3
MAX_PAGES = 30


def _question_array(count: int, **answer_fields: dict) -> dict:
    fields = {"question": {"type": "string"}, **answer_fields, "explanation": {"type": "string"}}
    return {
        "type": "array",
        "minItems": count,
        "maxItems": count,
        "items": {"type": "object", "properties": fields, "required": list(fields)},
    }


QUIZ_SCHEMA = {
    "type": "object",
    "properties": {
        "topic": {
            "type": "string",
            "description": "강의자료의 핵심 주제 한 줄"
        },
        "multiple_choice": _question_array(
            NUM_MCQ,
            choices={"type": "array", "minItems": 4, "maxItems": 4, "items": {"type": "string"}},
            answer_number={"type": "integer", "enum": [1, 2, 3, 4]},
        ),
        "short_answer": _question_array(NUM_SHORT, answer={"type": "string"}),
    },
    "required": ["topic", "multiple_choice", "short_answer"],
}


# ============================================================
# 시스템 프롬프트: 퀴즈 출제자 페르소나
# ============================================================

SYSTEM_PROMPT = f"""당신은 대학교 학생의 시험 대비를 돕는 친절한 조교입니다.

주어진 강의자료를 읽고, 학생이 핵심 개념을 제대로 이해했는지 스스로 점검할 수 있는 복습 퀴즈를 만듭니다.

[중요 출력 형식]
- 사고 과정 보여주지 말고 바로 JSON으로만 답하세요.
- 마크다운 코드 블록(```)으로 감싸지 마세요. 순수 JSON만 출력.
- topic은 주제, multiple_choice는 객관식 배열, short_answer는 단답형 배열입니다.

[출제 규칙]
- 객관식 {NUM_MCQ}문제 + 단답형 {NUM_SHORT}문제, 총 {NUM_MCQ + NUM_SHORT}문제
- 객관식 multiple_choice: question, choices, answer_number, explanation을 모두 작성하세요.
  choices는 서로 다른 보기 4개입니다. answer_number는 해당 보기의 순서(첫째 1, 둘째 2, 셋째 3, 넷째 4)입니다.
- 단답형 short_answer: question, answer, explanation을 작성하고, answer는 한 단어 또는 한 문장 이내로 쓰세요.
- 모든 문제는 반드시 강의자료에 명시된 내용에만 근거할 것 (추측 금지)
- 단순 암기보다 개념 이해를 묻는 문제 위주
- 정답과 함께 1~2문장 짜리 해설을 반드시 포함
- 모든 텍스트는 한국어로 작성
"""


def _extract_json(s: str) -> str:
    """모델 응답에서 JSON 부분만 추출 (markdown fence / 잡문 / 다중 객체 안전)."""
    # ```json ... ``` 블록 우선
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", s, re.DOTALL)
    if m:
        return m.group(1)
    # 첫 { 부터 시작해서 raw_decode로 첫 객체만 잘라냄 (모델이 두 개 뱉어도 안전)
    start = s.find("{")
    if start < 0:
        return s
    try:
        decoder = json.JSONDecoder()
        _, end = decoder.raw_decode(s[start:])
        return s[start : start + end]
    except json.JSONDecodeError:
        # raw_decode 실패 — 마지막 } 까지 폴백
        end = s.rfind("}")
        if end > start:
            return s[start : end + 1]
        return s


# ============================================================
# 1단계: PDF 텍스트 추출
# ============================================================

def read_pdf(pdf: str | Path | BinaryIO, max_pages: int = MAX_PAGES) -> tuple[str, int]:
    """앞 max_pages쪽의 텍스트와 전체 페이지 수를 반환합니다."""
    reader = PdfReader(pdf)
    pages = []
    for i, page in enumerate(reader.pages[:max_pages], 1):
        text = (page.extract_text() or "").strip()
        if text:
            pages.append(f"--- Page {i} ---\n{text}")
    return "\n\n".join(pages), len(reader.pages)


def extract_text_from_pdf(pdf_path: str, max_pages: int = MAX_PAGES) -> str:
    """PDF에서 페이지별 텍스트를 추출하고 합칩니다."""
    text, _ = read_pdf(pdf_path, max_pages)
    return text


def generate_quiz(lecture_text: str) -> dict:
    """강의 텍스트를 받아 검증된 퀴즈를 반환합니다."""
    response = ollama.chat(**_chat_kwargs(lecture_text))
    return parse_model_quiz(response["message"]["content"])


def _chat_kwargs(lecture_text: str) -> dict:
    return dict(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    "아래 강의자료를 읽고 복습 퀴즈를 만들어 주세요.\n\n"
                    "=== 강의자료 시작 ===\n"
                    f"{lecture_text}\n"
                    "=== 강의자료 끝 ==="
                ),
            },
        ],
        format=QUIZ_SCHEMA,
        think=False,
        options={
            "temperature": 0.3,
            "num_ctx": 32768,
            "num_predict": 4000,
        },
    )


def generate_quiz_stream(lecture_text: str):
    """응답을 누적해 반환합니다. 마지막 값은 parse_model_quiz()에서 읽습니다."""
    acc = ""
    for chunk in ollama.chat(stream=True, **_chat_kwargs(lecture_text)):
        delta = chunk.get("message", {}).get("content", "")
        if delta:
            acc += delta
            yield acc


def _read_quiz_json(raw: str) -> dict:
    try:
        quiz = json.loads(_extract_json(raw))
    except json.JSONDecodeError as error:
        raise ValueError("모델이 읽을 수 있는 JSON을 반환하지 않았습니다.") from error
    if not isinstance(quiz, dict) or not isinstance(quiz.get("topic"), str) or not quiz["topic"].strip():
        raise ValueError("퀴즈 주제가 비어 있거나 형식이 올바르지 않습니다.")
    return quiz


def parse_model_quiz(raw: str) -> dict:
    """모델의 객관식 정답 번호를 보기 문구로 변환해 저장용 구조를 만듭니다."""
    response = _read_quiz_json(raw)
    multiple_choice = response.get("multiple_choice")
    short_answer = response.get("short_answer")
    if not isinstance(multiple_choice, list) or len(multiple_choice) != NUM_MCQ:
        raise ValueError(f"객관식 문항이 {NUM_MCQ}개여야 합니다.")
    if not isinstance(short_answer, list) or len(short_answer) != NUM_SHORT:
        raise ValueError(f"단답형 문항이 {NUM_SHORT}개여야 합니다.")

    questions = []
    for index, question in enumerate(multiple_choice, 1):
        if not isinstance(question, dict):
            raise ValueError(f"{index}번 객관식 문항의 형식이 올바르지 않습니다.")
        choices = question.get("choices")
        answer_number = question.get("answer_number")
        if not isinstance(choices, list) or len(choices) != 4:
            raise ValueError(f"{index}번 문항에는 보기 4개가 필요합니다.")
        if type(answer_number) is not int or not 1 <= answer_number <= 4:
            raise ValueError(f"{index}번 문항의 정답 번호가 올바르지 않습니다.")
        questions.append({
            "type": "객관식",
            "question": question.get("question"),
            "choices": choices,
            "answer": choices[answer_number - 1],
            "explanation": question.get("explanation"),
        })

    for index, question in enumerate(short_answer, NUM_MCQ + 1):
        if not isinstance(question, dict):
            raise ValueError(f"{index}번 단답형 문항의 형식이 올바르지 않습니다.")
        questions.append({
            "type": "단답형",
            "question": question.get("question"),
            "answer": question.get("answer"),
            "explanation": question.get("explanation"),
        })

    return _validate_quiz({"topic": response["topic"], "questions": questions})


def parse_quiz(raw: str) -> dict:
    """저장된 퀴즈의 문항을 화면에 표시하기 전에 검사합니다."""
    return _validate_quiz(_read_quiz_json(raw))


def _validate_quiz(quiz: dict) -> dict:
    questions = quiz.get("questions")
    if not isinstance(questions, list) or not questions:
        raise ValueError("퀴즈에 문항이 없습니다.")

    for index, question in enumerate(questions, 1):
        if not isinstance(question, dict) or question.get("type") not in ("객관식", "단답형"):
            raise ValueError(f"{index}번 문항의 형식이 올바르지 않습니다.")
        if not all(
            isinstance(question.get(field), str) and question[field].strip()
            for field in ("question", "answer", "explanation")
        ):
            raise ValueError(f"{index}번 문항의 질문, 정답, 해설을 확인해 주세요.")
        if question["type"] == "객관식":
            choices = question.get("choices")
            if not isinstance(choices, list) or not all(
                isinstance(choice, str) and choice.strip() for choice in choices
            ):
                raise ValueError(f"{index}번 문항의 보기가 올바르지 않습니다.")
            distinct_choices = {choice.strip() for choice in choices}
            if len(choices) != 4 or len(distinct_choices) != 4:
                raise ValueError(f"{index}번 문항에는 서로 다른 보기 4개가 필요합니다.")
            if question["answer"].strip() not in distinct_choices:
                raise ValueError(f"{index}번 문항의 정답이 보기와 일치하지 않습니다.")
    return quiz


def serialize_quiz(quiz: dict) -> str:
    return json.dumps(quiz, ensure_ascii=False, indent=2) + "\n"


# ============================================================
# 3단계: 예쁘게 출력
# ============================================================

def print_quiz(quiz: dict) -> None:
    """터미널에 보기 좋게 출력합니다."""
    line = "=" * 60
    print(f"\n{line}")
    print(f"  📚  주제: {quiz.get('topic', '(주제 미정)')}")
    print(line)

    for i, q in enumerate(quiz.get("questions", []), 1):
        qtype = q.get("type", "")
        print(f"\n[문제 {i}] ({qtype})")
        print(f"  Q. {q.get('question', '')}")
        if qtype == "객관식":
            for j, c in enumerate(q.get("choices", []), 1):
                print(f"     {j}) {c}")
        print(f"  ✓ 정답: {q.get('answer', '')}")
        print(f"  💡 해설: {q.get('explanation', '')}")

    print(f"\n{line}\n")


# ============================================================
# 메인
# ============================================================

def main() -> int:
    parser = argparse.ArgumentParser(description="강의자료에서 복습 퀴즈를 만듭니다.")
    parser.add_argument(
        "input", nargs="?", default=Path("sample.pdf"), type=Path,
        help="PDF, UTF-8 TXT 또는 Markdown 강의자료",
    )
    input_path = parser.parse_args().input
    suffix = input_path.suffix.lower()
    if suffix not in (".pdf", ".txt", ".md"):
        parser.error("PDF, TXT, MD 파일을 지정하세요.")

    try:
        if suffix == ".pdf":
            text, total_pages = read_pdf(input_path)
            if not text.strip():
                raise ValueError(f"PDF의 앞 {MAX_PAGES}페이지에 추출할 텍스트가 없습니다. 텍스트 PDF나 TXT를 사용하세요.")
            if total_pages > MAX_PAGES:
                print(f"PDF {total_pages}페이지 중 앞 {MAX_PAGES}페이지를 사용합니다.")
        else:
            text = input_path.read_text(encoding="utf-8-sig")
            if not text.strip():
                raise ValueError("강의자료에 텍스트가 없습니다.")
    except (OSError, ValueError, PyPdfError) as error:
        print(f"강의자료를 읽을 수 없습니다. {error}", file=sys.stderr)
        return 1

    print(f"{input_path.name}에서 {len(text):,}자 추출")
    print(f"Gemma 4 ({MODEL})로 퀴즈 생성 중...")
    started = time.monotonic()
    try:
        quiz = generate_quiz(text)
    except (ConnectionError, httpx.RequestError):
        print("Ollama에 연결할 수 없습니다. Ollama 앱을 열거나 ollama serve를 실행한 뒤 다시 시도하세요.", file=sys.stderr)
        return 1
    except ollama.ResponseError as error:
        hint = f"ollama pull {MODEL}을 실행하세요." if error.status_code == 404 else str(error)
        print(f"Ollama 호출에 실패했습니다. {hint}", file=sys.stderr)
        return 1
    except ValueError as error:
        print(f"퀴즈를 생성할 수 없습니다. {error}", file=sys.stderr)
        return 1

    output_path = input_path.with_suffix(".quiz.json")
    pending = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=output_path.parent, prefix=".quiz-", delete=False
        ) as stream:
            pending = Path(stream.name)
            stream.write(serialize_quiz(quiz))
        pending.replace(output_path)
    except OSError as error:
        print(f"퀴즈를 저장할 수 없습니다. {error}", file=sys.stderr)
        return 1
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)

    print(f"완료 ({time.monotonic() - started:.1f}초)")
    print_quiz(quiz)
    print(f"JSON 저장: {output_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
