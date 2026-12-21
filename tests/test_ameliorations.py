# -*- coding: utf-8 -*-
"""Vraies formes d'onde, volume en direct, annuler une suppression, clavier, aperçu au survol, visite guidée."""
import numpy as np
import pytest


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _window():
    import main
    w = main.MainWindow(deferred=True)
    w._save_timer.stop()
    return w


def test_peaks_and_levels():
    import engine
    e = engine.AudioEngine()
    sr = engine.SR
    x = np.zeros((sr, 2), np.float32)
    x[sr // 2:, :] = 0.5                                   # silence puis son fort
    e.load = lambda path: x
    pk = e.peaks("x", 10)
    assert len(pk) == 10 and pk[0] == 0.0 and pk[-1] == 1.0
    assert len(e.peaks("x", 10, trim=[0.5, None])) == 10
    e.buses = [type("B", (), {"voices": [engine.Voice(x, 1.0, 1, "k")]})()]
    e.buses[0].voices[0].pos = sr // 2 + 10
    assert e.levels()["k"] > 0.5
    e.buses[0].voices[0].pos = 0
    assert e.levels()["k"] == 0.0


def test_pad_uses_real_peaks(qapp):
    from widgets import Pad
    p = Pad("Bruh", ("#000", "#0af"))
    fake = p._bars(8)
    p.setPeaks([0.0, 1.0] * 4)
    assert p._bars(8) != fake and max(p._bars(8)) == 1.0


def test_undo_remove_and_keyboard(qapp, tmp_path):
    from PySide6.QtCore import Qt, QEvent
    from PySide6.QtGui import QKeyEvent
    w = _window()
    w.cfg["favorites"] = [{"id": f"f{i}", "name": f"S{i}", "file": None, "url": None, "folder": "Général",
                           "hotkey": None, "gain": 1.0} for i in range(3)]
    w.cfg["current_folder"] = "__all__"
    w.refresh_board()
    w.show()
    w.remove_fav(1)
    assert [f["id"] for f in w.cfg["favorites"]] == ["f0", "f2"]
    w.toastw._action[1]()                                  # « Annuler »
    assert [f["id"] for f in w.cfg["favorites"]] == ["f0", "f1", "f2"]
    w.go(0)
    key = lambda k: w._board_key(QKeyEvent(QEvent.KeyPress, k, Qt.NoModifier))
    assert key(Qt.Key_Right) and w._kb_sel == 0
    assert key(Qt.Key_Right) and w._kb_sel == 1
    assert w.board_grid.items[1].selected and not w.board_grid.items[0].selected
    clicked = []
    w.click_fav = lambda fav: clicked.append(fav["id"])
    assert key(Qt.Key_Return) and clicked == ["f1"]
    assert key(Qt.Key_Delete) and [f["id"] for f in w.cfg["favorites"]] == ["f0", "f2"]
    w.close()


def test_hover_preview_toggle_and_tour(qapp):
    w = _window()
    w.set_hover_preview(False)
    assert w.cfg["hover_preview"] is False
    w._result_hover("A", "http://x/a", True)
    assert not w._hover_timer.isActive()
    w.set_hover_preview(True)
    w._result_hover("A", "http://x/a", True)
    assert w._hover_timer.isActive()
    w._result_hover("A", "http://x/a", False)
    assert not w._hover_timer.isActive()
    w.show()
    w.cfg["tour_done"] = False
    w.start_tour()
    t = w._tour
    assert t is not None
    for _i in range(len(t.steps)):
        t._next()
    assert w._tour is None and w.cfg["tour_done"] is True
    w.close()
