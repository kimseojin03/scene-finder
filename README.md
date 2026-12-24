# SCENE FINDER

**단어 하나로 떠오르는 영화 장면.** AI가 영화를 보고 그 영화에만 있는 단어를 뽑아, 단어로 장면을 찾고 쇼츠로 보는 서비스입니다.

**[웹사이트 열기](https://kimseojin03.github.io/scene-finder/)** · **[시연 영상 보기](https://kimseojin03.github.io/scene-finder/docs/demo.mp4)** · **[프로젝트 소개 PDF](docs/SCENE_FINDER.pdf)**

| 영화에서 나온 키워드 | 단어로 장면 찾기 |
|---|---|
| ![첫 화면](docs/1.jpg) | ![검색 결과](docs/2.jpg) |
| **영화 등록과 AI 분석** | **쇼츠로 보기** |
| ![분석 화면](docs/3.jpg) | ![쇼츠 화면](docs/4.jpg) |

## 주요 기능

- **AI 분석:** 영화를 등록하면 Gemini가 화면과 소리를 보고 장면, 키워드, 한국어 자막을 만듭니다.
- **검색:** 키워드와 비슷한 말로 찾습니다. "핑크"로 검색해도 "분홍 나비"가 나옵니다.
- **쇼츠:** 섞어서 재생하고, 스포일러 직전에 멈춥니다. 장면에 대해 AI에게 질문할 수도 있습니다.
- **영화로 이어 보기:** 쇼츠가 영화의 어디인지 표시하고 그 지점부터 재생합니다.

## 핵심 알고리즘

- **장면 고르기:** 그 영화에만 있는 구체적인 단어가 화면이나 대사에 실제로 나온 12~45초 장면을 AI가 고릅니다.
- **키워드 점수:** 중요도(1~5) × 희귀도. 희귀도 = ln((전체 영화 수 + 1) ÷ 단어가 나온 영화 수) + 0.3
- **두 단계 검색:** 먼저 글자가 맞는 장면을 찾고, AI 검색은 영상 대신 키워드 목록만 보고 뜻이 같은 단어를 고릅니다.

## 사용한 기술

| 역할 | 기술 |
|---|---|
| AI | Google Gemini 3.8 Flash |
| 서버와 데이터베이스 | Python, FastAPI, SQLite |
| 화면 | HTML, CSS, JavaScript |
| 영상 처리 | FFmpeg |
| 개발 도움 | Claude (코드 작성, 예시 영화 2편 사전 분석) |

## 폴더 구조

| 위치 | 내용 |
|---|---|
| 최상위 파일, `clips/`, `films/`, `thumbs/` | 깃허브 페이지로 열리는 웹사이트. 설치 없이 볼 수 있습니다. |
| [`app/`](app) | PC에서 실행하는 전체 버전. 실행 방법은 [app/README.md](app/README.md)에 있습니다. |
| [`docs/`](docs) | 시연 영상, 소개 PDF, 화면 사진 |

웹사이트에서 AI 기능을 쓰려면 **AI 연결**에 본인의 Gemini API 키를 넣어야 합니다. 키는 입력한 브라우저에만 저장되고, 이 저장소에는 없습니다.

## 수록 영화

발췌하거나 화질을 낮춰 실었습니다.

- *Sintel* © Blender Foundation, [durian.blender.org](https://durian.blender.org), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)
- *Big Buck Bunny* © 2008 Blender Foundation, [www.bigbuckbunny.org](https://www.bigbuckbunny.org), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)
- *Elephants Dream* © 2006 Blender Foundation / Netherlands Media Art Institute, [www.elephantsdream.org](https://www.elephantsdream.org), [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/)
- *WING IT!* © Blender Foundation, [studio.blender.org](https://studio.blender.org), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- *Caminandes: Gran Dillama* © Blender Foundation, [caminandes.com](http://www.caminandes.com), [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). 이 영화에서 만든 파일(`films/caminandes.mp4`, `clips/caminandes-*`, `thumbs/caminandes-*`)도 같은 CC BY-SA 3.0입니다.
