"""Re-theme an old Sohogi stylesheet onto the deep-space glass design system.

- drops page-wide rules (:root, *, html, body, main, the old header and brand) so the shared layout wins
- maps the old variables to design-system tokens on a page wrapper class
- shifts blue hues toward indigo/violet, keeps cyan, and turns solid dark panel backgrounds into glass
Usage: retheme.py IN.css OUT.css WRAPPER_CLASS
"""
import colorsys
import re
import sys

src, out, wrapper = sys.argv[1], sys.argv[2], sys.argv[3]
css = open(src, encoding="utf-8").read()
css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)

DROP_SELECTOR = re.compile(
    r"^(:root|\*|html|body|main|button, ?input, ?select|button, ?textarea, ?input|button,input,select|textarea|textarea:focus"
    r"|\.(learning|academy|question)-header\b.*|\.(learning-)?brand\b.*|\.eyebrow)$"
)


def split_rules(text):
    """Yield (selector, body) for top-level rules; @media blocks are processed recursively."""
    i, n = 0, len(text)
    while i < n:
        j = text.find("{", i)
        if j == -1:
            break
        selector = text[i:j].strip()
        depth, k = 1, j + 1
        while k < n and depth:
            depth += {"{": 1, "}": -1}.get(text[k], 0)
            k += 1
        yield selector, text[j + 1:k - 1]
        i = k


def hex_to_rgb(h):
    h = h.lstrip("#")
    if len(h) in (3, 4):
        h = "".join(c * 2 for c in h)
    r, g, b = (int(h[x:x + 2], 16) for x in (0, 2, 4))
    a = int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
    return r, g, b, a


def shift(r, g, b, a, background=False):
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    deg = h * 360
    if s > 0.12 and 200 <= deg <= 238:      # blues -> indigo/violet
        deg = deg + 32
    h = (deg % 360) / 360
    r2, g2, b2 = (round(v * 255) for v in colorsys.hls_to_rgb(h, l, s))
    if background and l < 0.16 and a > 0.55:  # solid dark panels -> translucent glass
        a = round(min(a, 0.5) if l < 0.08 else min(a, 0.62), 2)
    return r2, g2, b2, a


def fmt(r, g, b, a):
    return f"rgba({r}, {g}, {b}, {a:g})" if a < 1 else f"#{r:02x}{g:02x}{b:02x}"


COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*(?:,\s*[\d.]+\s*)?\)")


def recolor(value, background):
    def one(m):
        token = m.group(0)
        if token.startswith("#"):
            if len(token) - 1 not in (3, 4, 6, 8):
                return token
            r, g, b, a = hex_to_rgb(token)
        else:
            parts = [float(p) for p in re.findall(r"[\d.]+", token)]
            r, g, b = (int(p) for p in parts[:3])
            a = parts[3] if len(parts) > 3 else 1.0
        return fmt(*shift(r, g, b, a, background))
    return COLOR.sub(one, value)


def process_body(body):
    out_decls = []
    for decl in body.split(";"):
        if ":" not in decl:
            continue
        prop, value = decl.split(":", 1)
        prop = prop.strip()
        if prop == "font-family" and "Inter" in value:
            value = " var(--font)"
        is_bg = prop in ("background", "background-color", "background-image")
        out_decls.append(f"{prop}:{recolor(value, is_bg)}")
    return ";".join(out_decls)


def process(text):
    pieces = []
    for selector, body in split_rules(text):
        if selector.startswith("@media") or selector.startswith("@supports"):
            inner = process(body)
            if inner.strip():
                pieces.append(f"{selector}{{{inner}}}")
        elif selector.startswith("@keyframes"):
            pieces.append(f"{selector}{{{recolor(body, True)}}}")
        else:
            kept = [s for s in (x.strip() for x in selector.split(",")) if not DROP_SELECTOR.match(s)]
            if kept:
                pieces.append(f"{', '.join(kept)}{{{process_body(body)}}}")
    return "\n".join(pieces)


# old variable names -> design-system tokens (scoped to the page wrapper)
TOKENS = f""".{wrapper} {{
  --panel: rgba(255, 255, 255, .045); --panel-2: rgba(255, 255, 255, .07); --panel2: rgba(255, 255, 255, .07);
  --line-strong: rgba(167, 139, 250, .45); --muted: var(--text-2); --blue: var(--violet); --gold: var(--amber);
  --yellow: var(--amber); --bg: transparent;
}}
.{wrapper} h1, .{wrapper} h2, .{wrapper} h3 {{ font-family: var(--font-display); }}
"""

result = (
    f"/* Generated from {src.split('/')[-1]} by scripts/retheme.py, then hand-tuned. */\n"
    + TOKENS
    + process(css)
)
open(out, "w", encoding="utf-8").write(result)
print(f"{src}: {len(css)} -> {len(result)} chars")
