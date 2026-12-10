"""Whiteboard drawing for the anxiety episode (Python port of the canvas version).
draw(t, LN, path): LN = {id: {'s': start, 'd': dur}}; writes a 1240x920 PNG."""
import math
from PIL import Image, ImageDraw, ImageFont
INK, RED, BLUE, GREEN, ORANGE = '#1f2733', '#d23b3b', '#2b5fb0', '#2f8f4a', '#e07a2c'
FONT = '/kaggle/working/orw/PatrickHand-Regular.ttf'
_fc = {}
def font(sz):
    if sz not in _fc:
        try: _fc[sz] = ImageFont.truetype(FONT, sz)
        except Exception: _fc[sz] = ImageFont.truetype('DejaVuSans.ttf', int(sz * .8))
    return _fc[sz]
clamp = lambda x: max(0.0, min(1.0, x))
SS = 2  # supersample

def draw(t, LN, path):
    at = lambda i, f=0: LN[i]['s'] + LN[i]['d'] * f
    kw = lambda t0, d=.6: clamp((t - t0) / d)
    im = Image.new('RGB', (1240 * SS, 920 * SS), '#fbfbf7'); g = ImageDraw.Draw(im)
    for i in range(6): g.rectangle([0, (120 + i * 140) * SS, 1240 * SS, (122 + i * 140) * SS], fill='#f3f3ef')
    def wtext(txt, x, y, size, col, k, align='left'):
        if k <= 0: return
        f = font(size * SS); w = g.textlength(txt, font=f); x0 = (x * SS - w / 2) if align == 'center' else x * SS
        lay = Image.new('L', im.size, 0); ImageDraw.Draw(lay).text((x0, y * SS), txt, font=f, fill=255, anchor='lm')
        cut = int(x0 - 8 + (w + 16) * clamp(k)); lay.paste(0, (max(cut, 0), 0, im.size[0], im.size[1]))
        im.paste(Image.new('RGB', im.size, col), (0, 0), lay)
    def wline(x0, y0, x1, y1, col, k, wd=6):
        if k <= 0: return
        k = clamp(k); xe, ye = x0 + (x1 - x0) * k, y0 + (y1 - y0) * k
        g.line([x0 * SS, y0 * SS, xe * SS, ye * SS], fill=col, width=wd * SS)
        for (px, py) in ((x0, y0), (xe, ye)): r = wd * SS / 2; g.ellipse([px * SS - r, py * SS - r, px * SS + r, py * SS + r], fill=col)
    def wpath(pts, col, k, wd=6, close=False):
        if k <= 0: return
        P = pts + [pts[0]] if close else pts
        segs = [math.dist(P[i - 1], P[i]) for i in range(1, len(P))]; rem = sum(segs) * clamp(k)
        for i in range(1, len(P)):
            if rem <= 0: break
            f = min(1, rem / segs[i - 1]); wline(P[i - 1][0], P[i - 1][1], P[i][0], P[i][1], col, f, wd); rem -= segs[i - 1]
    circ = lambda cx, cy, r, n=28: [(cx + math.cos(-math.pi / 2 + i / n * 2 * math.pi) * r, cy + math.sin(-math.pi / 2 + i / n * 2 * math.pi) * r) for i in range(n + 1)]
    wtext('What is ANXIETY?', 620, 72, 92, INK, kw(at('c01', .1), .9), 'center'); wline(320, 122, 920, 122, INK, kw(at('c01', .7), .5), 5)
    wtext('threat response', 40, 200, 62, BLUE, kw(at('t02', .25), .7)); wtext('sympathetic nervous system', 440, 200, 62, BLUE, kw(at('t02', .62), .9))
    wline(35, 202, 420, 198, RED, kw(at('c03', .1), .25), 7); wline(435, 202, 1215, 197, RED, kw(at('c03', .3), .35), 7)
    wtext('stress system', 440, 272, 62, BLUE, kw(at('t04', .25), .7)); wline(435, 274, 790, 270, RED, kw(at('c05', .15), .3), 7)
    ak = kw(at('t06', .45), .9); ax, ay = 620, 410
    wpath(circ(ax, ay, 62), INK, ak, 6); wpath(circ(ax, ay, 22), INK, kw(at('t06', .55), .5), 5)
    for i in range(5): wline(ax - 34 + i * 17, ay + 42, ax - 34 + i * 17, ay + 50, INK, kw(at('t06', .65), .3), 4)
    if at('t07', .38) < t < at('t07', 1) + .3 and math.sin(t * 30) > 0:
        for a, b, c, d in ((75, -40, 105, -60), (82, 0, 118, 0), (-75, -40, -105, -60), (-82, 0, -118, 0)): wline(ax + a, ay + b, ax + c, ay + d, RED, 1, 5)
    wtext('BRAIN ALARM', ax, ay + 98, 54, INK, kw(at('t06', .8), .5), 'center')
    fk = kw(at('t07', .2), .8); fx, fy = 190, 420
    wpath([(fx - 40, fy + 50), (fx - 48, fy + 5), (fx - 20, fy - 25), (fx - 10, fy - 70), (fx + 20, fy - 20), (fx + 30, fy - 45), (fx + 48, fy + 5), (fx + 40, fy + 50)], ORANGE, fk, 7, True)
    wtext('REAL FIRE', fx, fy + 98, 54, INK, kw(at('t07', .3), .5), 'center'); wtext('= alarm ✓', fx, fy + 150, 50, GREEN, kw(at('t07', .35), .5), 'center')
    wtext('♥ heart pounds', 30, 650, 50, INK, kw(at('t07', .55), .5)); wtext('~ fast breathing', 30, 712, 50, INK, kw(at('t07', .7), .5)); wtext('↑ muscles ready', 30, 774, 50, INK, kw(at('t07', .86), .5))
    tx, ty = 1040, 420; tk = kw(at('t10', .05), .7)
    wpath([(tx - 55, ty + 45), (tx - 55, ty - 20), (tx - 62, ty - 45), (tx - 30, ty - 62), (tx + 30, ty - 62), (tx + 62, ty - 45), (tx + 55, ty - 20), (tx + 55, ty + 45)], '#9a6a3a', tk, 7, True)
    for i in range(3): wline(tx - 30 + i * 30, ty - 5, tx - 18 + i * 30, ty + 15, '#3a2a1a', kw(at('t10', .2), .3), 6)
    wtext('BURNT TOAST', tx, ty + 98, 54, INK, kw(at('t10', .15), .5), 'center')
    bk = kw(at('t10', .45), .6); wpath([(880, 610), (1200, 610), (1200, 680), (930, 680), (905, 705), (910, 680), (880, 680)], INK, bk, 5, True)
    wtext('"we need to talk"', 1040, 645, 48, INK, kw(at('t10', .6), .6), 'center')
    wtext('= alarm !', tx, ty + 150, 50, RED, kw(at('t10', .3), .5), 'center')
    wtext('FALSE ALARM', 1040, 770, 64, RED, kw(at('t09', .55), .6), 'center')
    wtext('feeling = REAL ✓', 320, 862, 60, GREEN, kw(at('t12', .45), .6), 'center'); wtext('fire = NOT REAL ✗', 900, 862, 60, RED, kw(at('t12', .75), .6), 'center')
    bt = kw(at('c13', .55), .6); bx, by = 620, 650
    wpath([(bx - 70, by - 32), (bx + 60, by - 32), (bx + 60, by + 32), (bx - 70, by + 32)], INK, bt, 6, True); wline(bx + 62, by - 12, bx + 62, by + 12, INK, bt, 12); wline(bx - 50, by, bx - 10, by, GREEN, bt, 12)
    wline(bx - 90, by - 55, bx + 85, by + 55, RED, kw(at('t14', .25), .3), 9); wline(bx + 85, by - 55, bx - 90, by + 55, RED, kw(at('t14', .32), .3), 9)
    im.resize((1240, 920), Image.LANCZOS).save(path)
