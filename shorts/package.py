"""4단계(수동 업로드 모드): 영상 + 업로드 정보를 '업로드 대기' 폴더에 저장.

사람이 YouTube Studio 에서 직접 올리고 예약하므로 API 심사가 필요 없고,
유튜브 약관상 자동화 리스크도 없습니다.

폴더 구조 예)
  ready_to_upload/
    업로드_목록.md                       ← 대기 중인 영상 한눈에 보기 (예약 날짜순)
    2026-12-12_004_예금과 적금/
      004_예금과 적금.mp4
      업로드정보.txt                      ← 유튜브 제목·설명·태그 + 틱톡 캡션, 예약 시각
    완료/                                ← 업로드 끝난 폴더는 여기로 옮기기 (mark-uploaded 가 자동으로 옮김)
"""
import re
import shutil
from datetime import date, datetime, timedelta
from pathlib import Path

from .config import ROOT

WEEKDAYS = "월화수목금토일"
TIKTOK_BASE_TAGS = ["기초금융노트", "금융", "금융공부", "재테크", "경제상식"]


def tiktok_caption(meta) -> str:
    """틱톡용 캡션: 제목 + 설명 + 해시태그 (틱톡은 설명란 대신 캡션 하나만 있음)."""
    desc = re.sub(r"#(\d+)", r"\1편", meta["description"])  # '#001' 이 해시태그로 잡히지 않게
    tags = []
    for t in TIKTOK_BASE_TAGS + list(meta.get("tags", [])):
        t = re.sub(r"\s+", "", t)
        if t and t not in tags:
            tags.append(t)
    return f"{meta['title']}\n\n{desc}\n\n" + " ".join("#" + t for t in tags[:10])


def upload_root(cfg) -> Path:
    p = Path(cfg["youtube"].get("upload_folder", "ready_to_upload"))
    return p if p.is_absolute() else ROOT / p


def next_free_date(taken: list) -> date:
    """내일부터 시작해, 이미 예약 날짜로 잡힌 날을 건너뛴 첫 날짜."""
    used = {date.fromisoformat(d) for d in taken if d}
    d = date.today() + timedelta(days=1)
    while d in used:
        d += timedelta(days=1)
    return d


def _info_text(meta, publish_date, publish_time):
    wd = WEEKDAYS[publish_date.weekday()]
    return f"""[기초금융노트 업로드 정보]

■ 예약 공개: {publish_date.isoformat()} ({wd}) {publish_time}

■ 제목 (그대로 복사)
{meta["title"]}

■ 설명 (그대로 복사)
{meta["description"]}

■ 태그 (Studio '자세히 보기' > 태그 칸에 복사)
{", ".join(meta["tags"])}

■ Studio 설정 체크리스트
  [ ] 시청자층: 아니요, 아동용이 아닙니다
  [ ] 변경되거나 합성된 콘텐츠: 아니요 (그래픽 + AI 내레이션 교육 영상)
  [ ] 카테고리: 교육 / 동영상 언어: 한국어
  [ ] 공개 상태: 예약 → {publish_date.isoformat()} {publish_time}
  [ ] 업로드 후: python -m shorts.pipeline mark-uploaded <번호> <영상 링크>

==================== 틱톡 ====================

■ 캡션 (그대로 복사, 해시태그 포함)
{tiktok_caption(meta)}

■ 틱톡 설정 체크리스트 (tiktok.com 웹 업로드 기준)
  [ ] 같은 mp4 파일 업로드
  [ ] 커버: 첫 장면 그대로 또는 핵심 문구 장면 선택
  [ ] 더 보기(고급 설정) > "AI 생성 콘텐츠" 켜기 (AI 내레이션)
  [ ] 일정 예약: {publish_date.isoformat()} {publish_time} (웹에서 최대 약 10일 뒤까지 가능)

길이: {meta["duration_sec"]}초
"""


def make_package(tid, term, video: Path, meta: dict, cfg: dict, taken_dates: list) -> dict:
    root = upload_root(cfg)
    publish_date = next_free_date(taken_dates)
    folder = root / f"{publish_date.isoformat()}_{tid}_{term}".replace("/", "_")
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copy(video, folder / video.name)
    (folder / "업로드정보.txt").write_text(
        _info_text(meta, publish_date, cfg["youtube"]["publish_time"]), encoding="utf-8-sig")
    return {"folder": str(folder), "publish_date": publish_date.isoformat(),
            "packaged_at": datetime.now().isoformat(timespec="seconds")}


def write_index(cfg, state, topics):
    """업로드 대기 중인 영상 목록(예약 날짜순)을 업로드_목록.md 로 정리."""
    root = upload_root(cfg)
    root.mkdir(parents=True, exist_ok=True)
    names = {t["id"]: t["term"] for t in topics}
    pending = sorted(((v["publish_date"], k) for k, v in state["packaged"].items()
                      if k not in state["uploaded"]))
    lines = ["# 업로드 대기 목록", "",
             "Studio 에서 위에서부터 차례로 업로드·예약하세요. 각 폴더의 `업로드정보.txt` 를 복사해 붙여넣으면 됩니다.", "",
             "| 예약 날짜 | 편 | 폴더 |", "|---|---|---|"]
    for d, k in pending:
        wd = WEEKDAYS[date.fromisoformat(d).weekday()]
        lines.append(f"| {d} ({wd}) {cfg['youtube']['publish_time']} | #{k} {names.get(k, '')} | "
                     f"{Path(state['packaged'][k]['folder']).name} |")
    if not pending:
        lines.append("| - | 대기 중인 영상 없음 | - |")
    (root / "업로드_목록.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def move_to_done(cfg, folder: str):
    src = Path(folder)
    if src.exists():
        done = upload_root(cfg) / "완료"
        done.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(done / src.name))
