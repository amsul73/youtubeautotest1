"""설정 파일(config.yaml)과 .env 를 읽어오는 모듈."""
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
OUTPUT = ROOT / "output"
STATE_FILE = ROOT / "state.json"


def load_env() -> None:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                # 이 프로젝트의 .env 가 윈도우 환경변수 등에 남아 있는 예전 값보다 우선
                os.environ[k.strip()] = v.strip().strip('"').strip("'")


def load_config() -> dict:
    load_env()
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    for k in ("font_bold", "font_regular"):  # 상대 경로는 저장소 기준으로
        path = Path(cfg["video"][k])
        cfg["video"][k] = str(path if path.is_absolute() else ROOT / path)
    return cfg


def has_openai_key() -> bool:
    return bool(os.environ.get("OPENAI_API_KEY"))
