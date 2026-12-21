# -*- coding: utf-8 -*-
"""Capture du son du PC : enregistre ce qui sort des haut-parleurs / du casque (WASAPI loopback).

Tout le travail audio se fait dans un fil dédié : la librairie `soundcard` y initialise COM
elle-même, sans toucher au fil de l'interface (déjà initialisé par Qt)."""
import logging
import threading

import numpy as np

log = logging.getLogger("boomsy")

SR = 48000


def available():
    """True si la capture du son du PC est possible sur cette machine (Windows + soundcard)."""
    try:
        import importlib.util
        return importlib.util.find_spec("soundcard") is not None
    except Exception:
        return False


class PcCapture:
    """Enregistre la sortie audio par défaut. Lire `chunks` (stéréo float32) et `peak` pendant l'enregistrement."""

    BLOCK = SR // 50          # 20 ms

    def __init__(self, max_seconds=120, sr=SR):
        self.sr = sr
        self.max_frames = int(max_seconds * sr)
        self.chunks = []
        self.frames = 0
        self.peak = 0.0
        self.error = None
        self.device_name = None
        self._go = False
        self._ready = threading.Event()
        self._thread = None

    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self, timeout=3.0):
        """Démarre la capture. Renvoie True si le périphérique a pu s'ouvrir."""
        self.chunks, self.frames, self.peak, self.error = [], 0, 0.0, None
        self._go = True
        self._ready.clear()
        self._thread = threading.Thread(target=self._run, name="boomsy-pccapture", daemon=True)
        self._thread.start()
        self._ready.wait(timeout)
        return self.error is None and self.running

    def _run(self):
        try:
            import sys
            if sys.platform == "win32" and "soundcard" in sys.modules:
                # soundcard initialise COM (MTA) à son premier import, dans le fil qui l'importe ; pour les
                # captures suivantes, ce nouveau fil doit l'initialiser lui-même. (Pas avant le premier import :
                # soundcard prendrait la réponse « déjà initialisé » pour une erreur.)
                import ctypes
                ctypes.windll.ole32.CoInitializeEx(None, 0)
            import warnings
            import soundcard as sc
            warnings.filterwarnings("ignore", module="soundcard")
            spk = sc.default_speaker()
            self.device_name = spk.name
            mic = sc.get_microphone(id=str(spk.id), include_loopback=True)
            with mic.recorder(samplerate=self.sr, channels=2, blocksize=self.BLOCK) as rec:
                self._ready.set()
                while self._go:
                    d = rec.record(numframes=self.BLOCK)
                    self.feed(d)
        except Exception as ex:
            self.error = str(ex) or ex.__class__.__name__
            log.warning("Capture du son du PC impossible : %s", self.error, exc_info=True)
        finally:
            self._go = False
            self._ready.set()

    def feed(self, d):
        """Ajoute un bloc (trames × canaux). Séparé de _run pour pouvoir le tester sans carte son."""
        d = np.asarray(d, np.float32)
        if d.ndim == 1:
            d = d[:, None]
        if d.shape[1] == 1:
            d = np.repeat(d, 2, axis=1)
        elif d.shape[1] > 2:
            d = d[:, :2]
        room = self.max_frames - self.frames
        if room <= 0:
            self._go = False
            return
        d = d[:room]
        self.chunks.append(d)
        self.frames += len(d)
        self.peak = float(np.abs(d).max()) if len(d) else 0.0
        if self.frames >= self.max_frames:
            self._go = False

    def stop(self):
        """Arrête et renvoie l'enregistrement (trames × 2), blancs du début et de la fin retirés."""
        self._go = False
        if self._thread is not None:
            self._thread.join(2.0)
        self._thread = None
        return trim_silence(np.concatenate(self.chunks) if self.chunks else np.zeros((0, 2), np.float32), self.sr)


def trim_silence(x, sr=SR, rel=0.02, floor=1e-4):
    """Retire le silence au début et à la fin (garde 50 ms avant, 100 ms après)."""
    if not len(x):
        return x
    a = np.abs(x).max(axis=1) if x.ndim == 2 else np.abs(x)
    idx = np.flatnonzero(a > max(float(a.max()) * rel, floor))
    if not idx.size:
        return x[:0]
    return x[max(0, idx[0] - sr // 20):min(len(x), idx[-1] + sr // 10)]
