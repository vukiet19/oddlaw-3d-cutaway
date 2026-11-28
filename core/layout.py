"""The same caption, label, callout, watermark and thumbnail layout for every renderer."""
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

PACKAGED_FONT = Path(__file__).resolve().parents[1] / "library/fonts/Inter.ttf"


def font_path(theme=None, assets=None):
    if theme and theme.get("font_asset") and assets and theme["font_asset"] in assets:
        return str(assets[theme["font_asset"]])
    options = [os.environ.get("ODDLAW_FONT"), PACKAGED_FONT, Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"/"segoeuib.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"]
    for p in filter(None, options):
        if Path(p).is_file():
            return str(p)
    raise ValueError("Set ODDLAW_FONT to a local .ttf font")


def _hex_rgb(value):
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))


def _theme_palette(theme):
    t = theme or {}
    card_rgb = _hex_rgb(t.get("card_color", "#0D1B26"))
    card_alpha = round(t.get("card_opacity", 230 / 255) * 255)
    text_rgb = _hex_rgb(t.get("text_color", "#FBF9F4"))
    accent_rgb = _hex_rgb(t.get("accent_color", "#89E8DA"))
    return card_rgb, card_alpha, text_rgb, accent_rgb


def safe_rect(w, h, theme=None):
    sz = (theme or {}).get("safe_zone")
    if not sz:
        return 0, 0, w, h
    return (
        round(w * sz.get("left", 0.0)),
        round(h * sz.get("top", 0.0)),
        round(w * (1.0 - sz.get("right", 0.0))),
        round(h * (1.0 - sz.get("bottom", 0.0))),
    )


def _load_font(font_file, size):
    font = ImageFont.truetype(font_file, size)
    if Path(font_file) == PACKAGED_FONT:
        try:
            font.set_variation_by_axes([32, 680])
        except OSError:
            pass
    return font


def wrapped(text, font, width, draw):
    lines = []
    for paragraph in text.splitlines():
        line = ""
        for word in paragraph.split():
            candidate = (line + " " + word).strip()
            if line and draw.textlength(candidate, font=font) > width:
                lines.append(line)
                line = word
            else:
                line = candidate
        if line:
            lines.append(line)
    return "\n".join(lines)


def card(layer, text, style, active_word=None, theme=None, assets=None, reserved=()):
    w, h = layer.size
    unit = min(w, h)
    proportions = {"label": (.038, .095, .78, .13), "caption": (.051, .77, .80, .23),
                   "thumbnail": (.078, .11, .82, .32)}
    relative_size, anchor, relative_width, max_height = proportions[style]
    if style == "caption" and w > h:
        anchor = .91
    sx0, sy0, sx1, sy1 = safe_rect(w, h, theme)
    x = max(round(w * .075), sx0)
    pad = max(3, round(unit * .023))
    max_w = min(round(w * relative_width), sx1 - x)
    if max_w < 2 * pad + 24:
        raise ValueError(f"{style} width is too narrow inside safe_zone")
    draw = ImageDraw.Draw(layer)
    size = max(9, round(unit * relative_size))
    minimum = max(8, round(size * .72))
    font_file = font_path(theme, assets)
    for size in range(size, minimum - 1, -1):
        font = _load_font(font_file, size)
        lines = wrapped(text, font, max_w - 2 * pad, draw)
        space = max(1, round(size * .15))
        left, top, right, bottom = draw.multiline_textbbox((0, 0), lines, font=font, spacing=space)
        tw, th = right - left, bottom - top
        if tw + 2 * pad <= max_w and th + 2 * pad <= max_height * h:
            break
    else:
        raise ValueError(f"{style} is too long for this format; split the text across shots: {text}")
    if style == "caption":
        y = min(round(h * anchor), sy1) - (th + 2 * pad)
    else:
        y = max(round(h * anchor), sy0)
    y = _avoid_boxes(x, y, tw + 2 * pad, th + 2 * pad, reserved,
                     step=-1 if style == "caption" else 1, gap=max(4, round(unit * .012)))
    box = (x, y, x + tw + 2 * pad, y + th + 2 * pad)
    if (theme or {}).get("safe_zone") and (box[0] < sx0 or box[1] < sy0 or box[2] > sx1 or box[3] > sy1):
        raise ValueError(f"{style} falls outside configured theme.safe_zone: {text}")
    card_rgb, card_alpha, text_rgb, accent_rgb = _theme_palette(theme)
    draw.rounded_rectangle(box, radius=max(3, pad // 2), fill=(*card_rgb, card_alpha))
    # Shape once per line, then colour its coverage mask. All glyphs keep their
    # original kerning, bearings and antialiasing across karaoke transitions.
    single = draw.textbbox((0, 0), "A", font=font)
    pair = draw.multiline_textbbox((0, 0), "A\nA", font=font, spacing=space)
    stride = pair[3] - single[3]
    base = accent_rgb if style == "label" else text_rgb
    colored = Image.new("RGB", (tw + 2 * pad, th + 2 * pad), base)
    coverage = Image.new("L", colored.size, 0)
    glyphs = ImageDraw.Draw(coverage)
    word_index = 0
    for row, line in enumerate(lines.splitlines()):
        origin = (pad - left, pad - top + row * stride)
        glyphs.text(origin, line, font=font, fill=255)
        tokens = line.split()
        if active_word is not None and word_index <= active_word < word_index + len(tokens):
            selected = active_word - word_index
            before = " ".join(tokens[:selected])
            through = " ".join(tokens[:selected + 1])
            half_space = draw.textlength(" ", font=font) / 2
            x0 = round(origin[0] + draw.textlength(before, font=font) + half_space) if selected else 0
            x1 = round(origin[0] + draw.textlength(through, font=font) + half_space) if selected + 1 < len(tokens) else colored.width
            bounds = glyphs.textbbox(origin, line, font=font)
            colored.paste(accent_rgb, (x0, bounds[1], x1, bounds[3]))
        word_index += len(tokens)
    colored.putalpha(coverage)
    layer.alpha_composite(colored, (x, y))
    return box


def render_watermark(layer, theme, assets=None, is_thumbnail=False, occupied=()):
    wm = (theme or {}).get("watermark")
    if not wm or (is_thumbnail and not wm.get("on_thumbnail", False)):
        return None
    w, h = layer.size
    unit = min(w, h)
    sx0, sy0, sx1, sy1 = safe_rect(w, h, theme)
    margin = max(6, round(unit * (0.015 if (theme or {}).get("safe_zone") else 0.05)))
    pos = wm.get("position", "top-right")
    opacity = wm.get("opacity", 0.82)
    card_rgb, card_alpha, _, accent_rgb = _theme_palette(theme)

    if "text" in wm:
        scale = wm.get("scale", 0.030)
        size = max(10, round(unit * scale))
        font = _load_font(font_path(theme, assets), size)
        pad_x = max(8, round(size * 0.52))
        pad_y = max(5, round(size * 0.34))
        probe = ImageDraw.Draw(layer)
        l, t, r, b = probe.textbbox((0, 0), wm["text"], font=font)
        bw, bh = (r - l) + 2 * pad_x, (b - t) + 2 * pad_y
        bx = (sx0 + margin) if pos.endswith("left") else (sx1 - margin - bw)
        by = (sy0 + margin) if pos.startswith("top") else (sy1 - margin - bh)
        by = _avoid_boxes(bx, by, bw, bh, occupied,
                          step=1 if pos.startswith("top") else -1, gap=margin)
        if bx < sx0 or by < sy0 or bx + bw > sx1 or by + bh > sy1:
            raise ValueError("theme.watermark exceeds safe_zone bounds")
        badge = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        bd = ImageDraw.Draw(badge)
        bd.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=max(4, pad_y),
                             fill=(*card_rgb, round(card_alpha * opacity)))
        bd.text((pad_x - l, pad_y - t), wm["text"], font=font,
                fill=(*accent_rgb, round(255 * opacity)))
        layer.alpha_composite(badge, (bx, by))
        return (bx, by, bx + bw, by + bh)

    img_path = assets[wm["asset"]]
    scale = wm.get("scale", 0.12)
    with Image.open(img_path) as raw:
        im = raw.convert("RGBA")
    target_w = max(16, round(unit * scale))
    target_h = max(8, round(im.height * target_w / im.width))
    im = im.resize((target_w, target_h), Image.Resampling.LANCZOS)
    alpha = im.getchannel("A").point(lambda a: round(a * opacity))
    im.putalpha(alpha)
    bx = (sx0 + margin) if pos.endswith("left") else (sx1 - margin - target_w)
    by = (sy0 + margin) if pos.startswith("top") else (sy1 - margin - target_h)
    by = _avoid_boxes(bx, by, target_w, target_h, occupied,
                      step=1 if pos.startswith("top") else -1, gap=margin)
    if bx < sx0 or by < sy0 or bx + target_w > sx1 or by + target_h > sy1:
        raise ValueError("theme.watermark asset exceeds safe_zone bounds")
    layer.alpha_composite(im, (bx, by))
    return (bx, by, bx + target_w, by + target_h)


def _overlaps(a, b, pad=8):
    return not (a[2] + pad <= b[0] or a[0] >= b[2] + pad or a[3] + pad <= b[1] or a[1] >= b[3] + pad)


def _avoid_boxes(x, y, w, h, boxes, *, step, gap):
    """Move inward from the chosen edge past any intersecting rectangle."""
    for box in sorted(boxes, key=lambda b: b[1] if step > 0 else -b[3]):
        if _overlaps((x, y, x + w, y + h), box, gap):
            y = box[3] + gap if step > 0 else box[1] - h - gap
    return y


def render_callouts(layer, callouts_for_frame, theme=None, assets=None, occupied=None):
    if not callouts_for_frame:
        return
    w, h = layer.size
    unit = min(w, h)
    sx0, sy0, sx1, sy1 = safe_rect(w, h, theme)
    edge_pad = max(8, round(unit * 0.015))
    bx_min, by_min = sx0 + edge_pad, sy0 + edge_pad
    bx_max, by_max = sx1 - edge_pad, sy1 - edge_pad
    card_rgb, card_alpha, text_rgb, accent_rgb = _theme_palette(theme)
    font_size = max(11, round(unit * 0.030))
    font = _load_font(font_path(theme, assets), font_size)
    pad = max(5, round(unit * 0.015))
    max_tw = min(round(unit * 0.42), bx_max - bx_min - 2 * pad)
    space = max(1, round(font_size * 0.14))
    placed = list(occupied or [])
    draw = ImageDraw.Draw(layer)

    for c in callouts_for_frame:
        if not c.get("in_front", True):
            continue
        px, py = float(c["px"]), float(c["py"])
        lines = wrapped(c["text"], font, max(40, max_tw), draw)
        l, t, r, b = draw.multiline_textbbox((0, 0), lines, font=font, spacing=space)
        tw, th = r - l, b - t
        bw, bh = tw + 2 * pad, th + 2 * pad
        if bw > bx_max - bx_min or bh > by_max - by_min:
            raise ValueError(f"Callout does not fit inside safe_zone: {c['text']}")

        box_at = c.get("box_at")
        gap = round(unit * 0.09)
        candidates = [
            (round(px - bw / 2), round(py - bh - gap)),
            (round(px + gap * 0.8), round(py - bh / 2)),
            (round(px - bw - gap * 0.8), round(py - bh / 2)),
            (round(px - bw / 2), round(py + gap)),
        ]
        if box_at:
            candidates.insert(0, (round(box_at[0] * w) - bw // 2, round(box_at[1] * h) - bh // 2))
        box = None
        for cand_x, cand_y in candidates:
            x0 = max(bx_min, min(bx_max - bw, cand_x))
            y0 = max(by_min, min(by_max - bh, cand_y))
            cand = (x0, y0, x0 + bw, y0 + bh)
            if not any(_overlaps(cand, o) for o in placed):
                box = cand
                break
        if box is None:
            # Keep the existing cards readable when every placement is blocked.
            continue
        placed.append(box)

        # Leader line from nearest point on callout box edge to projected 3D anchor
        ax = max(box[0], min(round(px), box[2]))
        ay = max(box[1], min(round(py), box[3]))
        tx, ty = round(px), round(py)
        back_w = max(4, round(unit * 0.0055))
        fore_w = max(2, round(unit * 0.0026))
        draw.line((ax, ay, tx, ty), fill=(*card_rgb, 235), width=back_w)
        draw.line((ax, ay, tx, ty), fill=(*accent_rgb, 255), width=fore_w)
        r_out = max(6, round(unit * 0.009))
        r_in = max(3, round(unit * 0.005))
        draw.ellipse((tx - r_out, ty - r_out, tx + r_out, ty + r_out), fill=(*card_rgb, 245))
        draw.ellipse((tx - r_in, ty - r_in, tx + r_in, ty + r_in), fill=(*accent_rgb, 255))

        draw.rounded_rectangle(box, radius=max(4, pad // 2), fill=(*card_rgb, card_alpha))
        draw.multiline_text((box[0] + pad - l, box[1] + pad - t), lines, font=font,
                            spacing=space, fill=(*text_rgb, 255))


def overlay_parts(size, shot, theme=None, assets=None, is_thumbnail=False, reserved=()):
    layer = Image.new("RGBA", size)
    occupied = list(reserved)
    for field in ("caption", "label", "thumbnail"):
        if shot.get(field):
            occupied.append(card(layer, shot[field], field, theme=theme, assets=assets,
                                 reserved=occupied))
    wm_box = render_watermark(layer, theme, assets=assets, is_thumbnail=is_thumbnail, occupied=occupied)
    if wm_box:
        occupied.append(wm_box)
    return layer, occupied


def overlay(size, shot, theme=None, assets=None, callout_frame=None, is_thumbnail=False, reserved=()):
    layer, occupied = overlay_parts(size, shot, theme, assets, is_thumbnail, reserved)
    if callout_frame:
        render_callouts(layer, callout_frame, theme=theme, assets=assets, occupied=occupied)
    return layer
