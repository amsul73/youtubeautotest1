"""쇼츠 자동 생성 파이프라인.

사용법:
  python -m shorts.pipeline next            # 아직 안 만든 다음 용어로 쇼츠 1개 생성 (매일 실행용)
  python -m shorts.pipeline render 002      # 특정 번호 쇼츠 생성
  python -m shorts.pipeline render 002 --silent   # 음성 없이 화면만 미리보기 (비용 0원)
"""
import argparse
import json
import shutil
import sys

import yaml

from . import render, script_gen, tts
from .config import CONTENT, OUTPUT, STATE_FILE, has_openai_key, load_config


def load_topics():
    return yaml.safe_load((CONTENT / "topics.yaml").read_text(encoding="utf-8"))


def load_state():
    return json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else {"done": []}


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def get_script(topic, cfg):
    """대본이 이미 있으면 재사용, 없으면 API로 생성해서 저장(사람이 검수·수정 가능)."""
    path = CONTENT / "scripts" / f"{topic['id']}.json"
    if path.exists():
        script = json.loads(path.read_text(encoding="utf-8"))
        script_gen.validate_script(script)
        return script
    if not has_openai_key():
        sys.exit(f"[중단] {path.name} 대본이 없고 OPENAI_API_KEY 도 없습니다. "
                 "대본 JSON 을 직접 넣거나 .env 에 키를 설정하세요.")
    print(f"[1/3] 대본 생성 중: {topic['term']}")
    script = script_gen.generate_script(topic, cfg)
    path.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    return script


def produce(topic, cfg, silent):
    script = get_script(topic, cfg)
    work = OUTPUT / topic["id"]
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    mode = "무음 미리보기" if silent else "음성 포함"
    print(f"[2/3] 음성 + 장면 카드 만드는 중 ({mode}): #{script['id']} {script['term']}")
    segments = []
    for i, scene in enumerate(script["scenes"]):
        audio = tts.synth(scene["narration"], work / f"scene{i:02d}", cfg, silent)
        dur = tts.duration(audio) + cfg["video"]["scene_padding_sec"]
        card = render.make_card(script, i, cfg, cfg["channel_name"], work / f"scene{i:02d}.png")
        segments.append(render.make_segment(card, audio, dur, cfg, work / f"seg{i:02d}.mp4"))

    print("[3/3] 영상 합치는 중")
    final = render.concat(segments, work / f"{script['id']}_{script['term']}.mp4".replace("/", "_"))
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
    if total > 60:
        print("  [주의] 60초를 넘었습니다. 대본을 줄이는 걸 권장합니다.")
    return final


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("next").add_argument("--silent", action="store_true")
    r = sub.add_parser("render")
    r.add_argument("id")
    r.add_argument("--silent", action="store_true")
    a = p.parse_args()

    cfg = load_config()
    silent = a.silent or not has_openai_key()
    if silent and not a.silent:
        print("OPENAI_API_KEY 가 없어 무음 미리보기 모드로 실행합니다.")

    topics = load_topics()
    state = load_state()
    if a.cmd == "next":
        todo = [t for t in topics if t["id"] not in state["done"]]
        if not todo:
            sys.exit("모든 주제를 다 만들었습니다. content/topics.yaml 에 주제를 추가하세요.")
        topic = todo[0]
    else:
        topic = next((t for t in topics if t["id"] == a.id), None) or sys.exit(f"주제 {a.id} 없음")

    produce(topic, cfg, silent)
    if not silent and topic["id"] not in state["done"]:
        state["done"].append(topic["id"])
        save_state(state)


if __name__ == "__main__":
    main()
