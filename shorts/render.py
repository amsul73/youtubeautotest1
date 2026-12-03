"""3단계: 장면 카드 이미지 + 음성 → 세로 쇼츠 mp4 (FFmpeg)."""
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# 밝은 테마: 크림 → 하늘색 그라데이션, 진한 남색 글씨, 파랑·노랑 포인트
BG_TOP = (255, 248, 231)
BG_BOTTOM = (219, 234, 254)
TEXT = (17, 24, 39)
BLUE = (37, 99, 235)
YELLOW = (255, 210, 63)
SUB_BG = (255, 255, 255, 235)
SUB_BORDER = (191, 219, 254)
DOT_OFF = (148, 163, 184, 120)

# 쇼츠 화면에서 오른쪽 버튼·하단 제목에 가리지 않도록 안전 영역 안에 배치
MARGIN_X = 100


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
    size = font.size
    for line in lines:
        x = (w - draw.textlength(line, font=font)) / 2
        draw.text((x, y), line, font=font, fill=fill)
        y += int(size * gap)
    return y


def make_card(script, idx, cfg, out: Path) -> Path:
    v = cfg["video"]
    W, H = v["width"], v["height"]
    scene = script["scenes"][idx]
    n = len(script["scenes"])

    img = Image.new("RGB", (W, H))
    px = ImageDraw.Draw(img)
    for y in range(H):  # 세로 그라데이션 배경
        t = y / H
        px.line([(0, y), (W, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(BG_TOP, BG_BOTTOM)))

    bold = lambda s: ImageFont.truetype(v["font_bold"], s)
    reg = lambda s: ImageFont.truetype(v["font_regular"], s)
    d = ImageDraw.Draw(img, "RGBA")
    max_w = W - MARGIN_X * 2

    # 시리즈 배지
    badge = f"금융 기초 #{script['id']}"
    f = bold(44)
    bw = d.textlength(badge, font=f) + 60
    bx = (W - bw) / 2
    d.rounded_rectangle([bx, 250, bx + bw, 330], radius=40, fill=YELLOW)
    d.text((bx + 30, 266), badge, font=f, fill=TEXT)

    # 오늘의 용어
    f = bold(84)
    _center_lines(d, _wrap(d, script["term"], f, max_w), f, 380, W, BLUE)

    # 핵심 문구(크게)
    f = bold(100)
    lines = _wrap(d, scene["headline"], f, max_w)
    block_h = len(lines) * int(f.size * 1.25)
    _center_lines(d, lines, f, 820 - block_h // 2, W, TEXT)

    # 자막 박스
    f = reg(52)
    lines = _wrap(d, scene["narration"], f, max_w - 60)
    line_h = int(f.size * 1.4)
    top = 1120
    d.rounded_rectangle([MARGIN_X - 10, top, W - MARGIN_X + 10, top + len(lines) * line_h + 60],
                        radius=30, fill=SUB_BG, outline=SUB_BORDER, width=4)
    _center_lines(d, lines, f, top + 30, W, TEXT, gap=1.4)

    # 진행 표시 점
    dot, gapx = 18, 22
    total = n * dot + (n - 1) * gapx
    x0 = (W - total) / 2
    for i in range(n):
        x = x0 + i * (dot + gapx)
        d.ellipse([x, 1560, x + dot, 1560 + dot], fill=BLUE if i <= idx else DOT_OFF)

    img.save(out)
    return out


def make_segment(card: Path, audio: Path, dur: float, cfg: dict, out: Path) -> Path:
    v = cfg["video"]
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error",
         "-loop", "1", "-framerate", str(v["fps"]), "-i", str(card),
         "-i", str(audio),
         "-filter_complex", "[1:a]aresample=44100,apad[a]", "-map", "0:v", "-map", "[a]",
         "-t", f"{dur:.3f}",
         "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage", "-pix_fmt", "yuv420p",
         "-r", str(v["fps"]), "-c:a", "aac", "-b:a", "192k", "-ac", "2", str(out)],
        check=True,
    )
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
