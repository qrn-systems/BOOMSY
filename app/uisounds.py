# -*- coding: utf-8 -*-
"""Sons de l'interface (micro coupé, clic, réussite…), style « Bulle ».

Ils sont calculés au lancement, sans aucun fichier audio, et sortent uniquement dans le casque :
le chat vocal, le replay et la capture du son du PC ne les reçoivent jamais."""
import time

import numpy as np

SR = 48000
C5, F5, A5, C6, E6 = 523.25, 698.46, 880.0, 1046.5, 1318.5
TAU, GAP = 0.050, 0.095          # durée d'extinction d'une note, écart entre deux notes (s)

# niveau perçu visé (dB, pondération A, fenêtre de 50 ms) : le clic très en retrait, le micro bien net
LEVEL = {"clic": -36, "inter-on": -30, "inter-off": -30, "erreur": -28, "effet-voix": -28, "tout-couper": -28}
LEVEL_DEFAULT = -26

# quand un même geste en demande plusieurs (clic + « ajouté au board »), seul le plus parlant est joué
PRIORITY = {"clic": 0, "inter-on": 1, "inter-off": 1, "effet-voix": 2, "tout-couper": 3, "enreg-debut": 3,
            "enreg-fin": 3, "reussite": 4, "micro-coupe": 5, "micro-actif": 5, "erreur": 6}


def _note(f, k=1.0, start=None, glide=0.018):
    """Une goutte : la hauteur glisse de `start` vers `f`, le son est presque pur."""
    tau = TAU * k
    n = int(SR * (tau * 6 + 0.03))
    t = np.arange(n) / SR
    start = start or f * 0.55
    ph = 2 * np.pi * np.cumsum(f + (start - f) * np.exp(-t / glide)) / SR
    x = np.sin(ph) + 0.16 * np.sin(2 * ph) * np.exp(-t / (tau * 0.5))
    env = np.exp(-t / tau) * np.minimum(1, t / 0.004)
    end = int(0.012 * SR)
    env[-end:] *= np.linspace(1, 0, end)
    return x * env


def _seq(*items):
    """(départ en s, note, volume), … -> un seul son."""
    out = np.zeros(max(int(a * SR) + len(x) for a, x, _v in items))
    for a, x, v in items:
        i = int(a * SR)
        out[i:i + len(x)] += x * v
    return out


def _loudness(x):
    n = len(x) + 4800
    f = np.fft.rfftfreq(n, 1 / SR) ** 2 + 1e-9
    a = 1.2589 * 12194 ** 2 * f ** 2 / ((f + 20.6 ** 2) * np.sqrt((f + 107.7 ** 2) * (f + 737.9 ** 2)) * (f + 12194 ** 2))
    y = np.fft.irfft(np.fft.rfft(x, n) * a, n) ** 2
    c = np.cumsum(y)
    return 10 * np.log10((c[2400:] - c[:-2400]).max() / 2400 + 1e-12)


def build():
    """{nom: tableau stéréo float32 à 48 kHz}"""
    n = _note
    raw = {
        "micro-coupe": _seq((0, n(F5), 1), (GAP, n(C5, 1.3), 1)),
        "micro-actif": _seq((0, n(C5), 1), (GAP, n(F5, 1.3), 1)),
        "clic": n(C6, 0.22),
        "inter-on": n(A5, 0.6, C5, 0.022),
        "inter-off": n(C5 * 0.84, 0.6, F5, 0.022),
        "enreg-debut": n(A5, 1.6),
        "enreg-fin": _seq((0, n(A5, 0.7), 1), (GAP * 1.35, n(A5, 0.9), 1)),
        "reussite": _seq((0, n(F5), 0.8), (GAP * 0.8, n(A5), 0.9), (GAP * 1.6, n(C6, 1.9), 1)),
        "erreur": _seq((0, n(207.6, 1.2, 330), 1), (GAP * 1.3, n(155.6, 1.6, 233), 1)),
        "tout-couper": _seq((0, n(C6, 0.5), 0.8), (GAP * 0.5, n(F5, 0.5), 0.9), (GAP, n(C5 * 0.75, 1.1), 1)),
        "effet-voix": _seq((0, n(C5, 0.8, C6, 0.03), 0.9), (GAP * 0.9, n(E6, 1.1, C5, 0.035), 0.8)),
    }
    out = {}
    for name, x in raw.items():
        x = x * 10 ** ((LEVEL.get(name, LEVEL_DEFAULT) - _loudness(x)) / 20)
        out[name] = np.ascontiguousarray(np.stack([x, x], 1), dtype=np.float32)
    return out


def gain_of(volume):
    """Position du curseur (0..1) -> gain, avec une courbe douce."""
    return max(0.0, min(1.0, float(volume))) ** 2 * 2.8


class UiSounds:
    """À appeler depuis le fil de l'interface. Les demandes d'un même geste sont regroupées."""

    def __init__(self, engine, enabled=True, volume=0.75):
        self.engine, self.enabled, self.volume = engine, bool(enabled), float(volume)
        self.paused = False        # pendant la capture du son du PC, qui les enregistrerait
        self._sounds = None
        self._pending = None       # (nom, moment de la demande)

    def play(self, name):
        if not self.enabled or self.paused or self.volume <= 0:
            return
        if self._pending is None:
            from PySide6.QtCore import QTimer
            self._pending = (name, time.monotonic())
            QTimer.singleShot(0, self.flush)
        elif PRIORITY[name] > PRIORITY[self._pending[0]]:
            self._pending = (name, self._pending[1])

    def flush(self):
        pending, self._pending = self._pending, None
        if pending is None or not self.enabled or self.paused:
            return
        name, asked = pending
        if name == "clic" and self.engine.last_play >= asked:
            return                 # le bouton vient de lancer un son : pas de clic par-dessus
        if self._sounds is None:
            self._sounds = build()
        self.engine.play_ui(self._sounds[name], gain_of(self.volume))


_current = None


def install(ui):
    global _current
    _current = ui
    return ui


def play(name):
    """Joue un son d'interface (sans effet tant que Boomsy n'est pas prêt)."""
    if _current is not None:
        _current.play(name)


def pause(on):
    if _current is not None:
        _current.paused = bool(on)
