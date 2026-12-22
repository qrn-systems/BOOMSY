# -*- coding: utf-8 -*-
"""Moteur audio : micro (+ effets) + sons -> câble virtuel (chat vocal) et casque."""
import collections
import itertools
import logging
import os
import threading
import time

import numpy as np
import soundfile as sf

try:
    import sounddevice as sd
except Exception as _ex:  # PortAudio absent
    sd = None
    SD_ERROR = _ex
else:
    SD_ERROR = None

from dsp import VoiceFX, MicEQ, SR
from i18n import _
from vbcable import is_installed

BLOCK = 480  # 10 ms
log = logging.getLogger("boomsy.audio")


def resample(x, sr_in, sr_out):
    if sr_in == sr_out or len(x) < 2:
        return x
    n_out = int(round(len(x) * sr_out / sr_in))
    t = np.linspace(0, len(x) - 1, n_out)
    idx = np.arange(len(x))
    return np.stack([np.interp(t, idx, x[:, c]) for c in range(x.shape[1])], 1).astype(np.float32)


def resample_hq(x, sr_in, sr_out):
    """Rééchantillonnage polyphase (filtre de Kaiser, très peu d'aliasing) : pour l'import des sons."""
    if sr_in == sr_out or len(x) < 2:
        return np.ascontiguousarray(x, dtype=np.float32)
    from math import gcd
    from scipy.signal import resample_poly
    g = gcd(int(sr_in), int(sr_out))
    up, down = int(sr_out) // g, int(sr_in) // g
    y = resample_poly(x, up, down, axis=0, window=("kaiser", 8.6), padtype="line")
    return np.ascontiguousarray(y, dtype=np.float32)


def _read_hq(path):
    """Décodage (libsndfile : MP3, WAV, OGG, FLAC ; FFmpeg pour le M4A) + rééchantillonnage haute qualité à SR."""
    if str(path).lower().endswith((".m4a", ".aac")):
        import convert
        data, sr = convert.decode(path)
    else:
        data, sr = sf.read(path, dtype="float32", always_2d=True)
    return resample_hq(data, int(sr), SR), SR


def decode_file(path, normalize=True):
    data, sr = _read_hq(path)
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    elif data.shape[1] > 2:
        data = data[:, :2]
    data = resample(data, sr, SR)
    if normalize and len(data):
        peak = float(np.abs(data).max())
        rms = float(np.sqrt(np.mean(data ** 2)))
        if peak > 1e-5 and rms > 1e-6:
            g = min(0.13 / rms, 0.84 / peak)   # ~ -18 dBFS RMS, crête <= -1.5 dB (marge pour la voix)
            data = data * g
    # petits fondus pour éviter les clics
    f = min(96, len(data) // 4)
    if f > 1:
        ramp = np.linspace(0, 1, f, dtype=np.float32)[:, None]
        data[:f] *= ramp
        data[-f:] *= ramp[::-1]
    return np.ascontiguousarray(data, dtype=np.float32)


EDIT_SPEEDS = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0)
EDIT_FX = ("echo", "reverb", "hall", "phone", "radio", "bass", "earrape")
EDIT_REPEAT = ("stutter", 2, 3, 4)
NORMALIZE_PEAK = 0.89          # -1 dBFS


def _fx_board(name):
    """Chaîne d'effets de l'éditeur, et la traîne (s) à garder après le son."""
    import audiofx as pb
    if name == "echo":
        return pb.Chain([pb.Delay(delay_seconds=0.28, feedback=0.38, mix=0.38)]), 1.6
    if name == "reverb":
        return pb.Chain([pb.Reverb(room_size=0.55, damping=0.5, wet_level=0.3, dry_level=0.8)]), 1.4
    if name == "hall":
        return pb.Chain([pb.Reverb(room_size=0.96, damping=0.25, wet_level=0.5, dry_level=0.7, width=1.0)]), 3.5
    if name == "phone":
        return pb.Chain([pb.HighpassFilter(450), pb.LowpassFilter(3200), pb.Distortion(drive_db=8),
                              pb.Gain(-4)]), 0.0
    if name == "radio":
        return pb.Chain([pb.HighpassFilter(300), pb.LowpassFilter(4800), pb.Distortion(drive_db=14),
                              pb.Compressor(threshold_db=-20, ratio=4), pb.Gain(-6)]), 0.0
    if name == "bass":
        return pb.Chain([pb.LowShelfFilter(cutoff_frequency_hz=110, gain_db=12, q=0.7),
                              pb.Limiter(threshold_db=-2)]), 0.0
    if name == "earrape":
        # fort et saturé, mais plafonné : ça reste drôle sans abîmer les oreilles
        return pb.Chain([pb.Gain(16), pb.Distortion(drive_db=24), pb.LowShelfFilter(cutoff_frequency_hz=150, gain_db=8),
                              pb.Limiter(threshold_db=-4)]), 0.0
    return None, 0.0


def apply_fx(x, name):
    board, tail = _fx_board(name)
    if board is None or not len(x):
        return x
    in_peak = float(np.abs(x).max())
    if tail:
        x = np.concatenate([x, np.zeros((int(tail * SR), x.shape[1]), np.float32)])
    y = board(np.ascontiguousarray(x.T, dtype=np.float32), SR).T
    out_peak = float(np.abs(y).max()) if len(y) else 0.0
    if out_peak > 1e-6:
        if name == "earrape":
            y = y * (0.75 / out_peak)                  # plafond fixe, quel que soit le son de départ
        elif name != "bass":
            y = y * (min(0.98, in_peak) / out_peak)   # même niveau que le son d'origine
    if tail:                        # retire le silence en trop à la fin de la traîne
        a = np.abs(y).max(axis=1)
        idx = np.flatnonzero(a > 1e-3)
        y = y[:idx[-1] + 1] if idx.size else y[:0]
    return np.ascontiguousarray(y, dtype=np.float32)


def apply_pitch(x, semitones):
    """Plus grave / plus aigu sans changer la durée (vocodeur de phase de dsp.SpectralVoice, timbre décalé
    avec la hauteur comme un changement de hauteur classique)."""
    from dsp import SpectralVoice
    st = float(semitones)
    lat = SpectralVoice.N
    out = np.empty_like(np.asarray(x, np.float32))
    for c in range(x.shape[1]):
        sv = SpectralVoice(SR)
        sv.pitch = st
        sv.formant = st
        s = np.concatenate([x[:, c].astype(np.float32), np.zeros(lat, np.float32)])
        y = np.concatenate([sv.process(s[i:i + 4096]) for i in range(0, len(s), 4096)])
        out[:, c] = y[lat:lat + len(x)]
    return np.ascontiguousarray(out, dtype=np.float32)


def apply_repeat(x, mode):
    """Répète le son : 2, 3 ou 4 fois, ou « stutter » (le début 3 fois, puis tout le son)."""
    if not len(x):
        return x
    gap = np.zeros((int(0.06 * SR), x.shape[1]), np.float32)
    if mode == "stutter":
        k = max(int(0.06 * SR), min(int(0.22 * SR), len(x) // 6))
        head = x[:k].copy()
        r = min(len(head), int(0.008 * SR))
        if r > 1:
            head[-r:] *= np.linspace(1, 0, r, dtype=np.float32)[:, None]
        return np.concatenate([head, head, head, x])
    n = int(mode) if str(mode).isdigit() else 1
    if n < 2:
        return x
    parts = []
    for i in range(n):
        parts.append(x)
        if i < n - 1:
            parts.append(gap)
    return np.concatenate(parts)


def apply_edits(arr, edits):
    """Retouches d'un son, sans toucher au fichier : vitesse, hauteur, inversion, répétition, effet voix,
    effet de son, volume / normalisation, fondus."""
    if not edits:
        return arr
    x = arr
    sp = edits.get("speed", 1.0)
    if sp and abs(sp - 1.0) > 1e-3 and len(x) > 1:
        x = resample(x, int(round(SR * sp)), SR)          # plus rapide = plus aigu (comme un disque)
    st = edits.get("pitch", 0)
    if st and len(x) > 1:
        try:
            x = apply_pitch(x, st)                         # plus grave / aigu sans changer la durée
        except Exception:
            log.warning("Changement de hauteur impossible", exc_info=True)
    if edits.get("reverse"):
        x = x[::-1]
    if edits.get("repeat"):
        x = apply_repeat(np.asarray(x, np.float32), edits["repeat"])
    preset = edits.get("voice")
    if preset:
        from dsp import merged_preset, render
        mono = render(x.mean(axis=1), merged_preset(preset), tail=0.6)
        peak = float(np.abs(mono).max()) if len(mono) else 0.0
        if peak > 0.98:
            mono = mono * (0.98 / peak)
        x = np.repeat(mono[:, None], 2, axis=1)
    if edits.get("fx"):
        try:
            x = apply_fx(np.asarray(x, np.float32), edits["fx"])
        except Exception:
            log.warning("Effet %s impossible", edits["fx"], exc_info=True)
    x = np.array(x, dtype=np.float32, copy=True)
    if edits.get("normalize") and len(x):
        peak = float(np.abs(x).max())
        if peak > 1e-5:
            x *= NORMALIZE_PEAK / peak
    gdb = edits.get("gain_db", 0)
    if gdb:
        x *= float(10 ** (gdb / 20))
    n = len(x)
    fi = min(n, int(max(0.0, edits.get("fade_in", 0.0)) * SR))
    fo = min(n, int(max(0.0, edits.get("fade_out", 0.0)) * SR))
    if fi > 1:
        x[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)[:, None]
    if fo > 1:
        x[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)[:, None]
    return np.ascontiguousarray(x)


def render_sound(arr, trim=None, edits=None, gain=1.0):
    """Le son tel qu'on l'entend : découpe, retouches et volume (sans dépasser 0 dB)."""
    x = arr
    if trim:
        a = max(0, int(trim[0] * SR))
        b = len(x) if trim[1] is None else min(len(x), int(trim[1] * SR))
        x = x[a:max(a, b)]
    x = apply_edits(x, edits) * float(gain or 1.0)
    peak = float(np.abs(x).max()) if len(x) else 0.0
    if peak > 0.99:
        x = x * (0.99 / peak)
    return np.ascontiguousarray(x, dtype=np.float32)


def export_mp3(path, arr, trim=None, edits=None, gain=1.0):
    """Enregistre le son retouché en MP3 (débit variable, qualité ~V2) à l'endroit choisi."""
    x = render_sound(arr, trim, edits, gain)
    with sf.SoundFile(path, "w", SR, x.shape[1], format="MP3", subtype="MPEG_LAYER_III",
                      compression_level=0.2, bitrate_mode="VARIABLE") as f:
        f.write(x)
    return len(x) / SR


class JitterBuffer:
    """Tampon entre deux horloges audio (micro -> câble).
    - pré-remplissage avant lecture (pas de micro-trous)
    - compensation douce de la dérive d'horloge (±0,4 %, inaudible) au lieu de couper / dupliquer des blocs
    """
    def __init__(self, target_frames=1920, cap=SR):
        self.lock = threading.Lock()
        self.data = np.zeros((cap, 2), np.float32)
        self.r = 0
        self.w = 0
        self.frac = 0.0
        self.set_target(target_frames)
        self.underruns = 0

    def set_target(self, t):
        with getattr(self, "lock", threading.Lock()):
            self.target = int(max(480, t))
            self.avg = float(self.target)
            self.started = False

    @property
    def count(self):
        return self.w - self.r

    def write(self, a):
        n = len(a)
        with self.lock:
            cap = len(self.data)
            if self.w + n > cap:
                c = self.w - self.r
                self.data[:c] = self.data[self.r:self.w]
                self.r, self.w = 0, c
            if self.w + n > cap:            # vraiment plein : on repart sur la cible
                keep = min(self.target, self.w - self.r)
                self.data[:keep] = self.data[self.w - keep:self.w]
                self.r, self.w = 0, keep
            self.data[self.w:self.w + n] = a
            self.w += n
            if self.count > 4 * self.target:  # gros retard (après un blocage) : on rattrape
                self.r = self.w - self.target
                self.frac = 0.0

    def read(self, n):
        out = np.zeros((n, 2), np.float32)
        with self.lock:
            c = self.count
            if not self.started:
                if c >= self.target:
                    self.started = True
                    self.avg = float(c)
                else:
                    return out
            self.avg += 0.02 * (c - self.avg)
            ratio = 1.0 + max(-0.004, min(0.004, 0.004 * (self.avg - self.target) / self.target))
            pos = self.frac + np.arange(n) * ratio
            last = int(pos[-1]) + 1
            if last >= c:                    # sous-alimentation : fondu et nouveau pré-remplissage
                m = max(0, min(n, c - 1))
                if m > 0:
                    seg = self.data[self.r:self.r + m]
                    out[:m] = seg * np.linspace(1, 0, m, dtype=np.float32)[:, None]
                self.r = self.w
                self.frac = 0.0
                self.started = False
                self.underruns += 1
                return out
            i0 = pos.astype(np.int64)
            t = (pos - i0).astype(np.float32)[:, None]
            base = self.data[self.r:self.r + last + 1]
            out[:] = base[i0] * (1 - t) + base[i0 + 1] * t
            adv = self.frac + n * ratio
            k = int(adv)
            self.frac = adv - k
            self.r += k
        return out

    def clear(self):
        with self.lock:
            self.r = self.w = 0
            self.frac = 0.0
            self.started = False


def _wasapi():
    try:
        return sd.WasapiSettings(auto_convert=True)
    except Exception:
        return None


def open_stream(cls, device, channels, cb, latency=0.04):
    info = sd.query_devices(device)
    api = sd.query_hostapis(info["hostapi"])["name"]
    tries = []
    if "WASAPI" in api:
        w = _wasapi()
        if w is not None:
            tries.append(dict(extra_settings=w))
    tries.append({})
    last = None
    for extra in tries:
        for lat in (latency, "high"):
            try:
                kw = dict(device=device, samplerate=SR, channels=channels, dtype="float32",
                          blocksize=0, callback=cb, **extra)
                if lat is not None:
                    kw["latency"] = lat
                s = cls(**kw)
                s.start()
                return s
            except Exception as ex:
                last = ex
    raise last


class ReplayBuffer:
    """Les dernières secondes de ce que la sortie vers le chat vocal a envoyé (ta voix + tes sons)."""

    def __init__(self, seconds=30):
        self.data = np.zeros((int(seconds * SR), 2), np.float32)
        self.w = 0          # trames écrites depuis le début
        self.lock = threading.Lock()

    def write(self, x):
        n = len(x)
        cap = len(self.data)
        with self.lock:
            if n >= cap:
                self.data[:] = x[-cap:]
                self.w += n
                return
            i = self.w % cap
            k = min(n, cap - i)
            self.data[i:i + k] = x[:k]
            if k < n:
                self.data[:n - k] = x[k:]
            self.w += n

    def snapshot(self, seconds=None):
        cap = len(self.data)
        with self.lock:
            have = min(self.w, cap)
            n = have if seconds is None else min(have, int(seconds * SR))
            if n <= 0:
                return np.zeros((0, 2), np.float32)
            end = self.w % cap
            start = (end - n) % cap
            if start < end:
                return self.data[start:end].copy()
            return np.concatenate([self.data[start:], self.data[:end]])

    def clear(self):
        with self.lock:
            self.w = 0


FADE_OUT = int(0.12 * SR)   # fondu à l'arrêt d'un son : pas de coupure sèche


class Voice:
    """Un son en cours de lecture sur une sortie."""
    __slots__ = ("data", "pos", "gain", "sid", "key", "loop", "fade", "fade_len")

    def __init__(self, data, gain, sid, key, loop=False):
        self.data, self.pos, self.gain = data, 0, float(gain)
        self.sid, self.key, self.loop = sid, key, bool(loop)
        self.fade = None        # trames restantes avant le silence (None : pas d'arrêt en cours)
        self.fade_len = 1

    @property
    def stopping(self):
        return self.fade is not None

    def stop(self, fade=FADE_OUT):
        if self.fade is None:
            self.fade = self.fade_len = max(1, int(fade))

    def mix_into(self, out, frames):
        """Ajoute ce son à `out` (frames x 2). Renvoie False quand il est terminé."""
        d = self.data
        total = len(d)
        if total == 0:
            return False
        if self.fade is not None:
            frames = min(frames, self.fade)
        buf = np.empty((frames, 2), np.float32)
        done = 0
        while done < frames:
            n = min(frames - done, total - self.pos)
            if n <= 0:
                if not self.loop:
                    break
                self.pos = 0
                continue
            buf[done:done + n] = d[self.pos:self.pos + n]
            self.pos += n
            done += n
        if done:
            if self.fade is None:
                out[:done] += buf[:done] * self.gain
            else:
                g0 = self.fade / self.fade_len
                g1 = max(0.0, (self.fade - done) / self.fade_len)
                out[:done] += buf[:done] * (np.linspace(g0, g1, done, dtype=np.float32)[:, None] * self.gain)
                self.fade -= done
        if self.fade is not None and self.fade <= 0:
            return False
        return self.loop or self.pos < total

    def progress(self):
        return self.pos / max(1, len(self.data))

    def remaining(self):
        """Secondes restantes (None pour un son en boucle)."""
        return None if self.loop else (len(self.data) - self.pos) / SR


class Bus:
    def __init__(self, engine, device, kind):
        self.engine, self.kind = engine, kind
        self.voices = []          # Voice en cours
        self.ui_voices = []       # sons de l'interface (casque seulement, volume à part)
        self.voice_ring = JitterBuffer(engine.jitter_frames())
        info = sd.query_devices(device)
        self.device_name = info["name"]
        self.device_sr = int(info.get("default_samplerate") or 0)
        self.channels = max(1, min(2, info["max_output_channels"]))
        self.peak = 0.0
        self.last_cb = time.monotonic()   # dernier appel du pilote (sert à repérer un flux mort)
        self.limiter = None
        try:
            import audiofx as _fx
            self.limiter = _fx.Chain([_fx.Limiter(threshold_db=-1.0, release_ms=60)])
        except Exception:
            log.warning("Limiteur indisponible : sortie sans limiteur", exc_info=True)
        self.stream = open_stream(sd.OutputStream, device, self.channels, self._cb, engine.latency_s())

    def _cb(self, outdata, frames, t, status):
        self.last_cb = time.monotonic()
        e = self.engine
        if status.output_underflow:
            e.glitches += 1
        out = np.zeros((frames, 2), np.float32)
        with e.lock:
            self.voices = [v for v in self.voices if v.mix_into(out, frames)]
        if e.duck_on:
            g0, g1 = e._duck_prev, e.duck_gain
            if abs(g0 - 1.0) > 1e-4 or abs(g1 - 1.0) > 1e-4:
                out *= np.linspace(g0, g1, frames, dtype=np.float32)[:, None]
        if self.kind == "cable":
            out *= e.sound_vol
            out += self.voice_ring.read(frames)
        else:
            out *= e.monitor_vol
            if e.hear_self:
                out += self.voice_ring.read(frames) * e.self_monitor_vol
            if self.ui_voices:
                with e.lock:
                    self.ui_voices = [v for v in self.ui_voices if v.mix_into(out, frames)]
        if self.limiter is not None:
            try:
                out = np.ascontiguousarray(self.limiter.process(out.T, SR, reset=False).T)
            except Exception:
                self.limiter = None     # on ne réessaie pas à chaque bloc (10 ms)
                log.error("Limiteur en erreur sur « %s » : désactivé", self.device_name, exc_info=True)
        np.clip(out, -1.0, 1.0, out=out)
        if self.kind == "cable" and e.replay is not None:
            e.replay.write(out)
        self.peak = max(self.peak * 0.8, float(np.abs(out).max()) if frames else 0.0)
        if self.channels == 1:
            outdata[:, 0] = out.mean(axis=1)
        else:
            outdata[:] = out


class AudioEngine:
    def __init__(self):
        self.lock = threading.Lock()
        self.sound_vol = 0.6
        self.monitor_vol = 0.5
        self.mic_vol = 1.0
        self.self_monitor_vol = 0.8
        self.mic_on = True
        self.ptt = False          # push-to-talk : la voix ne passe que pendant l'appui (ptt_open)
        self.ptt_open = False
        self.hear_self = False
        self.normalize = True
        self.fx = VoiceFX(SR)
        self.mic_eq = MicEQ(SR)
        self.mic_hist = np.zeros(4096, np.float32)     # dernières trames du micro après égaliseur (analyseur)
        self.buses = []
        self.mic_stream = None
        self.mic_name = None
        self.mic_last_cb = 0.0
        self.mic_in_peak = 0.0
        self.mic_out_peak = 0.0
        self.cache = collections.OrderedDict()   # sons décodés, du moins au plus récemment utilisé
        self.cache_bytes = 0
        self.cache_lock = threading.Lock()
        self.edit_cache = collections.OrderedDict()      # sons retouchés (vitesse, effet…) déjà calculés
        self.scope_in = np.zeros(480, np.float32)        # dernier bloc du micro, avant / après effets
        self.scope_out = np.zeros(480, np.float32)
        self._ids = itertools.count(1)
        self.buffer_ms = 40
        self.glitches = 0
        # ducking : baisse les sons quand on parle
        self.duck_on = False
        self.duck_db = -10.0
        self.duck_gain = 1.0
        self._duck_prev = 1.0
        # enregistreur
        self.rec_on = False
        self.rec_processed = True
        self.rec_chunks = []
        self._fx_error_logged = False
        self.replay = ReplayBuffer(30)
        self.last_play = 0.0      # moment du dernier son lancé (évite un clic d'interface par-dessus)

    def latency_s(self):
        return self.buffer_ms / 1000.0

    def jitter_frames(self):
        return int(SR * max(0.02, self.buffer_ms / 1000.0))

    # ----- sons
    CACHE_MAX_BYTES = 512 * 1024 * 1024   # au-delà, on oublie les sons les moins récemment joués

    def load(self, path):
        key = (path, self.normalize)
        with self.cache_lock:
            if key in self.cache:
                self.cache.move_to_end(key)
                return self.cache[key]
        arr = decode_file(path, self.normalize)
        with self.cache_lock:
            if key not in self.cache:
                self.cache[key] = arr
                self.cache_bytes += arr.nbytes
            while self.cache_bytes > self.CACHE_MAX_BYTES and len(self.cache) > 1:
                _k, old = self.cache.popitem(last=False)
                self.cache_bytes -= old.nbytes
        return arr

    def play(self, path, gain=1.0, exclusive_key=None, trim=None, monitor_only=False, loop=False, mode="restart",
             edits=None):
        arr = self.load(path)
        try:
            t0 = float(trim[0]) if trim else 0.0
            t1 = float(trim[1]) if trim and trim[1] else None
            if not (0 <= t0 < 1e5) or (t1 is not None and not (0 <= t1 < 1e5)):
                raise ValueError
        except (TypeError, ValueError, IndexError):
            trim = None           # découpe illisible (fichier .boomsy abîmé) : son entier
        if trim:
            a = max(0, int(t0 * SR))
            b_ = int(t1 * SR) if t1 else len(arr)
            b_ = min(len(arr), max(a + 1, b_))
            arr = arr[a:b_].copy()
            f = min(96, len(arr) // 4)
            if f > 1:
                ramp = np.linspace(0, 1, f, dtype=np.float32)[:, None]
                arr[:f] *= ramp
                arr[-f:] *= ramp[::-1]
        if edits:
            import json
            ek = (path, self.normalize, json.dumps(trim), json.dumps(edits, sort_keys=True))
            with self.cache_lock:
                done = self.edit_cache.get(ek)
            if done is None:
                done = apply_edits(arr, edits)
                with self.cache_lock:
                    self.edit_cache[ek] = done
                    while len(self.edit_cache) > 24:
                        self.edit_cache.popitem(last=False)
            arr = done
        return self.play_array(arr, gain, exclusive_key, monitor_only, loop, mode)

    PLAY_MODES = ("restart", "overlap", "solo")

    def play_array(self, arr, gain=1.0, exclusive_key=None, monitor_only=False, loop=False, mode="restart"):
        """mode : « restart » relance ce son s'il joue déjà, « overlap » le superpose à lui-même,
        « solo » arrête tous les autres sons d'abord (avec un fondu)."""
        sid = next(self._ids)
        self.last_play = time.monotonic()
        with self.lock:
            for b in self.buses:
                if monitor_only and b.kind != "monitor":
                    continue
                for v in b.voices:
                    if mode == "solo" or (mode != "overlap" and exclusive_key is not None and v.key == exclusive_key):
                        v.stop(FADE_OUT if mode == "solo" else 480)
                b.voices.append(Voice(arr, gain, sid, exclusive_key, loop))
        return sid

    def play_ui(self, arr, gain=1.0):
        """Son de l'interface : dans le casque et nulle part ailleurs. Ni « Couper tous les sons », ni le
        ducking, ni le volume des sons n'y touchent. Un casque réglé par erreur sur le câble vocal est ignoré."""
        with self.lock:
            for b in self.buses:
                if b.kind == "monitor" and not is_installed([b.device_name]):
                    del b.ui_voices[:-3]        # clics en rafale : quelques sons superposés au maximum
                    b.ui_voices.append(Voice(arr, gain, 0, None))

    def duration(self, path):
        return len(self.load(path)) / SR

    def start_recording(self, processed=True):
        self.rec_chunks = []
        self.rec_processed = processed
        self.rec_on = True

    def stop_recording(self):
        self.rec_on = False
        chunks, self.rec_chunks = self.rec_chunks, []   # libère la mémoire de la prise
        if not chunks:
            return np.zeros(0, np.float32)
        return np.concatenate(chunks)

    def stop_all(self, fade=True):
        with self.lock:
            for b in self.buses:
                if fade:
                    for v in b.voices:
                        v.stop()
                else:
                    b.voices = []

    def stop_key(self, key, fade=True):
        with self.lock:
            for b in self.buses:
                if fade:
                    for v in b.voices:
                        if v.key == key:
                            v.stop()
                else:
                    b.voices = [v for v in b.voices if v.key != key]

    # ----- test « mes amis m'entendent ? »
    TEST_FREQS = (880.0, 1320.0)

    def test_chime(self, seconds=0.9):
        """Petit carillon de test (deux notes), en stéréo."""
        n = int(seconds * SR)
        t = np.arange(n) / SR
        half = n // 2
        x = np.zeros(n, np.float32)
        for i, f in enumerate(self.TEST_FREQS):
            seg = slice(i * half, (i + 1) * half if i == 0 else n)
            tt = t[seg] - t[seg][0]
            x[seg] = 0.35 * np.sin(2 * np.pi * f * tt) * np.exp(-2.5 * tt)
        f = int(0.005 * SR)
        x[:f] *= np.linspace(0, 1, f)
        x[-f:] *= np.linspace(1, 0, f)
        return np.ascontiguousarray(np.stack([x, x], 1), dtype=np.float32)

    def play_on(self, kind, arr, gain=1.0, key=None):
        """Joue un tableau sur une seule sortie (« cable » ou « monitor »)."""
        sid = next(self._ids)
        with self.lock:
            for b in self.buses:
                if b.kind == kind:
                    b.voices.append(Voice(arr, gain, sid, key))
        return sid

    def cable_loopback_test(self, record_device, seconds=1.4):
        """Joue un carillon dans le câble et l'écoute à l'autre bout (ce que le chat vocal reçoit).
        Renvoie (niveau détecté 0..1, niveau du bruit de fond) ; lève une exception si l'écoute est impossible."""
        if not self.cable_active():
            raise RuntimeError(_("Aucun câble vocal actif"))
        got = []

        def cb(indata, frames, t, status):
            got.append(indata[:, 0].astype(np.float32).copy())
        idx = None
        for i in candidates(record_device, "input"):
            idx = i
            break
        if idx is None:
            raise RuntimeError(_("périphérique introuvable"))
        stream = open_stream(sd.InputStream, idx, 1, cb, 0.05)
        try:
            time.sleep(0.25)
            noise_n = sum(len(c) for c in got)
            self.play_on("cable", self.test_chime(), 1.0, "__test")
            time.sleep(seconds)
        finally:
            try:
                stream.stop(); stream.close()
            except Exception:
                pass
        x = np.concatenate(got) if got else np.zeros(0, np.float32)
        noise = x[:noise_n] if noise_n else np.zeros(0, np.float32)
        return tone_level(x[noise_n:], self.TEST_FREQS), tone_level(noise, self.TEST_FREQS)

    def playing(self):
        """{clé: (fraction, secondes restantes ou None si en boucle)} des sons en cours, hors fondus de fin."""
        res = {}
        with self.lock:
            if self.buses:
                for v in self.buses[0].voices:
                    if v.key is None or v.stopping:
                        continue
                    old = res.get(v.key)
                    if old is None or v.progress() > old[0]:
                        res[v.key] = (v.progress(), v.remaining())
        return res

    def levels(self):
        """{clé: volume 0..1} des sons en cours, mesuré autour de la position de lecture."""
        res = {}
        with self.lock:
            if self.buses:
                for v in self.buses[0].voices:
                    if v.key is None or v.stopping:
                        continue
                    d = v.data
                    a = max(0, min(len(d) - 1, int(v.pos)))
                    seg = d[a:a + 2048]
                    if not len(seg):
                        continue
                    rms = float(np.sqrt(np.mean(np.square(seg, dtype=np.float32)))) * v.gain
                    res[v.key] = max(res.get(v.key, 0.0), min(1.0, rms * 4.5))
        return res

    def peaks(self, path, n=96, trim=None):
        """Forme d'onde réduite à n valeurs 0..1 (le maximum de chaque tranche), pour dessiner les pads."""
        arr = self.load(path)
        mono = np.abs(arr).max(axis=1) if arr.ndim == 2 else np.abs(arr)
        if trim:
            try:
                a = max(0, int(float(trim[0]) * SR))
                b = int(float(trim[1]) * SR) if trim[1] else len(mono)
                if b > a + 1:
                    mono = mono[a:b]
            except (TypeError, ValueError, IndexError):
                pass
        if len(mono) < n:
            mono = np.pad(mono, (0, n - len(mono)))
        k = len(mono) // n
        env = mono[:k * n].reshape(n, k).max(axis=1)
        m = float(env.max()) or 1.0
        return [round(float(x) / m, 2) for x in env]

    def progress(self):
        """{clé: fraction} des sons en cours (pour l'animation des pads)."""
        return {k: f for k, (f, _r) in self.playing().items()}

    # ----- flux
    def stop_streams(self):
        for b in self.buses:
            try:
                b.stream.stop(); b.stream.close()
            except Exception as ex:
                log.warning("Fermeture de la sortie « %s » : %s", b.device_name, ex)
        self.buses = []
        if self.mic_stream is not None:
            try:
                self.mic_stream.stop(); self.mic_stream.close()
            except Exception as ex:
                log.warning("Fermeture du micro : %s", ex)
        self.mic_stream = None

    def start(self, mic, cable, monitor):
        """mic / cable / monitor : noms de périphériques (ou None)."""
        self.stop_streams()
        self.mic_name = None
        if sd is None:
            log.error("PortAudio indisponible : %s", SD_ERROR)
            return [_("Audio indisponible : {e}", e=SD_ERROR)]
        errors = []

        def attempt(name, kind, make):
            last = None
            for idx in candidates(name, kind):
                try:
                    return make(idx)
                except Exception as ex:
                    last = ex
            raise last or RuntimeError(_("périphérique introuvable"))

        if cable:
            try:
                self.buses.append(attempt(cable, "output", lambda i: Bus(self, i, "cable")))
            except Exception as ex:
                errors.append(_("Sortie vers le chat vocal : {e}", e=ex))
        if monitor and monitor != cable:
            try:
                self.buses.append(attempt(monitor, "output", lambda i: Bus(self, i, "monitor")))
            except Exception as ex:
                errors.append(_("Casque : {e}", e=ex))
        if mic:
            try:
                self.mic_last_cb = time.monotonic()
                self.mic_stream = attempt(mic, "input", lambda i: open_stream(sd.InputStream, i, 1, self._mic_cb, self.latency_s()))
                try:
                    self.mic_name = sd.query_devices(self.mic_stream.device)["name"]
                except Exception:
                    self.mic_name = mic
            except Exception as ex:
                errors.append(_("Micro : {e}", e=ex))
        log.info("Audio démarré — micro : %s | chat vocal : %s | casque : %s | tampon %d ms",
                 mic, cable, monitor, self.buffer_ms)
        for b in self.buses:
            log.info("  sortie %s : « %s », %s Hz, %d canal(aux)", b.kind, b.device_name, b.device_sr, b.channels)
        for err in errors:
            log.warning("  %s", err)
        return errors

    def _mic_cb(self, indata, frames, t, status):
        self.mic_last_cb = time.monotonic()
        if status.input_overflow:
            self.glitches += 1
        x = indata[:, 0].astype(np.float32) * self.mic_vol
        self.mic_in_peak = max(self.mic_in_peak * 0.85, float(np.abs(x).max()) if frames else 0.0)
        if not self.mic_on or (self.ptt and not self.ptt_open):
            self.mic_out_peak *= 0.85
            self._duck_prev = self.duck_gain = 1.0
            return
        try:
            x = self.mic_eq.process(x)
        except Exception:
            log.debug("Égaliseur du micro en erreur", exc_info=True)
        n = len(x)
        if n:
            if n >= len(self.mic_hist):
                self.mic_hist = x[-len(self.mic_hist):].astype(np.float32).copy()
            else:
                self.mic_hist = np.concatenate([self.mic_hist[n:], x.astype(np.float32)])
        try:
            y = self.fx.process(x)
        except Exception:
            y = x
            if not self._fx_error_logged:      # une seule fois : ce code tourne toutes les 10 ms
                self._fx_error_logged = True
                log.error("Effets voix en erreur : voix envoyée sans effet", exc_info=True)
        np.clip(y, -1.0, 1.0, out=y)
        self.scope_in, self.scope_out = x, y
        self.mic_out_peak = max(self.mic_out_peak * 0.85, float(np.abs(y).max()) if frames else 0.0)
        if self.rec_on:
            self.rec_chunks.append((y if self.rec_processed else x).astype(np.float32).copy())
        if self.duck_on:
            lvl = float(np.sqrt(np.mean(y * y))) if frames else 0.0
            target = 10 ** (self.duck_db / 20.0) if lvl > 0.012 else 1.0
            dt = frames / SR
            tau = 0.03 if target < self.duck_gain else 0.45
            self._duck_prev = self.duck_gain
            self.duck_gain += (target - self.duck_gain) * (1 - np.exp(-dt / tau))
        else:
            self._duck_prev = self.duck_gain = 1.0
        st = np.repeat(y[:, None], 2, axis=1)
        for b in self.buses:
            if b.kind == "cable" or self.hear_self:
                b.voice_ring.write(st)

    def cable_info(self):
        for b in self.buses:
            if b.kind == "cable":
                return b.device_name, b.device_sr
        return None, None

    def cable_active(self):
        return any(b.kind == "cable" for b in self.buses)

    def open_devices(self):
        """{"mic"|"cable"|"monitor": nom du périphérique réellement ouvert}."""
        res = {b.kind: b.device_name for b in self.buses}
        if self.mic_stream is not None:
            res["mic"] = self.mic_name
        return res

    def stalled_streams(self, timeout=1.5):
        """Flux qui ne reçoivent plus d'appels du pilote (périphérique débranché, pilote planté…)."""
        now = time.monotonic()
        dead = []
        flows = [(b.kind, b.stream, b.last_cb) for b in list(self.buses)]
        if self.mic_stream is not None:
            flows.append(("mic", self.mic_stream, self.mic_last_cb))
        for kind, stream, last in flows:
            try:
                active = stream.active
            except Exception:
                active = False
            if not active or now - last > timeout:
                dead.append(kind)
        return dead


# ----------------------------------------------------------------------------- détection d'un son de test
def tone_level(x, freqs, sr=SR):
    """Amplitude la plus forte trouvée aux fréquences `freqs` (Goertzel par fenêtres de 20 ms)."""
    x = np.asarray(x, np.float32).ravel()
    win = int(0.02 * sr)
    if len(x) < win:
        return 0.0
    best = 0.0
    n = (len(x) // win) * win
    frames = x[:n].reshape(-1, win) * np.hanning(win).astype(np.float32)
    t = np.arange(win) / sr
    for f in freqs:
        ref = np.exp(-2j * np.pi * f * t)
        amp = np.abs(frames @ ref) * 4.0 / win      # fenêtre de Hann : gain cohérent 0,5
        best = max(best, float(amp.max()))
    return best


def cable_record_name(cable_output_name, input_names):
    """Côté « enregistrement » d'un câble virtuel : CABLE Input -> CABLE Output, etc."""
    if not cable_output_name:
        return None
    base = cable_output_name.replace("Input", "Output").replace("INPUT", "OUTPUT")
    for n in input_names:
        if n == base or n.startswith(base[:31]) or base.startswith(n):
            return n
    for n in input_names:
        if "CABLE Output" in n:
            return n
    return None


# ----------------------------------------------------------------------------- périphériques
def list_devices():
    if sd is None:
        return [], [], None
    devs = sd.query_devices()
    apis = sd.query_hostapis()
    chosen = None
    for wanted in ("WASAPI", "MME"):
        for i, a in enumerate(apis):
            if wanted in a["name"]:
                chosen = i
                break
        if chosen is not None:
            break
    if chosen is None:
        try:
            chosen = sd.default.hostapi
        except Exception:
            chosen = devs[0]["hostapi"] if len(devs) else 0
    ins, outs = [], []
    for d in devs:
        if d["hostapi"] != chosen:
            continue
        if d["max_input_channels"] > 0:
            ins.append(d["name"])
        if d["max_output_channels"] > 0:
            outs.append(d["name"])
    return ins, outs, chosen


def default_names():
    try:
        di = sd.query_devices(kind="input")["name"]
    except Exception:
        di = ""
    try:
        do = sd.query_devices(kind="output")["name"]
    except Exception:
        do = ""
    return di, do


def candidates(name, kind):
    """Indices possibles pour ce nom, par ordre de préférence d'API (WASAPI, MME, DirectSound, autres)."""
    devs = sd.query_devices()
    apis = [a["name"] for a in sd.query_hostapis()]
    key = "max_input_channels" if kind == "input" else "max_output_channels"
    rank = lambda api: next((i for i, w in enumerate(("WASAPI", "MME", "DirectSound")) if w in api), 9)
    out = []
    for i, d in enumerate(devs):
        if d[key] <= 0:
            continue
        n = d["name"]
        if n == name or n.startswith(name[:31]) or name.startswith(n):
            out.append((rank(apis[d["hostapi"]]), 0 if n == name else 1, i))
    return [i for _, _, i in sorted(out)]


def find_device(name, kind, hostapi):
    if not name or sd is None:
        return None
    devs = sd.query_devices()
    key = "max_input_channels" if kind == "input" else "max_output_channels"
    cands = [(i, d) for i, d in enumerate(devs) if d[key] > 0]
    for pref in (lambda d: d["hostapi"] == hostapi, lambda d: True):
        for i, d in cands:
            if pref(d) and d["name"] == name:
                return i
        for i, d in cands:
            if pref(d) and (d["name"].startswith(name[:31]) or name.startswith(d["name"])):
                return i
    return None


# ----------------------------------------------------------------------------- branchements à chaud
def rescan_devices():
    """Relit la liste des périphériques : PortAudio la fige au démarrage, il faut le réinitialiser.
    Tous les flux doivent être fermés avant (AudioEngine.stop_streams)."""
    if sd is None:
        return
    try:
        sd._terminate()
    except Exception:
        pass
    sd._initialize()


def _winmm_names():
    import ctypes
    from ctypes import wintypes

    class INCAPS(ctypes.Structure):
        _fields_ = [("wMid", wintypes.WORD), ("wPid", wintypes.WORD), ("vDriverVersion", wintypes.UINT),
                    ("szPname", wintypes.WCHAR * 32), ("dwFormats", wintypes.DWORD),
                    ("wChannels", wintypes.WORD), ("wReserved1", wintypes.WORD)]

    class OUTCAPS(ctypes.Structure):
        _fields_ = INCAPS._fields_ + [("dwSupport", wintypes.DWORD)]

    mm = ctypes.windll.winmm
    res = []
    for count, caps_fn, cls in ((mm.waveInGetNumDevs, mm.waveInGetDevCapsW, INCAPS),
                                (mm.waveOutGetNumDevs, mm.waveOutGetDevCapsW, OUTCAPS)):
        names = []
        for i in range(int(count())):
            c = cls()
            if caps_fn(ctypes.c_size_t(i), ctypes.byref(c), ctypes.sizeof(c)) == 0:
                names.append(c.szPname)
        res.append(tuple(sorted(names)))
    return res[0], res[1]


def device_signature():
    """(entrées, sorties) présentes en ce moment, lues SANS PortAudio (dont la liste est figée)
    pour remarquer un micro, un casque ou VB-Cable branché / débranché. Quelques microsecondes.
    Windows uniquement (noms MME, tronqués à 31 caractères) ; None ailleurs."""
    import os
    if os.name != "nt":
        return None
    try:
        return _winmm_names()
    except Exception:
        return None


def same_device(a, b):
    """Même périphérique malgré les noms MME tronqués à 31 caractères."""
    if not a or not b:
        return False
    short, long_ = sorted((a, b), key=len)
    return short == long_ or (len(short) >= 31 and long_.startswith(short))


def device_present(name, names):
    return any(same_device(name, n) for n in names)
