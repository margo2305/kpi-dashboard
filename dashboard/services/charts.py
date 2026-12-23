import math
from html import escape

from services.calc import fmt

BLUE = "#0F4C81"
GREEN = "#27AF2B"
LIGHT_BLUE = "#87A6C0"
DARK = "#111111"
PIE_COLORS = [BLUE, GREEN, LIGHT_BLUE, DARK]


def nice_max(value):
    if value <= 0:
        return 1
    size = 10 ** (len(str(int(value))) - 1) if value >= 1 else 1
    for step in (1, 2, 4, 8, 10):
        if value <= step * size:
            return step * size
    return 10 * size


def line_chart(labels, values):
    width, height = 640, 260
    left, right, top, bottom = 52, 18, 16, 34
    plot_width = width - left - right
    plot_height = height - top - bottom
    max_value = nice_max(max(list(values) + [1]))

    parts = ['<svg viewBox="0 0 %d %d" role="img">' % (width, height)]

    for i in range(5):
        y = top + plot_height * (1 - i / 4)
        parts.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#e6e6e6"/>'
                     % (left, y, width - right, y))
        parts.append('<text x="%d" y="%.1f" text-anchor="end" font-size="12" fill="#777">%s</text>'
                     % (left - 8, y + 4, fmt(max_value * i / 4)))

    points = []
    for i, value in enumerate(values):
        if len(values) > 1:
            x = left + plot_width * i / (len(values) - 1)
        else:
            x = left + plot_width / 2
        y = top + plot_height * (1 - value / max_value)
        points.append((x, y))

    line = " ".join("%.1f,%.1f" % point for point in points)
    parts.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="2.5"/>' % (line, BLUE))

    for i, (x, y) in enumerate(points):
        parts.append('<circle cx="%.1f" cy="%.1f" r="6" fill="%s" stroke="%s" stroke-width="2">'
                     '<title>%s: %s</title></circle>'
                     % (x, y, GREEN, BLUE, escape(str(labels[i])), fmt(values[i])))
        parts.append('<text x="%.1f" y="%d" text-anchor="middle" font-size="12" fill="#555">%s</text>'
                     % (x, height - 10, escape(str(labels[i]))))

    parts.append("</svg>")
    return "".join(parts)


def doughnut(labels, values, colors):
    total = sum(values) or 1
    radius = 70
    circle = 2 * math.pi * radius

    parts = ['<svg viewBox="0 0 220 220" role="img">']
    shift = 0
    for i, value in enumerate(values):
        length = circle * value / total
        parts.append('<circle cx="110" cy="110" r="%d" fill="none" stroke="%s" stroke-width="34" '
                     'stroke-dasharray="%.2f %.2f" stroke-dashoffset="%.2f" transform="rotate(-90 110 110)">'
                     '<title>%s: %s</title></circle>'
                     % (radius, colors[i], length, circle - length, -shift, escape(labels[i]), fmt(value)))
        shift += length
    parts.append("</svg>")

    legend = []
    for i, value in enumerate(values):
        legend.append('<li class="d-flex align-items-center mb-1">'
                      '<span class="dot" style="background:%s"></span>'
                      '<span class="flex-grow-1">%s</span><b>%s</b></li>'
                      % (colors[i], escape(labels[i]), fmt(value)))

    return '<div class="donut">%s<ul class="list-unstyled w-100 mt-3 small">%s</ul></div>' % (
        "".join(parts), "".join(legend))


def bar_list(labels, values, colors):
    max_value = max(list(values) + [1])
    rows = []
    for i, value in enumerate(values):
        share = value / max_value * 100
        rows.append('<div class="mb-3">'
                    '<div class="d-flex justify-content-between small mb-1"><span>%s</span><b>%s</b></div>'
                    '<div class="progress" style="height: 12px">'
                    '<div class="progress-bar" style="width: %.1f%%; background-color: %s"></div>'
                    '</div></div>' % (escape(labels[i]), fmt(value), share, colors[i]))
    return "".join(rows)
