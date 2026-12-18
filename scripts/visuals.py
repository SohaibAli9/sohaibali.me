"""Hand-built SVG mini-visuals for the Exhibits strip, the static wave fallback, and the favicon.

Every exhibit visual is a 320x200 viewBox drawn from the real thing it represents.
The wave function mirrors waveY() in public/app.js so the SVG fallback matches the canvas.
"""

import math

INK = "#ece9e2"
MUTED = "#7f838c"
FAINT = "#3a3e47"
GRID = "#262930"
WARN = "#e8837f"
COPPER = "#e2a56c"

# Spectrum shared with app.js and styles.css: ice -> violet-silver -> amber-copper.
SPECTRUM = [(0.0, "#6fb2ff"), (0.24, "#86dcf2"), (0.5, "#c9c3ea"), (0.74, "#f2b892"), (1.0, "#ee9a5f")]


def _svg(slug, body, label):
    return ('<svg class="exv" viewBox="0 0 320 200" role="img" aria-label="%s" '
            'xmlns="http://www.w3.org/2000/svg" data-v="%s">%s</svg>') % (label, slug, body)


def _t(x, y, text, size=9, fill=MUTED, anchor="start", weight=400, extra=""):
    return ('<text x="%s" y="%s" font-size="%s" fill="%s" text-anchor="%s" font-weight="%s"%s>%s</text>'
            % (x, y, size, fill, anchor, weight, extra, text))


def fund_tax_check(a):
    usgo = [41.8, 63.2, 12.5, 88.0, 55.4, 27.9]
    widths = [38, 30, 44, 34, 40, 28]
    parts = [_t(24, 34, "fund"), _t(98, 34, "usgo %"), _t(156, 34, "ca"), _t(184, 34, "ny")]
    parts.append('<line x1="22" y1="40" x2="204" y2="40" stroke="%s"/>' % FAINT)
    for r, (val, w) in enumerate(zip(usgo, widths)):
        y = 56 + r * 22
        hot = val >= 50
        parts.append('<rect x="24" y="%d" width="%d" height="5" rx="2.5" fill="%s"/>' % (y - 5, w, FAINT))
        parts.append(_t(98, y, "%.1f" % val, 10, a if hot else INK, extra=' class="num"'))
        for cx in (160, 188):
            if hot:
                parts.append('<circle cx="%d" cy="%d" r="3.4" fill="%s"/>' % (cx, y - 3, a))
            else:
                parts.append('<circle cx="%d" cy="%d" r="3" fill="none" stroke="%s"/>' % (cx, y - 3, FAINT))
        parts.append('<line x1="22" y1="%d" x2="204" y2="%d" stroke="%s"/>' % (y + 8, y + 8, GRID))
        parts.append('<path d="M206 %d C 232 %d, 236 104, 252 104" fill="none" stroke="%s" stroke-opacity="%s" stroke-width="1.1"/>'
                     % (y - 3, y - 3, a if hot else FAINT, ".7" if hot else "1"))
    parts.append('<circle cx="272" cy="104" r="20" fill="#14161a" stroke="%s" stroke-width="1.4"/>' % a)
    parts.append(_t(272, 108, "mcp", 11, INK, "middle", 500))
    return _svg("fund-tax-check", "".join(parts), "Fund tax data grid flowing into an MCP server")


def sba_deal_check(a):
    cx, cy, r = 160, 146, 96
    lo, hi = 0.8, 2.0

    def ang(v):
        return math.pi * (1 - (v - lo) / (hi - lo))

    def pt(v, rad):
        t = ang(v)
        return cx + rad * math.cos(t), cy - rad * math.sin(t)

    def arc(v0, v1, color, opacity):
        x0, y0 = pt(v0, r)
        x1, y1 = pt(v1, r)
        return ('<path d="M%.1f %.1f A %d %d 0 0 1 %.1f %.1f" fill="none" stroke="%s" stroke-opacity="%s" '
                'stroke-width="9"/>' % (x0, y0, r, r, x1, y1, color, opacity))

    parts = [arc(0.8, 1.14, WARN, ".55"), arc(1.16, 1.24, "#e6b35a", ".7"), arc(1.26, 2.0, a, ".85")]
    for k in range(13):
        v = lo + k * 0.1
        x0, y0 = pt(v, r - 12)
        x1, y1 = pt(v, r - (18 if k % 5 == 0 else 15))
        parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s"/>' % (x0, y0, x1, y1, FAINT))
    tx, ty = pt(1.25, r + 12)
    parts.append(_t(round(tx, 1), round(ty, 1), "1.25x", 8.5, INK, "middle"))
    nx, ny = pt(1.42, r - 24)
    parts.append('<line x1="%d" y1="%d" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="2" stroke-linecap="round"/>'
                 % (cx, cy, nx, ny, INK))
    parts.append('<circle cx="%d" cy="%d" r="5" fill="#14161a" stroke="%s" stroke-width="2"/>' % (cx, cy, INK))
    parts.append(_t(cx - r, cy + 18, "0.8x", 8.5, MUTED, "middle"))
    parts.append(_t(cx + r, cy + 18, "2.0x", 8.5, MUTED, "middle"))
    parts.append(_t(cx, cy + 36, "DSCR 1.42x after stress", 10, INK, "middle", 500))
    return _svg("sba-deal-check", "".join(parts), "SBA debt service coverage stress gauge")


def a59_qaoa(a):
    x0, x1, y_top, y_bot, limit = 36, 296, 28, 178, 52
    nmax = 60.0

    def X(n):
        return x0 + (x1 - x0) * math.log(n) / math.log(nmax)

    def Y(n):
        return limit + 96 / (1 + 0.22 * (n - 1)) ** 0.85

    parts = ['<path d="M%d %d V%d H%d" fill="none" stroke="%s"/>' % (x0, y_top - 8, y_bot, x1, FAINT)]
    parts.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-opacity=".55" stroke-dasharray="3 4"/>'
                 % (x0, limit, x1, limit, INK))
    parts.append(_t(x1, limit - 7, "thermodynamic limit", 8.5, MUTED, "end"))
    ns = [1 + k * 0.25 for k in range(int((nmax - 1) / 0.25) + 1)]
    d = "M" + " L".join("%.1f %.1f" % (X(n), Y(n)) for n in ns)
    parts.append('<path d="%s" fill="none" stroke="%s" stroke-width="1.6"/>' % (d, a))
    for n in (1, 2, 3, 5, 8, 13, 21, 34, 55):
        x, y = X(n), Y(n)
        h = 0.22 * (y - limit)
        parts.append('<path d="M%.1f %.1f h6 M%.1f %.1f v%.1f M%.1f %.1f h6" stroke="%s" stroke-opacity=".8" fill="none"/>'
                     % (x - 3, y - h, x, y - h, 2 * h, x - 3, y + h, INK))
        parts.append('<circle cx="%.1f" cy="%.1f" r="1.8" fill="%s"/>' % (x, y, a))
    parts.append(_t(x0 + 4, 18, "p = 1, q = 3..20, every n &#8805; 1", 8.5, MUTED))
    parts.append(_t(x1, y_bot + 14, "n", 9, MUTED, "end"))
    return _svg("a59-qaoa-finite-size", "".join(parts),
                "Finite-size QAOA curve with certified interval brackets below its limit")


def lean_proof(a):
    leaf = '<rect x="%d" y="%d" width="%d" height="7" rx="2" fill="%s"/>'
    def bar(args):
        x1, y, x2, color = args
        return '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s"/>' % (x1, y, x2, y, color)
    p = []
    for x, w in ((34, 46), (92, 42), (178, 50), (240, 44)):
        p.append(leaf % (x, 38, w, FAINT))
    p.append(bar((30, 56, 140, "#9195a0")))
    p.append(_t(144, 59, "simp", 8, MUTED))
    p.append(bar((174, 56, 262, "#9195a0")))
    p.append(_t(266, 59, "omega", 8, MUTED))
    p.append(leaf % (52, 66, 70, "#555a65"))
    p.append(leaf % (196, 66, 72, "#555a65"))
    p.append(bar((40, 88, 256, "#9195a0")))
    p.append(_t(260, 91, "cases", 8, MUTED))
    p.append(leaf % (110, 98, 100, "#6f7480"))
    p.append(leaf % (230, 98, 50, FAINT))
    p.append(bar((88, 122, 252, a)))
    p.append(_t(160, 146, "&#8866; False", 16, a, "middle", 500))
    p.append(_t(24, 184, "0 sorry", 9, MUTED))
    p.append(_t(296, 184, "Lean 4 kernel checked", 9, MUTED, "end"))
    return _svg("math-research", "".join(p), "Lean 4 natural deduction proof tree ending in False")


def liftcert(a):
    rows, cols, m, cell, gap = 3, 5, 7, 5, 6
    block = m * cell
    w = cols * block + (cols - 1) * gap
    x0, y0 = (320 - w) / 2, 30
    shifts = [[0, 2, None, 5, 1], [3, None, 6, 0, 4], [None, 1, 4, 2, None]]
    p = []
    for r in range(rows):
        for c in range(cols):
            bx, by = x0 + c * (block + gap), y0 + r * (block + gap)
            s = shifts[r][c]
            stroke = a if (r, c) == (1, 2) else (FAINT if s is not None else GRID)
            dash = "" if s is not None else ' stroke-dasharray="2 3"'
            p.append('<rect x="%.1f" y="%.1f" width="%d" height="%d" rx="2" fill="none" stroke="%s"%s/>'
                     % (bx, by, block, block, stroke, dash))
            if s is None:
                continue
            for i in range(m):
                j = (i + s) % m
                p.append('<circle cx="%.1f" cy="%.1f" r="1.6" fill="%s"/>'
                         % (bx + j * cell + cell / 2, by + i * cell + cell / 2, a))
    p.append(_t(160, 176, "circulant blocks P^s over Z_7, relift to any Z_m", 8.5, MUTED, "middle"))
    return _svg("liftcert", "".join(p), "Quasi-cyclic parity check matrix of circulant permutation blocks")


def pareto(a):
    x0, x1, yt, yb = 40, 296, 26, 160

    def X(cost):
        return x0 + (x1 - x0) * (math.log(cost) - math.log(0.9)) / (math.log(16) - math.log(0.9))

    def Y(acc):
        return yb - (yb - yt) * (acc - 0.5) / 0.34

    others = [(6.4, .74), (2.1, .66), (4.8, .70), (9.2, .77), (1.2, .58), (14.5, .79), (3.0, .69), (7.7, .72), (1.6, .61)]
    p = ['<path d="M%d %d V%d H%d" fill="none" stroke="%s"/>' % (x0, yt - 10, yb, x1, FAINT)]
    for c, v in others:
        p.append('<circle cx="%.1f" cy="%.1f" r="2.6" fill="%s"/>' % (X(c), Y(v), "#5d626d"))
    frontier = [(1.2, .58), (1.6, .61), (2.1, .66), (3.0, .69), (3.26, .80)]
    d = "M%.1f %.1f" % (X(frontier[0][0]), Y(frontier[0][1]))
    for c, v in frontier[1:]:
        d += " H%.1f V%.1f" % (X(c), Y(v))
    d += " H%d" % x1
    p.append('<path d="%s" fill="none" stroke="%s" stroke-opacity=".55" stroke-width="1.2"/>' % (d, a))
    bx, by = X(11.91), Y(.80)
    cx, cy = X(3.26), Y(.80)
    p.append('<circle cx="%.1f" cy="%.1f" r="4" fill="none" stroke="%s" stroke-width="1.3"/>' % (bx, by, INK))
    p.append('<circle cx="%.1f" cy="%.1f" r="4.4" fill="%s"/><circle cx="%.1f" cy="%.1f" r="9" fill="none" stroke="%s" stroke-opacity=".4"/>'
             % (cx, cy, a, cx, cy, a))
    p.append(_t(round(cx, 1), round(cy - 15, 1), "$3.26", 9.5, INK, "middle", 500))
    p.append(_t(round(bx, 1), round(by - 15, 1), "$11.91", 9.5, MUTED, "middle"))
    p.append(_t(x1 - 4, yb - 14, "same quality, 72% cheaper", 8.5, INK, "end"))
    p.append(_t(x0 + 4, 14, "formula match", 8.5, MUTED))
    p.append(_t(x1, yb + 16, "cost per 1k regions", 8.5, MUTED, "end"))
    return _svg("doc-ai-eval-harness", "".join(p), "Cost versus accuracy Pareto frontier for document AI routing")


def gerberview(a):
    board = "#0f1513"
    p = ['<rect x="18" y="16" width="284" height="168" rx="8" fill="%s" stroke="#22302b"/>' % board]
    for x in range(30, 300, 16):
        for y in range(28, 180, 16):
            p.append('<circle cx="%d" cy="%d" r=".6" fill="#22302b"/>' % (x, y))
    traces = [
        [(122, 76), (98, 76), (78, 56), (48, 56)],
        [(122, 88), (64, 88)],
        [(122, 100), (94, 100), (74, 120), (74, 150)],
        [(122, 112), (106, 112), (106, 152)],
        [(198, 76), (222, 76), (242, 56), (272, 56)],
        [(198, 88), (256, 88)],
        [(198, 100), (226, 100), (246, 120), (272, 120)],
        [(198, 112), (214, 112), (214, 152)],
        [(150, 66), (150, 44), (172, 30), (250, 30)],
        [(170, 134), (170, 158), (190, 172), (262, 172)],
    ]
    for t in traces:
        d = "M" + " L".join("%d %d" % xy for xy in t)
        p.append('<path d="%s" fill="none" stroke="%s" stroke-opacity=".9" stroke-width="2.4" '
                 'stroke-linecap="round" stroke-linejoin="round"/>' % (d, a))
    p.append('<rect x="128" y="66" width="64" height="68" rx="3" fill="#161c1b" stroke="%s"/>' % FAINT)
    for y in (74, 86, 98, 110):
        p.append('<rect x="121" y="%d" width="7" height="4" fill="%s"/><rect x="192" y="%d" width="7" height="4" fill="%s"/>'
                 % (y, COPPER, y, COPPER))
    for x, y in [(42, 56), (58, 88), (74, 156), (106, 158), (278, 56), (262, 88), (278, 120), (214, 158), (256, 30), (268, 172)]:
        p.append('<circle cx="%d" cy="%d" r="5.2" fill="%s"/><circle cx="%d" cy="%d" r="1.9" fill="%s"/>'
                 % (x, y, COPPER, x, y, board))
    for x, y in [(30, 28), (290, 28), (30, 172), (290, 172)]:
        p.append('<circle cx="%d" cy="%d" r="4.5" fill="none" stroke="#33413c"/>' % (x, y))
    p.append(_t(160, 104, "U1", 10, "#8a948f", "middle", 500))
    return _svg("gerberview", "".join(p), "PCB traces, pads and an IC footprint")


def grounded_report(a):
    p = ['<rect x="22" y="20" width="124" height="160" rx="5" fill="#15171b" stroke="%s"/>' % GRID]
    chips = {40: ("4.2M", 1), 64: ("17.3%", 2), 112: ("$918K", 3), 152: ("0.42", None)}
    widths = {40: 52, 64: 40, 88: 96, 112: 34, 136: 88, 152: 46}
    for y, w in widths.items():
        p.append('<rect x="32" y="%d" width="%d" height="5" rx="2.5" fill="%s"/>' % (y - 4, w, FAINT))
        if y in chips:
            label, target = chips[y]
            cx = 32 + w + 6
            if target is None:
                p.append('<rect x="%d" y="%d" width="40" height="15" rx="3" fill="none" stroke="%s" stroke-dasharray="2 2"/>'
                         % (cx, y - 9, WARN))
                p.append(_t(cx + 20, y + 2, label, 9, WARN, "middle", extra=' text-decoration="line-through"'))
                p.append(_t(cx + 20, y + 22, "blocked", 8, WARN, "middle"))
            else:
                p.append('<rect x="%d" y="%d" width="42" height="15" rx="3" fill="#14161a" stroke="%s"/>' % (cx, y - 9, a))
                p.append(_t(cx + 21, y + 2, label, 9, INK, "middle", 500))
    # Sources: PDF page, spreadsheet, DOCX section.
    p.append('<rect x="220" y="20" width="78" height="48" rx="4" fill="#15171b" stroke="%s"/>' % GRID)
    p.append(_t(228, 33, "p. 12", 8.5, MUTED))
    for k, w in enumerate((56, 44, 60)):
        p.append('<rect x="228" y="%d" width="%d" height="3" rx="1.5" fill="%s"/>' % (40 + k * 8, w, FAINT))
    p.append('<rect x="225" y="45" width="68" height="9" rx="2" fill="%s" fill-opacity=".22"/>' % a)
    p.append('<rect x="220" y="78" width="78" height="48" rx="4" fill="#15171b" stroke="%s"/>' % GRID)
    for i in range(1, 4):
        p.append('<line x1="220" y1="%d" x2="298" y2="%d" stroke="%s"/>' % (78 + i * 12, 78 + i * 12, GRID))
    for j in range(1, 3):
        p.append('<line x1="%d" y1="78" x2="%d" y2="126" stroke="%s"/>' % (220 + j * 26, 220 + j * 26, GRID))
    p.append('<rect x="246" y="102" width="26" height="12" fill="%s" fill-opacity=".3" stroke="%s"/>' % (a, a))
    p.append(_t(285, 88, "B7", 8.5, MUTED, "middle"))
    p.append('<rect x="220" y="136" width="78" height="44" rx="4" fill="#15171b" stroke="%s"/>' % GRID)
    p.append(_t(228, 149, "&#167; 3.2", 8.5, MUTED))
    for k, w in enumerate((60, 48)):
        p.append('<rect x="228" y="%d" width="%d" height="3" rx="1.5" fill="%s"/>' % (158 + k * 8, w, FAINT))
    p.append('<rect x="225" y="163" width="56" height="9" rx="2" fill="%s" fill-opacity=".22"/>' % a)
    for (x0, y0), (x1, y1) in [((132, 31), (225, 49)), ((126, 55), (246, 108)), ((120, 103), (225, 167))]:
        mid = (x0 + x1) / 2
        p.append('<path d="M%d %d C %.0f %d, %.0f %d, %d %d" fill="none" stroke="%s" stroke-opacity=".7" stroke-width="1.1"/>'
                 % (x0, y0, mid, y0, mid, y1, x1, y1, a))
        p.append('<circle cx="%d" cy="%d" r="2" fill="%s"/>' % (x1, y1, a))
    return _svg("grounded-report-engine", "".join(p),
                "Report numbers linked to their source page, cell and section, one ungrounded value blocked")


def generic(a, slug):
    p = []
    for k in range(7):
        y = 40 + k * 20
        p.append('<path d="M24 %d C 110 %d, 210 %d, 296 %d" fill="none" stroke="%s" stroke-opacity="%.2f"/>'
                 % (y, y - 30, y + 30, y, a, 0.25 + k * 0.1))
    return _svg(slug, "".join(p), "Abstract line study")


VISUALS = {
    "fund-tax-check": fund_tax_check,
    "sba-deal-check": sba_deal_check,
    "a59-qaoa-finite-size": a59_qaoa,
    "math-research": lean_proof,
    "liftcert": liftcert,
    "doc-ai-eval-harness": pareto,
    "gerberview": gerberview,
    "grounded-report-engine": grounded_report,
}


def exhibit_svg(slug, accent):
    fn = VISUALS.get(slug)
    return fn(accent) if fn else generic(accent, slug)


def has_visual(slug):
    return slug in VISUALS


# ---- Wave -------------------------------------------------------------------------------------

def wave_y(i, n, x, t, mx=0.5, my=0.0, ma=0.0):
    """Vertical offset in [-1, 1] for ribbon line i of n at horizontal position x in [0, 1].

    Keep in lockstep with waveY() in public/app.js.
    """
    tau = math.pi * 2
    u = i / (n - 1) - 0.5
    env = 0.4 + 0.6 * math.sin(math.pi * x)
    d = x - mx
    g = math.exp(-d * d / 0.018) * ma
    center = (0.30 * math.sin(tau * 1.05 * x + 0.35 * t + 0.6) * env
              + 0.12 * math.sin(tau * 2.1 * x - 0.5 * t + 1.9)
              + g * my * 0.45)
    twist = math.cos(tau * 1.5 * x - 0.42 * t + 0.3 + g * 1.4)
    width = 1.0 * (0.45 + 0.55 * env)
    interference = 0.05 * math.sin(tau * 3.2 * x + 7.0 * u + 0.9 * t + g * 2.0)
    return center + u * width * twist + interference * (0.4 + abs(u))


def wave_svg(width=1200, height=240, lines=34, samples=110):
    stops = "".join('<stop offset="%s" stop-color="%s"/>' % (o, c) for o, c in SPECTRUM)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" preserveAspectRatio="none">' % (width, height),
           '<defs><linearGradient id="w" x1="0" x2="1" y1="0" y2="0">%s</linearGradient></defs>' % stops,
           '<g fill="none" stroke="url(#w)">']
    scale = height * 0.5 * 0.9
    for i in range(lines):
        u = abs(i / (lines - 1) - 0.5) * 2
        pts = []
        for s in range(samples + 1):
            x = s / samples
            pts.append("%.1f %.1f" % (x * width, height / 2 + wave_y(i, lines, x, 0.0) * scale))
        out.append('<path d="M%s" stroke-opacity="%.2f" stroke-width="%s" vector-effect="non-scaling-stroke"/>'
                   % (" L".join(pts), 0.3 + 0.7 * u ** 2, "1.1" if u > 0.9 else "0.7"))
    out.append("</g></svg>")
    return "".join(out)


def favicon_svg():
    stops = "".join('<stop offset="%s" stop-color="%s"/>' % (o, c) for o, c in SPECTRUM)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
            '<defs><linearGradient id="g" x1="0" x2="1">%s</linearGradient></defs>'
            '<rect width="64" height="64" rx="15" fill="#121316"/>'
            '<text x="32" y="38" text-anchor="middle" font-family="Helvetica Neue,Arial,sans-serif" '
            'font-weight="800" font-size="27" letter-spacing="-1.2" fill="#f1efe9">SA</text>'
            '<path d="M13 48 C 22 42, 30 54, 38 48 S 48 44, 51 47" fill="none" stroke="url(#g)" '
            'stroke-width="3.2" stroke-linecap="round"/></svg>') % stops
