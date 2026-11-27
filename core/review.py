"""Make the operator's contact sheet by decoding the actual finished master."""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .layout import font_path
from .media import binary, command


def contact_sheet(stage, work, timeline, fmt, safe_zone=None):
    entries = []
    for shot in timeline:
        first = shot["first_frame"]
        for frame in sorted({first,first+(shot["frames"]-1)//2,first+shot["frames"]-1}):
            entries.append((frame, shot["shot"], shot["backend"]))
    if len(entries) > 12:
        entries = [entries[round(i*(len(entries)-1)/11)] for i in range(12)]
    expression = "+".join(f"eq(n,{frame})" for frame, _, _ in entries)
    thumb_w = 240 if fmt["width"] < fmt["height"] else 300
    thumb_h = max(2, min(426, round(thumb_w*fmt["height"]/fmt["width"])))
    thumb_w = max(2, min(thumb_w, round(thumb_h*fmt["width"]/fmt["height"])))
    dest = work/"review"
    dest.mkdir()
    command([binary("ffmpeg"),"-nostdin","-v","error","-i",stage/"final.mp4","-vf",
             f"select='{expression}',scale={thumb_w}:{thumb_h}:flags=lanczos","-fps_mode","vfr",
             "-start_number","0",dest/"still-%03d.png"])
    cols = min(3,len(entries))
    cell_w = max(thumb_w,150)
    sheet = Image.new("RGB", (cols*cell_w,math.ceil(len(entries)/cols)*(thumb_h+38)),"#132329")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(font_path(),12)
    for i, (frame, shot, backend) in enumerate(entries):
        x, y = i%cols*cell_w, i//cols*(thumb_h+38)
        ox = x + (cell_w - thumb_w) // 2
        with Image.open(dest/f"still-{i:03d}.png") as still:
            sheet.paste(still.convert("RGB"), (ox, y))
        if safe_zone:
            sx0 = ox + round(thumb_w * safe_zone.get("left", 0.0))
            sy0 = y + round(thumb_h * safe_zone.get("top", 0.0))
            sx1 = ox + round(thumb_w * (1.0 - safe_zone.get("right", 0.0)))
            sy1 = y + round(thumb_h * (1.0 - safe_zone.get("bottom", 0.0)))
            draw.rectangle((sx0, sy0, sx1, sy1), outline="#8BE0CF", width=1)
        label = shot if len(shot) <= 20 else shot[:18]+"…"
        draw.text((x+6,y+thumb_h+1),label,fill="white",font=font)
        draw.text((x+6,y+thumb_h+17),f"{backend}   /   frame {frame}",fill="#8BE0CF",font=font)
    sheet.save(stage/"qa_contact.jpg",quality=92)
    return [frame for frame, _, _ in entries]
