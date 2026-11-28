# Windows에서 실행

Git, Python 3.12, Ollama를 설치합니다. Ollama 앱을 처음 연 뒤 PowerShell에서 모델을 내려받습니다. [Windows용 Ollama](https://ollama.com/download/windows) · [Gemma 4 E2B](https://ollama.com/library/gemma4:e2b)

```powershell
ollama pull gemma4:e2b
ollama list

git clone https://github.com/KCU-Hub/gemma4-quiz.git
cd gemma4-quiz
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 공개 예제로 확인

```powershell
.\.venv\Scripts\python.exe quiz_generator.py examples/graph-search.md
.\.venv\Scripts\python.exe -m streamlit run app.py
```

CLI 결과는 `examples/graph-search.quiz.json`에 저장됩니다. 웹에서는 `http://localhost:8501`을 열고 예제 Markdown을 **TXT 업로드**로 선택하거나 본문을 붙여넣습니다.

PowerShell 출력이 깨지면 `$env:PYTHONUTF8 = "1"`을 실행한 뒤 같은 명령을 다시 실행합니다. 모델 없이 테스트만 돌리려면 `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`를 사용합니다. [공통 문제 해결](./README.md#문제-해결)
