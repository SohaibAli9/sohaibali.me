"""Static ribbon for reduced motion, social cards and the no-JavaScript fallback."""

import math

SPECTRUM = [(0.0, "#7297b9"), (0.26, "#a7cbe3"), (0.5, "#cecbd3"), (0.74, "#e4c8a9"), (1.0, "#bf9269")]


def wave_y(i, n, x):
    """Match waveY() in public/app.js at rest, before pointer movement."""
    u = 2 * i / (n - 1) - 1
    phase = math.tau * x
    center = 0.32 * math.sin(2.7 * phase - 2.0) - 0.08 * math.sin(phase)
    fold = math.cos(1.86 * phase + 0.75)
    ripple = 0.105 * math.sin(3.2 * phase + 3.8 * u)
    return center + 0.51 * u * fold + ripple


def wave_svg(width=1200, height=160, lines=40, samples=160):
    stops = "".join('<stop offset="%s" stop-color="%s"/>' % (o, c) for o, c in SPECTRUM)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" preserveAspectRatio="none">' % (width, height),
           '<defs><linearGradient id="w" x1="0" x2="1" y1="0" y2="0">%s</linearGradient></defs>' % stops,
           '<g fill="none" stroke="url(#w)">']
    scale = height * 0.44
    for i in range(lines):
        u = abs(i / (lines - 1) - 0.5) * 2
        pts = []
        for s in range(samples + 1):
            x = s / samples
            pts.append("%.1f %.1f" % (x * width, height / 2 + wave_y(i, lines, x) * scale))
        out.append('<path d="M%s" stroke-opacity="%.2f" stroke-width="%s" vector-effect="non-scaling-stroke"/>'
                   % (" L".join(pts), 0.35 + 0.42 * u ** 2, "0.78"))
    out.append("</g></svg>")
    return "".join(out)


def favicon_svg():
    stops = "".join('<stop offset="%s" stop-color="%s"/>' % (o, c) for o, c in SPECTRUM)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
            '<defs><linearGradient id="g" x1="0" x2="1">%s</linearGradient></defs>'
            '<rect width="64" height="64" rx="15" fill="#101114"/>'
            '<text x="32" y="38" text-anchor="middle" font-family="Helvetica Neue,Arial,sans-serif" '
            'font-weight="800" font-size="27" letter-spacing="-1.2" fill="#f1efe9">SA</text>'
            '<path d="M13 48 C 22 42, 30 54, 38 48 S 48 44, 51 47" fill="none" stroke="url(#g)" '
            'stroke-width="3.2" stroke-linecap="round"/></svg>') % stops
