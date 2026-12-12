"""채널 프로필 사진과 배너를 만듭니다.
  - 유튜브: 프로필 800×800, 배너 2560×1440
  - 틱톡: 프로필 1080×1080 (틱톡은 배너가 없음)

  python -m shorts.branding        → assets/branding/ 에 저장

대표색은 영상과 같은 파랑(BLUE)·노랑(YELLOW) 두 가지만 쓰고, 나머지는 흰색과 파랑의 진하기 차이로만 표현합니다.
프로필은 아이콘 대신 채널 이름 글자를 크게 넣어, 작은 원 안에서도 무슨 채널인지 바로 읽히게 합니다.
"""
from PIL import Image, ImageDraw

from .config import ROOT, load_config
from .render import BLUE, YELLOW, _font

OUT = ROOT / "assets" / "branding"
WHITE = (255, 255, 255)
NAVY = (23, 52, 140)        # 파랑의 진한 톤 (글자용)
PALE = (232, 240, 254)      # 파랑의 아주 옅은 톤 (배경용)


def _fonts():
    v = load_config()["video"]
    return v["font_bold"], v["font_regular"]


def _center_text(d, cx, y, text, font, fill):
    w = d.textlength(text, font=font)
    d.text((cx - w / 2, y), text, font=font, fill=fill)


def profile_mark(W: int) -> Image.Image:
    """파란 바탕 + 흰 글자 '기초금융' + 노란 '노트' 띠. 원형으로 잘려도 글자가 원 안에 들어가게 배치."""
    S = W * 2  # 2배로 그린 뒤 축소
    img = Image.new("RGB", (S, S), BLUE)
    d = ImageDraw.Draw(img)
    bold, _ = _fonts()
    u = S / 100

    _center_text(d, S / 2, 24 * u, "기초금융", _font(bold, int(21 * u)), WHITE)

    f2 = _font(bold, int(18 * u))
    label = "노트"
    pw, ph = d.textlength(label, font=f2) + 18 * u, 26 * u
    x0, y0 = S / 2 - pw / 2, 52 * u
    d.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=ph / 2, fill=YELLOW)
    _center_text(d, S / 2, y0 + 2.4 * u, label, f2, NAVY)
    return img.resize((W, W), Image.LANCZOS)


def profile(path, W=800):
    profile_mark(W).save(path, quality=95)


def banner(path, channel):
    W, H = 2560, 1440
    img = Image.new("RGB", (W, H), PALE)
    d = ImageDraw.Draw(img)
    bold, regular = _fonts()

    # 바깥 장식(PC·TV 에서만 보임): 파랑·노랑 큰 원 두 개만
    d.ellipse([-260, -300, 620, 580], fill=YELLOW)
    d.ellipse([2080, 900, 2900, 1720], fill=BLUE)

    # 모든 기기에서 보이는 안전 영역: 가운데 1546×423 (x 507~2053, y 508~931)
    s = 340
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, s - 1, s - 1], radius=70, fill=255)
    img.paste(profile_mark(s), (560, 550), mask)

    tx = 970
    d.text((tx, 545), channel, font=_font(bold, 150), fill=NAVY)
    d.text((tx + 6, 730), "하루 1분, 금융 용어 한 단어씩", font=_font(regular, 64), fill=BLUE)

    f = _font(bold, 44)
    x = tx
    for label, bg, fg in [("매일 저녁 7시 업로드", BLUE, WHITE), ("금융 왕초보 환영", YELLOW, NAVY)]:
        w = d.textlength(label, font=f) + 64
        d.rounded_rectangle([x, 840, x + w, 912], radius=36, fill=bg)
        d.text((x + 32, 852), label, font=f, fill=fg)
        x += w + 20
    img.save(path, quality=95)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    channel = load_config().get("channel_name", "기초금융노트")
    profile(OUT / "profile_800.png")
    profile(OUT / "tiktok_profile_1080.png", W=1080)
    banner(OUT / "banner_2560x1440.png", channel)
    print("저장:", OUT)


if __name__ == "__main__":
    main()
