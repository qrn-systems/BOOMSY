# -*- coding: utf-8 -*-
"""Scénario de branchement / débranchement avec un faux PortAudio (lancé par test_audio_reconnect.py
dans un processus séparé, avec un dossier de données temporaire)."""
import json
import os
import sys
import types

import numpy as np

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
sys.path.insert(0, APP)

# ---------------------------------------------------------------- faux matériel
CLOCK = [1000.0]
SYSTEM = []          # périphériques branchés en ce moment
FROZEN = set()       # périphériques branchés mais dont le pilote ne rappelle plus
STREAMS = []
OPENED = []          # noms ouverts, dans l'ordre


def dev(name, ins, outs):
    return {"name": name, "hostapi": 0, "max_input_channels": ins, "max_output_channels": outs,
            "default_samplerate": 48000.0}


MIC_USB = dev("Microphone (USB Mic)", 1, 0)
MIC_RT = dev("Microphone (Realtek(R) Audio)", 2, 0)
CABLE = dev("CABLE Input (VB-Audio Virtual Cable)", 0, 2)
SPK = dev("Speakers (Realtek(R) Audio)", 0, 2)
HEADSET = dev("Headphones (USB Headset)", 0, 2)
WEBCAM = dev("Microphone (HD Webcam)", 1, 0)
SYSTEM[:] = [MIC_USB, MIC_RT, CABLE, SPK, HEADSET]


class FakeSD(types.ModuleType):
    def __init__(self):
        super().__init__("sounddevice")
        self.view = list(SYSTEM)
        self.default = types.SimpleNamespace(hostapi=0)
        self.inits = 0

    def _initialize(self):
        self.view = list(SYSTEM)
        self.inits += 1

    def _terminate(self):
        self.view = []

    def query_hostapis(self, index=None):
        apis = [{"name": "Windows WASAPI"}]
        return apis if index is None else apis[index]

    def query_devices(self, device=None, kind=None):
        if kind == "input":
            return MIC_RT
        if kind == "output":
            return SPK
        if device is None:
            return list(self.view)
        return self.view[device]

    def WasapiSettings(self, **kw):
        return None

    def _stream(self, kind):
        sd = self

        class Stream:
            def __init__(self, device, callback, channels, **kw):
                info = sd.view[device]
                if info not in SYSTEM:
                    raise RuntimeError("Unanticipated host error")
                self.device, self.info, self.cb, self.kind, self.channels = device, info, callback, kind, channels
                self.active = False
                STREAMS.append(self)

            def start(self):
                self.active = True
                OPENED.append(self.info["name"])

            def stop(self):
                self.active = False

            def close(self):
                if self in STREAMS:
                    STREAMS.remove(self)
        return Stream

    @property
    def OutputStream(self):
        return self._stream("out")

    @property
    def InputStream(self):
        return self._stream("in")


sd = FakeSD()
sys.modules["sounddevice"] = sd
st = types.SimpleNamespace(output_underflow=False, input_overflow=False)


def pump(seconds):
    """Le temps passe ; les pilotes des périphériques branchés appellent leurs flux."""
    for _i in range(int(seconds * 10)):
        CLOCK[0] += 0.1
        for s in list(STREAMS):
            if not s.active or s.info not in SYSTEM or s.info["name"] in FROZEN:
                continue
            if s.kind == "out":
                s.cb(np.zeros((480, s.channels), np.float32), 480, None, st)
            else:
                s.cb(np.zeros((480, 1), np.float32), 480, None, st)


import paths  # noqa: E402

with open(paths.CONFIG_PATH, "w", encoding="utf-8") as f:
    json.dump({"mic": MIC_USB["name"], "cable": CABLE["name"], "monitor": HEADSET["name"], "onboarded": True, "lang": "fr"}, f)

import engine as eng  # noqa: E402
import main  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

fake_time = types.SimpleNamespace(monotonic=lambda: CLOCK[0])
eng.time = fake_time
main.time = fake_time
eng.device_signature = lambda: (tuple(sorted(d["name"][:31] for d in SYSTEM if d["max_input_channels"])),
                                tuple(sorted(d["name"][:31] for d in SYSTEM if d["max_output_channels"])))

app = QApplication.instance() or QApplication([])
w = main.MainWindow(deferred=True)
w.audio_watch.stop()            # on appelle le contrôle à la main
w.show()
w.init_audio(onboarding=False)
toasts = []
w.toast = lambda msg, err=False: toasts.append((msg, err))
e = w.engine


def tick(n=1):
    for _i in range(n):
        pump(2.0)
        w._audio_watch_tick()


def opened():
    return {k: v for k, v in e.open_devices().items()}


def check(label, mic, cable, monitor):
    got = opened()
    exp = {"mic": mic["name"], "cable": cable["name"], "monitor": monitor["name"]}
    assert got == exp, f"{label} : {got} != {exp}"
    saved = {k: w.cfg[k] for k in ("mic", "cable", "monitor")}
    assert saved == {"mic": MIC_USB["name"], "cable": CABLE["name"], "monitor": HEADSET["name"]}, \
        f"{label} : config modifiée {saved}"
    print("ok", label, got)


check("démarrage", MIC_USB, CABLE, HEADSET)
w._audio_watch_tick()
inits = sd.inits
tick(4)
assert sd.inits == inits, "relance alors que rien n'a changé"

# 1) casque USB débranché -> les sons passent sur les haut-parleurs, la config garde le casque
SYSTEM.remove(HEADSET)
tick(3)
check("casque débranché", MIC_USB, CABLE, SPK)
assert any("débranché" in m or "Speakers" in m for m, _e in toasts), toasts

# 2) casque rebranché -> repris automatiquement
SYSTEM.append(HEADSET)
tick(3)
check("casque rebranché", MIC_USB, CABLE, HEADSET)

# 3) micro USB débranché puis rebranché
SYSTEM.remove(MIC_USB)
tick(3)
check("micro débranché", MIC_RT, CABLE, HEADSET)
SYSTEM.append(MIC_USB)
tick(3)
check("micro rebranché", MIC_USB, CABLE, HEADSET)

# 4) un périphérique sans rapport (webcam) : pas de coupure
inits = sd.inits
SYSTEM.append(WEBCAM)
tick(4)
assert sd.inits == inits, "relance inutile pour une webcam"
check("webcam branchée", MIC_USB, CABLE, HEADSET)

# 5) VB-Cable débranché (pilote retiré) puis revenu
SYSTEM.remove(CABLE)
tick(3)
got = opened()
assert "cable" not in got and got["monitor"] == HEADSET["name"], got
SYSTEM.append(CABLE)
tick(3)
check("VB-Cable revenu", MIC_USB, CABLE, HEADSET)

# 6) pilote figé sans débranchement : le flux muet est relancé
toasts.clear()
FROZEN.add(CABLE["name"])
inits = sd.inits
pump(0.1)
w._audio_watch_tick()
tick(2)
assert sd.inits == inits + 1, "flux muet non relancé"
assert any("ne répondait plus" in m for m, _e in toasts), toasts
FROZEN.clear()
tick(3)
check("pilote relancé", MIC_USB, CABLE, HEADSET)

# 7) Boomsy lancé avant que le casque soit prêt : repris dès le premier contrôle
SYSTEM.remove(HEADSET)
w.reconnect_audio(manual=True)
assert opened()["monitor"] == SPK["name"]
SYSTEM.append(HEADSET)
w._watch["sig"] = None          # comme juste après le lancement
tick(1)
check("casque prêt après le lancement", MIC_USB, CABLE, HEADSET)

# 8) pilote qui reste figé : les relances s'espacent (pas de boucle toutes les 4 s)
FROZEN.add(CABLE["name"])
inits = sd.inits
tick(30)            # 60 s
assert sd.inits - inits <= 6, f"trop de relances : {sd.inits - inits}"
FROZEN.clear()
print("relances en 60 s avec un pilote figé :", sd.inits - inits)
print("SCENARIO OK")
