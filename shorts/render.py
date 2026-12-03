"""3단계: 장면 카드 + 아이콘 + 애니메이션 + 음성 → 세로 쇼츠 mp4 (Pillow + FFmpeg).

장면(scene)마다 `visual` 로 화면 가운데 그림을 정합니다.
  {"type": "icons", "items": ["bank", "question"]}                       아이콘 등장(톡 튀어나옴) + 둥실둥실
  {"type": "flow",  "items": [{"icon": "cookie", "label": "1,000원"}, ...]}  아이콘 → 아이콘 순서대로 등장
  {"type": "count", "to": 30000, "suffix": "원", "label": "1년 이자"}       숫자가 0부터 올라감
  {"type": "bars",  "unit": "만 원", "max": 260,
   "bars": [{"label": "단리", "value": 200}, {"label": "복리", "value": 259}]}  막대그래프가 자라남
`visual` 이 없으면 `icon` 키(문자열) 하나를 보여주고, 그것도 없으면 전구 아이콘을 씁니다.
"""
import math
import subprocess
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .config import ROOT

ICON_DIR = ROOT / "assets" / "icons"

# 밝은 테마
BG_TOP = (255, 248, 231)
BG_BOTTOM = (219, 234, 254)
TEXT = (17, 24, 39)
SUBTLE = (71, 85, 105)
BLUE = (37, 99, 235)
YELLOW = (255, 210, 63)
BAR_COLORS = [(148, 163, 184), BLUE, (249, 115, 22)]
SUB_BG = (255, 255, 255, 235)
SUB_BORDER = (191, 219, 254)
DOT_OFF = (148, 163, 184, 120)

# 쇼츠 화면에서 오른쪽 버튼·하단 제목에 가리지 않도록 안전 영역 안에 배치
MARGIN_X = 100
HEADLINE_CY = 590      # 핵심 문구 세로 중심
VISUAL_CY = 910        # 그림 영역 세로 중심 (약 740~1090)
SUB_TOP = 1120         # 자막 박스 위치


def available_icons() -> list:
    return sorted(p.stem for p in ICON_DIR.glob("*.png"))


# ---------- 기본 도구 ----------
def _ease_out_cubic(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def _ease_out_back(x):
    x = min(max(x, 0.0), 1.0)
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


@lru_cache(maxsize=None)
def _font(path, size):
    return ImageFont.truetype(path, size)


@lru_cache(maxsize=None)
def _icon(name, size):
    path = ICON_DIR / f"{name}.png"
    if not path.exists():
        path = ICON_DIR / "light_bulb.png"
    return Image.open(path).convert("RGBA").resize((size, size), Image.LANCZOS)


@lru_cache(maxsize=None)
def _shadow(w):
    h = max(8, w // 6)
    img = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse([20, 20, 20 + w, 20 + h], fill=(30, 58, 138, 60))
    return img.filter(ImageFilter.GaussianBlur(8))


def _wrap(draw, text, font, max_w):
    """한국어용 줄바꿈: 띄어쓰기 기준, 한 단어가 너무 길면 글자 단위로 자름."""
    lines, cur = [], ""
    for word in text.split(" "):
        trial = f"{cur} {word}".strip()
        if draw.textlength(trial, font=font) <= max_w:
            cur = trial
            continue
        if cur:
            lines.append(cur)
        cur = ""
        for ch in word:
            if draw.textlength(cur + ch, font=font) > max_w and cur:
                lines.append(cur)
                cur = ""
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def _center_lines(draw, lines, font, y, w, fill, gap=1.25):
    for line in lines:
        x = (w - draw.textlength(line, font=font)) / 2
        draw.text((x, y), line, font=font, fill=fill)
        y += int(font.size * gap)
    return y


def _text_center(draw, cx, y, text, font, fill):
    draw.text((cx - draw.textlength(text, font=font) / 2, y), text, font=font, fill=fill)


def _paste_icon(frame, name, size, cx, cy, scale=1.0, bob=0.0):
    """아이콘을 (cx, cy) 중심에 그림자와 함께 붙임. scale: 등장 애니메이션, bob: 위아래 흔들림."""
    if scale <= 0.01:
        return
    s = max(1, int(size * scale))
    ic = _icon(name, s)
    sh = _shadow(int(size * 0.7 * min(scale, 1.0)) or 1)
    frame.alpha_composite(sh, (int(cx - sh.width / 2), int(cy + size * 0.42 - sh.height / 2)))
    frame.alpha_composite(ic, (int(cx - s / 2), int(cy - s / 2 + bob)))


def _fmt(value, decimals):
    return f"{value:,.{decimals}f}"


# ---------- 장면 하나 ----------
class Scene:
    def __init__(self, script, idx, cfg):
        v = cfg["video"]
        self.W, self.H = v["width"], v["height"]
        self.fb, self.fr = v["font_bold"], v["font_regular"]
        self.scene = script["scenes"][idx]
        self.visual = self._normalize_visual(self.scene)
        self.base = self._make_base(script, idx)
        self.headline = self._make_headline()

    @staticmethod
    def _normalize_visual(scene):
        vis = scene.get("visual")
        if not vis:
            icon = scene.get("icon") or "light_bulb"
            items = icon if isinstance(icon, list) else [icon]
            return {"type": "icons", "items": items}
        return vis

    def _make_base(self, script, idx):
        """움직이지 않는 부분(배경, 배지, 용어, 자막, 진행 점)을 한 번만 그려둠."""
        W, H = self.W, self.H
        img = Image.new("RGBA", (W, H))
        px = ImageDraw.Draw(img)
        for y in range(H):
            t = y / H
            px.line([(0, y), (W, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(BG_TOP, BG_BOTTOM)))
        d = ImageDraw.Draw(img, "RGBA")
        max_w = W - MARGIN_X * 2

        badge = f"금융 기초 #{script['id']}"
        f = _font(self.fb, 44)
        bw = d.textlength(badge, font=f) + 60
        bx = (W - bw) / 2
        d.rounded_rectangle([bx, 220, bx + bw, 300], radius=40, fill=YELLOW)
        d.text((bx + 30, 236), badge, font=f, fill=TEXT)

        f = _font(self.fb, 76)
        _center_lines(d, _wrap(d, script["term"], f, max_w), f, 330, W, BLUE)

        f = _font(self.fr, 52)
        lines = _wrap(d, self.scene["narration"], f, max_w - 60)
        line_h = int(f.size * 1.4)
        d.rounded_rectangle([MARGIN_X - 10, SUB_TOP, W - MARGIN_X + 10, SUB_TOP + len(lines) * line_h + 60],
                            radius=30, fill=SUB_BG, outline=SUB_BORDER, width=4)
        _center_lines(d, lines, f, SUB_TOP + 30, W, TEXT, gap=1.4)

        n = len(script["scenes"])
        dot, gapx = 18, 22
        x0 = (W - (n * dot + (n - 1) * gapx)) / 2
        for i in range(n):
            x = x0 + i * (dot + gapx)
            d.ellipse([x, 1560, x + dot, 1560 + dot], fill=BLUE if i <= idx else DOT_OFF)
        return img

    def _make_headline(self):
        layer = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        f = _font(self.fb, 92)
        lines = _wrap(d, self.scene["headline"], f, self.W - MARGIN_X * 2)
        block_h = len(lines) * int(f.size * 1.2)
        _center_lines(d, lines, f, HEADLINE_CY - block_h // 2, self.W, TEXT, gap=1.2)
        return layer

    # --- 프레임 ---
    def frame(self, t):
        img = self.base.copy()
        # 핵심 문구: 아래에서 살짝 올라오며 나타남
        p = _ease_out_cubic(t / 0.35)
        if p >= 1:
            img.alpha_composite(self.headline)
        elif p > 0:
            layer = self.headline.copy()
            layer.putalpha(layer.getchannel("A").point(lambda a: int(a * p)))
            img.alpha_composite(layer, (0, int((1 - p) * 30)))
        getattr(self, "_v_" + self.visual["type"], self._v_icons)(img, t)
        return img

    def _bob(self, t, phase=0.0):
        return math.sin(t * 2 * math.pi / 2.2 + phase) * 8

    def _v_icons(self, img, t):
        items = self.visual.get("items", ["light_bulb"])[:3]
        n = len(items)
        size = {1: 300, 2: 250, 3: 210}[n]
        gap = 60
        total = n * size + (n - 1) * gap
        for i, name in enumerate(items):
            cx = (self.W - total) / 2 + size / 2 + i * (size + gap)
            sc = _ease_out_back((t - 0.15 - i * 0.2) / 0.45)
            _paste_icon(img, name, size, cx, VISUAL_CY, sc, self._bob(t, i))

    def _v_flow(self, img, t):
        items = self.visual["items"][:3]
        n = len(items)
        size = 200 if n == 3 else 230
        arrow_w = 90
        slot = (self.W - MARGIN_X * 2 - (n - 1) * arrow_w) / n
        d = ImageDraw.Draw(img, "RGBA")
        fl = _font(self.fb, 44)
        fa = _font(self.fb, 80)
        for i, it in enumerate(items):
            start = 0.15 + i * 0.45
            cx = MARGIN_X + slot / 2 + i * (slot + arrow_w)
            sc = _ease_out_back((t - start) / 0.45)
            _paste_icon(img, it["icon"], size, cx, VISUAL_CY - 30, sc, self._bob(t, i))
            a = _ease_out_cubic((t - start - 0.15) / 0.3)
            if a > 0 and it.get("label"):
                lines = _wrap(d, it["label"], fl, slot + arrow_w - 10)
                y = VISUAL_CY - 30 + size / 2 + 20
                for line in lines:
                    _text_center(d, cx, y, line, fl, TEXT + (int(255 * a),))
                    y += int(fl.size * 1.2)
            if i < n - 1:
                a = _ease_out_cubic((t - start - 0.3) / 0.25)
                if a > 0:
                    ax = cx + slot / 2 + arrow_w / 2
                    _text_center(d, ax - (1 - a) * 20, VISUAL_CY - 80, "→", fa, BLUE + (int(255 * a),))

    def _v_count(self, img, t):
        v = self.visual
        d = ImageDraw.Draw(img, "RGBA")
        dec = v.get("decimals", 0)
        p = _ease_out_cubic((t - 0.2) / 1.1)
        val = v.get("from", 0) + (v["to"] - v.get("from", 0)) * p
        text = f"{v.get('prefix', '')}{_fmt(val, dec)}{v.get('suffix', '')}"
        f = _font(self.fb, 140)
        while d.textlength(text, font=f) > self.W - MARGIN_X * 2 and f.size > 60:
            f = _font(self.fb, f.size - 10)
        if v.get("icon"):
            _paste_icon(img, v["icon"], 150, self.W / 2, VISUAL_CY - 110,
                        _ease_out_back(t / 0.45), self._bob(t))
            y_num = VISUAL_CY - 10
        else:
            y_num = VISUAL_CY - 90
        # 다 올라가면 살짝 커졌다 돌아오는 강조
        pulse = 1 + 0.06 * math.sin(min(max((t - 1.3) / 0.3, 0), 1) * math.pi)
        if pulse > 1.001:
            f = _font(self.fb, int(f.size * pulse))
        _text_center(d, self.W / 2, y_num, text, f, BLUE)
        if v.get("label"):
            fl = _font(self.fr, 48)
            _text_center(d, self.W / 2, y_num + 170, v["label"], fl, SUBTLE)

    def _v_bars(self, img, t):
        v = self.visual
        bars = v["bars"][:3]
        n = len(bars)
        d = ImageDraw.Draw(img, "RGBA")
        vmax = v.get("max") or max(b["value"] for b in bars)
        max_h = 230
        bw = 170
        gap = 120 if n == 2 else 70
        total = n * bw + (n - 1) * gap
        base_y = VISUAL_CY + 115
        fl = _font(self.fb, 46)
        fv = _font(self.fb, 50)
        d.line([(self.W / 2 - total / 2 - 40, base_y), (self.W / 2 + total / 2 + 40, base_y)],
               fill=(148, 163, 184), width=4)
        for i, b in enumerate(bars):
            # 모든 막대가 동시에 자라야 중간 프레임에서도 크기 비교가 틀리지 않음
            p = _ease_out_cubic((t - 0.15) / 1.0)
            x = (self.W - total) / 2 + i * (bw + gap)
            cx = x + bw / 2
            h = max_h * (b["value"] / vmax) * p
            default = {1: [BLUE], 2: BAR_COLORS[:2], 3: BAR_COLORS}[n][i]
            color = tuple(b["color"]) if b.get("color") else default
            if h > 2:
                d.rounded_rectangle([x, base_y - h, x + bw, base_y], radius=18, fill=color)
            if p > 0:
                dec = b.get("decimals", v.get("decimals", 0))
                val = f"{_fmt(b['value'] * p, dec)}{v.get('unit', '')}"
                _text_center(d, cx, base_y - h - 64, val, fv, TEXT + (int(255 * min(p * 2, 1)),))
            _text_center(d, cx, base_y + 18, b["label"], fl, SUBTLE)


# ---------- 영상 만들기 ----------
def make_thumbnail(script, idx, cfg, out: Path) -> Path:
    """장면의 완성된 모습(애니메이션 끝난 상태)을 이미지로 저장 — 검수/썸네일용."""
    Scene(script, idx, cfg).frame(5.0).convert("RGB").save(out)
    return out


def make_segment(script, idx, audio: Path, dur: float, cfg: dict, out: Path) -> Path:
    v = cfg["video"]
    sc = Scene(script, idx, cfg)
    fps = v["fps"]
    n_frames = int(round(dur * fps))
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{sc.W}x{sc.H}", "-r", str(fps), "-i", "-",
         "-i", str(audio),
         "-filter_complex", "[1:a]aresample=44100,apad[a]", "-map", "0:v", "-map", "[a]",
         "-t", f"{n_frames / fps:.3f}",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-ac", "2", str(out)],
        stdin=subprocess.PIPE,
    )
    for i in range(n_frames):
        proc.stdin.write(sc.frame(i / fps).convert("RGB").tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg 실패: {out}")
    return out


def concat(segments: list, out: Path) -> Path:
    lst = out.with_suffix(".txt")
    lst.write_text("".join(f"file '{s.resolve()}'\n" for s in segments), encoding="utf-8")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(out)],
        check=True,
    )
    lst.unlink()
    return out
