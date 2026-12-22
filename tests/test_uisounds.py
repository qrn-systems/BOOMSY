# -*- coding: utf-8 -*-
"""Sons de l'interface : dans le casque seulement, un seul par geste, coupés pendant la capture du PC."""
import time
import types

import numpy as np
import pytest

import engine as eng
import uisounds


def _bus(e, kind, name):
    b = eng.Bus.__new__(eng.Bus)
    b.engine, b.kind, b.device_name, b.channels = e, kind, name, 2
    b.voices, b.ui_voices, b.limiter, b.peak = [], [], None, 0.0
    b.voice_ring = eng.JitterBuffer(e.jitter_frames())
    return b


def _render(b, frames=4800):
    out = np.zeros((frames, 2), np.float32)
    b._cb(out, frames, None, types.SimpleNamespace(output_underflow=False))
    return float(np.abs(out).max())


@pytest.fixture
def audio():
    e = eng.AudioEngine()
    e.buses = [_bus(e, "cable", "CABLE Input (VB-Audio Virtual Cable)"), _bus(e, "monitor", "Casque")]
    return e


def test_seulement_dans_le_casque(audio):
    e = audio
    for x in uisounds.build().values():
        e.play_ui(x, uisounds.gain_of(1.0))
        assert _render(e.buses[0]) == 0.0          # rien vers le chat vocal
        assert _render(e.buses[1]) > 0.01
    assert not np.abs(e.replay.snapshot(30)).any()   # ni dans le replay


def test_casque_regle_sur_le_cable_reste_muet(audio):
    audio.buses = [_bus(audio, "monitor", "CABLE Input (VB-Audio Virtual Cable)")]
    audio.play_ui(uisounds.build()["clic"])
    assert _render(audio.buses[0]) == 0.0


def test_tout_couper_et_volume_des_sons_n_y_touchent_pas(audio):
    audio.monitor_vol = 0.0
    audio.play_ui(uisounds.build()["tout-couper"])
    audio.stop_all()
    assert _render(audio.buses[1]) > 0.01


def test_sons_propres():
    sounds = uisounds.build()
    assert set(sounds) == set(uisounds.PRIORITY)
    for name, x in sounds.items():
        assert x.dtype == np.float32 and x.shape[1] == 2 and len(x) < uisounds.SR, name
        assert np.abs(x).max() * uisounds.gain_of(1.0) < 1.0, name
        assert np.abs(x[0]).max() < 1e-3 and np.abs(x[-1]).max() < 1e-3, name


@pytest.fixture
def ui():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    played = []
    fake = types.SimpleNamespace(last_play=0.0, play_ui=lambda arr, g: played.append(arr))
    before = uisounds._current
    u = uisounds.install(uisounds.UiSounds(fake))

    def names():
        app.processEvents(); time.sleep(0.005); app.processEvents()
        res = [next(k for k, v in u._sounds.items() if v is a) for a in played]
        played.clear()
        return res
    yield u, names
    uisounds._current = before


def test_un_seul_son_par_geste(ui):
    u, names = ui
    uisounds.play("clic"); uisounds.play("reussite"); uisounds.play("inter-on")
    assert names() == ["reussite"]
    uisounds.play("clic")
    u.engine.last_play = time.monotonic()           # le bouton a lancé un son
    assert names() == []


def test_coupes_par_le_reglage_et_pendant_la_capture(ui):
    u, names = ui
    uisounds.play("clic"); assert names() == ["clic"]
    uisounds.pause(True); uisounds.play("erreur"); assert names() == []
    uisounds.pause(False); u.enabled = False; uisounds.play("erreur"); assert names() == []


def test_boutons_et_interrupteurs(ui):
    from widgets import Button, Toggle
    u, names = ui
    Button("x").click(); assert names() == ["clic"]
    t = Toggle(False)
    t.click(); assert names() == ["inter-on"]
    t.click(); assert names() == ["inter-off"]
    t.setChecked(True); assert names() == []        # changé par le programme, pas par l'utilisateur
