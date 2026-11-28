# macOS에서 실행

Git, Python 3.12, Ollama를 설치합니다. Ollama 앱을 처음 연 뒤 터미널에서 모델을 내려받습니다. 모델 다운로드에는 네트워크와 디스크 여유 공간이 필요합니다. [Ollama 설치](https://ollama.com/download) · [Gemma 4 E2B](https://ollama.com/library/gemma4:e2b)

```bash
ollama pull gemma4:e2b
ollama list

git clone https://github.com/KCU-Hub/gemma4-quiz.git
cd gemma4-quiz
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

## 공개 예제로 확인

```bash
.venv/bin/python quiz_generator.py examples/graph-search.md
.venv/bin/python -m streamlit run app.py
```

CLI 결과는 `examples/graph-search.quiz.json`에 저장됩니다. 웹에서는 `http://localhost:8501`을 열고 예제 Markdown을 **TXT 업로드**로 선택하거나 본문을 붙여넣습니다.

설치와 실제 모델 실행을 함께 점검하려면 저장소 루트에서 `./precheck.sh`를 실행합니다. 연결 오류가 나면 Ollama 앱을 먼저 열거나 `ollama serve`를 실행합니다. [공통 문제 해결](./README.md#문제-해결)
