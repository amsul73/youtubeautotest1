# 로컬 PC 설정 가이드 (윈도우 기준)

내 PC의 Claude Code 가 매일 쇼츠 1편을 **만들고 → 검수하고 → 업로드 대기 폴더에 저장**하도록 설정하는 순서입니다.
업로드는 사람이 YouTube Studio 에서 직접 합니다(주 1회 몰아서 10~15분). 처음 설정은 30~40분이면 됩니다.

```
[윈도우 작업 스케줄러] 매일 정해진 시간
      └─ run_daily.bat
           └─ claude -p "...매일 업로드 절차 실행..."  ← Claude 가 CLAUDE.md 절차대로 진행
                ├─ 대본 초안 (OpenAI)  → Claude 검수·수정
                ├─ 음성 (OpenAI TTS) + 영상 (FFmpeg)
                └─ 업로드 대기 폴더에 저장 (영상 + 제목·설명·태그·추천 예약 날짜)

[나] 주 1회 YouTube Studio 에서 폴더를 보며 업로드·예약 (7번 참고)
```

> 왜 자동 업로드가 아닌가요?
> - YouTube API 는 구글 **심사(audit)를 받지 않은 프로젝트**로 올린 영상을 **비공개로 잠급니다**.
>   잠긴 영상은 Studio 에서도 공개로 바꿀 수 없다는 보고가 많아, 심사 전에는 쓸모가 없습니다.
> - 브라우저를 자동 조작해 Studio 에 올리는 방법은 유튜브 약관(자동화 수단 금지)에 걸려 **채널이 위험**할 수 있습니다.
> - 그래서 심사 통과 전까지는 **만들기·검수는 Claude, 업로드 클릭은 사람**으로 나눕니다.

---

## 1. 프로그램 설치

명령 프롬프트(cmd) 또는 PowerShell 을 열고 한 줄씩 실행합니다.

```powershell
winget install -e --id Python.Python.3.12
```
```powershell
winget install -e --id Gyan.FFmpeg
```
```powershell
winget install -e --id Git.Git
```

설치 후 **창을 닫았다가 다시 열고** 확인합니다.

```powershell
python --version
```
```powershell
ffmpeg -version
```

**Claude Code 설치** (터미널용 프로그램, claude.ai 웹·앱과 별도로 설치해야 합니다):

```bat
curl -fsSL https://claude.ai/install.cmd -o install.cmd && install.cmd && del install.cmd
```

안 되면 `winget install Anthropic.ClaudeCode`. 설치 후 **창을 새로 열고** `claude` 를 실행해
Claude 구독 계정으로 로그인합니다. 최신 설치 방법: https://code.claude.com/docs

> `'claude'은(는) 내부 또는 외부 명령...이 아닙니다` 가 나오면: 설치는 됐지만 경로 등록이 안 된 것입니다.
> 시작 메뉴 → "계정의 환경 변수 편집" → 사용자 변수 **Path** → 편집 → 새로 만들기 →
> `%USERPROFILE%\.local\bin` 추가 → 확인 → 창을 새로 열기.

## 2. 저장소 받기 + 라이브러리 설치

명령 프롬프트(cmd)·PowerShell 어디서나 됩니다. 영상 파일이 OneDrive 로 계속 동기화되지 않도록
"문서" 폴더 대신 `C:\work` 를 씁니다.

```bat
mkdir C:\work
```
```bat
cd /d C:\work
```
```bat
git clone https://github.com/amsul73/youtubeautotest1.git
```
```bat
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

## 4. 업로드 대기 폴더 위치 정하기 (선택)

기본값은 저장소 안 `ready_to_upload\` 폴더입니다. 다른 곳(예: 동영상 폴더)에 두고 싶으면
`config.yaml` 의 `upload_folder` 를 바꿉니다.

```yaml
  upload_folder: "C:/Users/내이름/Videos/기초금융노트"
```

## 5. 수동으로 한 번 돌려보기

저장소 폴더에서 Claude Code 를 실행합니다.

```powershell
claude
```

Claude 에게 `/daily-short` 라고 입력하면 `CLAUDE.md` 의 절차대로 1편을 만들어 업로드 대기 폴더에 저장합니다.
처음 몇 번은 이렇게 **옆에서 지켜보며** 대본 검수가 잘 되는지 확인하세요.

## 6. 매일 자동 실행 (작업 스케줄러)

1. 시작 메뉴 → **작업 스케줄러** → 오른쪽 **기본 작업 만들기**
2. 이름: `기초금융노트 매일 업로드` → 트리거: **매일**, 시간: 예) 오전 10:00
3. 동작: **프로그램 시작** → 프로그램: `run_daily.bat` 의 전체 경로
   (예: `C:\work\youtubeautotest1\run_daily.bat`)
   - **시작 위치**에 `C:\work\youtubeautotest1` 을 넣습니다.
4. 마침 → 만든 작업 우클릭 → **속성**
   - "사용자가 로그온할 때만 실행" 유지 (Claude 로그인 정보를 쓰기 위해)
   - 조건 탭: "컴퓨터의 AC 전원이 켜져 있는 경우에만" 해제(노트북이면), **"작업을 실행하기 위해 절전 모드 종료"** 체크

결과 확인:
- `ready_to_upload\업로드_목록.md` — 업로드할 영상과 추천 예약 날짜
- `logs\upload_log.md` — 매일 만든 영상과 검수 내용
- `logs\daily.log` — 실행 기록 전체 (문제가 생겼을 때)
- `python -m shorts.pipeline status` — 다음 번호, 대기·완료 편수

> PC 가 꺼져 있으면 그날은 실행되지 않습니다. 다음 날 켜져 있으면 다음 번호부터 이어서 진행합니다.

## 7. 매주 업로드하기 (사람, 10~15분)

1. `ready_to_upload\업로드_목록.md` 를 엽니다. 예약 날짜 순으로 정리되어 있습니다.
2. https://studio.youtube.com → **만들기 → 동영상 업로드** → 목록 맨 위 폴더의 mp4 선택
3. 같은 폴더의 `업로드정보.txt` 를 열어 **제목·설명·태그**를 복사해 붙여넣습니다.
4. 체크리스트대로 설정: 아동용 아님 / 변경·합성 콘텐츠 아니요 / 공개 상태 **예약** → 추천 날짜 19:00
5. 업로드가 끝나면 영상 링크를 복사해서 완료 표시를 합니다. 폴더가 `완료\` 로 옮겨집니다.

```powershell
python -m shorts.pipeline mark-uploaded 004 https://youtube.com/shorts/영상ID
```

> 완료 표시는 Claude Code 에 "004 올렸어, 링크는 …" 라고 말해도 대신 해줍니다.
> 업로드를 며칠 미뤄도 괜찮습니다. 추천 예약 날짜가 지났다면 Studio 에서 가까운 날짜로 바꿔 예약하세요.

## 8. 비용 (참고)

| 항목 | 1편당 | 월 30편 |
|---|---|---|
| 대본 (OpenAI) | 몇 원 | 수백 원 |
| 음성 (OpenAI TTS) | 수십 원 | 1~2천 원 |
| Claude 검수 | Claude 구독에 포함 (사용량 한도 내) | - |
| 영상 제작·Studio 업로드 | 0원 | 0원 |

## 문제 해결

| 증상 | 해결 |
|---|---|
| `You have no credits remaining` | platform.openai.com 에서 API 크레딧 충전 |
| 업로드 대기 폴더가 안 생김 | `logs\upload_log.md` 에 Claude 가 남긴 중단 이유 확인 (검수에서 막혔을 수 있음) |
| (api 모드) `유튜브 로그인이 만료` | `secrets\youtube_token.json` 삭제 → `python -m shorts.pipeline login`. 9번의 "앱 게시" 확인 |
| 영상에 한글이 □ 로 나옴 | `config.yaml` 의 폰트 경로가 `assets/fonts/...` 인지 확인 |
| 작업 스케줄러가 실행 안 됨 | `logs\daily.log` 확인. `claude` 명령이 PowerShell 에서 바로 실행되는지 확인 |

---

## 9. (나중에·선택) 유튜브 API 자동 업로드 설정

> **API 심사를 신청해서 통과한 뒤에만** 필요합니다. 그 전에는 건너뛰세요.
> 통과 후 `config.yaml` 에서 `upload_mode: "api"`, `schedule: true` 로 바꾸면 매일 자동 공개 예약까지 됩니다.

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

### 심사 신청
Google Cloud 의 **YouTube API Services – Audit and Quota Extension Form** 으로 신청합니다.
"본인 채널에 직접 제작한 교육 영상을 업로드하는 개인용 도구"임을 설명하면 됩니다. 결과까지 보통 몇 주 걸립니다.
