"""Programmatic multi-resolution icon generator for Offline Regex Studio.

Generates a crisp Deep Charcoal-Plum (#121017) & Electric Gold / Vivid Aqua
(#FACC15 / #2DD4BF) stylized `/.*$/` regex-badge icon saved to `assets/app_icon.ico`.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


BG_CANVAS = (18, 16, 23, 255)      # #121017 Deep Charcoal-Plum
SURFACE = (28, 24, 36, 255)        # #1C1824 Elevated Card Surface
BORDER = (49, 43, 63, 255)         # #312B3F Structural Border
GOLD = (250, 204, 21, 255)         # #FACC15 Electric Gold
AQUA = (45, 212, 191, 255)         # #2DD4BF Vivid Aqua
EMERALD = (52, 211, 153, 255)      # #34D399 Emerald
TEXT_LIGHT = (248, 250, 252, 255)  # #F8FAFC Primary Text


def _load_mono_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Attempt to load Consolas Bold / DejaVuSansMono Bold, falling back gracefully."""
    candidates = [
        "consolab.ttf",
        "C:/Windows/Fonts/consolab.ttf",
        "C:/Windows/Fonts/lucon.ttf",
        "DejaVuSansMono-Bold.ttf",
        "arialbd.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def render_icon_frame(size: int) -> Image.Image:
    """Render a high-contrast regex studio badge at a given square pixel dimension."""
    # Draw at 4x supersampling for crisp anti-aliased edges
    scale = 4
    dim = size * scale
    img = Image.new("RGBA", (dim, dim), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = int(dim * 0.05)
    radius = int(dim * 0.22)

    # Outer rounded badge background
    draw.rounded_rectangle(
        [pad, pad, dim - pad, dim - pad],
        radius=radius,
        fill=BG_CANVAS,
        outline=BORDER,
        width=max(2, int(dim * 0.03)),
    )

    # Subtle inner elevated plate
    inner_pad = int(dim * 0.12)
    inner_radius = int(dim * 0.16)
    draw.rounded_rectangle(
        [inner_pad, inner_pad, dim - inner_pad, dim - inner_pad],
        radius=inner_radius,
        fill=SURFACE,
    )

    # Top accent bar (Electric Gold -> Vivid Aqua split)
    bar_y1 = int(dim * 0.18)
    bar_y2 = int(dim * 0.225)
    bar_x1 = int(dim * 0.20)
    bar_mid = int(dim * 0.56)
    bar_x2 = int(dim * 0.80)
    draw.rounded_rectangle([bar_x1, bar_y1, bar_mid, bar_y2], radius=bar_y2 - bar_y1, fill=GOLD)
    draw.rounded_rectangle([bar_mid + int(dim * 0.025), bar_y1, bar_x2, bar_y2], radius=bar_y2 - bar_y1, fill=AQUA)

    # Bottom railroad node motif (dot --- capsule --- dot)
    rail_y = int(dim * 0.78)
    rail_h = max(2, int(dim * 0.022))
    draw.line([(int(dim * 0.22), rail_y), (int(dim * 0.78), rail_y)], fill=AQUA, width=rail_h)

    dot_r = int(dim * 0.042)
    for cx, color in [(int(dim * 0.22), GOLD), (int(dim * 0.50), EMERALD), (int(dim * 0.78), AQUA)]:
        draw.ellipse([cx - dot_r, rail_y - dot_r, cx + dot_r, rail_y + dot_r], fill=color, outline=BG_CANVAS, width=max(1, int(dim * 0.012)))

    # Stylized `/.*$/` glyph centered in the badge
    if size <= 16:
        # Simplified high-legibility glyph for tiny 16x16 taskbar/titlebar icon
        font = _load_mono_font(int(dim * 0.42))
        text = ".*"
        bbox = draw.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        tx = (dim - tw) // 2 - bbox[0]
        ty = int(dim * 0.48) - th // 2 - bbox[1]
        draw.text((tx, ty), text, font=font, fill=GOLD)
    else:
        font = _load_mono_font(int(dim * 0.27))
        tokens = [
            ("/", AQUA),
            (".*", GOLD),
            ("$", TEXT_LIGHT),
            ("/", AQUA),
        ]
        widths = []
        max_h = 0
        for tok, _ in tokens:
            bb = draw.textbbox((0, 0), tok, font=font)
            widths.append((bb[2] - bb[0], bb[0], bb[1], bb[3] - bb[1]))
            max_h = max(max_h, bb[3] - bb[1])

        gap = int(dim * 0.01)
        total_w = sum(w[0] for w in widths) + gap * (len(tokens) - 1)
        cursor_x = (dim - total_w) // 2
        center_y = int(dim * 0.50)

        for (tok, color), (tw, bx0, by0, th) in zip(tokens, widths):
            ty = center_y - th // 2 - by0
            draw.text((cursor_x - bx0, ty), tok, font=font, fill=color)
            cursor_x += tw + gap

    return img.resize((size, size), Image.Resampling.LANCZOS)


def generate_icon(output_path: Path) -> Path:
    """Generate and save multi-resolution Windows .ico file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sizes = [16, 32, 48, 256]
    frames = [render_icon_frame(s) for s in sizes]
    # Save largest frame as base with all sizes embedded
    frames[-1].save(
        output_path,
        format="ICO",
        sizes=[(s, s) for s in sizes],
        append_images=frames[:-1],
    )
    return output_path


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent
    icon_file = project_root / "assets" / "app_icon.ico"
    saved = generate_icon(icon_file)
    print(f"Generated icon: {saved} ({saved.stat().st_size} bytes)")
