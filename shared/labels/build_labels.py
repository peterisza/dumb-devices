#!/usr/bin/env python3
"""Build the ROCKS device labels (1:1 SVG, all text converted to outlines).

Design rules
- Every bus terminal block uses the ROCKS palette: dark graphite (#2b2d2f), a single bolt-yellow
  (#ffc414) accent bar and header text, and consistent white 1-2 character pin labels (+, −, D;
  D2, D1, −, + on the Bus controller).
- Output / input terminal groups sit in warm stone bordered blocks with a horizontal header
  separator and subtle column dividers aligned directly to the screw openings.
- Contact relay outputs use the IEC 60617 normally-open relay contact symbol (two terminal dots,
  angled switch blade, dashed actuation linkage).
- All strokes and symbols are emitted as filled geometry for faithful rendering in ImageMagick,
  KiCad 3D renders, browsers, and print workflows.

Run:  python3 build_labels.py             (writes each project's enclosure/label.svg)
      python3 build_labels.py <folder>    (previews: writes <folder>/<device>.svg)
Uses macOS CoreText (Helvetica Neue) natively, with a fontTools fallback on Linux.
"""
import ctypes
import glob
import math
import os
import sys


def f(v):
    s = ('%.3f' % v).rstrip('0').rstrip('.')
    return '0' if s == '-0' else s


# --------------------------------------------------------------------------- Text outline engine

class _CoreTextFace:
    """Extract exact SVG glyph paths and ink bounding boxes via macOS CoreText."""
    REF_SIZE = 100.0
    _loaded = False

    @classmethod
    def _init_libs(cls):
        if cls._loaded:
            return
        cls.cf = ctypes.CDLL('/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation')
        cls.ct = ctypes.CDLL('/System/Library/Frameworks/CoreText.framework/CoreText')
        cls.cg = ctypes.CDLL('/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics')

        cls.cf.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
        cls.cf.CFStringCreateWithCString.restype = ctypes.c_void_p
        cls.cf.CFRelease.argtypes = [ctypes.c_void_p]

        cls.ct.CTFontCreateWithName.argtypes = [ctypes.c_void_p, ctypes.c_double, ctypes.c_void_p]
        cls.ct.CTFontCreateWithName.restype = ctypes.c_void_p
        cls.ct.CTFontGetCapHeight.argtypes = [ctypes.c_void_p]
        cls.ct.CTFontGetCapHeight.restype = ctypes.c_double
        cls.ct.CTFontGetGlyphsForCharacters.argtypes = [
            ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint16), ctypes.POINTER(ctypes.c_uint16), ctypes.c_long
        ]
        cls.ct.CTFontGetGlyphsForCharacters.restype = ctypes.c_bool
        cls.ct.CTFontGetAdvancesForGlyphs.argtypes = [
            ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint16), ctypes.c_void_p, ctypes.c_long
        ]
        cls.ct.CTFontGetAdvancesForGlyphs.restype = ctypes.c_double
        cls.ct.CTFontCreatePathForGlyph.argtypes = [ctypes.c_void_p, ctypes.c_uint16, ctypes.c_void_p]
        cls.ct.CTFontCreatePathForGlyph.restype = ctypes.c_void_p

        class CGPoint(ctypes.Structure):
            _fields_ = [('x', ctypes.c_double), ('y', ctypes.c_double)]

        class CGSize(ctypes.Structure):
            _fields_ = [('width', ctypes.c_double), ('height', ctypes.c_double)]

        class CGRect(ctypes.Structure):
            _fields_ = [('origin', CGPoint), ('size', CGSize)]

        class CGPathElement(ctypes.Structure):
            _fields_ = [('type', ctypes.c_int32), ('points', ctypes.POINTER(CGPoint))]

        cls.APPLIER = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.POINTER(CGPathElement))
        cls.cg.CGPathApply.argtypes = [ctypes.c_void_p, ctypes.c_void_p, cls.APPLIER]
        cls.cg.CGPathGetPathBoundingBox.argtypes = [ctypes.c_void_p]
        cls.cg.CGPathGetPathBoundingBox.restype = CGRect
        cls._loaded = True

    def __init__(self, ps_name):
        self._init_libs()
        s = self.cf.CFStringCreateWithCString(None, ps_name.encode('utf-8'), 0x08000100)
        self.font = self.ct.CTFontCreateWithName(s, self.REF_SIZE, None)
        self.cf.CFRelease(s)
        self.cap_ratio = self.ct.CTFontGetCapHeight(self.font) / self.REF_SIZE
        self._cache = {}

    def _glyph(self, ch):
        if ch in self._cache:
            return self._cache[ch]
        chars = (ctypes.c_uint16 * 1)(ord(ch))
        glyphs = (ctypes.c_uint16 * 1)(0)
        ok = self.ct.CTFontGetGlyphsForCharacters(self.font, chars, glyphs, 1)
        if not ok or glyphs[0] == 0:
            self._cache[ch] = (0, 0.3 * self.REF_SIZE, [], None)
            return self._cache[ch]
        g = glyphs[0]
        adv = self.ct.CTFontGetAdvancesForGlyphs(self.font, 0, glyphs, None, 1)
        cg_path = self.ct.CTFontCreatePathForGlyph(self.font, g, None)
        cmds = []
        bbox = None
        if cg_path:
            bb = self.cg.CGPathGetPathBoundingBox(cg_path)
            if not math.isinf(bb.origin.x) and bb.size.width > 0:
                bbox = (bb.origin.x, bb.origin.y, bb.origin.x + bb.size.width, bb.origin.y + bb.size.height)

            def cb(_info, elem):
                t = elem.contents.type
                pts = elem.contents.points
                if t == 0:
                    cmds.append(('M', pts[0].x, pts[0].y))
                elif t == 1:
                    cmds.append(('L', pts[0].x, pts[0].y))
                elif t == 2:
                    cmds.append(('Q', pts[0].x, pts[0].y, pts[1].x, pts[1].y))
                elif t == 3:
                    cmds.append(('C', pts[0].x, pts[0].y, pts[1].x, pts[1].y, pts[2].x, pts[2].y))
                elif t == 4:
                    cmds.append(('Z',))
            self.cg.CGPathApply(cg_path, None, self.APPLIER(cb))
            self.cf.CFRelease(cg_path)
        self._cache[ch] = (g, adv, cmds, bbox)
        return self._cache[ch]

    def ink_bbox(self, text, cap, track=0.0):
        size = cap / self.cap_ratio
        scale = size / self.REF_SIZE
        x = 0.0
        min_x = min_y = float('inf')
        max_x = max_y = float('-inf')
        for idx, ch in enumerate(text):
            _, adv, _, bbox = self._glyph(ch)
            if bbox is not None:
                min_x = min(min_x, x + bbox[0] * scale)
                min_y = min(min_y, bbox[1] * scale)
                max_x = max(max_x, x + bbox[2] * scale)
                max_y = max(max_y, bbox[3] * scale)
            x += adv * scale + (track * size if idx < len(text) - 1 else 0.0)
        if math.isinf(min_x):
            return (0.0, 0.0, x, cap)
        return (min_x, min_y, max_x, max_y)

    def width(self, text, cap, track=0.0):
        bx0, _, bx1, _ = self.ink_bbox(text, cap, track)
        return bx1 - bx0

    def path(self, text, x, y, cap, anchor='start', track=0.0, vcenter=False):
        size = cap / self.cap_ratio
        scale = size / self.REF_SIZE
        bx0, by0, bx1, by1 = self.ink_bbox(text, cap, track)
        if anchor == 'middle':
            x -= (bx0 + bx1) / 2.0
        elif anchor == 'end':
            x -= bx1
        if vcenter:
            y += (by0 + by1) / 2.0
        out = []
        for idx, ch in enumerate(text):
            _, adv, cmds, _ = self._glyph(ch)
            for c in cmds:
                op = c[0]
                if op == 'Z':
                    out.append('Z')
                elif op in ('M', 'L'):
                    out.append('%s%s %s' % (op, f(x + c[1] * scale), f(y - c[2] * scale)))
                elif op == 'Q':
                    out.append('Q%s %s %s %s' % (
                        f(x + c[1] * scale), f(y - c[2] * scale),
                        f(x + c[3] * scale), f(y - c[4] * scale),
                    ))
                elif op == 'C':
                    out.append('C%s %s %s %s %s %s' % (
                        f(x + c[1] * scale), f(y - c[2] * scale),
                        f(x + c[3] * scale), f(y - c[4] * scale),
                        f(x + c[5] * scale), f(y - c[6] * scale),
                    ))
            x += adv * scale + (track * size if idx < len(text) - 1 else 0.0)
        return ''.join(out)


class _FontToolsFace:
    """Fallback outline engine for non-macOS hosts with fontTools + Inter installed."""
    FONT_DIRS = ['/usr/share/fonts/opentype/inter', os.path.expanduser('~/Library/Fonts'), '/Library/Fonts']

    @classmethod
    def _find(cls, name):
        for d in cls.FONT_DIRS:
            p = os.path.join(d, name)
            if os.path.exists(p):
                return p
        hits = glob.glob('/usr/share/fonts/**/' + name, recursive=True)
        if hits:
            return hits[0]
        raise SystemExit('Font not found: ' + name)

    def __init__(self, filename):
        from fontTools.ttLib import TTFont
        self.f = TTFont(self._find(filename))
        self.gs = self.f.getGlyphSet()
        self.cmap = self.f.getBestCmap()
        self.upm = self.f['head'].unitsPerEm
        self.cap_ratio = self.f['OS/2'].sCapHeight / self.upm
        self.hmtx = self.f['hmtx']

    def ink_bbox(self, text, cap, track=0.0):
        from fontTools.pens.boundsPen import BoundsPen
        size = cap / self.cap_ratio
        k = size / self.upm
        x = 0.0
        min_x = min_y = float('inf')
        max_x = max_y = float('-inf')
        for idx, ch in enumerate(text):
            g = self.cmap.get(ord(ch))
            if g:
                bp = BoundsPen(self.gs)
                self.gs[g].draw(bp)
                if bp.bounds:
                    gx0, gy0, gx1, gy1 = bp.bounds
                    min_x = min(min_x, x + gx0 * k)
                    min_y = min(min_y, gy0 * k)
                    max_x = max(max_x, x + gx1 * k)
                    max_y = max(max_y, gy1 * k)
                x += self.hmtx[g][0] * k
            else:
                x += 0.3 * size
            if idx < len(text) - 1:
                x += track * size
        if math.isinf(min_x):
            return (0.0, 0.0, x, cap)
        return (min_x, min_y, max_x, max_y)

    def width(self, text, cap, track=0.0):
        bx0, _, bx1, _ = self.ink_bbox(text, cap, track)
        return bx1 - bx0

    def path(self, text, x, y, cap, anchor='start', track=0.0, vcenter=False):
        from fontTools.pens.svgPathPen import SVGPathPen
        from fontTools.pens.transformPen import TransformPen
        size = cap / self.cap_ratio
        k = size / self.upm
        bx0, by0, bx1, by1 = self.ink_bbox(text, cap, track)
        if anchor == 'middle':
            x -= (bx0 + bx1) / 2.0
        elif anchor == 'end':
            x -= bx1
        if vcenter:
            y += (by0 + by1) / 2.0
        pen = SVGPathPen(self.gs, ntos=f)
        for idx, ch in enumerate(text):
            g = self.cmap.get(ord(ch))
            if not g:
                x += 0.3 * size
                continue
            tp = TransformPen(pen, (k, 0, 0, -k, x, y))
            self.gs[g].draw(tp)
            x += self.hmtx[g][0] * k + (track * size if idx < len(text) - 1 else 0.0)
        return pen.getCommands()


if sys.platform == 'darwin':
    BOLD = _CoreTextFace('HelveticaNeue-Bold')
    MED = _CoreTextFace('HelveticaNeue-Medium')
else:
    BOLD = _FontToolsFace('Inter-Bold.otf')
    MED = _FontToolsFace('Inter-SemiBold.otf')


# --------------------------------------------------------------------------- ROCKS palette

PAPER = '#f7f6f2'
INK = '#232527'
MUTED = '#66645e'

BUS_BG = '#2b2d2f'
BUS_ACCENT = '#ffc414'
BUS_TEXT = '#ffffff'
BUS_DIV = '#45484c'
BUS_SUB_DIV = '#686c72'

IO_BG = '#ebe7de'
IO_BORDER = '#d5d0c4'
IO_COMMON = '#e0dbd0'
IO_DIV = '#d2cdc1'
IO_HEAD = '#63605a'

MARK = (
    '<g transform="translate({x} {y}) scale({s})"><g stroke-linejoin="round">'
    '<g stroke="#2f3133" stroke-width=".35" stroke-opacity=".28">'
    '<path fill="#c9c5bd" d="M6 12.5 12 6.5 14.5 14.5z"/>'
    '<path fill="#dcd8d1" d="M12 6.5 20.5 5.5 21.5 13 14.5 14.5z"/>'
    '<path fill="#c3bfb7" d="M20.5 5.5 26.5 9.5 21.5 13z"/>'
    '<path fill="#a9a59e" d="M26.5 9.5 29.5 17.5 21.5 13z"/>'
    '<path fill="#96928b" d="M21.5 13 29.5 17.5 27.5 25 18 21z"/>'
    '<path fill="#b3afa8" d="M14.5 14.5 21.5 13 18 21z"/>'
    '<path fill="#a29e97" d="M3 21 6 12.5 14.5 14.5 18 21 9 27z"/>'
    '<path fill="#86827c" d="M9 27 18 21 19 27.5z"/>'
    '<path fill="#7a7670" d="M18 21 27.5 25 19 27.5z"/>'
    '</g>'
    '<path fill="none" stroke="#2f3133" stroke-width="1.3" d="M3 21 6 12.5 12 6.5 20.5 5.5 26.5 9.5 29.5 17.5 27.5 25 19 27.5 9 27z"/>'
    '<path fill="#ffc414" stroke="#2f3133" stroke-width="1.1" d="M18.6 8.2 11.6 18h4.4l-2.1 7.6 8-11.1h-4.6l2.9-6.3z"/>'
    '</g></g>'
)


# --------------------------------------------------------------------------- primitives

def rect(x, y, w, h, fill, rx=0.0):
    rx_attr = (' rx="%s"' % f(rx)) if rx else ''
    return '<rect x="%s" y="%s" width="%s" height="%s"%s fill="%s"/>' % (
        f(x), f(y), f(w), f(h), rx_attr, fill
    )


def bordered_rect(x, y, w, h, fill, border, bw=0.20, rx=0.65):
    return (
        rect(x, y, w, h, border, rx=rx) + '\n  ' +
        rect(x + bw, y + bw, w - 2 * bw, h - 2 * bw, fill, rx=max(rx - bw, 0.0))
    )


def text_el(face, s, x, y, cap, fill, anchor='start', track=0.0, vcenter=False):
    d = face.path(s, x, y, cap, anchor=anchor, track=track, vcenter=vcenter)
    return '<path fill="%s" d="%s"/>' % (fill, d)


def fit_cap(face, s, cap, max_w, track=0.0):
    w = face.width(s, cap, track)
    return cap if w <= max_w else cap * max_w / w


def pin_glyph(p, x, cy, cap, fill, pin_w):
    """Draw a pin label dead-centered on (x, cy) using true ink bbox and matched geometric +/-."""
    stem = cap * 0.215

    if p == '+':
        arm = cap * 0.86
        return (
            rect(x - arm / 2.0, cy - stem / 2.0, arm, stem, fill, rx=stem * 0.14) + '\n  ' +
            rect(x - stem / 2.0, cy - arm / 2.0, stem, arm, fill, rx=stem * 0.14)
        )
    if p == '−':
        arm = cap * 0.82
        return rect(x - arm / 2.0, cy - stem / 2.0, arm, stem, fill, rx=stem * 0.14)
    if len(p) == 2 and p[1] == '−':
        digit = p[0]
        bx0, by0, bx1, by1 = BOLD.ink_bbox(digit, cap)
        dw = bx1 - bx0
        gap = cap * 0.17
        arm = cap * 0.56
        total = dw + gap + arm
        left_x = x - total / 2.0
        digit_x = left_x - bx0
        digit_base_y = cy + (by0 + by1) / 2.0
        return (
            text_el(BOLD, digit, digit_x, digit_base_y, cap, fill, 'start') + '\n  ' +
            rect(left_x + dw + gap, cy - stem / 2.0, arm, stem, fill, rx=stem * 0.14)
        )

    track = -0.02 if len(p) >= 2 else 0.0
    c = fit_cap(BOLD, p, cap, pin_w, track=track)
    return text_el(BOLD, p, x, cy, c, fill, 'middle', track=track, vcenter=True)


def filled_line(x0, y0, x1, y1, thickness, fill):
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    if L == 0:
        return ''
    nx, ny = -dy / L * (thickness / 2.0), dx / L * (thickness / 2.0)
    pts = [
        (x0 + nx, y0 + ny),
        (x1 + nx, y1 + ny),
        (x1 - nx, y1 - ny),
        (x0 - nx, y0 - ny),
    ]
    d = 'M' + 'L'.join('%s %s' % (f(px), f(py)) for px, py in pts) + 'Z'
    return '<path fill="%s" d="%s"/>' % (fill, d)


def contact_switch_symbol(a, b, y_top, y_bot, fill=INK):
    """IEC 60617 normally-open relay contact between x=a and x=b with dashed actuation linkage."""
    cy = (y_top + y_bot) / 2.0 + 0.72
    mid = (a + b) / 2.0
    t = 0.34
    r = 0.44
    lx = mid - 0.85
    rx = mid + 0.85
    bx1 = rx + 0.04
    by1 = cy - 0.98
    mx = (lx + bx1) / 2.0
    my = (cy + by1) / 2.0
    dw = 0.25
    parts = [
        '<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (f(a), f(cy), f(r), fill),
        '<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (f(b), f(cy), f(r), fill),
        rect(a, cy - t / 2.0, lx - a + 0.06, t, fill),
        rect(rx, cy - t / 2.0, b - rx, t, fill, rx=0.06),
        filled_line(lx, cy, bx1, by1, t, fill),
        '<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (f(lx), f(cy), f(t * 0.52), fill),
        '<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (f(bx1), f(by1), f(t * 0.50), fill),
        rect(mx - dw / 2.0, my - 0.56, dw, 0.34, fill, rx=0.05),
        rect(mx - dw / 2.0, my - 1.12, dw, 0.34, fill, rx=0.05),
        rect(mx - dw / 2.0, my - 1.68, dw, 0.34, fill, rx=0.05),
    ]
    return '\n  '.join(parts)


class Label(list):
    def __init__(self, name, W, H, title, desc):
        super().__init__()
        self.name, self.W, self.H, self.title, self.desc = name, W, H, title, desc

    def svg(self):
        head = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="%smm" height="%smm" viewBox="0 0 %s %s">\n'
            '  <title>%s</title>\n  <desc>%s</desc>\n'
            % (f(self.W), f(self.H), f(self.W), f(self.H), self.title, self.desc)
        )
        body = '  ' + rect(0, 0, self.W, self.H, PAPER, rx=0.85) + '\n' + ''.join('  %s\n' % e for e in self)
        return head + body + '</svg>\n'


def header(L, W, top=0.95, name_cap=2.6, spec=None, spec_cap=1.22, left=1.15, mark=3.05, right=None):
    right = W - left if right is None else right
    L.append(MARK.format(x=f(left - 0.15), y=f(top - 0.15), s=f(mark / 32.0)))
    L.append(text_el(BOLD, 'ROCKS', left + mark + 0.55, top + mark / 2.0, 1.18, INK, track=0.10, vcenter=True))
    y = top + mark + 0.85 + name_cap
    cap = fit_cap(BOLD, L.name, name_cap, right - left)
    L.append(text_el(BOLD, L.name, left, y, cap, INK))
    if spec:
        y += 1.05 + spec_cap
        scap = fit_cap(MED, spec, spec_cap, right - left)
        L.append(text_el(MED, spec, left, y, scap, MUTED))
    return y


def draw_terminals(L, groups, edge='bottom', strip=7.4, margin=0.75, pad=1.35):
    H = L.H
    bottom = edge == 'bottom'
    pan0 = (H - margin - strip) if bottom else margin
    pan1 = pan0 + strip

    for g in groups:
        xs = g['xs']
        is_bus = g['kind'] == 'bus'
        gpad = g.get('pad', pad)
        x0 = g['x0'] if g.get('x0') is not None else (min(xs) - gpad)
        x1 = g['x1'] if g.get('x1') is not None else (max(xs) + gpad)
        w = x1 - x0

        bar_h = 0.48
        bar_inset = 0.36

        if is_bus:
            L.append(rect(x0, pan0, w, strip, BUS_BG, rx=0.65))
            bar_pad = 0.55
            bar_y = (pan0 + bar_inset) if bottom else (pan1 - bar_inset - bar_h)
            L.append(rect(x0 + bar_pad, bar_y, w - 2 * bar_pad, bar_h, BUS_ACCENT, rx=0.22))
            if bottom:
                head_cy = pan0 + bar_inset + bar_h + 1.05
                pin_y0 = pan0 + bar_inset + bar_h + 2.05
                pin_y1 = pan1 - 0.35
            else:
                head_cy = pan1 - bar_inset - bar_h - 1.05
                pin_y0 = pan0 + 0.35
                pin_y1 = pan1 - bar_inset - bar_h - 2.05
            div_y0 = pin_y0 + 0.22
            div_y1 = pin_y1 - 0.22
        else:
            bw = 0.20
            L.append(bordered_rect(x0, pan0, w, strip, IO_BG, IO_BORDER, bw=bw, rx=0.65))
            if bottom:
                sep_y = pan0 + 2.38
                head_cy = (pan0 + bw + sep_y) / 2.0
                pin_y0 = sep_y
                pin_y1 = pan1 - bw
                div_y0 = sep_y
                div_y1 = pan1 - bw
            else:
                sep_y = pan1 - 2.38
                head_cy = (sep_y + pan1 - bw) / 2.0
                pin_y0 = pan0 + bw
                pin_y1 = sep_y
                div_y0 = pan0 + bw
                div_y1 = sep_y - 0.14

            if g.get('tint_first'):
                mid01 = (xs[0] + xs[1]) / 2.0
                L.append(rect(x0 + bw, sep_y, mid01 - (x0 + bw), pan1 - sep_y - bw, IO_COMMON, rx=0.45))
                L.append(rect(x0 + bw, sep_y, mid01 - (x0 + bw), 0.55, IO_COMMON))
                L.append(rect(mid01 - 0.55, sep_y, 0.55, pan1 - sep_y - bw, IO_COMMON))
            if g.get('title') or g.get('captions'):
                L.append(rect(x0 + bw, sep_y - 0.14, w - 2 * bw, 0.14, IO_DIV))

        pin_cy = (pin_y0 + pin_y1) / 2.0
        head_cap = g.get('head_cap', 0.96)
        head_col = BUS_ACCENT if is_bus else IO_HEAD
        if g.get('title'):
            L.append(text_el(BOLD if is_bus else MED, g['title'], (x0 + x1) / 2.0, head_cy, head_cap, head_col, 'middle', track=0.12, vcenter=True))
        for cx, ct_txt in g.get('captions', []):
            L.append(text_el(BOLD if is_bus else MED, ct_txt, cx, head_cy, head_cap, head_col, 'middle', track=0.10, vcenter=True))

        if not g.get('symbol') and len(xs) > 1:
            div_col = BUS_DIV if is_bus else IO_DIV
            strong_idx = g.get('strong_div')
            for i in range(len(xs) - 1):
                mx = (xs[i] + xs[i + 1]) / 2.0
                if strong_idx is not None and i == strong_idx:
                    if bottom:
                        L.append(rect(mx - 0.11, pan0 + bar_inset + bar_h + 0.40, 0.22, pan1 - (pan0 + bar_inset + bar_h + 0.40) - 0.50, BUS_SUB_DIV, rx=0.08))
                    else:
                        L.append(rect(mx - 0.11, pan0 + 0.50, 0.22, (pan1 - bar_inset - bar_h - 0.40) - (pan0 + 0.50), BUS_SUB_DIV, rx=0.08))
                else:
                    L.append(rect(mx - 0.08, div_y0, 0.16, div_y1 - div_y0, div_col, rx=0.06))

        pin_col = BUS_TEXT if is_bus else INK
        pin_cap = g.get('cap', 2.05)
        pin_w = g.get('pin_w', 3.1)
        for x, p in zip(xs, g.get('pins', [])):
            if p:
                L.append(pin_glyph(p, x, pin_cy, pin_cap, pin_col, pin_w))

        if g.get('symbol') == 'contact':
            L.append(contact_switch_symbol(xs[0], xs[1], pin_y0 + 0.18, pin_y1 - 0.42, fill=INK))


def bus_group(xs, order=('+', '−', 'D'), title='BUS', **kw):
    return dict(kind='bus', xs=list(xs), pins=list(order), title=title, **kw)


# --------------------------------------------------------------------------- labels

DESC_SLIDE = 'Finished label at 1:1 scale. Apply with the terminal blocks facing the screw openings.'


def contact_relay():
    L = Label('Contact relay', 29, 21, 'ROCKS - Contact relay', DESC_SLIDE)
    header(L, 29, top=0.92, name_cap=2.55, spec='2 channels · 80 mA max', spec_cap=1.22)
    draw_terminals(L, [
        bus_group([2.5, 6.0, 9.5], pad=1.42, cap=2.05, pin_w=3.15),
        dict(kind='io', xs=[16.5, 20.0], pins=[None, None], title='OUT 1', symbol='contact', pad=1.38),
        dict(kind='io', xs=[23.5, 27.0], pins=[None, None], title='OUT 2', symbol='contact', pad=1.38),
    ], strip=7.4, margin=0.75)
    return L


def contact_input():
    L = Label('Contact input', 29, 23, 'ROCKS - Contact input',
              DESC_SLIDE + ' Pins from left to right: +24 V, 0 V, DATA, Common, IN1, IN2, IN3, IN4.')
    header(L, 29, top=1.08, name_cap=2.65, spec='4 inputs · voltage-free contacts', spec_cap=1.25)
    xs = [2.675 + 3.5 * i for i in range(8)]
    draw_terminals(L, [
        bus_group(xs[:3], x0=1.225, x1=11.125, cap=2.05, pin_w=3.15),
        dict(kind='io', xs=xs[3:], pins=['C', '1', '2', '3', '4'], title='INPUTS',
             x0=11.725, x1=28.625, cap=2.05, pin_w=3.15, tint_first=True),
    ], strip=7.65, margin=0.82)
    return L


def led_8w():
    # 28 mm rear-load board, 27 × 21.30 mm recess with 0.25 mm per edge.
    L = Label('LED driver', 26.5, 20.8, 'ROCKS - LED driver', DESC_SLIDE)
    header(L, 26.5, top=1.02, name_cap=2.60, spec='24 V · 8 W · dimmable only', spec_cap=1.18, left=1.1, mark=2.9)
    xs = [3.255, 8.255, 13.255, 18.255, 23.255]
    draw_terminals(L, [
        bus_group(xs[:3], pad=1.85, cap=2.15, pin_w=4.1),
        dict(kind='io', xs=xs[3:], pins=['+', '−'], title='LED', pad=1.85, cap=2.15, pin_w=4.1),
    ], strip=7.3, margin=0.72)
    return L


def led_18w():
    L = Label('Dual LED driver', 30, 23.5, 'ROCKS - Dual LED driver', DESC_SLIDE)
    header(L, 30, top=1.12, name_cap=2.70, spec='24 V · 18 W total · dimmable only', spec_cap=1.28, left=1.2)
    xs = [2.5, 7.5, 12.5, 17.5, 22.5, 27.5]
    draw_terminals(L, [
        bus_group(xs[:3], x0=0.70, x1=14.30, cap=2.12, pin_w=4.1),
        dict(kind='io', xs=xs[3:], pins=['1−', '2−', '+'], title='LED', x0=15.70, x1=29.30, cap=2.12, pin_w=4.1),
    ], strip=7.8, margin=0.85)
    return L


def heating_valve():
    L = Label('Heating valve driver', 48, 14, 'ROCKS - Heating valve driver',
              'Finished label at 1:1 scale. Apply it to the left side of the sloped roof with the title reading from the front.')
    header(L, 48, top=1.40, name_cap=3.15, spec='8 valves · 24 V · 5 W max each', spec_cap=1.35,
           left=1.65, mark=3.35, right=36.5)
    bx, by, bw, bh = 37.45, 1.35, 8.95, 3.25
    L.append(rect(bx, by, bw, bh, BUS_BG, rx=0.55))
    bar_x = bx + 0.52
    bar_w = 0.52
    L.append(rect(bar_x, by + 0.52, bar_w, bh - 1.04, BUS_ACCENT, rx=0.20))
    text_cx = (bar_x + bar_w + bx + bw - 0.15) / 2.0
    L.append(text_el(BOLD, '24 V BUS', text_cx, by + bh / 2.0, 1.02, BUS_TEXT, 'middle', track=0.06, vcenter=True))
    return L


def bus_controller():
    W, H = 31.3, 41.2
    L = Label('Bus controller', W, H, 'ROCKS - Bus controller',
              'Finished label at 1:1 scale. Align the top terminal block with the 4-pin bus terminal and the USB marking with the USB port.')
    xs = [8.03, 13.11, 18.19, 23.27]
    draw_terminals(L, [
        bus_group(
            xs, order=('D2', 'D1', '−', '+'), title=None,
            captions=[((xs[0] + xs[1]) / 2.0, 'DATA'), ((xs[2] + xs[3]) / 2.0, '24 V')],
            x0=4.5, x1=26.8, cap=2.20, pin_w=4.3, strong_div=1,
        )
    ], edge='top', strip=8.0, margin=0.85)
    y = 14.3
    L.append(MARK.format(x=f(2.2), y=f(y), s=f(4.3 / 32.0)))
    L.append(text_el(BOLD, 'ROCKS', 7.3, y + 4.3 / 2.0, 1.55, INK, track=0.10, vcenter=True))
    L.append(text_el(BOLD, 'Bus controller', 2.4, y + 8.7, fit_cap(BOLD, 'Bus controller', 3.1, 26.5), INK))
    L.append(text_el(MED, '2 bus lines · USB to the computer', 2.4, y + 12.1,
                     fit_cap(MED, '2 bus lines · USB to the computer', 1.32, 26.5), MUTED))
    ux, uy, uw, uh = 2.1, 33.85, W - 4.2, 5.45
    L.append(bordered_rect(ux, uy, uw, uh, IO_BG, IO_BORDER, bw=0.22, rx=0.65))
    L.append(text_el(BOLD, 'USB', W / 2.0, uy + uh / 2.0, 2.05, INK, 'middle', track=0.08, vcenter=True))
    return L


def presence_base():
    W, H = 36.0, 20.0
    L = Label('Presence sensor', W, H, 'ROCKS - Presence sensor',
              'Print at actual size. Fit between the marks on the outside back, with BUS toward the cable slot.')
    # Rear view reverses the PCB order. Align the symbols with the three wire entries.
    cx = W / 2 + 7.925
    draw_terminals(L, [bus_group([cx - 3.5, cx, cx + 3.5], title='BUS / REAR',
                                 pad=3.05, head_cap=0.93)], edge='top', strip=7.0, margin=1.1)
    L.append(MARK.format(x='1.15', y='2.15', s=f(4.8 / 32)))
    L.append(text_el(BOLD, 'ROCKS', 6.45, 4.55, 1.68, INK, track=0.13, vcenter=True))
    L.append(text_el(BOLD, L.name, 1.55, 13.05, fit_cap(BOLD, L.name, 3.0, W - 3.1), INK))
    L.append(text_el(MED, '24 V DC   ·   24 GHz radar', 1.55, 17.55, 1.45, MUTED))
    return L


def touch_base():
    W, H = 13.5, 9.0
    L = Label('Touch base', W, H, 'ROCKS - Touch panel base',
              'Finished label at 1:1 scale. Fit under the 3 screw-access holes, with the dark BUS strip at the top.')
    xs, pins = [3.25, 6.75, 10.25], ['D', '−', '+']
    x0, y0, bw, bh = 0.50, 0.45, W - 1.00, 4.45
    bar_h = 0.38
    bar_y = y0 + bh - 0.30 - bar_h
    L.append(rect(x0, y0, bw, bh, BUS_BG, rx=0.52))
    L.append(rect(x0 + 0.48, bar_y, bw - 0.96, bar_h, BUS_ACCENT, rx=0.18))
    pin_cy = (y0 + bar_y) / 2.0
    for i in range(2):
        mx = (xs[i] + xs[i + 1]) / 2.0
        L.append(rect(mx - 0.07, y0 + 0.48, 0.14, bar_y - y0 - 0.96, BUS_DIV, rx=0.05))
    for x, p in zip(xs, pins):
        L.append(pin_glyph(p, x, pin_cy, 1.92, BUS_TEXT, 3.05))
    bot_cy = (y0 + bh + H) / 2.0 + 0.08
    mark_s = 2.75
    L.append(MARK.format(x=f(0.65), y=f(bot_cy - mark_s / 2.0), s=f(mark_s / 32.0)))
    L.append(text_el(BOLD, 'Touch base', 3.65, bot_cy, fit_cap(BOLD, 'Touch base', 1.48, 9.25), INK, vcenter=True))
    return L


LABELS = {
    '0V-contact-driver': contact_relay,
    '4ch-contact-input': contact_input,
    '8W-led-driver': led_8w,
    '18W-led-driver': led_18w,
    '24V-heating-valve-controller': heating_valve,
    'test-bus-controller': bus_controller,
    'wall-panel': touch_base,
    'radar-presence-sensor': presence_base,
}


if __name__ == '__main__':
    here = os.path.dirname(os.path.abspath(__file__))
    repo = os.path.dirname(os.path.dirname(here))
    for dev, fn in LABELS.items():
        if len(sys.argv) > 1:
            os.makedirs(sys.argv[1], exist_ok=True)
            path = os.path.join(sys.argv[1], dev + '.svg')
        else:
            section = 'archive' if dev == 'test-bus-controller' else 'devices'
            path = os.path.join(repo, section, dev, 'enclosure', 'label.svg')
            if section == 'archive' and not os.path.isdir(os.path.dirname(path)):
                continue
        with open(path, 'w') as fh:
            fh.write(fn().svg())
        print('wrote', path)
