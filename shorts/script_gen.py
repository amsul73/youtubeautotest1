"""1단계: 용어 → 대본(JSON). OpenAI API 사용."""
import json

from .config import CONTENT


def build_prompt(topic: dict) -> str:
    from .render import available_icons

    tpl = (CONTENT / "prompts" / "script_prompt.md").read_text(encoding="utf-8")
    return tpl.format(**topic, icon_list=", ".join(available_icons()))


def generate_script(topic: dict, cfg: dict) -> dict:
    from openai import OpenAI

    client = OpenAI()
    resp = client.chat.completions.create(
        model=cfg["openai"]["script_model"],
        messages=[{"role": "user", "content": build_prompt(topic)}],
        response_format={"type": "json_object"},
    )
    script = json.loads(resp.choices[0].message.content)
    validate_script(script)
    return script


def validate_script(script: dict) -> None:
    for key in ("id", "term", "title", "scenes", "description", "tags"):
        if key not in script:
            raise ValueError(f"대본에 '{key}' 항목이 없습니다")
    if not 3 <= len(script["scenes"]) <= 9:
        raise ValueError(f"장면 수가 이상합니다: {len(script['scenes'])}")
    for s in script["scenes"]:
        if not s.get("headline") or not s.get("narration"):
            raise ValueError(f"장면에 headline/narration 이 비어 있습니다: {s}")
        _check_visual(s)


VISUAL_TYPES = {"icons", "flow", "count", "bars"}


def _check_visual(scene: dict) -> None:
    """그림 설정이 잘못돼도 영상이 깨지지 않게, 모르는 아이콘은 경고 후 전구로 대체."""
    from .render import available_icons

    icons = set(available_icons())

    def fix(name):
        if name in icons:
            return name
        print(f"  [경고] 없는 아이콘 '{name}' → light_bulb 로 대체")
        return "light_bulb"

    vis = scene.get("visual")
    if not vis:
        if isinstance(scene.get("icon"), list):
            scene["icon"] = [fix(n) for n in scene["icon"]]
        elif scene.get("icon"):
            scene["icon"] = fix(scene["icon"])
        return
    if vis.get("type") not in VISUAL_TYPES:
        raise ValueError(f"알 수 없는 visual type: {vis.get('type')}")
    if vis["type"] == "icons":
        vis["items"] = [fix(n) for n in vis.get("items", [])] or ["light_bulb"]
    elif vis["type"] == "flow":
        for it in vis["items"]:
            it["icon"] = fix(it.get("icon", ""))
    elif vis["type"] == "count":
        float(vis["to"])
        if vis.get("icon"):
            vis["icon"] = fix(vis["icon"])
    elif vis["type"] == "bars":
        for b in vis["bars"]:
            float(b["value"])
