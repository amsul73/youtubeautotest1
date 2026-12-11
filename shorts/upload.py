"""4단계: 완성된 쇼츠를 YouTube Data API 로 업로드.

처음 한 번은 브라우저가 열려 채널의 구글 계정으로 로그인해야 합니다.
로그인 정보는 secrets/youtube_token.json 에 저장되어 다음부터 자동으로 쓰입니다.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .config import ROOT

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
SECRETS = ROOT / "secrets"
CLIENT_SECRET = SECRETS / "client_secret.json"
TOKEN = SECRETS / "youtube_token.json"
KST = timezone(timedelta(hours=9))


def get_service():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    creds = None
    if TOKEN.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception as e:  # 토큰 만료(테스트 모드 앱은 7일) 등
                raise SystemExit(f"[중단] 유튜브 로그인이 만료되었습니다: {e}\n"
                                 "secrets/youtube_token.json 을 지우고 "
                                 "'python -m shorts.pipeline login' 으로 다시 로그인하세요.")
        else:
            if not CLIENT_SECRET.exists():
                raise SystemExit(f"[중단] {CLIENT_SECRET} 가 없습니다. docs/LOCAL_SETUP.md 의 "
                                 "'유튜브 업로드 설정'을 먼저 진행하세요.")
            flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET), SCOPES)
            creds = flow.run_local_server(port=0)
        SECRETS.mkdir(exist_ok=True)
        TOKEN.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds)


def next_publish_time(cfg: dict, already_scheduled: list) -> str:
    """이미 예약된 날짜 다음 날(없으면 내일) publish_time(KST) 을 RFC3339 로 반환."""
    hh, mm = map(int, cfg["youtube"]["publish_time"].split(":"))
    now = datetime.now(KST)
    day = now.date() + timedelta(days=1)
    taken = {datetime.fromisoformat(t).astimezone(KST).date() for t in already_scheduled if t}
    while day in taken:
        day += timedelta(days=1)
    return datetime(day.year, day.month, day.day, hh, mm, tzinfo=KST).isoformat()


def upload(video: Path, meta: dict, cfg: dict, publish_at: str | None = None) -> str:
    from googleapiclient.http import MediaFileUpload

    y = cfg["youtube"]
    status = {
        "privacyStatus": "private" if publish_at else y["privacy"],
        "selfDeclaredMadeForKids": y["made_for_kids"],
        "containsSyntheticMedia": y["contains_synthetic_media"],
    }
    if publish_at:
        status["publishAt"] = publish_at
    tags, total = [], 0
    for t in meta["tags"]:  # 유튜브 태그 총 길이 제한(500자) 안으로
        if total + len(t) + 2 > 480:
            break
        tags.append(t)
        total += len(t) + 2
    body = {
        "snippet": {
            "title": meta["title"][:100],
            "description": meta["description"][:4900],
            "tags": tags,
            "categoryId": y["category_id"],
            "defaultLanguage": "ko",
            "defaultAudioLanguage": "ko",
        },
        "status": status,
    }
    request = get_service().videos().insert(
        part="snippet,status", body=body,
        media_body=MediaFileUpload(str(video), mimetype="video/mp4", chunksize=-1, resumable=True),
    )
    response = None
    while response is None:
        _, response = request.next_chunk()
    return response["id"]


def load_meta(work: Path) -> dict:
    return json.loads((work / "upload_meta.json").read_text(encoding="utf-8"))
