"""기초금융노트 쇼츠 파이프라인.

  python -m shorts.pipeline status              다음에 만들 번호와 진행 현황
  python -m shorts.pipeline script 004          대본만 생성 (이미 있으면 그대로 둠, --force 로 새로 생성)
  python -m shorts.pipeline render 004          음성 + 영상 생성 (--silent: 음성 없이 미리보기)
  python -m shorts.pipeline upload 004          유튜브 업로드 (config.yaml 의 youtube 설정대로)
  python -m shorts.pipeline login               유튜브 계정 로그인만 (처음 1회)
  python -m shorts.pipeline next                다음 번호 대본 + 영상 한 번에 (업로드는 안 함)
"""
import argparse
import json
import shutil
import sys
from datetime import datetime

import yaml

from . import render, script_gen, tts
from .config import CONTENT, OUTPUT, STATE_FILE, has_openai_key, load_config

MAX_SEC = 59.0


def load_topics():
    return yaml.safe_load((CONTENT / "topics.yaml").read_text(encoding="utf-8"))


def load_state():
    state = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else {}
    state.setdefault("done", [])
    state.setdefault("uploaded", {})
    return state


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def find_topic(tid):
    t = next((t for t in load_topics() if t["id"] == tid), None)
    if not t:
        sys.exit(f"[중단] content/topics.yaml 에 {tid} 번 주제가 없습니다.")
    return t


def next_topic(state, key="uploaded"):
    done = state[key]
    for t in load_topics():
        if t["id"] not in done:
            return t
    sys.exit("모든 주제를 다 만들었습니다. content/topics.yaml 에 주제를 추가하세요.")


def script_path(tid):
    return CONTENT / "scripts" / f"{tid}.json"


def work_dir(tid):
    return OUTPUT / tid


def find_video(tid):
    vids = sorted(work_dir(tid).glob(f"{tid}_*.mp4"))
    return vids[0] if vids else None


# ---------- 단계별 명령 ----------
def cmd_status(cfg, state):
    t = next_topic(state)
    print(f"다음 업로드할 번호: {t['id']} ({t['term']})")
    print(f"  대본: {'있음' if script_path(t['id']).exists() else '없음'}"
          f" / 영상: {'있음' if find_video(t['id']) else '없음'}")
    print(f"업로드 완료: {len(state['uploaded'])}편 / 전체 주제: {len(load_topics())}편")
    for tid, u in sorted(state["uploaded"].items())[-5:]:
        print(f"  #{tid} → https://youtu.be/{u['video_id']}  ({u.get('publish_at') or u['privacy']})")


def cmd_script(cfg, topic, force=False):
    path = script_path(topic["id"])
    if path.exists() and not force:
        script = json.loads(path.read_text(encoding="utf-8"))
        script_gen.validate_script(script)
        print(f"대본 있음: {path}")
        return script
    if not has_openai_key():
        sys.exit("[중단] OPENAI_API_KEY 가 없습니다. .env 파일을 확인하세요.")
    print(f"대본 생성 중: #{topic['id']} {topic['term']}")
    script = script_gen.generate_script(topic, cfg)
    path.write_text(json.dumps(script, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"대본 저장: {path}")
    return script


def cmd_render(cfg, topic, silent):
    script = cmd_script(cfg, topic)
    work = work_dir(topic["id"])
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    mode = "무음 미리보기" if silent else "음성 포함"
    print(f"음성 + 장면 만드는 중 ({mode}): #{script['id']} {script['term']}")
    segments = []
    for i, scene in enumerate(script["scenes"]):
        audio = tts.synth(scene["narration"], work / f"scene{i:02d}", cfg, silent)
        dur = tts.duration(audio) + cfg["video"]["scene_padding_sec"]
        render.make_thumbnail(script, i, cfg, work / f"scene{i:02d}.png")
        segments.append(render.make_segment(script, i, audio, dur, cfg, work / f"seg{i:02d}.mp4"))

    print("영상 합치는 중")
    name = f"{script['id']}_{script['term']}.mp4".replace("/", "_").replace("\\", "_")
    final = render.concat(segments, work / name)
    for f in list(work.glob("seg*.mp4")) + list(work.glob("scene*.mp3")) + list(work.glob("scene*.wav")):
        f.unlink()
    total = tts.duration(final)

    meta = {
        "title": f"{script['title']} #shorts",
        "description": script["description"] + "\n\n" + " ".join(f"#{t}" for t in script["tags"]),
        "tags": script["tags"],
        "duration_sec": round(total, 1),
        "silent_preview": silent,
    }
    (work / "upload_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"완료: {final}  ({total:.1f}초)")
    if total > MAX_SEC:
        print(f"[경고] {total:.1f}초로 쇼츠 기준(60초)에 가깝거나 넘습니다. 대본을 줄인 뒤 다시 render 하세요.")
    if not silent:
        state = load_state()
        if topic["id"] not in state["done"]:
            state["done"].append(topic["id"])
            save_state(state)
    return final


def cmd_upload(cfg, topic, publish_at=None, force=False):
    from . import upload

    tid = topic["id"]
    if (force or publish_at) and not sys.stdin.isatty():
        # 자동 실행(Claude 등)에서는 재업로드·임의 예약을 막고, 사람이 터미널에서 직접 칠 때만 허용
        sys.exit("[중단] --force / --publish-at 은 사람이 터미널에서 직접 실행할 때만 쓸 수 있습니다.")
    state = load_state()
    if tid in state["uploaded"] and not force:
        u = state["uploaded"][tid]
        sys.exit(f"[건너뜀] #{tid} 은 이미 업로드됨: https://youtu.be/{u['video_id']} (다시 올리려면 --force)")
    video = find_video(tid)
    if not video:
        sys.exit(f"[중단] #{tid} 영상이 없습니다. 먼저 render 하세요.")
    meta = upload.load_meta(work_dir(tid))
    if meta.get("silent_preview"):
        sys.exit("[중단] 무음 미리보기 영상은 업로드하지 않습니다. --silent 없이 render 하세요.")
    if meta["duration_sec"] > MAX_SEC:
        sys.exit(f"[중단] {meta['duration_sec']}초 — 쇼츠 길이 초과 위험. 대본을 줄이세요.")

    if publish_at is None and cfg["youtube"].get("schedule"):
        publish_at = upload.next_publish_time(cfg, [u.get("publish_at") for u in state["uploaded"].values()])
    print(f"업로드 중: {video.name}" + (f" (공개 예약: {publish_at})" if publish_at else
                                       f" ({cfg['youtube']['privacy']})"))
    vid = upload.upload(video, meta, cfg, publish_at)
    state["uploaded"][tid] = {
        "video_id": vid,
        "title": meta["title"],
        "privacy": "private" if publish_at else cfg["youtube"]["privacy"],
        "publish_at": publish_at,
        "uploaded_at": datetime.now().isoformat(timespec="seconds"),
    }
    save_state(state)
    print(f"업로드 완료: https://youtu.be/{vid}")
    return vid


def main():
    p = argparse.ArgumentParser(description="기초금융노트 쇼츠 파이프라인")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("login")
    s = sub.add_parser("script")
    s.add_argument("id", nargs="?")
    s.add_argument("--force", action="store_true")
    r = sub.add_parser("render")
    r.add_argument("id")
    r.add_argument("--silent", action="store_true")
    u = sub.add_parser("upload")
    u.add_argument("id")
    u.add_argument("--publish-at", help="공개 예약 시각, 예: 2026-12-12T19:00:00+09:00")
    u.add_argument("--force", action="store_true")
    n = sub.add_parser("next")
    n.add_argument("--silent", action="store_true")
    a = p.parse_args()

    cfg = load_config()
    state = load_state()

    if a.cmd == "status":
        cmd_status(cfg, state)
    elif a.cmd == "login":
        from . import upload
        upload.get_service()
        print("유튜브 로그인 완료 (secrets/youtube_token.json 저장)")
    elif a.cmd == "script":
        topic = find_topic(a.id) if a.id else next_topic(state)
        cmd_script(cfg, topic, a.force)
    elif a.cmd == "render":
        silent = a.silent or not has_openai_key()
        if silent and not a.silent:
            print("OPENAI_API_KEY 가 없어 무음 미리보기 모드로 실행합니다.")
        cmd_render(cfg, find_topic(a.id), silent)
    elif a.cmd == "upload":
        cmd_upload(cfg, find_topic(a.id), a.publish_at, a.force)
    elif a.cmd == "next":
        topic = next_topic(state, key="done")
        cmd_render(cfg, topic, a.silent or not has_openai_key())


if __name__ == "__main__":
    main()
