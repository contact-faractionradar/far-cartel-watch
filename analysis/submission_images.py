"""Logo (512x512) and cover (1280x720) for the ETHGlobal submission."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "img" / "submission"
OUT.mkdir(parents=True, exist_ok=True)
BG, INK, RED, MUTED = (19, 20, 23), (236, 234, 228), (209, 69, 59), (163, 166, 173)


def font(size, bold=False):
    for name in (["segoeuib.ttf", "arialbd.ttf"] if bold else ["segoeui.ttf", "arial.ttf"]):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


# Logo: a magnifying glass over a rising fee line.
logo = Image.new("RGB", (512, 512), BG)
d = ImageDraw.Draw(logo)
pts = [(70, 380), (150, 360), (210, 300), (280, 250), (350, 215), (440, 205)]
d.line(pts, fill=RED, width=14, joint="curve")
d.line([(70, 405), (440, 405)], fill=MUTED, width=4)
d.ellipse((215, 120, 395, 300), outline=INK, width=18)
d.line([(370, 280), (445, 360)], fill=INK, width=26)
d.text((256, 460), "CARTEL WATCH", font=font(40, True), fill=INK, anchor="mm")
logo.save(OUT / "logo.png")

# Cover: headline plus the fee-path chart.
cover = Image.new("RGB", (1280, 720), BG)
d = ImageDraw.Draw(cover)
d.text((60, 60), "Cartel Watch", font=font(64, True), fill=INK)
d.text((60, 150), "AI liquidity providers on Uniswap v4 form a cartel.", font=font(34), fill=INK)
d.text((60, 198), "Pre-registered proof on Hedera. Audited verdicts on ENS.", font=font(30), fill=MUTED)
chart = Image.open(ROOT / "docs" / "img" / "fee_paths.png").convert("RGB")
chart.thumbnail((1160, 440))
cover.paste(chart, ((1280 - chart.width) // 2, 255))
cover.save(OUT / "cover.png")
print("wrote", OUT)
