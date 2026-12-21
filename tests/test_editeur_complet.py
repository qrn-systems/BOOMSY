# -*- coding: utf-8 -*-
"""Éditeur de son : hauteur, volume / normalisation, effets, répétition, annuler / rétablir, zoom, variante."""
import numpy as np
import pytest


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _tone(sec=1.0, amp=0.3):
    from engine import SR
    t = np.linspace(0, sec, int(sec * SR), endpoint=False)
    return np.repeat((amp * np.sin(2 * np.pi * 220 * t)).astype(np.float32)[:, None], 2, axis=1)


def test_new_edits_render():
    import engine as e
    x = _tone()
    assert abs(len(e.apply_edits(x, {"pitch": -7})) - len(x)) < e.SR * 0.02          # même durée
    assert len(e.apply_edits(x, {"repeat": 3})) > 3 * len(x)
    st = e.apply_edits(x, {"repeat": "stutter"})
    assert len(x) < len(st) < 2 * len(x)
    for fx in e.EDIT_FX:
        y = e.apply_edits(x, {"fx": fx})
        assert y.ndim == 2 and y.shape[1] == 2 and np.isfinite(y).all()
        assert float(np.abs(y).max()) <= 0.99
    assert len(e.apply_edits(x, {"fx": "hall"})) > len(x) + e.SR      # la traîne de réverb est gardée
    assert abs(float(np.abs(e.apply_edits(x, {"fx": "earrape"})).max()) - 0.75) < 0.01
    n = e.apply_edits(x, {"normalize": True})
    assert abs(float(np.abs(n).max()) - e.NORMALIZE_PEAK) < 1e-3
    q = e.apply_edits(x, {"gain_db": -6})
    assert abs(float(np.abs(q).max()) / 0.3 - 10 ** (-6 / 20)) < 0.01


def test_clean_edits_new_keys():
    from boomsyfile import clean_edits
    ed = clean_edits({"pitch": 30, "gain_db": -3.04, "normalize": True, "fx": "hall", "repeat": "stutter"})
    assert ed == {"pitch": 12, "gain_db": -3.0, "normalize": True, "fx": "hall", "repeat": "stutter"}
    assert clean_edits({"pitch": 0, "gain_db": 0, "normalize": 1, "fx": "rm -rf", "repeat": 9}) is None


def _dialog(tmp_path):
    import soundfile as sf
    import main
    from ui_tools import TrimDialog
    w = main.MainWindow(deferred=True)
    w._save_timer.stop()
    f = tmp_path / "a.wav"
    sf.write(str(f), _tone(2.0)[:, 0], 48000)
    fav = {"id": "a", "name": "Bruh", "file": str(f), "hotkey": "f1", "plays": 4}
    w.cfg["favorites"] = [fav]
    return w, fav, TrimDialog(w, fav)


def test_editor_undo_redo_and_variant(qapp, tmp_path):
    w, fav, d = _dialog(tmp_path)
    d.pitch.setValue(5); d._push_state()
    d.sound_fx.setCurrentIndex(d.sound_fx.findData("echo")); d._push_state()
    d.repeat.setIndex(3, emit=True); d._push_state()
    assert d.edits() == {"pitch": 5, "fx": "echo", "repeat": 3}
    d.undo()
    assert d.edits() == {"pitch": 5, "fx": "echo"}
    d.undo(); d.undo()
    assert d.edits() is None and not d.b_undo.isEnabled()
    d.redo(); d.redo()
    assert d.edits() == {"pitch": 5, "fx": "echo"}
    d.save_as_new()
    favs = w.cfg["favorites"]
    assert len(favs) == 2 and favs[0] is fav and "edits" not in fav            # l'original ne bouge pas
    v = favs[1]
    assert v["edits"] == {"pitch": 5, "fx": "echo"} and v["id"] != "a"
    assert "hotkey" not in v and "plays" not in v and v["name"].startswith("Bruh")


def test_waveform_zoom(qapp, tmp_path):
    w, fav, d = _dialog(tmp_path)
    wv = d.wave
    wv.resize(800, 260)
    wv.set_view(0.25, 0.5)
    assert abs(wv.zoom - 4) < 1e-6
    for f in (0.3, 0.42):
        assert abs(wv._f(wv._x(f)) - f) < 1e-3
    wv.set_view(-1, 0.00001)                       # bornes et zoom maximum respectés
    assert wv.v0 == 0 and wv.v1 > 0
    wv.mouseDoubleClickEvent(None)
    assert (wv.v0, wv.v1) == (0.0, 1.0)
    d.reject()
