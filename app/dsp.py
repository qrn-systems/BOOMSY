# -*- coding: utf-8 -*-
"""Traitement de la voix en temps réel.

SpectralVoice : vocodeur de phase à verrouillage de pics (Laroche & Dolson)
  - pitch (demi-tons) indépendant des formants (timbre)
  - modes robot / chuchotement
VoiceFX : chaîne complète (gate -> voix -> crunch -> filtre -> mod -> écho -> reverb -> dynamique)
"""
import logging
import threading
import numpy as np

try:
    import audiofx as pb
except Exception:  # pragma: no cover
    pb = None

SR = 48000


class SpectralVoice:
    N = 2048
    H = 512

    def __init__(self, sr=SR):
        self.sr = sr
        N, H = self.N, self.H
        self.win = np.hanning(N + 1)[:N].astype(np.float64)
        self.norm = 1.0 / (np.sum(self.win ** 2) / H)
        self.bins = N // 2 + 1
        self.k = np.arange(self.bins)
        self.expected = 2 * np.pi * H * self.k / N
        self.center = np.where(self.k % 2 == 0, 1.0, -1.0).astype(complex)
        self.reset()
        self.pitch = 0.0       # demi-tons
        self.formant = 0.0     # demi-tons (0 = timbre conservé)
        self.mode = 0          # 0 normal, 1 robot, 2 chuchotement
        # auto-tune
        self.at_on = False
        self.at_key = 0        # 0 = Do ... 11 = Si
        self.at_scale = 0      # 0 chromatique, 1 majeure, 2 mineure
        self.at_speed = 0.0    # ms (0 = instantané, effet « robot chanteur »)
        self.at_strength = 1.0
        self.at_corr = 0.0
        self.f0 = 0.0
        self.lifter = 48       # coupure cepstrale (~1 ms)

    def reset(self):
        N, H = self.N, self.H
        self.inbuf = np.zeros(N)
        self.fill = 0
        self.outacc = np.zeros(N)
        self.outq = np.zeros(H)  # pré-remplissage = latence fixe
        self.prev_phase = np.zeros(self.bins)
        self.prev_peaks = np.zeros(0, dtype=np.int64)
        self.prev_rot = np.zeros(0)

    @property
    def active(self):
        return abs(self.pitch) > 1e-3 or abs(self.formant) > 1e-3 or self.mode != 0 or self.at_on

    # ---- détection de hauteur (YIN)
    def _yin(self, frame):
        W, TMAX, TMIN = 1024, 800, 40
        seg = frame[-(W + TMAX):]
        if np.dot(seg[:W], seg[:W]) < W * 1e-6:
            return 0.0
        L = 4096
        x1 = seg[:W]
        acf = np.fft.irfft(np.fft.rfft(seg, L) * np.conj(np.fft.rfft(x1, L)), L)[:TMAX + 1]
        e1 = np.dot(x1, x1)
        cs = np.concatenate([[0.0], np.cumsum(seg * seg)])
        e2 = cs[W:W + TMAX + 1] - cs[0:TMAX + 1]
        d = e1 + e2 - 2 * acf
        d[0] = 1.0
        cm = d[1:] * np.arange(1, TMAX + 1) / np.maximum(np.cumsum(d[1:]), 1e-12)
        cm = np.concatenate([[1.0], cm])
        cand = np.flatnonzero(cm[TMIN:] < 0.15)
        if cand.size == 0:
            return 0.0
        t = cand[0] + TMIN
        while t + 1 < TMAX and cm[t + 1] < cm[t]:
            t += 1
        if 1 <= t < TMAX:
            a, b, c = cm[t - 1], cm[t], cm[t + 1]
            den = a - 2 * b + c
            t = t + (0.5 * (a - c) / den if abs(den) > 1e-12 else 0.0)
        return self.sr / t

    SCALES = {0: list(range(12)), 1: [0, 2, 4, 5, 7, 9, 11], 2: [0, 2, 3, 5, 7, 8, 10]}

    def _autotune(self, frame):
        f0 = self._yin(frame)
        self.f0 = f0
        H = self.H
        if f0 <= 0:
            self.at_corr *= 0.9
            return self.at_corr
        midi = 69 + 12 * np.log2(f0 / 440.0)
        allowed = [(n + self.at_key) % 12 for n in self.SCALES.get(self.at_scale, self.SCALES[0])]
        base = np.floor(midi)
        best = None
        for o in range(-1, 2):
            for n in allowed:
                cand = (base // 12 + o) * 12 + n
                if best is None or abs(cand - midi) < abs(best - midi):
                    best = cand
        target = (best - midi) * self.at_strength
        if self.at_speed <= 0.5:
            self.at_corr = target
        else:
            alpha = 1.0 - np.exp(-H / (self.at_speed * self.sr / 1000.0))
            self.at_corr += (target - self.at_corr) * alpha
        return self.at_corr

    # ---- enveloppe spectrale (cepstre lissé)
    def _envelope(self, mag):
        logm = np.log(mag + 1e-9)
        cep = np.fft.irfft(logm)
        L = self.lifter
        cep[L:-L] = 0.0
        return np.exp(np.fft.rfft(cep).real)

    def _frame(self, frame):
        N, H = self.N, self.H
        X = np.fft.rfft(frame * self.win)
        mag = np.abs(X)
        phase = np.angle(X)
        dphi = phase - self.prev_phase - self.expected
        self.prev_phase = phase
        dphi = (dphi + np.pi) % (2 * np.pi) - np.pi
        inst_bin = self.k + dphi * N / (2 * np.pi * H)  # fréquence vraie, en bins

        corr = self._autotune(frame) if self.at_on else 0.0
        r = 2.0 ** ((self.pitch + corr) / 12.0)
        fr = 2.0 ** (self.formant / 12.0)
        env = self._envelope(mag)
        flat = mag / env

        if self.mode in (1, 2):
            envs = self._shift_env(env, fr)
            if self.mode == 1:   # robot : trames à phase nulle -> buzz à SR/H Hz, enveloppe de la voix
                Y = envs * self.center   # impulsion au centre de la trame
            else:                # chuchotement : enveloppe sur bruit
                Y = envs * np.exp(1j * np.random.uniform(-np.pi, np.pi, self.bins))
            return self._match(Y, mag)

        # --- décalage par régions de pics
        m = flat
        thr = m.max() * 1e-3
        p = np.flatnonzero((m[2:-2] > m[1:-3]) & (m[2:-2] >= m[3:-1]) &
                           (m[2:-2] > m[:-4]) & (m[2:-2] >= m[4:]) & (m[2:-2] > thr)) + 2
        if p.size == 0:
            Y = np.zeros(self.bins, complex)
        else:
            # frontières de régions = milieu entre pics
            bounds = (p[:-1] + p[1:]) // 2
            region = np.searchsorted(bounds, self.k, side="right")
            fpk = inst_bin[p]
            delta = fpk * (r - 1.0)                # décalage en bins (réel)
            shift = np.rint(delta).astype(np.int64)
            # suivi des pics : on hérite la rotation du pic précédent le plus proche
            if self.prev_peaks.size:
                j = np.searchsorted(self.prev_peaks, p)
                j = np.clip(j, 1, self.prev_peaks.size - 1) if self.prev_peaks.size > 1 else np.zeros_like(p)
                if self.prev_peaks.size > 1:
                    left = self.prev_peaks[j - 1]; right = self.prev_peaks[j]
                    j = np.where(np.abs(p - left) <= np.abs(p - right), j - 1, j)
                rot_prev = self.prev_rot[j]
            else:
                rot_prev = np.zeros(p.size)
            rot = (rot_prev + 2 * np.pi * delta * H / N) % (2 * np.pi)
            self.prev_peaks, self.prev_rot = p, rot
            dest = self.k + shift[region]
            ok = (dest >= 0) & (dest < self.bins)
            Xc = flat * np.exp(1j * (phase + rot[region]))
            Y = np.zeros(self.bins, complex)
            np.add.at(Y, dest[ok], Xc[ok])
        Y *= self._shift_env(env, fr)
        return self._match(Y, mag)

    @staticmethod
    def _match(Y, mag):
        ein = float(np.dot(mag, mag))
        eout = float(np.vdot(Y, Y).real)
        if eout > 1e-12:
            Y *= min(4.0, np.sqrt(ein / eout))
        return Y

    def _shift_env(self, env, fr):
        if abs(fr - 1.0) < 1e-4:
            return env
        src = self.k / fr
        return np.interp(src, self.k, env, right=env[-1])

    def process(self, x):
        """x : bloc mono float32 de longueur quelconque. Retourne un bloc de même longueur."""
        N, H = self.N, self.H
        out = np.empty(len(x), np.float32)
        pos = 0
        o = 0
        q = self.outq
        while pos < len(x):
            take = min(H - self.fill, len(x) - pos)
            self.inbuf[N - H + self.fill:N - H + self.fill + take] = x[pos:pos + take]
            self.fill += take
            pos += take
            if self.fill == H:
                Y = self._frame(self.inbuf)
                y = np.fft.irfft(Y, N) * self.win * self.norm
                self.outacc += y
                q = np.concatenate([q, self.outacc[:H]])
                self.outacc = np.concatenate([self.outacc[H:], np.zeros(H)])
                self.inbuf = np.concatenate([self.inbuf[H:], np.zeros(H)])
                self.fill = 0
        n = len(x)
        out[:] = q[:n]
        self.outq = q[n:]
        return out


class RingMod:
    def __init__(self, sr=SR):
        self.sr, self.phase, self.freq, self.mix = sr, 0.0, 60.0, 0.5

    def process(self, x):
        n = len(x)
        ph = self.phase + 2 * np.pi * self.freq * np.arange(n) / self.sr
        self.phase = float((self.phase + 2 * np.pi * self.freq * n / self.sr) % (2 * np.pi))
        return (x * (1 - self.mix) + x * np.sin(ph) * self.mix).astype(np.float32)


# --------------------------------------------------------------------------- chaîne complète
DEFAULT_FX = {
    "denoise": {"on": False, "strength": 1.0, "vad": True},
    "gate":    {"on": False, "threshold": -50.0},
    "autotune": {"on": False, "key": 0, "scale": 0, "speed": 0.0, "strength": 1.0},
    "eq":      {"on": False, "low": 0.0, "mid": 0.0, "high": 0.0},
    "voice":   {"on": False, "pitch": 0.0, "formant": 0.0, "mode": 0},
    "crunch":  {"on": False, "drive": 12.0, "bits": 16.0},
    "filter":  {"on": False, "low": 300.0, "high": 3400.0},
    "ring":    {"on": False, "freq": 60.0, "mix": 0.5},
    "chorus":  {"on": False, "rate": 1.2, "depth": 0.35, "mix": 0.5},
    "echo":    {"on": False, "time": 0.28, "feedback": 0.35, "mix": 0.3},
    "reverb":  {"on": False, "size": 0.6, "damping": 0.4, "mix": 0.3},
    "dyn":     {"on": True, "comp": 0.3, "gain": 0.0},
}

PRESETS = {
    "Naturelle": {},
    "Démon":      {"voice": {"on": True, "pitch": -7.0, "formant": -4.0, "mode": 0},
                   "crunch": {"on": True, "drive": 8.0, "bits": 16.0},
                   "reverb": {"on": True, "size": 0.5, "damping": 0.6, "mix": 0.22}},
    "Grave":      {"voice": {"on": True, "pitch": -4.0, "formant": -1.5, "mode": 0}},
    "Aiguë":      {"voice": {"on": True, "pitch": 4.0, "formant": 1.5, "mode": 0}},
    "Chipmunk":   {"voice": {"on": True, "pitch": 9.0, "formant": 6.0, "mode": 0}},
    "Géant":      {"voice": {"on": True, "pitch": -10.0, "formant": -6.0, "mode": 0},
                   "reverb": {"on": True, "size": 0.85, "damping": 0.3, "mix": 0.3}},
    "Robot":      {"voice": {"on": True, "pitch": 0.0, "formant": 0.0, "mode": 1},
                   "ring": {"on": True, "freq": 90.0, "mix": 0.35},
                   "echo": {"on": True, "time": 0.06, "feedback": 0.2, "mix": 0.15}},
    "Chuchotement": {"voice": {"on": True, "pitch": 0.0, "formant": 0.0, "mode": 2},
                   "reverb": {"on": True, "size": 0.3, "damping": 0.5, "mix": 0.15}},
    "Radio":      {"filter": {"on": True, "low": 400.0, "high": 3000.0},
                   "crunch": {"on": True, "drive": 14.0, "bits": 16.0}},
    "Téléphone":  {"filter": {"on": True, "low": 500.0, "high": 2600.0},
                   "crunch": {"on": True, "drive": 6.0, "bits": 10.0}},
    "Alien":      {"voice": {"on": True, "pitch": 3.0, "formant": -3.0, "mode": 0},
                   "ring": {"on": True, "freq": 35.0, "mix": 0.6},
                   "chorus": {"on": True, "rate": 3.0, "depth": 0.6, "mix": 0.5}},
    "Auto-tune":  {"autotune": {"on": True, "key": 0, "scale": 0, "speed": 0.0, "strength": 1.0},
                   "reverb": {"on": True, "size": 0.45, "damping": 0.5, "mix": 0.15}},
    "Voix studio": {"denoise": {"on": True, "strength": 1.0, "vad": True},
                   "eq": {"on": True, "low": 2.5, "mid": -1.5, "high": 3.0},
                   "dyn": {"on": True, "comp": 0.5, "gain": 1.5}},
    "Cathédrale": {"reverb": {"on": True, "size": 0.95, "damping": 0.2, "mix": 0.45}},
    "Caverne":    {"echo": {"on": True, "time": 0.38, "feedback": 0.45, "mix": 0.35},
                   "reverb": {"on": True, "size": 0.7, "damping": 0.5, "mix": 0.3}},
    "Mégaphone":  {"filter": {"on": True, "low": 600.0, "high": 4200.0},
                   "crunch": {"on": True, "drive": 22.0, "bits": 16.0},
                   "echo": {"on": True, "time": 0.09, "feedback": 0.15, "mix": 0.15}},
}


def merged_preset(name):
    import copy
    fx = copy.deepcopy(DEFAULT_FX)
    for k, v in PRESETS.get(name, {}).items():
        fx[k].update(v)
    return fx


class VoiceFX:
    def __init__(self, sr=SR):
        self.sr = sr
        self.enabled = True
        self.lock = threading.Lock()
        self.params = merged_preset("Naturelle")
        self.version = 0
        self._applied = -1
        self.voice = SpectralVoice(sr)
        self.ring = RingMod(sr)
        self.den = None
        try:
            import denoise as _dn
            self.den = _dn.Denoiser()
        except Exception as ex:
            logging.getLogger("boomsy.audio").warning("Suppression de bruit RNNoise indisponible : %s", ex)
            self.den = None
        if pb is not None:
            self.p_gate = pb.NoiseGate(threshold_db=-50, ratio=10, attack_ms=1, release_ms=120)
            self.p_hp = pb.HighpassFilter(300)
            self.p_lp = pb.LowpassFilter(3400)
            self.p_dist = pb.Distortion(12)
            self.p_bits = pb.Bitcrush(16)
            self.p_chorus = pb.Chorus()
            self.p_delay = pb.Delay(0.28, 0.35, 0.3)
            self.p_reverb = pb.Reverb()
            self.p_comp = pb.Compressor(threshold_db=-18, ratio=3, attack_ms=5, release_ms=120)
            self.p_gain = pb.Gain(0)
            self.p_limit = pb.Limiter(threshold_db=-1.0, release_ms=80)
            self.p_eq_low = pb.LowShelfFilter(cutoff_frequency_hz=140, gain_db=0, q=0.7)
            self.p_eq_mid = pb.PeakFilter(cutoff_frequency_hz=1100, gain_db=0, q=0.8)
            self.p_eq_high = pb.HighShelfFilter(cutoff_frequency_hz=5200, gain_db=0, q=0.7)
            self.pre_gate = pb.Chain([])
            self.mid = pb.Chain([])
            self.post = pb.Chain([])
            self.tail = pb.Chain([self.p_limit])

    def set_params(self, params):
        import copy
        with self.lock:
            self.params = copy.deepcopy(params)
            self.version += 1

    def _apply(self):
        P = self.params
        if pb is None:
            return
        dn = P.get("denoise", {})
        self.den_on = bool(dn.get("on")) and self.den is not None
        if self.den is not None:
            self.den.strength = float(dn.get("strength", 1.0))
            self.den.vad_gate = bool(dn.get("vad", True))
        g = P["gate"]; self.p_gate.threshold_db = float(g["threshold"])
        self.pre_gate = pb.Chain([self.p_gate] if g["on"] else [])
        v = P["voice"]
        was = self.voice.active
        self.voice.pitch = float(v["pitch"]) if v["on"] else 0.0
        self.voice.formant = float(v["formant"]) if v["on"] else 0.0
        self.voice.mode = int(v["mode"]) if v["on"] else 0
        at = P.get("autotune", {})
        self.voice.at_on = bool(at.get("on"))
        self.voice.at_key = int(at.get("key", 0))
        self.voice.at_scale = int(at.get("scale", 0))
        self.voice.at_speed = float(at.get("speed", 0.0))
        self.voice.at_strength = float(at.get("strength", 1.0))
        if not was and self.voice.active:
            self.voice.reset()
        mid = []
        c = P["crunch"]
        if c["on"]:
            self.p_dist.drive_db = float(c["drive"])
            mid.append(self.p_dist)
            if c["bits"] < 15.5:
                self.p_bits.bit_depth = float(c["bits"]); mid.append(self.p_bits)
        eq = P.get("eq", {})
        if eq.get("on"):
            self.p_eq_low.gain_db = float(eq.get("low", 0))
            self.p_eq_mid.gain_db = float(eq.get("mid", 0))
            self.p_eq_high.gain_db = float(eq.get("high", 0))
            mid += [self.p_eq_low, self.p_eq_mid, self.p_eq_high]
        f = P["filter"]
        if f["on"]:
            self.p_hp.cutoff_frequency_hz = float(f["low"]); self.p_lp.cutoff_frequency_hz = float(f["high"])
            mid += [self.p_hp, self.p_lp]
        self.mid = pb.Chain(mid)
        r = P["ring"]; self.ring.freq = float(r["freq"]); self.ring.mix = float(r["mix"])
        post = []
        ch = P["chorus"]
        if ch["on"]:
            self.p_chorus.rate_hz = float(ch["rate"]); self.p_chorus.depth = float(ch["depth"]); self.p_chorus.mix = float(ch["mix"])
            post.append(self.p_chorus)
        e = P["echo"]
        if e["on"]:
            self.p_delay.delay_seconds = float(e["time"]); self.p_delay.feedback = float(e["feedback"]); self.p_delay.mix = float(e["mix"])
            post.append(self.p_delay)
        rv = P["reverb"]
        if rv["on"]:
            self.p_reverb.room_size = float(rv["size"]); self.p_reverb.damping = float(rv["damping"])
            self.p_reverb.wet_level = float(rv["mix"]); self.p_reverb.dry_level = float(1.0 - 0.6 * rv["mix"])
            self.p_reverb.width = 1.0
            post.append(self.p_reverb)
        d = P["dyn"]
        if d["on"]:
            amt = float(d["comp"])
            self.p_comp.threshold_db = -6 - 30 * amt
            self.p_comp.ratio = 1.5 + 6 * amt
            post.append(self.p_comp)
        self.p_gain.gain_db = float(d["gain"])
        post.append(self.p_gain)
        self.post = pb.Chain(post)

    def process(self, x):
        """x : mono float32. Retourne mono float32 même longueur."""
        if self.version != self._applied:
            with self.lock:
                self._apply()
                self._applied = self.version
        if not self.enabled or pb is None:
            return x
        sr = self.sr
        if getattr(self, "den_on", False):
            x = self.den.process(x)
        y = x[None, :].astype(np.float32, copy=False)
        if len(self.pre_gate):
            y = self.pre_gate.process(y, sr, reset=False)
        if self.voice.active:
            y = self.voice.process(y[0])[None, :]
        if len(self.mid):
            y = self.mid.process(y, sr, reset=False)
        if self.params["ring"]["on"]:
            y = self.ring.process(y[0])[None, :]
        y = self.post.process(y, sr, reset=False)
        y = self.tail.process(y, sr, reset=False)
        return y[0]


def render(mono, params, sr=SR, tail=1.2):
    """Applique une chaîne d'effets à un son entier (hors temps réel). Compense la latence."""
    fx = VoiceFX(sr)
    fx.set_params(params)
    x = np.concatenate([mono.astype(np.float32), np.zeros(int(sr * tail), np.float32)])
    out = np.concatenate([fx.process(x[i:i + 480]) for i in range(0, len(x), 480)])
    lat = 0
    if fx.voice.active:
        lat += SpectralVoice.N
    if getattr(fx, "den_on", False):
        lat += 1440
    out = out[lat:]
    # retire le silence final
    nz = np.flatnonzero(np.abs(out) > 1e-4)
    end = (nz[-1] + 1 + int(0.05 * sr)) if nz.size else len(mono)
    return out[:min(len(out), end)]


# ---------------------------------------------------------------- égaliseur du micro
# (type, fréquence par défaut, Q par défaut, fréquence min, fréquence max)
MIC_EQ_BANDS = [
    ("low_shelf", 80.0, 0.7, 30.0, 200.0),
    ("peak", 200.0, 1.0, 100.0, 400.0),
    ("peak", 500.0, 1.0, 250.0, 1000.0),
    ("peak", 1200.0, 1.0, 600.0, 2500.0),
    ("peak", 3000.0, 1.0, 1500.0, 5000.0),
    ("peak", 6000.0, 1.2, 3500.0, 9000.0),
    ("high_shelf", 11000.0, 0.7, 7000.0, 16000.0),
]

DEFAULT_MIC_EQ = {
    "on": False,
    "hp": 0.0,                                     # coupe-bas (Hz), 0 = désactivé
    "gain": 0.0,                                   # volume de sortie (dB)
    "bands": [{"f": b[1], "g": 0.0, "q": b[2]} for b in MIC_EQ_BANDS],
    "preset": "Plat",
}

# gains par bande (7 valeurs), coupe-bas
MIC_EQ_PRESETS = {
    "Plat":            ([0, 0, 0, 0, 0, 0, 0], 0),
    "Voix chaude":     ([2.5, 2, 0.5, -1, 0, -1, -1.5], 70),
    "Voix claire":     ([-1, -1.5, -1, 0.5, 3, 2.5, 2], 90),
    "Radio pro":       ([3, 1.5, -2.5, 0, 3.5, 2, 1], 80),
    "Micro de casque": ([4, 2.5, -1.5, 0, 2.5, 1.5, 1], 60),
    "Moins de basses": ([-5, -3, -1, 0, 0.5, 0, 0], 120),
    "Voix grave":      ([5, 3.5, 1, -1.5, -1, -1.5, -2], 40),
}


def mic_eq_preset(name):
    """Réglages complets de l'égaliseur pour un preset."""
    import copy
    g, hp = MIC_EQ_PRESETS.get(name, MIC_EQ_PRESETS["Plat"])
    eq = copy.deepcopy(DEFAULT_MIC_EQ)
    eq["on"] = name != "Plat"
    eq["hp"] = float(hp)
    for b, gg in zip(eq["bands"], g):
        b["g"] = float(gg)
    eq["preset"] = name
    return eq


def clean_mic_eq(eq):
    """Valide une config d'égaliseur (fichier abîmé, ancienne version…)."""
    import copy
    out = copy.deepcopy(DEFAULT_MIC_EQ)
    if not isinstance(eq, dict):
        return out
    out["on"] = bool(eq.get("on", False))
    try:
        out["hp"] = min(300.0, max(0.0, float(eq.get("hp", 0))))
        out["gain"] = min(12.0, max(-12.0, float(eq.get("gain", 0))))
    except (TypeError, ValueError):
        pass
    bands = eq.get("bands")
    if isinstance(bands, list):
        for i, (b, spec) in enumerate(zip(bands, MIC_EQ_BANDS)):
            try:
                out["bands"][i] = {"f": min(spec[4], max(spec[3], float(b.get("f", spec[1])))),
                                   "g": min(15.0, max(-15.0, float(b.get("g", 0)))),
                                   "q": min(4.0, max(0.3, float(b.get("q", spec[2]))))}
            except (TypeError, ValueError, AttributeError):
                pass
    out["preset"] = str(eq.get("preset", "")) if eq.get("preset") else None
    return out


def biquad_response(kind, f0, gain_db, q, freqs, sr=SR):
    """Gain (dB) d'un filtre RBJ aux fréquences données : sert à dessiner la courbe de l'égaliseur."""
    A = 10 ** (gain_db / 40)
    w0 = 2 * np.pi * f0 / sr
    cw, sw = np.cos(w0), np.sin(w0)
    alpha = sw / (2 * q)
    if kind == "peak":
        b = [1 + alpha * A, -2 * cw, 1 - alpha * A]
        a = [1 + alpha / A, -2 * cw, 1 - alpha / A]
    elif kind == "low_shelf":
        s = 2 * np.sqrt(A) * alpha
        b = [A * ((A + 1) - (A - 1) * cw + s), 2 * A * ((A - 1) - (A + 1) * cw), A * ((A + 1) - (A - 1) * cw - s)]
        a = [(A + 1) + (A - 1) * cw + s, -2 * ((A - 1) + (A + 1) * cw), (A + 1) + (A - 1) * cw - s]
    elif kind == "high_shelf":
        s = 2 * np.sqrt(A) * alpha
        b = [A * ((A + 1) + (A - 1) * cw + s), -2 * A * ((A - 1) + (A + 1) * cw), A * ((A + 1) + (A - 1) * cw - s)]
        a = [(A + 1) - (A - 1) * cw + s, 2 * ((A - 1) - (A + 1) * cw), (A + 1) - (A - 1) * cw - s]
    elif kind == "highpass":
        b = [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2]
        a = [1 + alpha, -2 * cw, 1 - alpha]
    else:
        return np.zeros_like(freqs)
    w = 2 * np.pi * np.asarray(freqs) / sr
    z1, z2 = np.exp(-1j * w), np.exp(-2j * w)
    h = (b[0] + b[1] * z1 + b[2] * z2) / (a[0] + a[1] * z1 + a[2] * z2)
    return 20 * np.log10(np.maximum(np.abs(h), 1e-9))


def mic_eq_curve(eq, freqs, sr=SR):
    """Réponse totale (dB) de l'égaliseur du micro."""
    tot = np.zeros(len(freqs))
    if eq.get("hp", 0) >= 20:
        tot += biquad_response("highpass", eq["hp"], 0, 0.707, freqs, sr)
    for spec, b in zip(MIC_EQ_BANDS, eq["bands"]):
        if abs(b["g"]) > 0.01:
            tot += biquad_response(spec[0], b["f"], b["g"], b["q"], freqs, sr)
    return tot + eq.get("gain", 0.0)


class MicEQ:
    """Égaliseur du micro, appliqué avant les effets voix (et même quand les effets sont coupés)."""

    def __init__(self, sr=SR):
        self.sr = sr
        self.lock = threading.Lock()
        self.params = dict(DEFAULT_MIC_EQ)
        self.version, self._applied = 0, -1
        self.board = None

    def set_params(self, eq):
        with self.lock:
            self.params = clean_mic_eq(eq)
            self.version += 1

    def _build(self):
        P = self.params
        if pb is None or not P["on"]:
            self.board = None
            return
        fx = []
        if P["hp"] >= 20:
            fx.append(pb.HighpassFilter(cutoff_frequency_hz=float(P["hp"])))
        for spec, b in zip(MIC_EQ_BANDS, P["bands"]):
            if abs(b["g"]) < 0.01:
                continue
            cls = {"peak": pb.PeakFilter, "low_shelf": pb.LowShelfFilter, "high_shelf": pb.HighShelfFilter}[spec[0]]
            fx.append(cls(cutoff_frequency_hz=float(b["f"]), gain_db=float(b["g"]), q=float(b["q"])))
        if abs(P["gain"]) > 0.01:
            fx.append(pb.Gain(gain_db=float(P["gain"])))
        self.board = pb.Chain(fx) if fx else None

    def process(self, x):
        if self.version != self._applied:
            with self.lock:
                self._build()
                self._applied = self.version
        if self.board is None:
            return x
        return self.board.process(x[None, :].astype(np.float32, copy=False), self.sr, reset=False)[0]
