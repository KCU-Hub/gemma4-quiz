"""_extract_json 파서 회귀 테스트.

format=QUIZ_SCHEMA로 스키마를 강제해도 응답이 항상 순수 JSON인 것은 아닙니다.
모델이 마크다운 펜스로 감싸거나, 앞뒤에 잡문을 붙이거나, 객체를 두 개 뱉는
경우가 실제로 관측되어 폴백 파서를 두고 있습니다. 이 테스트는 그 폴백이
어떤 입력까지 방어하는지를 문서화하고 고정합니다.
"""

import json

import pytest

from quiz_generator import _extract_json, parse_quiz

VALID = '{"topic": "운영체제", "questions": []}'


def test_pure_json():
    assert json.loads(_extract_json(VALID))["topic"] == "운영체제"


def test_markdown_fence_with_lang():
    raw = f"```json\n{VALID}\n```"
    assert json.loads(_extract_json(raw))["topic"] == "운영체제"


def test_markdown_fence_without_lang():
    raw = f"```\n{VALID}\n```"
    assert json.loads(_extract_json(raw))["topic"] == "운영체제"


def test_prose_before_and_after():
    raw = f"알겠습니다. 아래와 같이 퀴즈를 만들었습니다.\n{VALID}\n도움이 되었길 바랍니다."
    assert json.loads(_extract_json(raw))["topic"] == "운영체제"


def test_two_objects_returns_only_first():
    """모델이 객체를 두 개 뱉어도 첫 번째만 잘라내야 합니다."""
    raw = f'{VALID}\n{{"topic": "두 번째", "questions": []}}'
    assert json.loads(_extract_json(raw))["topic"] == "운영체제"


def test_nested_braces_survive():
    """중첩 객체를 조기에 잘라먹지 않아야 합니다."""
    raw = '{"topic": "t", "questions": [{"type": "단답형", "answer": "a"}]}'
    parsed = json.loads(_extract_json(raw))
    assert parsed["questions"][0]["answer"] == "a"


def test_truncated_json_raises_on_parse():
    """절단된 응답은 조용히 통과시키지 말고 파싱 단계에서 실패해야 합니다.

    app.py가 JSONDecodeError를 잡아 사용자에게 재시도를 안내하므로,
    여기서 예외가 나는 것이 올바른 동작입니다.
    """
    raw = '{"topic": "운영체제", "questions": [{"type": "객관식"'
    with pytest.raises(json.JSONDecodeError):
        parse_quiz(raw)


def test_no_json_at_all_raises():
    with pytest.raises(json.JSONDecodeError):
        parse_quiz("모델이 JSON을 전혀 반환하지 않았습니다.")
