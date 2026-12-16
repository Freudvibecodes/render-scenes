"""Synthesized sound-design kit (no samples, no copyright). Everything is made from noise and sine waves.
    import sfx
    mix = sfx.Mix('voice.wav', total=82.0)
    mix.add('whoosh', 13.1); mix.add('pop', 14.0); mix.add('riser', 30.0, dur=1.5)
    mix.room_tone(); mix.beat(14.1, 20.3, bpm=118)    # muffled club kick under a scene
    mix.write('mix.wav')
Sounds: whoosh, whoosh_down, swish, pop, click, tick, ding, chime, ping (phone notification), thud, boom,
riser, sparkle, heartbeat, slot (reel clicks), rope (clink), record (scratch-like stop), glitch, typing, shutter."""
import numpy as np, soundfile as sf

SR = 44100
_rng = np.random.default_rng(7)
def _t(d): return np.arange(int(d * SR)) / SR
def _lp(x, k): return np.convolve(x, np.ones(max(1, k)) / max(1, k), mode='same')
def _sweep(d, k0, k1, n=24):
    x = _rng.standard_normal(int(d * SR)); y = np.zeros_like(x)
    for i, seg in enumerate(np.array_split(np.arange(len(x)), n)):
        k = int(k0 + (k1 - k0) * i / (n - 1)); y[seg] = _lp(x, k)[seg]
    return y / (np.abs(y).max() + 1e-9)
def _env(n, a, r):
    t = np.linspace(0, 1, n); return np.minimum(1, t / max(a, 1e-4)) * np.minimum(1, (1 - t) / max(r, 1e-4))
def _tone(f, d, decay, harm=(1,), amps=None):
    t = _t(d); amps = amps or [1 / (i + 1) for i in range(len(harm))]
    return sum(a * np.sin(2 * np.pi * f * h * t) for h, a in zip(harm, amps)) * np.exp(-t * decay)

def whoosh(dur=.9):      y = _sweep(dur, 70, 4); return y * _env(len(y), .75, .25) ** 1.5
def whoosh_down(dur=.8): y = _sweep(dur, 4, 70); return y * _env(len(y), .2, .8) ** 1.5
def swish(dur=.35):      y = _sweep(dur, 25, 3); return y * _env(len(y), .5, .5) ** 2
def pop():               t = _t(.3); return np.sin(2 * np.pi * (260 + 900 * t) * t) * np.exp(-t * 14)
def click():             t = _t(.04); return _rng.standard_normal(len(t)) * np.exp(-t * 180) * .7 + np.sin(2 * np.pi * 2200 * t) * np.exp(-t * 120) * .4
def tick():              t = _t(.05); return np.sin(2 * np.pi * 3200 * t) * np.exp(-t * 160)
def ding(f=1318.5):      return _tone(f, 1.6, 3.2, (1, 2.76, 5.4), [1, .35, .12])
def chime():
    out = np.zeros(int(1.9 * SR))
    for i, f in enumerate((1046.5, 1318.5, 1568.0)):
        s = ding(f) * .6; j = int(i * .09 * SR); out[j:j + len(s)] += s[:len(out) - j]
    return out
def ping():              return np.concatenate([_tone(1760, .12, 18, (1, 2), [1, .2]), _tone(2349, .45, 7, (1, 2), [1, .2])])
def thud():              t = _t(.4); f = 55 + 60 * np.exp(-t * 25); return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 10)
def boom():              t = _t(1.6); f = 38 + 50 * np.exp(-t * 8); return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.2) + .25 * _sweep(1.6, 60, 60) * np.exp(-t * 3)
def riser(dur=1.5):
    t = _t(dur); f = 180 * 2 ** (2.5 * t / dur); tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * .35
    return (tone + _sweep(dur, 60, 3) * .6) * (t / dur) ** 2
def sparkle():
    out = np.zeros(int(1.0 * SR))
    for i in range(9):
        s = _tone(2000 + 220 * i + _rng.uniform(-80, 80), .35, 12) * .5; j = int(i * .07 * SR); out[j:j + len(s)] += s[:len(out) - j]
    return out
def heartbeat():
    b = thud() * .9; out = np.zeros(int(.9 * SR)); out[:len(b)] += b; j = int(.22 * SR); out[j:j + len(b)] += .7 * b[:len(out) - j]; return out
def slot(dur=1.2, rate=16):
    out = np.zeros(int(dur * SR)); k = 0.0
    while k < dur - .05:
        c = click() * .6; j = int(k * SR); out[j:j + len(c)] += c[:len(out) - j]; k += 1 / (rate * (1 - .6 * k / dur))
    return out
def rope():              return _tone(2637, .5, 9, (1, 1.5, 2.3), [1, .5, .3]) * .6 + np.pad(_tone(3520, .3, 14) * .3, (0, int(.2 * SR)))
def record(dur=.5):      t = _t(dur); f = 400 * (1 - t / dur) ** 2 + 40; return np.sin(2 * np.pi * np.cumsum(f) / SR) * (1 - t / dur) * .7 + _sweep(dur, 8, 8) * .15
def glitch(dur=.25):     t = _t(dur); return np.sign(np.sin(2 * np.pi * 90 * t)) * (_rng.random(len(t)) > .5) * .4 * _env(len(t), .05, .3)
def typing(dur=1.5, cps=9):
    out = np.zeros(int(dur * SR)); k = 0.0
    while k < dur - .05:
        c = click() * _rng.uniform(.4, .8); j = int(k * SR); out[j:j + len(c)] += c[:len(out) - j]; k += _rng.uniform(.6, 1.4) / cps
    return out
def shutter():           a = click(); return np.concatenate([a, np.zeros(int(.06 * SR)), a * .7])

LEVEL = {'whoosh': .22, 'whoosh_down': .2, 'swish': .18, 'pop': .12, 'click': .2, 'tick': .12, 'ding': .1, 'chime': .1, 'ping': .12,
         'thud': .3, 'boom': .28, 'riser': .16, 'sparkle': .08, 'heartbeat': .3, 'slot': .14, 'rope': .1, 'record': .18,
         'glitch': .1, 'typing': .1, 'shutter': .15}

class Mix:
    def __init__(self, voice, total=None):
        import librosa
        v, _ = librosa.load(voice, sr=SR, mono=True); n = int((total or len(v) / SR) * SR)
        self.out = np.zeros(n); self.out[:min(n, len(v))] = v[:n]; self.n = n
    def put(self, sig, at, g):
        i = int(at * SR)
        if i >= self.n: return
        j = min(self.n, i + len(sig)); self.out[i:j] += g * sig[:j - i]
    def add(self, name, at, gain=None, **kw):
        self.put(globals()[name](**kw), at, LEVEL.get(name, .15) if gain is None else gain)
    def room_tone(self, gain=.006):
        """Very quiet warm hiss so silences never sound 'dead'."""
        self.out += gain * _lp(_rng.standard_normal(self.n), 30)
    def beat(self, a, b, bpm=118, gain=.09):
        """Muffled kick under a scene (fades in/out over .4 s)."""
        k = thud(); tt = a
        while tt < b - .1:
            self.put(k, tt, gain * min(1, (tt - a) / .4, (b - tt) / .4)); tt += 60 / bpm
    def duck(self, a, b, amount=.5):
        """Lower everything between a and b (e.g. under a big sound effect)."""
        i, j = int(a * SR), int(b * SR); self.out[i:j] *= amount
    def write(self, path):
        peak = np.abs(self.out).max()
        if peak > .98: self.out *= .98 / peak
        sf.write(path, self.out.astype(np.float32), SR); return path
