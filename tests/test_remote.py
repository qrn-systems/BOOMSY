# -*- coding: utf-8 -*-
"""Télécommande (API locale), replay des 30 dernières secondes et combos."""
import json
import os
import socket
import urllib.request
import urllib.error

import numpy as np
import pytest

SR = 48000


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close()
    return p


def test_replay_buffer_keeps_the_last_seconds():
    import engine
    rb = engine.ReplayBuffer(seconds=1)
    for i in range(30):                       # 30 blocs de 100 ms = 3 s, il n'en reste qu'1 s
        rb.write(np.full((4800, 2), i, np.float32))
    snap = rb.snapshot()
    assert snap.shape == (SR, 2)
    assert snap[0, 0] == 20 and snap[-1, 0] == 29
    assert rb.snapshot(0.1)[:, 0].tolist() == [29.0] * 4800


def test_remote_server_needs_the_token():
    import remote
    calls = []

    class A:
        def state(self): return {"sounds": [], "playing": {}}
        def play(self, i): calls.append(i); return True
        def stop(self): calls.append("stop")
        def random(self): pass
        def preset(self, n): return False
        def mic(self): return True
        def combo(self, c): return False
    port = _free_port()
    srv = remote.RemoteServer(A(), "secret-token-123", port, host="127.0.0.1")
    srv.start()
    try:
        base = f"http://127.0.0.1:{port}"
        with pytest.raises(urllib.error.HTTPError) as ex:
            urllib.request.urlopen(base + "/api/play?id=a&t=wrong")
        assert ex.value.code == 403
        r = json.load(urllib.request.urlopen(base + "/api/play?id=a&t=secret-token-123"))
        assert r["ok"] and calls == ["a"]
        page = urllib.request.urlopen(base + "/?t=secret-token-123").read().decode()
        assert "Boomsy" in page and "/api/state" in page
        assert srv.url().startswith(f"http://127.0.0.1:{port}/?t=")
    finally:
        srv.stop()


def test_clean_combo():
    import combos
    c = combos.clean_combo({"name": "x" * 80, "steps": [{"type": "wait", "s": 999}, {"type": "boom"},
                                                        {"type": "sound", "id": 3}, {"type": "mute", "s": "2"}]})
    assert len(c["name"]) == 40
    assert c["steps"] == [{"type": "wait", "s": combos.MAX_WAIT}, {"type": "mute", "s": 2.0}]
    assert combos.clean_combo("nope") is None


def _window():
    import main
    w = main.MainWindow(deferred=True)
    w._save_timer.stop()
    w.cfg["favorites"] = [{"id": "s0", "name": "Rire", "file": None, "url": None, "folder": "Général",
                           "hotkey": None, "gain": 1.0}]
    return w


def test_combo_runs_steps_in_order(qapp):
    from PySide6.QtTest import QTest
    w = _window()
    done = []
    w.play_fav = lambda f, preview=False: done.append(("son", f["id"]))
    w._hotkey_preset = lambda n: done.append(("voix", n))

    def toggle():
        w.engine.mic_on = not w.engine.mic_on
        done.append(("micro", w.engine.mic_on))
    w.toggle_mic = toggle
    w.engine.mic_on = True
    w.combo_runner.run({"id": "c", "steps": [{"type": "preset", "name": "Démon"}, {"type": "wait", "s": 0.1},
                                             {"type": "sound", "id": "s0"}, {"type": "mute", "s": 0.1}]})
    for _i in range(100):
        if len(done) == 4:
            break
        QTest.qWait(20)
    assert done == [("voix", "Démon"), ("son", "s0"), ("micro", False), ("micro", True)]
    w.close()


def test_save_replay_adds_a_sound(qapp):
    w = _window()
    assert w.save_replay() is None             # rien n'est passé : pas de son vide
    t = np.arange(SR) / SR
    x = (0.3 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    w.engine.replay.write(np.stack([x, x], 1))
    path = w.save_replay()
    assert path and os.path.exists(path)
    assert w.cfg["favorites"][-1]["file"] and w.cfg["favorites"][-1]["folder"] == main_replays()
    w.close()


def main_replays():
    import main
    return main._("Replays")


def test_remote_state_and_actions(qapp):
    w = _window()
    st = w.remote_state()
    assert st["sounds"][0]["id"] == "s0" and "presets" in st
    played = []
    w.click_fav = lambda f: played.append(f["id"])
    a = w._remote_actions()
    assert a.play("s0") and played == ["s0"]
    assert not a.play("inconnu")
    w.close()
