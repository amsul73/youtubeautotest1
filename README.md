# 금융 기초 — 유튜브 쇼츠 자동화

금융 지식이 전혀 없는 사람을 위한 **매일 1편 금융 용어 쇼츠**를 자동으로 만드는 파이프라인입니다.

```
용어 목록(topics.yaml) → 대본(JSON) → 음성(TTS) → 장면 카드 → 세로 mp4 + 업로드용 제목/설명
```

## 준비
1. Python 3.10+ 과 FFmpeg 설치
2. `pip install -r requirements.txt`
3. 한글 폰트: `config.yaml` 의 `font_bold`, `font_regular` 를 내 PC의 폰트 경로로 변경 (예: 나눔스퀘어라운드)
4. (음성 넣을 때) `.env.example` 을 `.env` 로 복사하고 `OPENAI_API_KEY` 입력
   - ChatGPT 구독과 **별도**입니다. platform.openai.com 에서 크레딧 충전 + 월 사용 한도 설정 권장

## 사용법
```bash
python -m shorts.pipeline render 001 --silent   # 음성 없이 화면만 미리보기 (0원)
python -m shorts.pipeline render 001            # 음성 포함 완성본
python -m shorts.pipeline next                  # 아직 안 만든 다음 용어로 1편 생성 (매일 실행용)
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
| `shorts/render.py` | 3단계: 장면 카드 + 영상 합성 (Pillow + FFmpeg) |
| `shorts/pipeline.py` | 전체 실행 |
| `state.json` | 완성한 번호 기록 (자동 생성) |

## 로드맵
- [x] 1~3단계 MVP: 대본 → 음성 → mp4
- [ ] 4단계: 업로드 — 당분간은 YouTube Studio 에서 주 1회 7편 예약 업로드(수동 검수 겸용).
      API 업로드는 심사 전 프로젝트면 영상이 비공개로 고정되므로, 채널이 자리 잡은 뒤 심사 신청
- [ ] 5단계: Claude 오케스트레이터 — 대본 사실 검증, 품질 검수, 실패 시 재시도
- [ ] 6단계: 매일 자동 실행 (스케줄러) + 결과 알림
- [ ] 확장: 배경 이미지/B-roll, 배경음악, 인스타 릴스·틱톡 동시 업로드

## 운영 원칙
- 금융 정보는 **틀리면 신뢰를 잃습니다.** 숫자·제도 설명은 업로드 전에 사람이 한 번 확인합니다.
- 수익화 대비: 사람 검수, 편마다 다른 예시·그림, 가능하면 본인 목소리로 '찍어낸 콘텐츠'가 되지 않게 합니다.
- 상품·종목 추천, 수익 보장 표현 금지. 설명란에 "투자 권유가 아님" 고지 포함.
