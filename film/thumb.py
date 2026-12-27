# SPDX-License-Identifier: MIT
"""The still picture used for sharing and as the video thumbnail, 1280x720. Make its background first:
blender -b --factory-startup -P film.py -- city --frames 200 --cam " 2.0,-6.2,12.4,1.6,-1,12.0,38" --size 1280x720 --out build/stills/thumb"""
import glob, os
from PIL import Image, ImageDraw, ImageFont
H = os.path.dirname(os.path.abspath(__file__))
FONT = os.environ.get("INTER") or glob.glob("/Applications/Blender.app/Contents/Resources/*/datafiles/fonts/Inter.woff2")[0]
im = Image.open(H + "/build/stills/thumb/00200.jpg").convert("RGB"); d = ImageDraw.Draw(im)
f = ImageFont.truetype(FONT, 100); f.set_variation_by_name("ExtraBold")
for i, t in enumerate(("Your radio", "hears noise.", "Let’s share it.")):
    d.text((500, 44 + i * 108), t, font=f, fill="#fff3e4" if i == 2 else "#1d0b26", stroke_width=5 if i == 2 else 0, stroke_fill="#1d0b26")
im.save(H + "/../media/share.jpg", quality=90)
