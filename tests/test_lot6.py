# -*- coding: utf-8 -*-
"""Voix modernes de Windows, push-to-talk, réactions automatiques et packs communautaires."""
import json
import os
import types

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_winrt_rate_and_voices_off_windows():
    import tts
    assert tts.winrt_speaking_rate(0) == 1.0
    assert tts.winrt_speaking_rate(-10) == 0.5 and tts.winrt_speaking_rate(10) > 2.0
    assert tts.winrt_speaking_rate(30) == 3.0
    if os.name != "nt":
        assert tts.list_winrt_voices() == []


def test_ptt_gates_voice_only():
    import engine
    e = engine.AudioEngine()
    ring = types.SimpleNamespace(data=[])
    bus = types.SimpleNamespace(kind="cable", voices=[], voice_ring=types.SimpleNamespace(write=ring.data.append))
    e.buses = [bus]
    e.fx.enabled = False
    st = types.SimpleNamespace(input_overflow=False)
    block = np.full((480, 1), 0.3, np.float32)
    e.ptt, e.ptt_open = True, False
    e._mic_cb(block, 480, None, st)
    assert ring.data == []                      # touche relâchée : la voix ne part pas
    e.ptt_open = True
    e._mic_cb(block, 480, None, st)
    assert len(ring.data) == 1
    e.ptt = False; e.ptt_open = False
    e._mic_cb(block, 480, None, st)
    assert len(ring.data) == 2                  # push-to-talk désactivé : voix toujours ouverte


def test_packs_index_and_install():
    import packs
    with open(os.path.join(ROOT, "packs", "index.json"), encoding="utf-8") as f:
        idx = packs.parse_index(f.read())
    assert {p["id"] for p in idx} == {p["id"] for p in packs.BUNDLED}
    assert all(p["sounds"] and p.get("name_en") for p in idx)
    with pytest.raises(ValueError):
        packs.parse_index('{"packs": [{"id": "x", "name": "x", "sounds": []}]}')
    assert packs.clean_pack({"id": "a", "name": "A", "sounds": [{"query": " boom "}, 4]})["sounds"] == [
        {"name": "boom", "query": "boom"}]

    class Bad:
        text = "<html>"

        def raise_for_status(self):
            pass
    got, online = packs.fetch_index(lambda u: Bad())
    assert not online and len(got) == len(packs.BUNDLED)

    pack = {"sounds": [{"name": "A", "query": "a"}, {"name": "B", "query": "b"}, {"name": "C", "query": "c"},
                       {"name": "D", "query": "d"}]}
    results = {"a": [("A", "u1")], "b": [], "c": [("C", "known")], "d": [("D", "u4")]}

    def download(u):
        if u == "u4":
            raise OSError("réseau")
        return "/tmp/" + u
    added, failed = packs.install(pack, results.get, download, known_urls={"known"})
    assert added == [("A", "u1", "/tmp/u1")] and failed == ["B", "D"]


def _window():
    import main
    w = main.MainWindow(deferred=True)
    w._save_timer.stop()
    return w


def test_reactions_and_ptt_poll(qapp, tmp_path):
    w = _window()
    snd = tmp_path / "a.wav"
    snd.write_bytes(b"x")
    w.cfg["favorites"] = [{"id": "r1", "name": "Boom", "file": str(snd), "url": None, "folder": "Général",
                           "hotkey": None, "gain": 1.0}]
    w.refresh_board()
    played = []
    w._play_path = lambda path, name, **kw: played.append(name)
    assert w.reaction_boxes["mute"].count() == 2
    w.reaction_boxes["mute"].setCurrentIndex(1)
    assert w.cfg["reactions"]["mute"] == "r1"
    w.engine.mic_on = True
    w.toggle_mic()                               # coupe le micro -> réaction « mute »
    assert played == ["Boom"]
    w.toggle_mic()                               # aucune réaction pour « unmute »
    assert played == ["Boom"] and not w.play_reaction("game")

    w.cfg["hotkeys"]["ptt"] = "f13"
    w.register_hotkeys()
    w._ptt_poll(pressed=True)
    assert w.engine.ptt_open
    w._ptt_until = 0.0
    w._ptt_poll(pressed=False)
    assert not w.engine.ptt_open
    w.close()


def test_install_pack_adds_folder(qapp, monkeypatch):
    import main
    w = _window()
    w.cfg["favorites"] = []
    monkeypatch.setattr(main.mi, "search", lambda q, page=1: [(q, "https://x/" + q + ".mp3")])
    monkeypatch.setattr(main.mi, "download", lambda u, folder: "/tmp/" + os.path.basename(u))
    w.bg = lambda fn, *a: fn(*a)
    w.ui = lambda fn: fn()
    out = []
    pack = {"name": "Test pack", "sounds": [{"name": "A", "query": "a"}, {"name": "B", "query": "b"}]}
    w.install_pack(pack, done=lambda a, f: out.append((len(a), f)))
    assert out == [(2, [])]
    assert "Test pack" in w.cfg["folders"] and w.cfg["current_folder"] == "Test pack"
    assert [f["name"] for f in w.cfg["favorites"]] == ["A", "B"]
    w.close()


def test_toggle_stays_in_place(qapp):
    """L'animation de l'interrupteur ne doit pas déplacer le widget (bug : il sautait en haut à gauche)."""
    import time
    from PySide6.QtWidgets import QApplication, QWidget
    from widgets import Toggle
    host = QWidget(); host.resize(200, 100)
    t = Toggle(False, host); t.move(120, 40); host.show()
    t.click()
    # le runner Windows de la CI peut être lent : on attend la fin de l'animation (2 s max)
    end = time.monotonic() + 2.0
    while time.monotonic() < end and t.getPos() != 1.0:
        QApplication.processEvents()
        time.sleep(0.01)
    assert (t.x(), t.y()) == (120, 40) and t.getPos() == 1.0
    host.close()


def test_board_click_plays_sound(qapp, tmp_path):
    """Un clic sur un pad doit vraiment lancer le son (bug : MainWindow.bg refusait les options)."""
    import time
    import soundfile as sf
    import engine
    from PySide6.QtWidgets import QApplication
    w = _window()
    wav = tmp_path / "a.wav"
    sf.write(str(wav), np.zeros(4800, np.float32), 48000)
    fav = {"id": "p1", "name": "A", "file": str(wav), "url": None, "folder": "Général", "hotkey": None, "gain": 1.0}
    w.cfg["favorites"] = [fav]
    bus = types.SimpleNamespace(kind="cable", voices=[])
    w.engine.buses = [bus]
    w.click_fav(fav)
    end = time.monotonic() + 2
    while not bus.voices and time.monotonic() < end:
        QApplication.processEvents(); time.sleep(0.01)
    assert len(bus.voices) == 1
    w.engine.buses = []
    w.close()


def _wheel(widget, dy=-120):
    from PySide6.QtCore import QPointF, QPoint, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication
    pos = QPointF(widget.width() / 2, widget.height() / 2)
    ev = QWheelEvent(pos, widget.mapToGlobal(pos), QPoint(), QPoint(0, dy), Qt.NoButton, Qt.NoModifier,
                     Qt.NoScrollPhase, False)
    QApplication.sendEvent(widget, ev)


def test_wheel_scrolls_page_instead_of_changing_values(qapp):
    """Bug : faire défiler le Studio ou les Réglages tournait les boutons et changeait les listes survolées."""
    from PySide6.QtWidgets import QApplication, QScrollArea, QWidget, QVBoxLayout, QComboBox
    from widgets import Knob, install_wheel_guard
    install_wheel_guard(QApplication.instance())
    area = QScrollArea(); area.setWidgetResizable(True); area.resize(300, 200)
    inner = QWidget(); lay = QVBoxLayout(inner)
    combo = QComboBox(); combo.addItems(["a", "b", "c"])
    knob = Knob("x", 0, 100, 50)
    lay.addWidget(combo); lay.addWidget(knob); lay.addSpacing(2000)
    area.setWidget(inner); area.show()
    QApplication.processEvents()
    _wheel(combo)
    _wheel(knob)
    assert combo.currentIndex() == 0 and knob._value == 50
    assert area.verticalScrollBar().value() > 0     # la page a bien défilé
    area.close()


def test_wizard_steps_and_checkbox(qapp):
    import setup_wizard
    bar = setup_wizard.StepBar(["a", "b", "c", "d"])
    bar.set_index(3)
    assert 3 not in bar.done                          # l'étape du test n'est pas validée avant le test
    cb = setup_wizard.CheckBox(); cb.resize(22, 22)
    cb.click()
    assert cb.isChecked()
    img = cb.grab().toImage()
    assert img.pixelColor(9, 15).lightness() > 200    # la coche blanche est dessinée
