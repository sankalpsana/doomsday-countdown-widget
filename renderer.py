"""Pillow RGBA renderer for the Avengers: Doomsday horizontal countdown widget."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

WIDGET_W = 640
WIDGET_H = 180
MARGIN = 14
CANVAS_W = WIDGET_W + MARGIN * 2
CANVAS_H = WIDGET_H + MARGIN * 2
SCALE = 2  # Supersampling factor for smooth anti-aliased geometry

FONTS_DIR = Path("C:/Windows/Fonts")
ASSETS_DIR = Path(__file__).resolve().parent / "assets"

THEME_ORDER = ("avengers", "fantastic_four", "xmen", "black_panther")


def scaled_canvas_size(scale: float = 1.0) -> tuple[int, int]:
    """Return output canvas (width, height) in pixels for a given widget scale."""
    return max(320, round(CANVAS_W * scale)), max(100, round(CANVAS_H * scale))


@dataclass(frozen=True)
class ThemePalette:
    key: str
    label: str
    logo_file: str
    logo_opacity: float
    shadow_rgba: tuple[int, int, int, int]
    panel_rgba: tuple[int, int, int, int]
    wash_rgba: tuple[int, int, int, int]
    aura_rgb: tuple[int, int, int]
    dot_matrix_rgba: tuple[int, int, int, int]
    border_rgba: tuple[int, int, int, int]
    sheen_rgba: tuple[int, int, int, int]
    bracket_rgba: tuple[int, int, int, int]
    tile_fill_rgba: tuple[int, int, int, int]
    tile_outline_rgba: tuple[int, int, int, int]
    tile_sheen_rgba: tuple[int, int, int, int]
    status_dot_glow_rgba: tuple[int, int, int, int]
    status_dot_rgba: tuple[int, int, int, int]
    title_rgba: tuple[int, int, int, int]
    meta_rgba: tuple[int, int, int, int]
    digit_glow_rgba: tuple[int, int, int, int]
    digit_rgba: tuple[int, int, int, int]
    unit_label_rgba: tuple[int, int, int, int]
    colon_glow_rgba: tuple[int, int, int, int]
    colon_rgba: tuple[int, int, int, int]
    status_rgba: tuple[int, int, int, int]
    footer_rgba: tuple[int, int, int, int]


THEMES: dict[str, ThemePalette] = {
    "avengers": ThemePalette(
        key="avengers",
        label="Avengers (Green)",
        logo_file="avengers.png",
        logo_opacity=0.84,
        shadow_rgba=(16, 185, 129, 95),
        panel_rgba=(5, 16, 10, 238),
        wash_rgba=(22, 163, 74, 58),
        aura_rgb=(34, 197, 94),
        dot_matrix_rgba=(74, 222, 128, 28),
        border_rgba=(74, 222, 128, 145),
        sheen_rgba=(187, 247, 208, 75),
        bracket_rgba=(74, 222, 128, 195),
        tile_fill_rgba=(3, 14, 8, 155),
        tile_outline_rgba=(74, 222, 128, 95),
        tile_sheen_rgba=(134, 239, 172, 65),
        status_dot_glow_rgba=(74, 222, 128, 150),
        status_dot_rgba=(134, 239, 172, 255),
        title_rgba=(134, 239, 172, 245),
        meta_rgba=(167, 243, 208, 195),
        digit_glow_rgba=(74, 222, 128, 185),
        digit_rgba=(240, 253, 244, 255),
        unit_label_rgba=(74, 222, 128, 220),
        colon_glow_rgba=(74, 222, 128, 140),
        colon_rgba=(110, 231, 183, 210),
        status_rgba=(74, 222, 128, 200),
        footer_rgba=(134, 239, 172, 150),
    ),
    "fantastic_four": ThemePalette(
        key="fantastic_four",
        label="Fantastic Four (Blue)",
        logo_file="fantastic_four.png",
        logo_opacity=0.74,
        shadow_rgba=(59, 130, 246, 98),
        panel_rgba=(5, 13, 25, 238),
        wash_rgba=(37, 99, 235, 64),
        aura_rgb=(59, 130, 246),
        dot_matrix_rgba=(96, 165, 250, 28),
        border_rgba=(96, 165, 250, 155),
        sheen_rgba=(191, 219, 254, 80),
        bracket_rgba=(96, 165, 250, 200),
        tile_fill_rgba=(4, 11, 22, 160),
        tile_outline_rgba=(96, 165, 250, 100),
        tile_sheen_rgba=(147, 197, 253, 70),
        status_dot_glow_rgba=(59, 130, 246, 160),
        status_dot_rgba=(147, 197, 253, 255),
        title_rgba=(147, 197, 253, 245),
        meta_rgba=(191, 219, 254, 195),
        digit_glow_rgba=(59, 130, 246, 185),
        digit_rgba=(239, 246, 255, 255),
        unit_label_rgba=(96, 165, 250, 225),
        colon_glow_rgba=(59, 130, 246, 145),
        colon_rgba=(147, 197, 253, 215),
        status_rgba=(96, 165, 250, 210),
        footer_rgba=(147, 197, 253, 155),
    ),
    "xmen": ThemePalette(
        key="xmen",
        label="X-Men (Yellow)",
        logo_file="xmen.png",
        logo_opacity=0.78,
        shadow_rgba=(250, 204, 21, 90),
        panel_rgba=(18, 13, 4, 238),
        wash_rgba=(234, 179, 8, 56),
        aura_rgb=(250, 204, 21),
        dot_matrix_rgba=(250, 204, 21, 26),
        border_rgba=(250, 204, 21, 155),
        sheen_rgba=(254, 240, 138, 80),
        bracket_rgba=(250, 204, 21, 200),
        tile_fill_rgba=(15, 11, 3, 164),
        tile_outline_rgba=(250, 204, 21, 100),
        tile_sheen_rgba=(253, 224, 71, 70),
        status_dot_glow_rgba=(234, 179, 8, 160),
        status_dot_rgba=(253, 224, 71, 255),
        title_rgba=(253, 224, 71, 245),
        meta_rgba=(254, 240, 138, 195),
        digit_glow_rgba=(234, 179, 8, 180),
        digit_rgba=(254, 252, 232, 255),
        unit_label_rgba=(250, 204, 21, 225),
        colon_glow_rgba=(234, 179, 8, 145),
        colon_rgba=(253, 224, 71, 215),
        status_rgba=(250, 204, 21, 210),
        footer_rgba=(253, 224, 71, 155),
    ),
    "black_panther": ThemePalette(
        key="black_panther",
        label="Black Panther (Violet)",
        logo_file="black_panther.png",
        logo_opacity=0.74,
        shadow_rgba=(168, 85, 247, 100),
        panel_rgba=(13, 6, 22, 238),
        wash_rgba=(147, 51, 234, 66),
        aura_rgb=(168, 85, 247),
        dot_matrix_rgba=(192, 132, 252, 28),
        border_rgba=(192, 132, 252, 155),
        sheen_rgba=(233, 213, 255, 80),
        bracket_rgba=(192, 132, 252, 200),
        tile_fill_rgba=(11, 5, 20, 164),
        tile_outline_rgba=(192, 132, 252, 105),
        tile_sheen_rgba=(216, 180, 254, 70),
        status_dot_glow_rgba=(168, 85, 247, 165),
        status_dot_rgba=(216, 180, 254, 255),
        title_rgba=(216, 180, 254, 245),
        meta_rgba=(233, 213, 255, 195),
        digit_glow_rgba=(168, 85, 247, 185),
        digit_rgba=(250, 245, 255, 255),
        unit_label_rgba=(192, 132, 252, 225),
        colon_glow_rgba=(168, 85, 247, 150),
        colon_rgba=(216, 180, 254, 215),
        status_rgba=(192, 132, 252, 210),
        footer_rgba=(216, 180, 254, 155),
    ),
}


def _rgb_hex(rgb: tuple[int, int, int]) -> str:
    return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"


def _mix_rgb(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(max(0, min(255, int(round(va + (vb - va) * t)))) for va, vb in zip(a, b))  # type: ignore[return-value]


def get_theme_ui_colors(theme_key: str) -> dict[str, str]:
    """Return hex color tokens for menus and Tk dialogs matching the active theme."""
    theme = THEMES.get(theme_key, THEMES["avengers"])
    panel = theme.panel_rgba[:3]
    aura = theme.aura_rgb
    title = theme.title_rgba[:3]
    digit = theme.digit_rgba[:3]
    muted = _mix_rgb(panel, title, 0.45)

    return {
        "bg": _rgb_hex(_mix_rgb(panel, (0, 0, 0), 0.15)),
        "surface": _rgb_hex(_mix_rgb(panel, aura, 0.10)),
        "surface_alt": _rgb_hex(_mix_rgb(panel, aura, 0.18)),
        "fg": _rgb_hex(digit),
        "label": _rgb_hex(title),
        "muted": _rgb_hex(muted),
        "accent": _rgb_hex(_mix_rgb(aura, (0, 0, 0), 0.12)),
        "accent_hover": _rgb_hex(aura),
        "border": _rgb_hex(_mix_rgb(panel, aura, 0.42)),
        "btn_bg": _rgb_hex(_mix_rgb(panel, aura, 0.16)),
        "btn_hover": _rgb_hex(_mix_rgb(panel, aura, 0.34)),
        "today_bg": _rgb_hex(_mix_rgb(panel, aura, 0.28)),
    }


def _ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _ease_in_quad(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t


def _ease_out_quad(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) * (1.0 - t)


def _ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    inv = 1.0 - t
    return 1.0 - inv * inv * inv


def _lerp_tuple(a: tuple[int, ...], b: tuple[int, ...], t: float) -> tuple[int, ...]:
    return tuple(int(round(va + (vb - va) * t)) for va, vb in zip(a, b))


def _lerp_theme(t1: ThemePalette, t2: ThemePalette, t: float) -> ThemePalette:
    return ThemePalette(
        key=f"{t1.key}->{t2.key}",
        label=t2.label,
        logo_file=t2.logo_file,
        logo_opacity=t1.logo_opacity + (t2.logo_opacity - t1.logo_opacity) * t,
        shadow_rgba=_lerp_tuple(t1.shadow_rgba, t2.shadow_rgba, t),  # type: ignore[arg-type]
        panel_rgba=_lerp_tuple(t1.panel_rgba, t2.panel_rgba, t),  # type: ignore[arg-type]
        wash_rgba=_lerp_tuple(t1.wash_rgba, t2.wash_rgba, t),  # type: ignore[arg-type]
        aura_rgb=_lerp_tuple(t1.aura_rgb, t2.aura_rgb, t),  # type: ignore[arg-type]
        dot_matrix_rgba=_lerp_tuple(t1.dot_matrix_rgba, t2.dot_matrix_rgba, t),  # type: ignore[arg-type]
        border_rgba=_lerp_tuple(t1.border_rgba, t2.border_rgba, t),  # type: ignore[arg-type]
        sheen_rgba=_lerp_tuple(t1.sheen_rgba, t2.sheen_rgba, t),  # type: ignore[arg-type]
        bracket_rgba=_lerp_tuple(t1.bracket_rgba, t2.bracket_rgba, t),  # type: ignore[arg-type]
        tile_fill_rgba=_lerp_tuple(t1.tile_fill_rgba, t2.tile_fill_rgba, t),  # type: ignore[arg-type]
        tile_outline_rgba=_lerp_tuple(t1.tile_outline_rgba, t2.tile_outline_rgba, t),  # type: ignore[arg-type]
        tile_sheen_rgba=_lerp_tuple(t1.tile_sheen_rgba, t2.tile_sheen_rgba, t),  # type: ignore[arg-type]
        status_dot_glow_rgba=_lerp_tuple(t1.status_dot_glow_rgba, t2.status_dot_glow_rgba, t),  # type: ignore[arg-type]
        status_dot_rgba=_lerp_tuple(t1.status_dot_rgba, t2.status_dot_rgba, t),  # type: ignore[arg-type]
        title_rgba=_lerp_tuple(t1.title_rgba, t2.title_rgba, t),  # type: ignore[arg-type]
        meta_rgba=_lerp_tuple(t1.meta_rgba, t2.meta_rgba, t),  # type: ignore[arg-type]
        digit_glow_rgba=_lerp_tuple(t1.digit_glow_rgba, t2.digit_glow_rgba, t),  # type: ignore[arg-type]
        digit_rgba=_lerp_tuple(t1.digit_rgba, t2.digit_rgba, t),  # type: ignore[arg-type]
        unit_label_rgba=_lerp_tuple(t1.unit_label_rgba, t2.unit_label_rgba, t),  # type: ignore[arg-type]
        colon_glow_rgba=_lerp_tuple(t1.colon_glow_rgba, t2.colon_glow_rgba, t),  # type: ignore[arg-type]
        colon_rgba=_lerp_tuple(t1.colon_rgba, t2.colon_rgba, t),  # type: ignore[arg-type]
        status_rgba=_lerp_tuple(t1.status_rgba, t2.status_rgba, t),  # type: ignore[arg-type]
        footer_rgba=_lerp_tuple(t1.footer_rgba, t2.footer_rgba, t),  # type: ignore[arg-type]
    )


def _load_font(candidates: tuple[str, ...], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in candidates:
        path = FONTS_DIR / name
        if path.exists():
            try:
                return ImageFont.truetype(str(path), size=max(8, size))
            except OSError:
                continue
    return ImageFont.load_default()


@lru_cache(maxsize=32)
def _get_fonts(days_len: int, scale: float) -> dict[str, ImageFont.FreeTypeFont | ImageFont.ImageFont]:
    base_digit = 44 if days_len <= 2 else (38 if days_len == 3 else 32)
    return {
        "title": _load_font(("bahnschrift.ttf", "segoeuib.ttf", "arialbd.ttf"), round(15 * scale)),
        "meta": _load_font(("consola.ttf", "segoeui.ttf", "arial.ttf"), round(12 * scale)),
        "digit": _load_font(("consolab.ttf", "consola.ttf", "arialbd.ttf"), round(base_digit * scale)),
        "colon": _load_font(("consolab.ttf", "consola.ttf", "arialbd.ttf"), round(36 * scale)),
        "label": _load_font(("bahnschrift.ttf", "segoeuib.ttf", "arialbd.ttf"), round(12 * scale)),
        "status": _load_font(("bahnschrift.ttf", "segoeui.ttf", "arial.ttf"), round(12 * scale)),
    }


@lru_cache(maxsize=8)
def _load_base_logo(logo_file: str) -> Image.Image | None:
    """Load and pre-size the emblem PNG with subtle bloom baked in."""
    logo_path = ASSETS_DIR / logo_file
    if not logo_path.exists():
        return None
    logo = Image.open(logo_path).convert("RGBA")
    base_dim = int(WIDGET_H * SCALE * 0.88)
    logo.thumbnail((base_dim, base_dim), Image.Resampling.LANCZOS)

    pad = 12 * SCALE
    canvas = Image.new("RGBA", (logo.width + pad * 2, logo.height + pad * 2), (0, 0, 0, 0))
    canvas.paste(logo, (pad, pad), logo)
    bloom = canvas.filter(ImageFilter.GaussianBlur(radius=4 * SCALE))
    br, bg, bb, ba = bloom.split()
    ba = ba.point([int(v * 0.35) for v in range(256)])
    out = Image.merge("RGBA", (br, bg, bb, ba))
    out.alpha_composite(canvas)
    return out


@lru_cache(maxsize=1)
def _get_geometry_masks() -> dict[str, object]:
    """Precompute blurred & clipped grayscale masks once for fast 30fps theme transitions."""
    w = CANVAS_W * SCALE
    h = CANVAS_H * SCALE
    m = MARGIN * SCALE
    ww = WIDGET_W * SCALE
    wh = WIDGET_H * SCALE
    radius = 18 * SCALE
    cx, cy = w // 2, h // 2

    shadow_l = Image.new("L", (w, h), 0)
    ImageDraw.Draw(shadow_l).rounded_rectangle(
        (m, m + 2 * SCALE, m + ww, m + wh + 2 * SCALE), radius=radius, fill=255
    )
    shadow_l = shadow_l.filter(ImageFilter.GaussianBlur(radius=9 * SCALE))

    panel_clip = Image.new("L", (w, h), 0)
    ImageDraw.Draw(panel_clip).rounded_rectangle((m, m, m + ww, m + wh), radius=radius, fill=255)

    wash_l = Image.new("L", (w, h), 0)
    ImageDraw.Draw(wash_l).ellipse(
        (cx - 210 * SCALE, cy - 90 * SCALE, cx + 210 * SCALE, cy + 90 * SCALE), fill=255
    )
    wash_l = wash_l.filter(ImageFilter.GaussianBlur(radius=36 * SCALE))

    dots_l = Image.new("L", (w, h), 0)
    dd = ImageDraw.Draw(dots_l)
    step = 16 * SCALE
    for gx in range(m + step, m + ww - step // 2, step):
        for gy in range(m + step, m + wh - step // 2, step):
            dd.ellipse((gx - SCALE, gy - SCALE, gx + SCALE, gy + SCALE), fill=255)

    emblem_radius = 84 * SCALE
    emblem_cy = cy + 2 * SCALE
    aura_rgba = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ard = ImageDraw.Draw(aura_rgba)
    for r, alpha in ((int(emblem_radius * 1.18), 24), (int(emblem_radius * 0.88), 36), (int(emblem_radius * 0.56), 46)):
        ard.ellipse((cx - r, emblem_cy - r, cx + r, emblem_cy + r), fill=(255, 255, 255, alpha))
    aura_l = aura_rgba.filter(ImageFilter.GaussianBlur(radius=18 * SCALE)).split()[3]

    dot_cx = (MARGIN + 24) * SCALE
    dot_cy = (MARGIN + 26) * SCALE
    dot_glow_l = Image.new("L", (w, h), 0)
    ImageDraw.Draw(dot_glow_l).ellipse(
        (dot_cx - 9 * SCALE, dot_cy - 9 * SCALE, dot_cx + 9 * SCALE, dot_cy + 9 * SCALE), fill=255
    )
    dot_glow_l = dot_glow_l.filter(ImageFilter.GaussianBlur(radius=4 * SCALE))

    tile_w = 126
    tile_h = 88
    gap = 28
    total_row_w = tile_w * 4 + gap * 3
    start_x = MARGIN + (WIDGET_W - total_row_w) // 2
    tile_y = MARGIN + 48
    tile_boxes_1x = [
        (start_x + idx * (tile_w + gap), tile_y, start_x + idx * (tile_w + gap) + tile_w, tile_y + tile_h)
        for idx in range(4)
    ]

    return {
        "shadow_l": shadow_l,
        "panel_clip": panel_clip,
        "wash_l": wash_l,
        "dots_l": dots_l,
        "aura_l": aura_l,
        "dot_glow_l": dot_glow_l,
        "tile_boxes_1x": tile_boxes_1x,
    }


def _tint_mask(mask: Image.Image, rgb: tuple[int, int, int], alpha_scale: float = 1.0) -> Image.Image:
    out = Image.new("RGBA", mask.size, (*rgb, 0))
    if alpha_scale >= 0.999:
        out.putalpha(mask)
    else:
        s = max(0.0, min(1.0, alpha_scale))
        out.putalpha(mask.point([int(v * s) for v in range(256)]))
    return out


def _draw_fallback_avengers_emblem(base: Image.Image, cx: int, cy: int, radius: int, aura_rgb: tuple[int, int, int]) -> None:
    emblem = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ed = ImageDraw.Draw(emblem)
    ring_r = int(radius * 0.78)
    ring_w = max(8, int(radius * 0.10))
    ring_bbox = (cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r)
    ed.arc(ring_bbox, start=310, end=238, fill=(*aura_rgb, 92), width=ring_w)
    ed.arc(ring_bbox, start=252, end=292, fill=(*aura_rgb, 70), width=ring_w)
    s = radius / 100.0
    ed.polygon([(cx + 2 * s, cy - 86 * s), (cx - 64 * s, cy + 78 * s), (cx - 38 * s, cy + 78 * s), (cx + 15 * s, cy - 58 * s)], fill=(*aura_rgb, 115))
    ed.polygon([(cx + 2 * s, cy - 86 * s), (cx + 26 * s, cy - 86 * s), (cx + 26 * s, cy + 62 * s), (cx + 2 * s, cy + 62 * s)], fill=(*aura_rgb, 115))
    base.alpha_composite(emblem)


def _paste_logo(
    panel: Image.Image,
    cx: int,
    cy: int,
    theme: ThemePalette,
    scale_factor: float,
    opacity_factor: float,
    fast_resample: bool,
) -> None:
    if opacity_factor <= 0.01 or scale_factor <= 0.05:
        return

    base_logo = _load_base_logo(theme.logo_file)
    if base_logo is None:
        _draw_fallback_avengers_emblem(panel, cx, cy, int(84 * SCALE * scale_factor), theme.aura_rgb)
        return

    if abs(scale_factor - 1.0) > 0.005:
        nw = max(4, int(round(base_logo.width * scale_factor)))
        nh = max(4, int(round(base_logo.height * scale_factor)))
        resample = Image.Resampling.BILINEAR if fast_resample else Image.Resampling.LANCZOS
        logo = base_logo.resize((nw, nh), resample)
    else:
        logo = base_logo

    alpha_mul = max(0.0, min(1.0, theme.logo_opacity * opacity_factor))
    if alpha_mul < 0.999:
        r_ch, g_ch, b_ch, a_ch = logo.split()
        a_ch = a_ch.point([int(v * alpha_mul) for v in range(256)])
        logo = Image.merge("RGBA", (r_ch, g_ch, b_ch, a_ch))

    lx = cx - logo.width // 2
    ly = cy - logo.height // 2
    panel.alpha_composite(logo, dest=(lx, ly))


def _render_background_shell(
    palette: ThemePalette,
    logos: list[tuple[ThemePalette, float, float]],
    scale: float,
    fast_resample: bool,
    border_pulse: float = 0.0,
) -> tuple[Image.Image, list[tuple[int, int, int, int]]]:
    """Compose the panel shell, aura, logos, borders, tiles, and header dot."""
    masks = _get_geometry_masks()
    shadow_l: Image.Image = masks["shadow_l"]  # type: ignore[assignment]
    panel_clip: Image.Image = masks["panel_clip"]  # type: ignore[assignment]
    wash_l: Image.Image = masks["wash_l"]  # type: ignore[assignment]
    dots_l: Image.Image = masks["dots_l"]  # type: ignore[assignment]
    aura_l: Image.Image = masks["aura_l"]  # type: ignore[assignment]
    dot_glow_l: Image.Image = masks["dot_glow_l"]  # type: ignore[assignment]
    tile_boxes_1x: list[tuple[int, int, int, int]] = masks["tile_boxes_1x"]  # type: ignore[assignment]

    w = CANVAS_W * SCALE
    h = CANVAS_H * SCALE
    m = MARGIN * SCALE
    ww = WIDGET_W * SCALE
    wh = WIDGET_H * SCALE
    radius = 18 * SCALE
    cx, cy = w // 2, h // 2

    shadow_alpha = min(1.0, (palette.shadow_rgba[3] / 255.0) + 0.25 * border_pulse)
    img = _tint_mask(shadow_l, palette.shadow_rgba[:3], shadow_alpha)

    panel = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(panel).rounded_rectangle((m, m, m + ww, m + wh), radius=radius, fill=palette.panel_rgba)
    panel.alpha_composite(_tint_mask(wash_l, palette.wash_rgba[:3], palette.wash_rgba[3] / 255.0))
    panel.alpha_composite(_tint_mask(dots_l, palette.dot_matrix_rgba[:3], palette.dot_matrix_rgba[3] / 255.0))
    panel.alpha_composite(_tint_mask(aura_l, palette.aura_rgb, min(1.0, 1.0 + 0.35 * border_pulse)))

    for logo_theme, logo_scale, logo_opacity in logos:
        _paste_logo(panel, cx, cy + 2 * SCALE, logo_theme, logo_scale, logo_opacity, fast_resample=fast_resample)

    clipped = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    clipped.paste(panel, (0, 0), panel_clip)
    img.alpha_composite(clipped)

    border_col = palette.border_rgba
    if border_pulse > 0.0:
        br, bg, bb, ba = border_col
        border_col = (
            min(255, int(br + (250 - br) * 0.45 * border_pulse)),
            min(255, int(bg + (220 - bg) * 0.45 * border_pulse)),
            min(255, int(bb + (90 - bb) * 0.45 * border_pulse)),
            min(255, int(ba + (255 - ba) * 0.65 * border_pulse)),
        )

    bd = ImageDraw.Draw(img)
    bd.rounded_rectangle(
        (m, m, m + ww, m + wh),
        radius=radius,
        outline=border_col,
        width=max(2, int(1.5 * SCALE)),
    )
    bd.line(
        (m + radius, m + 2 * SCALE, m + ww - radius, m + 2 * SCALE),
        fill=palette.sheen_rgba,
        width=SCALE,
    )

    b_len = 10 * SCALE
    b_pad = 11 * SCALE
    b_w = 2 * SCALE
    x0, y0, x1, y1 = m + b_pad, m + b_pad, m + ww - b_pad, m + wh - b_pad
    for pts in (
        [(x0, y0 + b_len), (x0, y0), (x0 + b_len, y0)],
        [(x1 - b_len, y0), (x1, y0), (x1, y0 + b_len)],
        [(x0, y1 - b_len), (x0, y1), (x0 + b_len, y1)],
        [(x1 - b_len, y1), (x1, y1), (x1, y1 - b_len)],
    ):
        bd.line(pts, fill=palette.bracket_rgba, width=b_w)

    tiles_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    td = ImageDraw.Draw(tiles_layer)
    for tx0, ty0, tx1, ty1 in tile_boxes_1x:
        sx0, sy0, sx1, sy1 = tx0 * SCALE, ty0 * SCALE, tx1 * SCALE, ty1 * SCALE
        td.rounded_rectangle(
            (sx0, sy0, sx1, sy1),
            radius=12 * SCALE,
            fill=palette.tile_fill_rgba,
            outline=palette.tile_outline_rgba,
            width=SCALE,
        )
        td.line(
            (sx0 + 10 * SCALE, sy0 + SCALE, sx1 - 10 * SCALE, sy0 + SCALE),
            fill=palette.tile_sheen_rgba,
            width=SCALE,
        )
    img.alpha_composite(tiles_layer)

    dot_cx = (MARGIN + 24) * SCALE
    dot_cy = (MARGIN + 26) * SCALE
    dot_r = 4 * SCALE
    img.alpha_composite(_tint_mask(dot_glow_l, palette.status_dot_glow_rgba[:3], palette.status_dot_glow_rgba[3] / 255.0))
    ImageDraw.Draw(img).ellipse(
        (dot_cx - dot_r, dot_cy - dot_r, dot_cx + dot_r, dot_cy + dot_r),
        fill=palette.status_dot_rgba,
    )

    out_w, out_h = scaled_canvas_size(scale)
    resample = Image.Resampling.BILINEAR if fast_resample else Image.Resampling.LANCZOS
    scaled_boxes = [
        (round(tx0 * scale), round(ty0 * scale), round(tx1 * scale), round(ty1 * scale))
        for tx0, ty0, tx1, ty1 in tile_boxes_1x
    ]
    return img.resize((out_w, out_h), resample), scaled_boxes


@lru_cache(maxsize=24)
def _build_static_background(theme_key: str, scale: float) -> tuple[Image.Image, list[tuple[int, int, int, int]]]:
    """Pre-render and cache steady-state background for a theme and scale."""
    theme = THEMES.get(theme_key, THEMES["avengers"])
    return _render_background_shell(theme, [(theme, 1.0, 1.0)], scale=scale, fast_resample=False)


def _build_transition_background(
    from_key: str,
    to_key: str,
    progress: float,
    scale: float,
    border_pulse: float = 0.0,
) -> tuple[Image.Image, ThemePalette, list[tuple[int, int, int, int]]]:
    """Render an animated frame where the old logo zooms toward the viewer and the new logo zooms forward from the back."""
    t_from = THEMES.get(from_key, THEMES["avengers"])
    t_to = THEMES.get(to_key, THEMES["avengers"])
    p = max(0.0, min(1.0, progress))

    color_t = _ease_in_out(p)
    palette = _lerp_theme(t_from, t_to, color_t)

    out_scale = 1.0 + 0.62 * _ease_in_quad(p)
    out_opacity = max(0.0, 1.0 - _ease_out_quad(min(1.0, p / 0.78)))

    p_in = max(0.0, min(1.0, (p - 0.14) / 0.86))
    in_scale = 0.36 + 0.64 * _ease_out_cubic(p_in)
    in_opacity = _ease_out_cubic(p_in)

    logos = [
        (t_to, in_scale, in_opacity),
        (t_from, out_scale, out_opacity),
    ]
    bg, tile_boxes = _render_background_shell(
        palette, logos, scale=scale, fast_resample=True, border_pulse=border_pulse
    )
    return bg, palette, tile_boxes


def render_widget_frame(
    event_name: str,
    target_label: str,
    days: int,
    hours: int,
    minutes: int,
    seconds: int,
    is_reached: bool,
    locked: bool,
    always_on_top: bool,
    desktop_only: bool = False,
    theme_key: str = "avengers",
    next_theme_key: str | None = None,
    transition_progress: float = 0.0,
    scale: float = 1.0,
    progress_ratio: float | None = None,
    elapsed_units: tuple[int, int, int, int] | None = None,
    finale_pulse: float = 0.0,
    click_through: bool = False,
    hover_paused: bool = False,
) -> Image.Image:
    """Composite live countdown text, progress bar, and status onto the active or transitioning theme."""
    if next_theme_key and next_theme_key != theme_key and 0.0 < transition_progress < 1.0:
        bg, theme, tile_boxes = _build_transition_background(
            theme_key,
            next_theme_key,
            transition_progress,
            scale=scale,
            border_pulse=finale_pulse if is_reached else 0.0,
        )
    else:
        theme = THEMES.get(theme_key, THEMES["avengers"])
        if is_reached and finale_pulse > 0.0:
            bg, tile_boxes = _render_background_shell(
                theme, [(theme, 1.0, 1.0)], scale=scale, fast_resample=True, border_pulse=finale_pulse
            )
        else:
            bg, tile_boxes = _build_static_background(theme.key, scale)

    frame = bg.copy()
    days_str = f"{days:02d}"
    fonts = _get_fonts(len(days_str), scale)

    def sx(v: float) -> int:
        return round(v * scale)

    glow = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    fd = ImageDraw.Draw(frame)

    title_text = (event_name.strip() or "UNTITLED EVENT").upper()
    if len(title_text) > 30:
        title_text = title_text[:28] + "..."
    fd.text(
        (sx(MARGIN + 36), sx(MARGIN + 26)),
        title_text,
        font=fonts["title"],
        fill=theme.title_rgba,
        anchor="lm",
    )

    fd.text(
        (sx(MARGIN + WIDGET_W - 20), sx(MARGIN + 26)),
        target_label,
        font=fonts["meta"],
        fill=theme.meta_rgba,
        anchor="rm",
    )

    units = [
        (days_str, "DAYS"),
        (f"{hours:02d}", "HOURS"),
        (f"{minutes:02d}", "MIN"),
        (f"{seconds:02d}", "SEC"),
    ]

    digit_glow_col = theme.digit_glow_rgba
    if is_reached:
        digit_glow_col = (250, 204, 21, min(255, int(140 + 100 * finale_pulse)))

    for idx, ((num_str, unit_label), (tx0, ty0, tx1, _)) in enumerate(zip(units, tile_boxes)):
        cx = (tx0 + tx1) // 2
        digit_y = ty0 + sx(34)
        label_y = ty0 + sx(70)

        gd.text((cx, digit_y), num_str, font=fonts["digit"], fill=digit_glow_col, anchor="mm")
        fd.text((cx, digit_y), num_str, font=fonts["digit"], fill=theme.digit_rgba, anchor="mm")
        fd.text((cx, label_y), unit_label, font=fonts["label"], fill=theme.unit_label_rgba, anchor="mm")

        if idx < 3:
            colon_x = tx1 + sx(14)
            colon_y = ty0 + sx(33)
            gd.text((colon_x, colon_y), ":", font=fonts["colon"], fill=theme.colon_glow_rgba, anchor="mm")
            fd.text((colon_x, colon_y), ":", font=fonts["colon"], fill=theme.colon_rgba, anchor="mm")

    glow = glow.filter(ImageFilter.GaussianBlur(radius=max(2, round(4 * scale))))
    frame = Image.alpha_composite(frame, glow)
    fd = ImageDraw.Draw(frame)
    for (num_str, _), (tx0, ty0, tx1, _) in zip(units, tile_boxes):
        cx = (tx0 + tx1) // 2
        fd.text((cx, ty0 + sx(34)), num_str, font=fonts["digit"], fill=theme.digit_rgba, anchor="mm")

    # Bottom status line
    if is_reached:
        if elapsed_units is not None:
            ed, eh, em, es = elapsed_units
            status_left = f"EVENT REACHED  •  T+{ed}D {eh:02d}:{em:02d}:{es:02d}"
        else:
            status_left = "EVENT REACHED"
        left_col = (253, 224, 71, min(255, int(205 + 50 * finale_pulse)))
    else:
        status_left = "LIVE PROTOCOL ACTIVE"
        left_col = theme.status_rgba

    flags: list[str] = []
    if hover_paused:
        flags.append("PAUSED")
    if click_through:
        flags.append("CLICK-THROUGH")
    if desktop_only:
        flags.append("DESKTOP ONLY")
    elif always_on_top:
        flags.append("PINNED")
    if locked:
        flags.append("LOCKED")
    flags.append("RIGHT-CLICK MENU")
    status_right = "  |  ".join(flags)

    fd.text(
        (sx(MARGIN + 22), sx(MARGIN + WIDGET_H - 22)),
        status_left,
        font=fonts["status"],
        fill=left_col,
        anchor="lm",
    )
    fd.text(
        (sx(MARGIN + WIDGET_W - 20), sx(MARGIN + WIDGET_H - 22)),
        status_right,
        font=fonts["meta"],
        fill=theme.footer_rgba,
        anchor="rm",
    )

    # Sleek bottom progress bar (alpha-composited so it never punches through panel opacity)
    if progress_ratio is not None:
        ratio = max(0.0, min(1.0, progress_ratio))
        bar_x0 = sx(MARGIN + 22)
        bar_x1 = sx(MARGIN + WIDGET_W - 22)
        bar_h = max(2, sx(3))
        bar_y0 = sx(MARGIN + WIDGET_H - 9)
        bar_y1 = bar_y0 + bar_h
        ar, ag, ab = theme.aura_rgb
        bar_layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        bd_bar = ImageDraw.Draw(bar_layer)
        bd_bar.rounded_rectangle((bar_x0, bar_y0, bar_x1, bar_y1), radius=bar_h, fill=(ar, ag, ab, 68))
        fill_w = int((bar_x1 - bar_x0) * ratio)
        if fill_w >= bar_h:
            fill_col = (250, 204, 21, 225) if is_reached else (ar, ag, ab, 215)
            bd_bar.rounded_rectangle((bar_x0, bar_y0, bar_x0 + fill_w, bar_y1), radius=bar_h, fill=fill_col)
            tip_x = bar_x0 + fill_w
            bd_bar.ellipse((tip_x - bar_h, bar_y0 - 1, tip_x + 1, bar_y1 + 1), fill=(255, 255, 255, 220))
        frame = Image.alpha_composite(frame, bar_layer)

    return frame
