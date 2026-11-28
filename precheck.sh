#!/usr/bin/env bash
# 공개 예제와 로컬 Ollama로 설치 상태를 확인합니다.
set -euo pipefail
cd "$(dirname "$0")"

python_bin=.venv/bin/python
if [[ ! -x "$python_bin" ]]; then
  echo "먼저 README의 Python 환경 설정을 완료하세요." >&2
  exit 1
fi

if ! "$python_bin" -c 'import httpx, ollama, pypdf, streamlit'; then
  echo "$python_bin -m pip install -r requirements.txt" >&2
  exit 1
fi

sample_dir=$(mktemp -d "${TMPDIR:-/tmp}/gemma4-quiz-check.XXXXXX")
trap 'rm -f "$sample_dir/graph-search.md" "$sample_dir/graph-search.quiz.json"; rmdir "$sample_dir"' EXIT
cp examples/graph-search.md "$sample_dir/graph-search.md"

echo "공개 예제로 퀴즈 생성과 JSON 저장을 점검합니다."
"$python_bin" quiz_generator.py "$sample_dir/graph-search.md"
"$python_bin" - "$sample_dir/graph-search.quiz.json" <<'PYTHON'
from pathlib import Path
import sys

from quiz_generator import parse_quiz

quiz = parse_quiz(Path(sys.argv[1]).read_text(encoding="utf-8"))
print(f"점검 완료. 저장된 퀴즈에서 {len(quiz['questions'])}문항을 확인했습니다.")
PYTHON

echo "웹 실행: .venv/bin/python -m streamlit run app.py"
