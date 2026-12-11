"""2단계: 장면별 narration → 음성 파일.

API 키가 없으면 '무음 모드'로 글자 수에 맞는 빈 오디오를 만들어
영상 레이아웃·길이를 비용 없이 미리 확인할 수 있게 합니다.
"""
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from .config import OUTPUT

CACHE_DIR = OUTPUT / ".tts_cache"


def synth(text: str, out: Path, cfg: dict, silent: bool) -> Path:
    if silent:
        sec = max(1.5, len(text) * cfg["video"]["silent_sec_per_char"])
        out = out.with_suffix(".wav")
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
             "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{sec:.2f}", str(out)],
            check=True,
        )
        return out

    from openai import OpenAI

    o = cfg["openai"]
    # 같은 문장·같은 음성 설정이면 예전에 만든 음성을 재사용 (화면만 고칠 때 API 비용 0원)
    key = json.dumps([text, o["tts_model"], o["tts_voice"], o.get("tts_instructions"),
                      o.get("tts_speed", 1.0)], ensure_ascii=False)
    cached = CACHE_DIR / (hashlib.sha256(key.encode()).hexdigest()[:20] + ".mp3")
    if cached.exists():
        shutil.copy(cached, out.with_suffix(".mp3"))
        return out.with_suffix(".mp3")
    raw = out.with_name(out.name + "_raw.mp3")
    with OpenAI().audio.speech.with_streaming_response.create(
        model=o["tts_model"], voice=o["tts_voice"], input=text,
        instructions=o.get("tts_instructions"),
    ) as resp:
        resp.stream_to_file(raw)
    final = change_speed(raw, out.with_suffix(".mp3"), o.get("tts_speed", 1.0))
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy(final, cached)
    return final


def change_speed(src: Path, dst: Path, speed: float) -> Path:
    """음높이는 그대로 두고 말하는 속도만 바꿈 (FFmpeg atempo)."""
    if abs(speed - 1.0) < 0.01:
        src.rename(dst)
        return dst
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src),
         "-filter:a", f"atempo={speed}", "-c:a", "libmp3lame", "-q:a", "2", str(dst)],
        check=True,
    )
    src.unlink()
    return dst


def duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(r.stdout.strip())
