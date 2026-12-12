"""기초금융노트 쇼츠 파이프라인.

  python -m shorts.pipeline status              다음에 만들 번호와 진행 현황
  python -m shorts.pipeline script 004          대본만 생성 (이미 있으면 그대로 둠, --force 로 새로 생성)
  python -m shorts.pipeline render 004          음성 + 영상 생성 (--silent: 음성 없이 미리보기)
  python -m shorts.pipeline publish 004         업로드 준비: manual 모드면 업로드 대기 폴더에 저장, api 모드면 업로드
  python -m shorts.pipeline mark-uploaded 004 <링크>   Studio 에서 직접 올린 뒤 완료 표시
  python -m shorts.pipeline upload 004          (api 모드 전용) 유튜브 API 로 업로드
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
    state.setdefault("packaged", {})
    return state


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def find_topic(tid):
    t = next((t for t in load_topics() if t["id"] == tid), None)
    if not t:
        sys.exit(f"[중단] content/topics.yaml 에 {tid} 번 주제가 없습니다.")
    return t


def next_topic(state, key="published"):
    """published: 업로드했거나 업로드 대기 폴더에 저장한 번호는 건너뜀."""
    done = set(state["uploaded"]) | set(state["packaged"]) if key == "published" else set(state[key])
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
    mode = cfg["youtube"].get("upload_mode", "manual")
    print(f"업로드 방식: {mode}")
    print(f"다음 작업할 번호: {t['id']} ({t['term']})")
    print(f"  대본: {'있음' if script_path(t['id']).exists() else '없음'}"
          f" / 영상: {'있음' if find_video(t['id']) else '없음'}")
    today = datetime.now().date().isoformat()
    made_today = [k for k, v in state["packaged"].items() if v.get("packaged_at", "").startswith(today)]
    made_today += [k for k, v in state["uploaded"].items() if v.get("uploaded_at", "").startswith(today)]
    print(f"오늘 이미 처리한 번호: {', '.join(sorted(set(made_today))) or '없음'}")
    pending = [k for k in state["packaged"] if k not in state["uploaded"]]
    print(f"업로드 대기(사람이 올릴 것): {len(pending)}편 / 업로드 완료: {len(state['uploaded'])}편"
          f" / 전체 주제: {len(load_topics())}편")
    for tid, u in sorted(state["uploaded"].items())[-5:]:
        print(f"  #{tid} → https://youtu.be/{u['video_id']}  ({u.get('publish_at') or u.get('privacy', '')})")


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


def _check_ready(tid):
    video = find_video(tid)
    if not video:
        sys.exit(f"[중단] #{tid} 영상이 없습니다. 먼저 render 하세요.")
    meta = json.loads((work_dir(tid) / "upload_meta.json").read_text(encoding="utf-8"))
    if meta.get("silent_preview"):
        sys.exit("[중단] 무음 미리보기 영상은 업로드하지 않습니다. --silent 없이 render 하세요.")
    if meta["duration_sec"] > MAX_SEC:
        sys.exit(f"[중단] {meta['duration_sec']}초 — 쇼츠 길이 초과 위험. 대본을 줄이세요.")
    return video, meta


def cmd_package(cfg, topic):
    from . import package

    tid = topic["id"]
    state = load_state()
    if tid in state["uploaded"]:
        sys.exit(f"[건너뜀] #{tid} 은 이미 업로드 완료로 표시되어 있습니다.")
    video, meta = _check_ready(tid)
    old = state["packaged"].get(tid)
    taken = [v["publish_date"] for k, v in state["packaged"].items() if k != tid and k not in state["uploaded"]]
    if old:  # 다시 만든 경우: 같은 예약 날짜 유지, 예전 폴더 교체
        try:
            shutil.rmtree(old["folder"])
        except FileNotFoundError:
            pass
        except PermissionError:
            sys.exit(_locked_msg(old["folder"]))
        taken = [d for d in taken if d != old["publish_date"]]
    info = package.make_package(tid, topic["term"], video, meta, cfg,
                                taken if not old else taken + [])
    if old and old["publish_date"] != info["publish_date"]:
        # 예전 예약 날짜를 그대로 쓰도록 폴더 이름·정보 다시 만들기
        shutil.rmtree(info["folder"], ignore_errors=True)
        info = package.make_package(tid, topic["term"], video, meta, cfg, _dates_before(old["publish_date"]))
    state["packaged"][tid] = info
    save_state(state)
    package.write_index(cfg, state, load_topics())
    print(f"업로드 대기 폴더에 저장: {info['folder']}")
    print(f"  추천 예약: {info['publish_date']} {cfg['youtube']['publish_time']}")
    return info


def _locked_msg(path):
    return (f"[중단] 파일이 다른 프로그램에서 열려 있어 바꿀 수 없습니다:\n       {path}\n"
            "       동영상 플레이어, 그 폴더를 연 탐색기(미리보기), YouTube Studio 업로드 창을 닫고 다시 실행하세요.")


def _dates_before(target):
    """next_free_date 가 target 날짜를 고르도록, 내일부터 target 전날까지를 '사용 중'으로 표시."""
    from datetime import date, timedelta
    d, end, out = date.today() + timedelta(days=1), date.fromisoformat(target), []
    while d < end:
        out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def cmd_mark_uploaded(cfg, topic, link):
    from . import package

    tid = topic["id"]
    state = load_state()
    vid = link.rstrip("/").split("/")[-1].split("?v=")[-1].split("?")[0]
    pk = state["packaged"].get(tid, {})
    state["uploaded"][tid] = {
        "video_id": vid,
        "privacy": "studio",
        "publish_at": pk.get("publish_date"),
        "uploaded_at": datetime.now().isoformat(timespec="seconds"),
    }
    save_state(state)
    if pk.get("folder"):
        package.move_to_done(cfg, pk["folder"])
    package.write_index(cfg, state, load_topics())
    print(f"#{tid} 업로드 완료로 표시: https://youtu.be/{vid}")


def cmd_publish(cfg, topic):
    if cfg["youtube"].get("upload_mode", "manual") == "api":
        return cmd_upload(cfg, topic)
    return cmd_package(cfg, topic)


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
    if cfg["youtube"].get("upload_mode", "manual") != "api":
        sys.exit("[중단] upload 는 api 모드 전용입니다. manual 모드에서는 publish 를 쓰세요.")
    video, meta = _check_ready(tid)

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
    pb = sub.add_parser("publish")
    pb.add_argument("id")
    mk = sub.add_parser("mark-uploaded")
    mk.add_argument("id")
    mk.add_argument("link", help="유튜브 영상 링크 또는 영상 ID")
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
    elif a.cmd == "publish":
        cmd_publish(cfg, find_topic(a.id))
    elif a.cmd == "mark-uploaded":
        cmd_mark_uploaded(cfg, find_topic(a.id), a.link)
    elif a.cmd == "next":
        topic = next_topic(state, key="done")
        cmd_render(cfg, topic, a.silent or not has_openai_key())


def _friendly_errors():
    """자주 나는 OpenAI 오류를 긴 영어 오류 대신 한국어 안내 한 줄로 보여줌."""
    try:
        main()
    except Exception as e:
        name = type(e).__name__
        msg = str(e)
        if name == "RateLimitError" and "credit" in msg.lower():
            sys.exit("[중단] OpenAI API 크레딧이 없습니다. platform.openai.com 의 Billing 에서 충전 상태를 확인하고,\n"
                     "       .env 의 키가 '크레딧을 충전한 조직(Organization)'에서 만든 키인지 확인하세요.")
        if name == "RateLimitError":
            sys.exit("[중단] OpenAI 요청이 너무 많습니다(속도 제한). 1~2분 뒤 다시 실행하세요.")
        if name == "AuthenticationError":
            sys.exit("[중단] OpenAI API 키가 올바르지 않습니다. .env 의 OPENAI_API_KEY 를 확인하세요.")
        if isinstance(e, PermissionError):
            sys.exit(_locked_msg(getattr(e, "filename", "") or ""))
        if name in ("APIConnectionError", "APITimeoutError"):
            sys.exit("[중단] OpenAI 서버에 연결하지 못했습니다. 인터넷 연결을 확인하고 다시 실행하세요.")
        raise


if __name__ == "__main__":
    _friendly_errors()
