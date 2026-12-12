# 기초금융노트 — 유튜브 쇼츠 자동화

금융 지식이 전혀 없는 사람을 위한 **매일 1편 금융 용어 쇼츠**를 자동으로 만드는 파이프라인입니다.

```
용어 목록(topics.yaml) → 대본(JSON) → 음성(TTS) → 장면 카드 → 세로 mp4 + 업로드용 제목/설명
```

## 로컬 PC에서 Claude 로 매일 자동 제작
👉 **[docs/LOCAL_SETUP.md](docs/LOCAL_SETUP.md)** — 설치, OpenAI 키, 작업 스케줄러, 주간 업로드 방법까지 순서대로.
Claude 가 매일 1편을 만들고 검수해서 **업로드 대기 폴더**에 저장하면, 사람이 주 1회 Studio 에서 예약 업로드합니다.
Claude 가 따르는 절차와 대본 검수 기준은 [CLAUDE.md](CLAUDE.md), 수동 실행은 Claude Code 에서 `/daily-short`.

## 준비
1. Python 3.10+ 과 FFmpeg 설치
2. `pip install -r requirements.txt`
4. (음성 넣을 때) `.env.example` 을 `.env` 로 복사하고 `OPENAI_API_KEY` 입력
   - ChatGPT 구독과 **별도**입니다. platform.openai.com 에서 크레딧 충전 + 월 사용 한도 설정 권장

## 사용법
```bash
python -m shorts.pipeline render 001 --silent   # 음성 없이 화면만 미리보기 (0원)
python -m shorts.pipeline render 001            # 음성 포함 완성본
python -m shorts.pipeline status                # 다음 번호·업로드 현황
python -m shorts.pipeline script 004            # 대본만 생성 (Claude 가 검수)
python -m shorts.pipeline publish 004           # 업로드 대기 폴더에 저장 (영상 + 업로드정보.txt)
python -m shorts.pipeline mark-uploaded 004 <링크>  # Studio 에서 올린 뒤 완료 표시
```
결과물: `output/<번호>/` 안에 mp4 와 `upload_meta.json`(제목·설명·태그).

## 구조
| 경로 | 역할 |
|---|---|
| `content/topics.yaml` | 60개 용어 커리큘럼 (쉬운 것 → 어려운 것) |
| `content/prompts/script_prompt.md` | 대본 작성 규칙 (말투, 길이, 금지 표현) |
| `content/scripts/<번호>.json` | 대본. 있으면 재사용, 없으면 API로 생성 후 저장 → **사람이 검수·수정 가능** |
| `shorts/script_gen.py` | 1단계: 대본 생성 (OpenAI) |
| `shorts/tts.py` | 2단계: 음성 생성 (OpenAI TTS / 키 없으면 무음) |
| `shorts/render.py` | 3단계: 장면 카드 + 아이콘·애니메이션 + 영상 합성 (Pillow + FFmpeg) |
| `assets/branding/` | 유튜브 프로필(800×800)·배너(2560×1440), 틱톡 프로필(1080×1080). 대표색 파랑·노랑 — `python -m shorts.branding` 으로 다시 생성 |
| `assets/icons/` | 무료 아이콘 54종 (Microsoft Fluent Emoji 3D, MIT 라이선스) |
| `shorts/package.py` | 4단계: 업로드 대기 폴더 만들기 (영상 + 제목·설명·태그·추천 예약일) |
| `shorts/upload.py` | (API 심사 통과 후) YouTube Data API 자동 업로드 |
| `shorts/pipeline.py` | 전체 실행 |
| `CLAUDE.md`, `.claude/` | 로컬 Claude 의 매일 작업 절차·검수 기준·권한 |
| `run_daily.bat` / `run_daily.sh` | 작업 스케줄러·cron 에서 매일 실행 |
| `assets/fonts/` | 나눔스퀘어라운드 (SIL OFL) |
| `state.json` | 완성한 번호 기록 (자동 생성) |

## 장면 그림(visual) 설정
대본 JSON 의 각 장면에 `visual` 을 넣으면 화면 가운데에 그림·애니메이션이 들어갑니다.

| type | 효과 | 예시 |
|---|---|---|
| `icons` | 아이콘 1~3개가 톡 튀어나오고 둥실둥실 | `{"type":"icons","items":["bank","question"]}` |
| `flow` | 아이콘 → 아이콘 순서대로 등장 | `{"type":"flow","items":[{"icon":"cookie","label":"작년 1,000원"},{"icon":"cookie","label":"올해 1,100원"}]}` |
| `count` | 숫자가 0부터 올라감 | `{"type":"count","to":30000,"suffix":"원","label":"1년 이자"}` |
| `bars` | 막대그래프가 자라남 (`max` 로 장면 간 같은 기준 유지) | `{"type":"bars","unit":"만","max":260,"bars":[{"label":"단리","value":200},{"label":"복리","value":259}]}` |

쓸 수 있는 아이콘 이름은 `assets/icons/` 의 파일 이름입니다. 새 아이콘은 같은 폴더에 PNG(정사각형, 투명 배경)로 넣으면 됩니다.

## 라이선스 고지
아이콘: [Microsoft Fluent Emoji](https://github.com/microsoft/fluentui-emoji) — MIT License (`assets/icons/LICENSE-fluentui-emoji.txt`)

## 로드맵
- [x] 1~3단계 MVP: 대본 → 음성 → mp4
- [x] 4단계: 업로드 대기 폴더 + 업로드정보 자동 생성 → 사람이 Studio 에서 예약 업로드
- [x] 5단계: Claude 총괄 — 대본 사실 검증·수정, 화면 검수, 실패 시 중단 (`CLAUDE.md`)
- [x] 6단계: 매일 자동 실행 (`run_daily.bat` + 작업 스케줄러)
- [ ] API 심사 통과 후 `upload_mode: api` 로 완전 자동 업로드
- [x] 장면별 아이콘 + 숫자·막대그래프 애니메이션
- [ ] 확장: 배경 이미지/B-roll, 배경음악, 인스타 릴스·틱톡 동시 업로드

## 운영 원칙
- 금융 정보는 **틀리면 신뢰를 잃습니다.** 숫자·제도 설명은 업로드 전에 사람이 한 번 확인합니다.
- 수익화 대비: 사람 검수, 편마다 다른 예시·그림, 가능하면 본인 목소리로 '찍어낸 콘텐츠'가 되지 않게 합니다.
- 상품·종목 추천, 수익 보장 표현 금지. 설명란에 "투자 권유가 아님" 고지 포함.
