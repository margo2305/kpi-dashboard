import math
from html import escape

YELLOW, DARK, RED, GREEN, ORANGE, GRAY, MUTED_BAR = "#FFD600", "#222222", "#E53935", "#2e7d32", "#FB8C00", "#9e9e9e", "#b0b7c3"
BAR_YELLOW = "#FBCF28"
PALETTE = [YELLOW, DARK, RED, GRAY]


def fmt(value):
    if isinstance(value, float) and not value.is_integer():
        return f"{value:,.1f}".replace(",", "\u00a0").replace(".", ",")
    return f"{int(value):,}".replace(",", "\u00a0")


def nice_max(value):
    if value <= 0:
        return 1
    magnitude = 10 ** (len(str(int(value))) - 1) if value >= 1 else 1
    for step in (1, 2, 4, 8, 10):
        if value <= step * magnitude:
            return step * magnitude
    return 10 * magnitude


def line_chart(labels, values, width=640, height=260):
    left, right, top, bottom = 52, 18, 16, 34
    plot_w, plot_h = width - left - right, height - top - bottom
    top_value = nice_max(max(list(values) + [1]))
    count = len(values)
    xs = [left + (plot_w * i / (count - 1) if count > 1 else plot_w / 2) for i in range(count)]
    ys = [top + plot_h * (1 - v / top_value) for v in values]
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="График публикаций по годам">']
    for i in range(5):
        y = top + plot_h * (1 - i / 4)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="#e6e6e6"/>')
        parts.append(f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="12" fill="#777">'
                     f'{fmt(top_value * i / 4)}</text>')
    points = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    parts.append(f'<polyline class="draw" pathLength="1" points="{points}" fill="none" stroke="{DARK}" stroke-width="2"/>')
    for i, (x, y, label, value) in enumerate(zip(xs, ys, labels, values)):
        parts.append(f'<circle class="dot-pt" style="--i:{i}" cx="{x:.1f}" cy="{y:.1f}" r="6" fill="{YELLOW}" stroke="{DARK}" stroke-width="2">'
                     f'<title>{escape(str(label))}: {fmt(value)}</title></circle>')
        parts.append(f'<text x="{x:.1f}" y="{height - 10}" text-anchor="middle" font-size="12" fill="#555">'
                     f'{escape(str(label))}</text>')
    parts.append("</svg>")
    return "".join(parts)


def hbar_chart(labels, values, colors, max_value=None, suffix=""):
    """Горизонтальные столбцы: подпись справа выровнена и переносится по словам,
    длина столбца пропорциональна максимуму, число стоит сразу за столбцом."""
    top_value = max_value or max(list(values) + [1])
    rows = []
    for i, (label, value, color) in enumerate(zip(labels, values, colors)):
        share = max(min(value, top_value) / top_value * 100, 0)
        rows.append(
            f'<li class="hrow" style="--w:{share:.1f}%; --i:{i}" title="{escape(label)}: {fmt(value)}{suffix}">'
            f'<span class="hlabel">{escape(label)}</span>'
            f'<span class="hplot"><span class="hbar" style="background:{escape(color)}"></span>'
            f'<b class="hval">{fmt(value)}{suffix}</b></span></li>')
    return f'<ul class="hbars">{"".join(rows)}</ul>'


def doughnut(labels, values, colors):
    total = sum(values) or 1
    radius = 70
    circle = 2 * math.pi * radius
    parts = ['<svg viewBox="0 0 220 220" role="img">']
    offset = 0
    sweep = 0.9
    for label, value, color in zip(labels, values, colors):
        part = circle * value / total
        parts.append(f'<circle class="seg" style="--c:{circle:.2f}; --p:{part:.2f}; --t:{sweep * value / total:.2f}s; '
                     f'--d:{sweep * offset / circle:.2f}s" cx="110" cy="110" r="{radius}" fill="none" stroke="{color}" stroke-width="34" '
                     f'stroke-dasharray="{part:.2f} {circle - part:.2f}" stroke-dashoffset="{-offset:.2f}" '
                     f'transform="rotate(-90 110 110)"><title>{escape(label)}: {fmt(value)}</title></circle>')
        offset += part
    parts.append("</svg>")
    legend = "".join(f'<li><span class="dot" style="background:{color}"></span><span class="name">{escape(label)}</span><b>{fmt(value)}</b></li>'
                     for label, value, color in zip(labels, values, colors))
    return f'<div class="donut">{"".join(parts)}<ul class="legend">{legend}</ul></div>'
