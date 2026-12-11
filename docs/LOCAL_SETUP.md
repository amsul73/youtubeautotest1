# 로컬 PC 설정 가이드 (윈도우 기준)

내 PC의 Claude Code 가 매일 쇼츠 1편을 **만들고 → 검수하고 → 유튜브에 올리도록** 설정하는 순서입니다.
처음 한 번만 하면 됩니다. 예상 소요 시간: 40분~1시간.

```
[윈도우 작업 스케줄러] 매일 정해진 시간
      └─ run_daily.bat
           └─ claude -p "...매일 업로드 절차 실행..."  ← Claude 가 CLAUDE.md 절차대로 진행
                ├─ 대본 초안 (OpenAI)  → Claude 검수·수정
                ├─ 음성 (OpenAI TTS) + 영상 (FFmpeg)
                └─ 유튜브 업로드 (YouTube Data API)
```

---

## 1. 프로그램 설치

PowerShell 을 열고 한 줄씩 실행합니다.

```powershell
winget install -e --id Python.Python.3.12
```
```powershell
winget install -e --id Gyan.FFmpeg
```
```powershell
winget install -e --id Git.Git
```

설치 후 **PowerShell 을 닫았다가 다시 열고** 확인합니다.

```powershell
python --version
```
```powershell
ffmpeg -version
```

Claude Code 설치(이미 있으면 생략): https://claude.com/claude-code 의 안내를 따르세요.

## 2. 저장소 받기 + 라이브러리 설치

```powershell
cd $HOME\Documents
```
```powershell
git clone https://github.com/amsul73/youtubeautotest1.git
```
```powershell
cd youtubeautotest1
```
```powershell
python -m pip install -r requirements.txt
```

> 한글 폰트(나눔스퀘어라운드)는 저장소 `assets/fonts/` 에 들어 있어 따로 설치할 필요가 없습니다.

## 3. OpenAI API 키

1. `.env.example` 을 복사해서 `.env` 파일을 만듭니다.
2. 메모장으로 `.env` 를 열고 `OPENAI_API_KEY=sk-...` 처럼 키를 넣고 저장합니다.
   - 키 발급·충전: https://platform.openai.com/api-keys (ChatGPT 구독과 별도 결제)
   - `.env` 는 `.gitignore` 에 들어 있어 GitHub 에 올라가지 않습니다. **절대 다른 곳에 붙여넣지 마세요.**

테스트:

```powershell
python -m shorts.pipeline render 001
```

`output\001\001_이자.mp4` 가 생기면 성공입니다.

## 4. 유튜브 업로드 설정 (Google Cloud)

채널을 만든 **구글 계정**으로 진행합니다.

1. https://console.cloud.google.com 접속 → 상단 프로젝트 선택 → **새 프로젝트** (이름 예: `basicfinnote`)
2. **API 및 서비스 → 라이브러리** → `YouTube Data API v3` 검색 → **사용**
3. **API 및 서비스 → OAuth 동의 화면**
   - User Type: **외부** → 앱 이름(예: 기초금융노트 업로더), 지원 이메일 입력
   - 범위(Scopes)는 비워둬도 됩니다.
   - **테스트 사용자**에 채널 구글 계정을 추가
   - ⚠️ 다 만든 뒤 **"앱 게시(프로덕션으로 푸시)"** 를 누르세요.
     테스트 상태로 두면 **로그인이 7일마다 만료**되어 자동 업로드가 멈춥니다.
     (본인만 쓰는 앱이라 구글 검수 없이도 "확인되지 않은 앱" 경고만 뜨고 사용 가능합니다.)
4. **API 및 서비스 → 사용자 인증 정보 → + 사용자 인증 정보 만들기 → OAuth 클라이언트 ID**
   - 애플리케이션 유형: **데스크톱 앱**
   - 만든 뒤 **JSON 다운로드**
5. 저장소 안에 `secrets` 폴더를 만들고, 받은 파일 이름을 `client_secret.json` 으로 바꿔 넣습니다.
   → `youtubeautotest1\secrets\client_secret.json`
6. 로그인(처음 1회):

   ```powershell
   python -m shorts.pipeline login
   ```

   브라우저가 열리면 **채널 계정**으로 로그인 → "확인되지 않은 앱" 경고에서 *고급 → 이동* → 허용.
   브랜드 채널이면 계정 선택 화면에서 **기초금융노트 채널**을 고르세요.

### 중요: 업로드 영상이 "비공개"로 올라가는 이유

구글 **API 심사(audit)를 받지 않은 프로젝트**로 올린 영상은 유튜브가 **비공개로 고정**합니다.
그래서 처음에는 이렇게 운영합니다.

| 단계 | 설정 (`config.yaml`) | 사람이 할 일 |
|---|---|---|
| 지금 (심사 전) | `privacy: "private"`, `schedule: false` | 매일(또는 주 1회 몰아서) Studio 에서 영상 확인 후 **공개/예약** 클릭 — 영상이 이미 올라가 있으니 1편당 30초 |
| 심사 통과 후 | `schedule: true` | 없음. 매일 19:00 자동 공개 |

심사 신청: Google Cloud 콘솔의 YouTube API 서비스 **감사 및 할당량 연장 양식**(YouTube API Services – Audit and Quota Extension Form).
채널이 어느 정도 운영된 뒤 신청하는 것을 권장합니다.

## 5. 수동으로 한 번 돌려보기

저장소 폴더에서 Claude Code 를 실행합니다.

```powershell
claude
```

Claude 에게 `/daily-short` 라고 입력하면 `CLAUDE.md` 의 절차대로 1편을 진행합니다.
처음 몇 번은 이렇게 **옆에서 지켜보며** 대본 검수가 잘 되는지 확인하세요.

## 6. 매일 자동 실행 (작업 스케줄러)

1. 시작 메뉴 → **작업 스케줄러** → 오른쪽 **기본 작업 만들기**
2. 이름: `기초금융노트 매일 업로드` → 트리거: **매일**, 시간: 예) 오전 10:00
3. 동작: **프로그램 시작** → 프로그램: `run_daily.bat` 의 전체 경로
   (예: `C:\Users\<사용자>\Documents\youtubeautotest1\run_daily.bat`)
   - **시작 위치**에 저장소 폴더 경로를 넣습니다.
4. 마침 → 만든 작업 우클릭 → **속성**
   - "사용자가 로그온할 때만 실행" 유지 (Claude 로그인 정보를 쓰기 위해)
   - 조건 탭: "컴퓨터의 AC 전원이 켜져 있는 경우에만" 해제(노트북이면), **"작업을 실행하기 위해 절전 모드 종료"** 체크

결과 확인:
- `logs\daily.log` — 매일 실행 기록 전체
- `logs\upload_log.md` — 업로드한 영상 표
- `python -m shorts.pipeline status` — 다음 번호와 최근 업로드 링크

> PC 가 꺼져 있으면 그날은 실행되지 않습니다. 다음 날 켜져 있으면 다음 번호부터 이어서 진행합니다.

## 7. 비용 (참고)

| 항목 | 1편당 | 월 30편 |
|---|---|---|
| 대본 (OpenAI) | 몇 원 | 수백 원 |
| 음성 (OpenAI TTS) | 수십 원 | 1~2천 원 |
| Claude 검수 | Claude 구독에 포함 (사용량 한도 내) | - |
| 영상·업로드 | 0원 | 0원 |

## 문제 해결

| 증상 | 해결 |
|---|---|
| `You have no credits remaining` | platform.openai.com 에서 API 크레딧 충전 |
| `유튜브 로그인이 만료` | `secrets\youtube_token.json` 삭제 → `python -m shorts.pipeline login`. 자주 반복되면 4-3의 "앱 게시" 확인 |
| `quotaExceeded` | YouTube API 일일 할당량 초과. 다음 날 자동 해소 (하루 1편이면 발생하지 않음) |
| 영상에 한글이 □ 로 나옴 | `config.yaml` 의 폰트 경로가 `assets/fonts/...` 인지 확인 |
| 작업 스케줄러가 실행 안 됨 | `logs\daily.log` 확인. `claude` 명령이 PowerShell 에서 바로 실행되는지 확인 |
