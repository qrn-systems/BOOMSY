# -*- coding: utf-8 -*-
"""Board : modes de lecture, fondus, apparence des sons, rangement par glisser, épinglés et récents."""
import os
import types

import numpy as np
import pytest

SR = 48000


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _tone(seconds=0.1):
    t = np.arange(int(seconds * SR)) / SR
    x = (0.5 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    return np.stack([x, x], 1)


def _fake_engine():
    import engine
    e = engine.AudioEngine()
    bus = types.SimpleNamespace(kind="cable", voices=[])
    e.buses = [bus]
    return e, bus


def _render(bus, frames):
    out = np.zeros((frames, 2), np.float32)
    bus.voices = [v for v in bus.voices if v.mix_into(out, frames)]
    return out


def test_loop_keeps_playing_and_wraps():
    e, bus = _fake_engine()
    snd = _tone(0.01)                       # 480 trames
    e.play_array(snd, 1.0, "a", loop=True)
    out = _render(bus, 2000)               # plus de 4 fois la longueur du son
    assert len(bus.voices) == 1
    assert np.allclose(out[480:960], snd)
    assert e.playing()["a"][1] is None      # pas de temps restant pour une boucle


def test_sound_ends_without_loop():
    e, bus = _fake_engine()
    e.play_array(_tone(0.01), 1.0, "a")
    _render(bus, 2000)
    assert bus.voices == []


def test_stop_fades_out_instead_of_cutting():
    import engine
    e, bus = _fake_engine()
    e.play_array(np.ones((SR, 2), np.float32), 1.0, "a")
    _render(bus, 480)
    e.stop_key("a")
    assert "a" not in e.playing()            # un son qui s'éteint n'est plus « en cours »
    out = _render(bus, engine.FADE_OUT + 480)
    assert out[0, 0] > 0.9 and out[engine.FADE_OUT // 2, 0] < 0.6
    assert np.all(out[engine.FADE_OUT:] == 0)
    assert bus.voices == []


def test_play_modes():
    e, bus = _fake_engine()
    long_ = np.ones((SR, 2), np.float32)
    e.play_array(long_, 1.0, "a")
    e.play_array(long_, 1.0, "a")                       # restart : l'ancien s'éteint
    assert [v.stopping for v in bus.voices] == [True, False]
    bus.voices = []
    e.play_array(long_, 1.0, "a", mode="overlap")
    e.play_array(long_, 1.0, "a", mode="overlap")       # overlap : les deux jouent
    assert [v.stopping for v in bus.voices] == [False, False]
    e.play_array(long_, 1.0, "b", mode="solo")          # solo : tous les autres s'éteignent
    assert [v.stopping for v in bus.voices] == [True, True, False]
    assert list(e.playing()) == ["b"]


def test_look_survives_export_import(tmp_path):
    import soundfile as sf
    import boomsyfile
    wav = tmp_path / "a.wav"
    sf.write(str(wav), _tone(0.1), SR)
    favs = [{"name": "A", "file": str(wav), "emoji": "🔥", "color": 3, "mode": "solo", "loop": True}]
    board = tmp_path / "b.boomsy"
    boomsyfile.export_board(str(board), favs, "test")
    dst = tmp_path / "dst"; dst.mkdir()
    new, _ = boomsyfile.import_board(str(board), str(dst), [])
    assert (new[0]["emoji"], new[0]["color"], new[0]["mode"], new[0]["loop"]) == ("🔥", 3, "solo", True)


def test_clean_look_rejects_bad_values():
    import boomsyfile
    import widgets
    assert boomsyfile.N_COLORS == len(widgets.PAD_GRADIENTS)
    f = boomsyfile.clean_look({"emoji": 42, "color": 99, "mode": "boom", "loop": "yes"})
    assert f == {"emoji": None, "color": None, "mode": "restart", "loop": False}


def _window(qapp, n=4):
    import main
    w = main.MainWindow(deferred=True)
    w._save_timer.stop()
    w.cfg["favorites"] = [{"id": f"s{i}", "name": f"Son {i}", "file": None, "url": None, "folder": "Général",
                           "hotkey": None, "gain": 1.0} for i in range(n)]
    w.cfg["current_folder"] = "__all__"
    w.refresh_board()
    return w


def _ids(w):
    return [f["id"] for f in w.cfg["favorites"]]


def test_drag_to_reorder(qapp):
    w = _window(qapp)
    w.reorder_fav("s0", 3)                  # avant le 4e
    assert _ids(w) == ["s1", "s2", "s0", "s3"]
    w.reorder_fav("s3", 0)
    assert _ids(w) == ["s3", "s1", "s2", "s0"]
    w.reorder_fav("s3", 4)                  # tout à la fin
    assert _ids(w) == ["s1", "s2", "s0", "s3"]
    w.reorder_fav("s2", 2)                  # même place : rien ne bouge
    assert _ids(w) == ["s1", "s2", "s0", "s3"]
    w.close()


def test_pinned_and_recent_views(qapp):
    w = _window(qapp)
    w.set_pinned("s2", True)
    w.set_folder("__pinned__")
    assert [f["id"] for f in w.visible_favs()] == ["s2"]
    for fid, t in (("s1", 10.0), ("s3", 30.0), ("s0", 20.0)):
        w.cfg["favorites"][w.fav_index(fid)]["last_played"] = t
    w.set_folder("__recent__")
    assert [f["id"] for f in w.visible_favs()] == ["s3", "s0", "s1"]
    assert set(w.board_pads) == {"s3", "s0", "s1"}
    w.close()


def test_config_keeps_new_fields(qapp):
    import main
    cfg = {k: v for k, v in main.DEFAULT_CFG.items()}
    cfg["pad_size"] = "énorme"
    cfg["favorites"] = [{"name": "x", "pinned": "oui", "plays": "abc", "last_played": True, "emoji": "😂", "color": 2}]
    main._sanitize_config(cfg)
    f = cfg["favorites"][0]
    assert cfg["pad_size"] == "m"
    assert (f["pinned"], f["plays"], f["last_played"], f["emoji"], f["color"]) == (False, 0, 0.0, "😂", 2)
