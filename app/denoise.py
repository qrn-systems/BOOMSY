# -*- coding: utf-8 -*-
"""Suppression de bruit par réseau de neurones (RNNoise, Xiph.org) en temps réel.

RNNoise traite des trames de 480 échantillons à 48 kHz (10 ms) et renvoie aussi
une probabilité de voix, utilisée pour couper le micro quand on ne parle pas.
"""
import ctypes
import os
import sys

import numpy as np

FRAME = 480


def _lib_path():
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "rnnoise.dll" if os.name == "nt" else "librnnoise.so")


_lib = None


def _load():
    global _lib
    if _lib is None:
        lib = ctypes.CDLL(_lib_path())
        lib.rnnoise_create.argtypes = [ctypes.c_void_p]
        lib.rnnoise_create.restype = ctypes.c_void_p
        lib.rnnoise_destroy.argtypes = [ctypes.c_void_p]
        lib.rnnoise_process_frame.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_float),
                                              ctypes.POINTER(ctypes.c_float)]
        lib.rnnoise_process_frame.restype = ctypes.c_float
        _lib = lib
    return _lib


def available():
    try:
        _load()
        return True
    except Exception:
        return False


class Denoiser:
    """Flux continu : process(x) renvoie un bloc de même longueur (latence fixe de 10 ms)."""

    def __init__(self):
        self.lib = _load()
        self.st = self.lib.rnnoise_create(None)
        self.inbuf = np.zeros(0, np.float32)
        self.outq = np.zeros(FRAME, np.float32)      # latence constante d'une trame
        self.dryq = np.zeros(FRAME + 960, np.float32)   # RNNoise a 20 ms de délai interne
        self.frame = np.zeros(FRAME, np.float32)
        self.ptr = self.frame.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
        self.strength = 1.0       # 0..1 : mélange signal débruité / original
        self.vad_gate = True      # coupe quand aucune voix n'est détectée
        self.vad = 0.0
        self._gain = 1.0

    def __del__(self):
        try:
            self.lib.rnnoise_destroy(self.st)
        except Exception:
            pass

    def process(self, x):
        n = len(x)
        self.inbuf = np.concatenate([self.inbuf, x.astype(np.float32)])
        outs, drys = [self.outq], [self.dryq]
        while len(self.inbuf) >= FRAME:
            fr = self.inbuf[:FRAME]
            self.inbuf = self.inbuf[FRAME:]
            self.frame[:] = fr * 32768.0
            p = float(self.lib.rnnoise_process_frame(self.st, self.ptr, self.ptr))
            self.vad = 0.7 * self.vad + 0.3 * p
            y = self.frame / 32768.0
            if self.vad_gate:
                target = 1.0 if self.vad > 0.35 else 0.05
                g = np.empty(FRAME, np.float32)
                coef = 0.15 if target > self._gain else 0.02   # ouverture rapide, fermeture douce
                cur = self._gain
                for i in range(0, FRAME, 48):
                    cur += (target - cur) * coef
                    g[i:i + 48] = cur
                self._gain = cur
                y = y * g
            outs.append(y.astype(np.float32))
            drys.append(fr)
        q = np.concatenate(outs)
        d = np.concatenate(drys)
        y = q[:n]
        dry = d[:n]
        self.outq = q[n:]
        self.dryq = d[n:]
        s = self.strength
        if s >= 0.999:
            return y
        return (y * s + dry * (1 - s)).astype(np.float32)
