# Gemma 4 강의 복습 퀴즈 생성기

PDF나 텍스트 강의자료를 읽고 객관식 5문제와 단답형 3문제를 생성하는 실습 도구입니다. 기본 설정은 내 컴퓨터에서 실행하는 Ollama와 `gemma4:e2b`를 사용합니다.

2026 소프트웨어학부 세미나에서 시작했습니다. [발표 슬라이드](./gemma4-seminar.pptx)

## 빠른 시작

### 1. Ollama와 Gemma 4 준비

Python 3.12, Git, Ollama를 설치합니다. Ollama 앱을 열어 두거나 별도 터미널에서 `ollama serve`를 실행한 채로 아래 명령을 입력합니다. 첫 다운로드에는 인터넷 연결이 필요하며 모델 크기는 기기와 Ollama 버전에 따라 달라집니다. `ollama list`에 `gemma4:e2b`가 표시되면 준비가 끝난 것입니다. [Ollama 설치](https://ollama.com/download) · [Gemma 4 E2B](https://ollama.com/library/gemma4:e2b)

```bash
ollama pull gemma4:e2b
ollama list
```

### 2. 저장소 받기와 의존성 설치

아래 명령은 macOS와 Linux용입니다. PowerShell 명령은 Windows 가이드에 있습니다. 이후 명령도 `gemma4-quiz` 폴더에서 실행합니다. [macOS 가이드](./SETUP_macos.md) · [Windows 가이드](./SETUP_windows.md)

```bash
git clone https://github.com/KCU-Hub/gemma4-quiz.git
cd gemma4-quiz
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

### 3. 공개 예제로 CLI 실행

```bash
.venv/bin/python quiz_generator.py examples/graph-search.md
```

터미널에서 문항과 해설을 확인할 수 있으며, 같은 결과가 `examples/graph-search.quiz.json`에도 저장됩니다. 내 자료로 복습하려면 예제 경로를 PDF, UTF-8 TXT 또는 Markdown 파일 경로로 바꿉니다. 경로에 공백이 있으면 따옴표로 감쌉니다. 같은 입력 경로로 다시 실행하면 저장 파일을 덮어씁니다.

### 4. 브라우저에서 풀고 내려받기

```bash
.venv/bin/python -m streamlit run app.py
```

브라우저의 `http://localhost:8501`을 엽니다. **PDF 업로드**, **TXT 업로드**(TXT·MD), **텍스트 직접 입력** 중 하나를 고르고 **퀴즈 생성**을 누릅니다. CLI와 같은 예제로 연습하려면 TXT 업로드에서 `examples/graph-search.md`를 선택합니다.

객관식은 보기를 고르면 정답 여부와 해설이 나옵니다. 단답형은 답을 생각한 뒤 **정답 보기**를 펼쳐 확인합니다. **퀴즈 JSON 다운로드**를 누르면 문항, 보기, 정답, 해설을 저장해 다시 열어 볼 수 있습니다.

다른 로컬 Gemma 4 모델을 쓰려면 해당 모델을 받은 뒤 `quiz_generator.py`의 `MODEL`을 바꿉니다.

## 코드가 작동하는 방식

1. CLI와 웹은 PDF 추출과 퀴즈 생성 코드를 공유합니다. 텍스트 파일은 UTF-8로 읽고, PDF는 앞 30쪽에서 글자를 추출합니다. [quiz_generator.py](./quiz_generator.py)
2. Ollama에 강의자료와 JSON 스키마를 보냅니다. 스키마는 객관식 5개와 단답형 3개, 객관식 보기 4개와 정답 번호를 요구합니다. 파이썬에서 문항 수와 필수 항목, 보기의 중복 여부와 정답 번호를 검사한 뒤 번호를 실제 보기 문구로 바꿉니다. [생성 및 검증 코드](./quiz_generator.py)
3. CLI는 입력 파일 옆에 JSON을 저장합니다. 웹은 생성 중 진행 상황을 표시하고, 생성이 끝나면 선택한 보기의 문구를 저장된 정답과 비교합니다. 두 방식 모두 `topic`과 `questions`가 들어 있는 같은 형식의 JSON을 내보냅니다. [웹 앱](./app.py)

## 문제 해결

| 증상 | 확인할 내용 |
|---|---|
| Ollama에 연결할 수 없음 | Ollama 앱이 실행 중인지 확인하거나 `ollama serve`를 실행합니다. |
| 모델을 찾을 수 없음 | `ollama pull gemma4:e2b`를 실행합니다. |
| PDF에서 추출한 텍스트가 없음 | 앞 30쪽에서 텍스트를 읽습니다. 스캔 문서라면 OCR로 텍스트를 추출해 TXT로 입력합니다. |
| 생성된 문항이 형식 검사를 통과하지 못함 | 다시 생성하거나 입력을 한 단원으로 줄입니다. |

## Currently implemented

- CLI의 PDF·TXT·MD 입력과 JSON 저장
- Streamlit의 파일 업로드·붙여넣기, 자가 점검, JSON 다운로드
- Ollama 구조화 출력과 렌더링 전 문항 형식 검사
- 공개 그래프 탐색 예제와 자동 회귀 테스트

모델을 호출하지 않고 회귀 테스트를 실행할 수 있습니다. macOS·Linux의 `./precheck.sh`는 실제 로컬 모델로 공개 예제를 생성하고 저장된 JSON을 확인합니다.

```bash
.venv/bin/python -m unittest discover -s tests -v
./precheck.sh
```

## Planned

- 영문 README
- 이미지 기반 강의자료 입력

## Design intent

강의자료를 로컬에서 처리하고, 문항이 입력 자료에 근거하도록 프롬프트를 구성합니다. Ollama에 JSON 스키마를 전달한 뒤 앱에서도 결과를 검증합니다. PDF 입력은 앞 30쪽을 읽으며 텍스트 분량과 실행 시간은 자료와 기기에 따라 달라집니다. [Ollama 채팅 API](https://docs.ollama.com/api/chat)

## Non-goals

클라우드 모델 연동, LMS와 성적 시스템 연동, 운영 환경 배포는 프로젝트 범위 밖입니다.

## Redacted

기존 시연에서 사용한 강의자료와 학생·강사 식별정보는 비공개입니다. 저장소에는 직접 작성한 그래프 탐색 예제가 들어 있습니다.

## 라이선스

학습·연구·발표 용도로 사용할 수 있습니다. 모델 라이선스는 Ollama의 모델 페이지에서 확인할 수 있습니다. [Gemma 4 E2B](https://ollama.com/library/gemma4:e2b)
