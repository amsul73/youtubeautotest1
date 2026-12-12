"""채널 프로필 사진과 배너를 만듭니다.
  - 유튜브: 프로필 800×800, 배너 2560×1440
  - 틱톡: 프로필 1080×1080 (틱톡은 배너가 없음)

  python -m shorts.branding        → assets/branding/ 에 저장
로고(노트 + 상승 막대그래프)는 크게 그린 뒤 줄여서 작은 크기에서도 선명하게 보이게 합니다.
"""
from PIL import Image, ImageDraw, ImageFilter

from .config import ROOT, load_config
from .render import BG_BOTTOM, BG_TOP, BLUE, ICON_DIR, SUBTLE, TEXT, YELLOW, _font

OUT = ROOT / "assets" / "branding"
SKY = (147, 197, 253)
WHITE = (255, 255, 255)


def _gradient(w, h, top, bottom, diagonal=False):
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    n = w + h if diagonal else h
    for i in range(n):
        t = i / n
        c = tuple(int(a + (b - a) * t) for a, b in zip(top, bottom))
        if diagonal:
            d.line([(i, 0), (0, i)], fill=c, width=2)
        else:
            d.line([(0, i), (w, i)], fill=c)
    return img


def logo_mark(size: int) -> Image.Image:
    """노트(흰 종이 + 노란 스프링) 위에 올라가는 막대그래프 로고. 투명 배경."""
    S = size * 4  # 4배로 그린 뒤 축소 → 매끈한 가장자리
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    u = S / 100

    # 그림자
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([16 * u, 18 * u, 86 * u, 96 * u], radius=9 * u, fill=(15, 23, 42, 70))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3 * u)))

    # 종이
    d.rounded_rectangle([14 * u, 12 * u, 84 * u, 92 * u], radius=9 * u, fill=WHITE)
    # 왼쪽 여백 줄 + 가로줄
    d.line([(26 * u, 22 * u), (26 * u, 86 * u)], fill=(254, 202, 202), width=int(1.2 * u))
    for y in (34, 46, 58, 70, 82):
        d.line([(30 * u, y * u), (78 * u, y * u)], fill=(219, 234, 254), width=int(1.2 * u))
    # 스프링 고리
    for x in (28, 42, 56, 70):
        d.rounded_rectangle([(x - 3) * u, 6 * u, (x + 3) * u, 19 * u], radius=3 * u, fill=YELLOW,
                            outline=(234, 179, 8), width=int(0.8 * u))
    # 막대그래프 (점점 올라감)
    bars = [(34, 66, SKY), (47, 56, SKY), (60, 44, BLUE)]
    for x, top, col in bars:
        d.rounded_rectangle([x * u, top * u, (x + 10) * u, 82 * u], radius=2.5 * u, fill=col)
    # 상승 화살표
    d.line([(33 * u, 58 * u), (46 * u, 47 * u), (56 * u, 50 * u), (72 * u, 30 * u)],
           fill=(249, 115, 22), width=int(3 * u), joint="curve")
    d.polygon([(76 * u, 25 * u), (64 * u, 29 * u), (73 * u, 37 * u)], fill=(249, 115, 22))
    return img.resize((size, size), Image.LANCZOS)


def profile(path, W=800):
    img = _gradient(W, W, (59, 130, 246), (29, 78, 216), diagonal=True).convert("RGBA")
    # 은은한 원형 빛
    glow = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    k = W / 800
    ImageDraw.Draw(glow).ellipse([120 * k, 100 * k, 680 * k, 660 * k], fill=(255, 255, 255, 40))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(60 * k)))
    # 유튜브는 원형으로 잘라 보여주므로 가운데 원 안에 로고 배치
    m = W * 5 // 8
    mark = logo_mark(m)
    img.alpha_composite(mark, ((W - m) // 2, (W - m) // 2 + W // 80))
    img.convert("RGB").save(path, quality=95)


def banner(path, channel):
    W, H = 2560, 1440
    img = _gradient(W, H, BG_TOP, BG_BOTTOM).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")

    # 장식 원 (PC·TV 에서만 보이는 바깥 영역) — 별도 레이어에 그려 반투명하게 합성
    deco = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deco)
    for cx, cy, r, col in [(260, 300, 260, (255, 210, 63, 70)), (2350, 1180, 320, (147, 197, 253, 90)),
                           (2300, 250, 140, (37, 99, 235, 30)), (380, 1220, 180, (37, 99, 235, 25))]:
        dd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    img.alpha_composite(deco)

    # 장식 아이콘 (안전 영역 바깥, 원본 크기 이하로만 사용)
    for name, x, y, s in [("coin", 230, 560, 200), ("money_bag", 2150, 520, 230),
                          ("light_bulb", 330, 880, 170), ("chart_up", 2250, 880, 180)]:
        ic = Image.open(ICON_DIR / f"{name}.png").convert("RGBA").resize((s, s), Image.LANCZOS)
        img.alpha_composite(ic, (x - s // 2, y - s // 2))

    # 모든 기기에서 보이는 안전 영역: 가운데 1546×423 (x 507~2053, y 508~931)
    mark = logo_mark(360)
    img.alpha_composite(mark, (560, 540))

    tx = 990
    f = _font(load_config()["video"]["font_bold"], 150)
    d.text((tx, 545), channel, font=f, fill=TEXT)
    f = _font(load_config()["video"]["font_regular"], 64)
    d.text((tx + 6, 735), "하루 1분, 금융 용어 한 단어씩", font=f, fill=SUBTLE)

    # 태그 알약
    f = _font(load_config()["video"]["font_bold"], 44)
    x = tx
    for label, bg, fg in [("매일 업로드", BLUE, WHITE), ("금융 왕초보 환영", YELLOW, TEXT)]:
        w = d.textlength(label, font=f) + 64
        d.rounded_rectangle([x, 840, x + w, 912], radius=36, fill=bg)
        d.text((x + 32, 852), label, font=f, fill=fg)
        x += w + 20
    img.convert("RGB").save(path, quality=95)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    channel = load_config().get("channel_name", "기초금융노트")
    profile(OUT / "profile_800.png")
    profile(OUT / "tiktok_profile_1080.png", W=1080)
    banner(OUT / "banner_2560x1440.png", channel)
    print("저장:", OUT)


if __name__ == "__main__":
    main()
