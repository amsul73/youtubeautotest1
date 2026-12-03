"""1단계: 용어 → 대본(JSON). OpenAI API 사용."""
import json

from .config import CONTENT


def build_prompt(topic: dict) -> str:
    tpl = (CONTENT / "prompts" / "script_prompt.md").read_text(encoding="utf-8")
    return tpl.format(**topic)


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
