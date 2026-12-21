# -*- coding: utf-8 -*-
"""Effets audio de Boomsy (remplacent Pedalboard).

Même interface que la partie de Pedalboard que Boomsy utilisait : chaque effet s'appelle
``effet(x, sr, reset=True)`` ou ``effet.process(x, sr, reset=False)`` avec ``x`` de forme
(canaux, échantillons) en float32, et ses réglages sont des attributs modifiables à tout moment.
``reset=False`` garde l'état d'un appel à l'autre (traitement en temps réel par blocs).

Algorithmes classiques (domaine public / publications) :
- filtres : bilinéaire du 1er ordre et biquads du « Audio EQ Cookbook » (R. Bristow-Johnson) ;
- compresseur, limiteur et noise gate : suiveurs d'enveloppe attaque / relâchement ;
- réverb : Freeverb (Jezar at Dreampoint, domaine public) ;
- chorus et écho : lignes à retard.
"""
import math

import numpy as np
from scipy.signal import lfilter

_TWO_PI = 2.0 * math.pi


def db_to_gain(db):
    return 10.0 ** (float(db) / 20.0)


def _as_block(x):
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        x = x[None, :]
    return x


class Plugin:
    """Base : gère l'état par canal et la fréquence d'échantillonnage."""

    def __init__(self):
        self._sr = None
        self._nch = None

    def _prepare(self, sr, nch, reset):
        if reset or self._sr != sr or self._nch != nch:
            self._sr, self._nch = sr, nch
            self._reset_state(sr, nch)

    def _reset_state(self, sr, nch):
        pass

    def reset(self):
        self._sr = self._nch = None

    def process(self, x, sample_rate, reset=True):
        x = _as_block(x)
        self._prepare(float(sample_rate), x.shape[0], reset)
        if x.shape[1] == 0:
            return x.copy()
        return np.ascontiguousarray(self._process(x), dtype=np.float32)

    __call__ = process


class Chain(Plugin):
    """Chaîne d'effets appliqués dans l'ordre."""

    def __init__(self, plugins=None):
        super().__init__()
        self.plugins = list(plugins or [])

    def __len__(self):
        return len(self.plugins)

    def __iter__(self):
        return iter(self.plugins)

    def process(self, x, sample_rate, reset=True):
        y = _as_block(x)
        for p in self.plugins:
            y = p.process(y, sample_rate, reset=reset)
        return np.ascontiguousarray(y, dtype=np.float32)

    __call__ = process


class Gain(Plugin):
    def __init__(self, gain_db=1.0):
        super().__init__()
        self.gain_db = gain_db

    def _process(self, x):
        return x * db_to_gain(self.gain_db)


class Distortion(Plugin):
    """Saturation douce : tanh(gain × x)."""

    def __init__(self, drive_db=25.0):
        super().__init__()
        self.drive_db = drive_db

    def _process(self, x):
        return np.tanh(x * db_to_gain(self.drive_db))


class Bitcrush(Plugin):
    """Réduction de résolution : arrondi à 2^bits niveaux."""

    def __init__(self, bit_depth=8.0):
        super().__init__()
        self.bit_depth = bit_depth

    def _process(self, x):
        scale = 2.0 ** (float(self.bit_depth) - 1.0)
        return np.round(x * scale) / scale


# ------------------------------------------------------------------------------------------ filtres
class _IIR(Plugin):
    """Filtre IIR (b, a) appliqué par scipy.signal.lfilter, avec état par canal."""

    def _coeffs(self, sr):
        raise NotImplementedError

    def _key(self):
        return ()

    def _reset_state(self, sr, nch):
        self._zi = None
        self._ck = None

    def _process(self, x):
        key = self._key()
        if key != self._ck:
            b, a = self._coeffs(self._sr)
            self._b, self._a = np.asarray(b, np.float64), np.asarray(a, np.float64)
            self._ck = key
            order = max(len(self._a), len(self._b)) - 1
            if self._zi is None or self._zi.shape[1] != order:
                self._zi = np.zeros((x.shape[0], order))
        y, self._zi = lfilter(self._b, self._a, x.astype(np.float64), axis=1, zi=self._zi)
        return y


def _bilinear_first_order(sr, f, high):
    f = min(max(float(f), 1.0), sr * 0.49)
    n = math.tan(math.pi * f / sr)
    if high:
        b = (1.0 / (1.0 + n), -1.0 / (1.0 + n))
    else:
        b = (n / (1.0 + n), n / (1.0 + n))
    return b, (1.0, (n - 1.0) / (1.0 + n))


class HighpassFilter(_IIR):
    """Passe-haut du 1er ordre (6 dB/octave)."""

    def __init__(self, cutoff_frequency_hz=50.0):
        super().__init__()
        self.cutoff_frequency_hz = cutoff_frequency_hz

    def _key(self):
        return (float(self.cutoff_frequency_hz),)

    def _coeffs(self, sr):
        return _bilinear_first_order(sr, self.cutoff_frequency_hz, True)


class LowpassFilter(_IIR):
    """Passe-bas du 1er ordre (6 dB/octave)."""

    def __init__(self, cutoff_frequency_hz=50.0):
        super().__init__()
        self.cutoff_frequency_hz = cutoff_frequency_hz

    def _key(self):
        return (float(self.cutoff_frequency_hz),)

    def _coeffs(self, sr):
        return _bilinear_first_order(sr, self.cutoff_frequency_hz, False)


class _Biquad(_IIR):
    def __init__(self, cutoff_frequency_hz=440.0, gain_db=0.0, q=0.7071067690849304):
        super().__init__()
        self.cutoff_frequency_hz = cutoff_frequency_hz
        self.gain_db = gain_db
        self.q = q

    def _key(self):
        return (float(self.cutoff_frequency_hz), float(self.gain_db), float(self.q))

    def _parts(self, sr):
        f = min(max(float(self.cutoff_frequency_hz), 2.0), sr * 0.49)
        A = 10.0 ** (float(self.gain_db) / 40.0)
        w0 = _TWO_PI * f / sr
        alpha = math.sin(w0) / (2.0 * max(float(self.q), 1e-3))
        return A, math.cos(w0), alpha


class PeakFilter(_Biquad):
    def _coeffs(self, sr):
        A, c, al = self._parts(sr)
        b = (1 + al * A, -2 * c, 1 - al * A)
        a = (1 + al / A, -2 * c, 1 - al / A)
        return [v / a[0] for v in b], [v / a[0] for v in a]


class LowShelfFilter(_Biquad):
    def _coeffs(self, sr):
        A, c, al = self._parts(sr)
        s = 2 * math.sqrt(A) * al
        b = (A * ((A + 1) - (A - 1) * c + s), 2 * A * ((A - 1) - (A + 1) * c), A * ((A + 1) - (A - 1) * c - s))
        a = ((A + 1) + (A - 1) * c + s, -2 * ((A - 1) + (A + 1) * c), (A + 1) + (A - 1) * c - s)
        return [v / a[0] for v in b], [v / a[0] for v in a]


class HighShelfFilter(_Biquad):
    def _coeffs(self, sr):
        A, c, al = self._parts(sr)
        s = 2 * math.sqrt(A) * al
        b = (A * ((A + 1) + (A - 1) * c + s), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - s))
        a = ((A + 1) - (A - 1) * c + s, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - s)
        return [v / a[0] for v in b], [v / a[0] for v in a]


# ------------------------------------------------------------------------------------------ dynamique
def _cte(ms, sr):
    """Coefficient d'un suiveur d'enveloppe à un pôle (0 = instantané)."""
    return 0.0 if ms < 1e-3 else math.exp(-_TWO_PI * 1000.0 / sr / ms)


def _compress(x, state, thr, ratio, at, rt):
    """Compresseur à détection de crête, échantillon par échantillon (x : liste de float).
    Retourne la liste des gains et le nouvel état de l'enveloppe."""
    env = state
    inv = 1.0 / thr
    expo = 1.0 / ratio - 1.0
    gains = [1.0] * len(x)
    for i, v in enumerate(x):
        a = -v if v < 0 else v
        env = a + (at if a > env else rt) * (env - a)
        if env >= thr:
            gains[i] = (env * inv) ** expo
    return gains, env


class Compressor(Plugin):
    def __init__(self, threshold_db=0.0, ratio=1.0, attack_ms=1.0, release_ms=100.0):
        super().__init__()
        self.threshold_db, self.ratio, self.attack_ms, self.release_ms = threshold_db, ratio, attack_ms, release_ms

    def _reset_state(self, sr, nch):
        self._env = [0.0] * nch

    def _process(self, x):
        sr = self._sr
        thr, ratio = db_to_gain(self.threshold_db), max(1.0, float(self.ratio))
        at, rt = _cte(float(self.attack_ms), sr), _cte(float(self.release_ms), sr)
        y = np.empty_like(x)
        for c in range(x.shape[0]):
            g, self._env[c] = _compress(x[c].tolist(), self._env[c], thr, ratio, at, rt)
            y[c] = x[c] * np.asarray(g, np.float32)
        return y


class Limiter(Plugin):
    """Limiteur : compresseur doux (−10 dB, 4:1) puis compresseur rapide au seuil, gain de rattrapage
    et écrêtage final à ±1."""

    def __init__(self, threshold_db=-10.0, release_ms=100.0):
        super().__init__()
        self.threshold_db, self.release_ms = threshold_db, release_ms

    def _reset_state(self, sr, nch):
        self._env1 = [0.0] * nch
        self._env2 = [0.0] * nch

    def _process(self, x):
        sr = self._sr
        thr = db_to_gain(self.threshold_db)
        at1, rt1 = _cte(2.0, sr), _cte(200.0, sr)
        at2, rt2 = _cte(0.001, sr), _cte(float(self.release_ms), sr)
        t1 = db_to_gain(-10.0)
        makeup = 10.0 ** (10.0 * (1.0 - 0.25) / 40.0) * 10.0 ** (-float(self.threshold_db) / 20.0)
        y = np.empty_like(x)
        for c in range(x.shape[0]):
            s = x[c]
            g1, self._env1[c] = _compress(s.tolist(), self._env1[c], t1, 4.0, at1, rt1)
            s = s * np.asarray(g1, np.float32)
            g2, self._env2[c] = _compress(s.tolist(), self._env2[c], thr, 1000.0, at2, rt2)
            y[c] = s * np.asarray(g2, np.float32)
        return np.clip(y * makeup, -1.0, 1.0)


class NoiseGate(Plugin):
    """Noise gate : enveloppe RMS (relâchement 50 ms) lissée par attaque / relâchement, puis
    expansion vers le bas sous le seuil."""

    def __init__(self, threshold_db=-100.0, ratio=10.0, attack_ms=1.0, release_ms=100.0):
        super().__init__()
        self.threshold_db, self.ratio, self.attack_ms, self.release_ms = threshold_db, ratio, attack_ms, release_ms

    def _reset_state(self, sr, nch):
        self._rms = [0.0] * nch
        self._env = [0.0] * nch

    def _process(self, x):
        sr = self._sr
        thr = db_to_gain(self.threshold_db)
        inv = 1.0 / thr
        expo = max(1.0, float(self.ratio)) - 1.0
        rr = _cte(50.0, sr)
        at, rt = _cte(float(self.attack_ms), sr), _cte(float(self.release_ms), sr)
        y = np.empty_like(x)
        for c in range(x.shape[0]):
            ms, env = self._rms[c], self._env[c]
            vals = x[c].tolist()
            gains = [1.0] * len(vals)
            for i, v in enumerate(vals):
                p = v * v
                ms = p if p > ms else p + rr * (ms - p)
                r = math.sqrt(ms)
                env = r + (at if r > env else rt) * (env - r)
                if env <= thr:
                    gains[i] = (env * inv) ** expo
            self._rms[c], self._env[c] = ms, env
            y[c] = x[c] * np.asarray(gains, np.float32)
        return y


# ------------------------------------------------------------------------------------------ retards
class _DelayLine:
    """Historique circulaire simple : garde les `size` derniers échantillons écrits."""

    def __init__(self, size):
        self.buf = np.zeros(size, np.float64)

    def read(self, delay, n):
        """Échantillons écrits `delay` pas avant chacun des `n` prochains (delay >= n)."""
        start = len(self.buf) - delay
        return self.buf[start:start + n]

    def write(self, v):
        n = len(v)
        if n >= len(self.buf):
            self.buf[:] = v[-len(self.buf):]
        else:
            self.buf[:-n] = self.buf[n:]
            self.buf[-n:] = v


class Delay(Plugin):
    """Écho : ligne à retard avec réinjection, mélangée au son direct."""

    def __init__(self, delay_seconds=0.5, feedback=0.0, mix=0.5):
        super().__init__()
        self.delay_seconds, self.feedback, self.mix = delay_seconds, feedback, mix

    def _reset_state(self, sr, nch):
        self._lines = [None] * nch

    def _process(self, x):
        d = max(1, min(int(round(float(self.delay_seconds) * self._sr)), int(self._sr * 30)))
        fb, mix = float(self.feedback), float(self.mix)
        y = np.empty(x.shape, np.float64)
        for c in range(x.shape[0]):
            line = self._lines[c]
            if line is None or len(line.buf) != d:       # nouveau retard : on garde le plus récent
                new = _DelayLine(d)
                if line is not None:
                    keep = min(d, len(line.buf))
                    new.buf[-keep:] = line.buf[-keep:]
                line = self._lines[c] = new
            s = x[c].astype(np.float64)
            pos = 0
            while pos < len(s):
                n = min(d, len(s) - pos)
                wet = line.read(d, n).copy()
                line.write(s[pos:pos + n] + fb * wet)
                y[c, pos:pos + n] = s[pos:pos + n] * (1.0 - mix) + wet * mix
                pos += n
        return y


class Chorus(Plugin):
    """Chorus : retard d'environ 7 ms modulé par un LFO sinusoïdal (un décalage de phase par canal)."""

    def __init__(self, rate_hz=1.0, depth=0.25, centre_delay_ms=7.0, feedback=0.0, mix=0.5):
        super().__init__()
        self.rate_hz, self.depth, self.centre_delay_ms, self.feedback, self.mix = rate_hz, depth, centre_delay_ms, feedback, mix

    MAX_MS = 100.0

    def _reset_state(self, sr, nch):
        self._hist = np.zeros((nch, int(sr * self.MAX_MS * 2 / 1000) + 4))
        self._phase = 0.0

    def _process(self, x):
        sr = self._sr
        n = x.shape[1]
        nch = x.shape[0]
        H = self._hist.shape[1]
        centre = min(max(float(self.centre_delay_ms), 1.0), self.MAX_MS)
        depth = min(max(float(self.depth), 0.0), 1.0)
        ph = self._phase + _TWO_PI * float(self.rate_hz) * np.arange(n) / sr
        self._phase = float((self._phase + _TWO_PI * float(self.rate_hz) * n / sr) % _TWO_PI)
        fb, mix = min(max(float(self.feedback), -0.95), 0.95), float(self.mix)
        y = np.empty((nch, n))
        for c in range(nch):
            lfo = np.sin(ph + c * math.pi / 2)
            delay = np.maximum(1.0, (centre + centre * 0.9 * depth * lfo) * sr / 1000.0)
            buf = np.concatenate([self._hist[c], np.zeros(n)])
            s = x[c].astype(np.float64)
            if abs(fb) < 1e-6:
                buf[H:] = s
                pos = H + np.arange(n) - delay
                i0 = np.floor(pos).astype(np.int64)
                fr = pos - i0
                wet = buf[i0] * (1 - fr) + buf[i0 + 1] * fr
            else:
                wet = np.empty(n)
                for i in range(n):
                    p = H + i - delay[i]
                    i0 = int(p)
                    f = p - i0
                    w = buf[i0] * (1 - f) + buf[i0 + 1] * f
                    wet[i] = w
                    buf[H + i] = s[i] + fb * w
            self._hist[c] = buf[-H:]
            y[c] = s * (1.0 - mix) + wet * mix
        return y


class Reverb(Plugin):
    """Réverb Freeverb : 8 filtres en peigne amortis en parallèle puis 4 passe-tout en série, par canal."""

    COMBS = (1116, 1188, 1277, 1356, 1422, 1491, 1557, 1617)
    ALLPASSES = (556, 441, 341, 225)
    SPREAD = 23

    def __init__(self, room_size=0.5, damping=0.5, wet_level=0.33, dry_level=0.4, width=1.0, freeze_mode=0.0):
        super().__init__()
        self.room_size, self.damping, self.wet_level = room_size, damping, wet_level
        self.dry_level, self.width, self.freeze_mode = dry_level, width, freeze_mode

    def _reset_state(self, sr, nch):
        k = sr / 44100.0
        self._combs, self._aps = [], []
        for c in range(min(nch, 2)):
            off = self.SPREAD * c
            self._combs.append([[_DelayLine(int((L + off) * k)), np.zeros(1)] for L in self.COMBS])
            self._aps.append([_DelayLine(int((L + off) * k)) for L in self.ALLPASSES])

    @staticmethod
    def _comb(line, zi, inp, fb, damp):
        L = len(line.buf)
        out = np.empty(len(inp))
        pos = 0
        while pos < len(inp):
            n = min(L, len(inp) - pos)
            o = line.read(L, n).copy()
            lp, zi = lfilter([1.0 - damp], [1.0, -damp], o, zi=zi)
            line.write(inp[pos:pos + n] + fb * lp)
            out[pos:pos + n] = o
            pos += n
        return out, zi

    @staticmethod
    def _allpass(line, inp):
        L = len(line.buf)
        out = np.empty(len(inp))
        pos = 0
        while pos < len(inp):
            n = min(L, len(inp) - pos)
            bv = line.read(L, n).copy()
            v = inp[pos:pos + n]
            line.write(v + bv * 0.5)
            out[pos:pos + n] = bv - v
            pos += n
        return out

    def _process(self, x):
        nch = x.shape[0]
        fb = float(self.room_size) * 0.28 + 0.7
        damp = float(self.damping) * 0.4
        wet = float(self.wet_level) * 3.0
        dry = float(self.dry_level) * 2.0
        width = float(self.width)
        wet1, wet2 = 0.5 * wet * (1.0 + width), 0.5 * wet * (1.0 - width)
        xs = x.astype(np.float64)
        inp = (xs[0] + xs[1] if nch >= 2 else xs[0]) * 0.015
        outs = []
        for c in range(min(nch, 2)):
            acc = np.zeros(x.shape[1])
            for comb in self._combs[c]:
                o, comb[1] = self._comb(comb[0], comb[1], inp, fb, damp)
                acc += o
            for ap in self._aps[c]:
                acc = self._allpass(ap, acc)
            outs.append(acc)
        if nch == 1:
            return (outs[0] * wet1 + xs[0] * dry)[None, :]
        y = xs * dry
        y[0] += outs[0] * wet1 + outs[1] * wet2
        y[1] += outs[1] * wet1 + outs[0] * wet2
        return y
