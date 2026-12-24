"""Generate the workflow illustration GIF/PNG. Requires Pillow; the newsletter
pipeline itself uses only the Python standard library."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1200, 675
HERE = Path(__file__).resolve().parent
REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
BG = (250, 246, 238)
INK = (24, 28, 38)
MUTED = (105, 112, 128)
STEPS = [
    ("COLLECT", "Authorized data only", (255, 107, 87)),
    ("SCORE", "Rank + engagement growth", (66, 103, 245)),
    ("ANALYZE REVIEWS", "Sentiment, themes, cautions", (0, 150, 136)),
    ("STORY ANGLES", "Why now? For whom?", (240, 168, 64)),
    ("NEWSLETTER", "Markdown + HTML draft", (46, 160, 90)),
    ("HUMAN REVIEW", "Approve before sending", (150, 90, 200)),
]


def font(size, bold=False):
    return ImageFont.truetype(BOLD if bold else REG, size)


def frame(active):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.ellipse((-130, -150, 230, 210), fill=(255, 232, 214))
    d.ellipse((1010, 470, 1320, 780), fill=(220, 243, 238))
    d.text((70, 54), "DAILY WEBTOON NEWSLETTER AUTOMATION", font=font(25, True), fill=MUTED)
    d.text((70, 96), "From trend signals to an editor-approved issue", font=font(42, True), fill=INK)
    # Six connected cards, two rows of three.
    for i, (title, sub, color) in enumerate(STEPS):
        row, col = divmod(i, 3)
        x = 70 + col * 370
        y = 190 + row * 190
        fill = color if i == active else (255, 255, 255)
        text = (255, 255, 255) if i == active else INK
        sub_color = (255, 255, 255) if i == active else MUTED
        d.rounded_rectangle((x, y, x + 320, y + 140), radius=26, fill=fill,
                            outline=color, width=4)
        d.ellipse((x + 24, y + 24, x + 72, y + 72), fill=(255, 255, 255) if i == active else color)
        d.text((x + 48, y + 48), str(i + 1), font=font(26, True),
               fill=color if i == active else (255, 255, 255), anchor="mm")
        d.text((x + 24, y + 82), title, font=font(25, True), fill=text)
        d.text((x + 24, y + 112), sub, font=font(19), fill=sub_color)
        if col < 2:
            d.text((x + 345, y + 70), "›", font=font(44, True), fill=MUTED, anchor="mm")
    d.text((70, 612), "Illustration/recreation created with Muse. Sample workflow, not live platform data.",
           font=font(23), fill=MUTED)
    return img


frames = [frame(i) for i in range(len(STEPS))]
frames[0].save(HERE / "workflow.gif", save_all=True, append_images=frames[1:],
               duration=1200, loop=0, optimize=True)
frames[-1].save(HERE / "workflow.png")
print(HERE / "workflow.gif")
