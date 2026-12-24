# SCENE FINDER

**단어 하나로 떠오르는 영화 장면.** 영화를 등록하면 AI가 화면과 소리를 분석해 그 영화에만 있는 단어를 뽑고, 단어로 장면을 찾아 쇼츠로 볼 수 있는 웹서비스입니다.

## 주요 기능

- **영화 등록:** 파일(MP4, WebM, MKV) 또는 유튜브 링크
- **AI 분석:** 장면 나누기, 키워드, 한국어 자막, 감정, 스포일러 판정
- **검색:** 키워드와 비슷한 말로 바로 찾고, 처음 보는 단어는 AI가 저장된 키워드 중 뜻이 같은 것을 골라 기억
- **쇼츠:** 무작위 재생, 스포일러 직전 멈춤, 비슷한 장면, 장면에 대해 질문
- **영화로 이어 보기:** 쇼츠가 영화의 어디쯤인지 표시하고 그 지점부터 재생

## 기술

| 역할 | 사용 기술 |
|---|---|
| 서버 | Python, FastAPI |
| 화면 | HTML, CSS, JavaScript |
| 데이터베이스 | SQLite |
| AI | Google Gemini API |
| 영상 처리 | FFmpeg |

## 실행 방법

Python 3.10 이상이 필요합니다.

1. `settings.example.txt`를 같은 폴더에 `settings.txt`로 복사하고 `GEMINI_API_KEY=` 뒤에 본인의 키를 넣습니다.
2. 윈도우는 `start_windows.bat`을 실행합니다. 맥은 터미널에서 `bash start_mac.command`를 실행합니다.
3. 브라우저에서 `http://127.0.0.1:8000`이 열립니다.

키가 없어도 기본 영화 두 편의 쇼츠와 키워드 검색은 볼 수 있습니다. API 키가 든 `settings.txt`는 저장소에 올리지 마세요.

## 구조

| 파일 | 내용 |
|---|---|
| `server.py` | 웹 서버와 API |
| `ai.py` | Gemini 영화 분석, 비슷한 말, 검색 |
| `db.py` | 데이터베이스 테이블과 저장 |
| `web/` | 화면 |
| `seed/` | 기본 영화 두 편의 장면 정보 |

## 수록 영화

발췌하고 크기를 바꿔 실었습니다.

- *Big Buck Bunny* © 2008 Blender Foundation, [www.bigbuckbunny.org](https://www.bigbuckbunny.org), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)
- *Elephants Dream* © 2006 Blender Foundation / Netherlands Media Art Institute, [www.elephantsdream.org](https://www.elephantsdream.org), [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/)
