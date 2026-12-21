# -*- coding: utf-8 -*-
"""Capture du son du PC, Discord Rich Presence, copie pour Discord, manette / MIDI, bilan partageable."""
import os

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


def test_pc_capture_buffers_and_trims():
    from pccapture import PcCapture, SR
    c = PcCapture(max_seconds=1)
    c.feed(np.zeros((SR // 10, 2), np.float32))                     # blanc au début
    c.feed(np.full((SR // 5, 1), 0.5, np.float32))                  # mono -> stéréo
    c.feed(np.zeros((SR // 2, 6), np.float32))                      # 5.1 -> 2 canaux, blanc à la fin
    c.feed(np.ones((SR, 2), np.float32))                            # au-delà de la limite d'1 s : coupé
    assert c.frames == SR and not c._go
    y = c.stop()
    assert y.ndim == 2 and y.shape[1] == 2
    # le blanc du début est retiré (on garde 50 ms avant le son), la fin est le dernier bloc tronqué
    assert abs(len(y) / SR - 0.95) < 0.01
    assert float(np.abs(y).max()) == 1.0


def test_discord_presence_frames():
    import discord_rpc as d
    raw = d.pack(d.OP_FRAME, {"cmd": "SET_ACTIVITY", "x": "é"})
    assert d.unpack(raw) == (d.OP_FRAME, {"cmd": "SET_ACTIVITY", "x": "é"})
    a = d.build_activity("D" * 200, "3 sons joués", 1700000000.4, "Télécharger Boomsy — un libellé bien trop long")
    assert len(a["details"]) == 128 and a["state"] == "3 sons joués"
    assert a["timestamps"]["start"] == 1700000000
    assert len(a["buttons"][0]["label"]) <= 32 and a["buttons"][0]["url"].startswith("https://github.com/")
    p = d.Presence(client_id="")
    assert not p.supported
    p.set_enabled(True)
    assert not p.enabled                     # sans identifiant d'application : rien ne démarre


def test_gamepad_and_midi_events():
    import padinput as pi
    assert pi.pressed_buttons(0, 0x1000 | 0x0100) == ["A", "LB"]
    assert pi.pressed_buttons(0x1000, 0x1000) == []
    assert pi.pressed_buttons(0, 0, 0, 200, 250, 255) == ["LT"]
    assert pi.midi_event(0x90 | (36 << 8) | (100 << 16)) == "midi:note:36"
    assert pi.midi_event(0x90 | (36 << 8)) is None                  # note on vélocité 0 = relâchement
    assert pi.midi_event(0x80 | (36 << 8) | (64 << 16)) is None
    st = {}
    assert pi.midi_event(0xB0 | (20 << 8) | (127 << 16), st) == "midi:cc:20"
    assert pi.midi_event(0xB0 | (20 << 8) | (127 << 16), st) is None
    assert pi.midi_event(0xB0 | (20 << 8), st) is None
    assert pi.midi_event(0xB0 | (20 << 8) | (127 << 16), st) == "midi:cc:20"
    assert "C2" in pi.describe("midi:note:36") and "A" in pi.describe("pad:A")


def test_pad_binding_plays_sound(qapp):
    w = _window()
    played = []
    w.play_fav = lambda fav, preview=False: played.append(fav["name"])
    w.ui = lambda fn: fn()
    w.cfg["favorites"] = [{"id": "a", "name": "Bruh", "pad_bind": "pad:A"}, {"id": "b", "name": "Boom", "pad_bind": "midi:note:36"}]
    w._on_pad_input("midi:note:36")
    w._on_pad_input("pad:B")
    assert played == ["Boom"]
    assert not w.pad_input._threads          # aucun son associé au démarrage : rien ne tourne en fond


def test_copy_for_discord_puts_mp3_on_clipboard(qapp, tmp_path):
    import soundfile as sf
    from PySide6.QtWidgets import QApplication
    w = _window()
    w.bg = lambda fn, *a, **k: fn(*a, **k)
    w.ui = lambda fn: fn()
    src = tmp_path / "s.wav"
    t = np.linspace(0, 1, 48000, endpoint=False)
    sf.write(str(src), (0.3 * np.sin(2 * np.pi * 300 * t)).astype(np.float32), 48000)
    fav = {"id": "z", "name": "Vine: boom?", "file": str(src), "trim": [0.2, 0.8], "edits": {"speed": 2.0}}
    w.copy_for_discord(fav)
    urls = QApplication.clipboard().mimeData().urls()
    assert len(urls) == 1
    out = urls[0].toLocalFile()
    assert out.endswith("Vine boom.mp3") and os.path.getsize(out) > 500
    # vide le presse-papiers : sinon Qt détruit ces données pendant l'arrêt de Python (plantage, code 1 sous Windows)
    QApplication.clipboard().clear()


def test_recap_image_and_record_dialog(qapp):
    import profiles
    from ui_tools import RecordDialog
    w = _window()
    favs = [{"id": str(i), "name": f"Son {i}", "plays": i * 3, "folder": "Memes", "file": f"/x/voix_{i}.wav"} for i in range(5)]
    st = profiles.recap_stats(favs)
    assert st["total"] == 30 and [f["name"] for f in st["top"]] == ["Son 4", "Son 3", "Son 2"]
    assert st["folder"] == "Memes" and st["made"] == 5
    img = profiles.render_recap(favs, w.fav_colors)
    assert (img.width(), img.height()) == (1200, 675)
    assert not profiles.render_recap([], w.fav_colors).isNull()
    d = RecordDialog(w, 1)
    assert d.pc and not d.fx_t.isVisible()
    d.src.setIndex(0, emit=True)
    assert not d.pc
    d.reject()


def test_update_notes_follow_app_language():
    import importlib.util, pathlib, updater
    root = pathlib.Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location("release_notes", root / "ci" / "release-notes.py")
    rn = importlib.util.module_from_spec(spec); spec.loader.exec_module(rn)
    body = rn.build("4.3.0")
    en, fr = updater.notes_for(body, "en"), updater.notes_for(body, "fr")
    assert en.startswith("### New setup") and "Capturer" not in en and "<details>" not in en
    assert fr.startswith("### Nouveau setup") and "Capture PC sound" not in fr and "</details>" not in fr
    assert updater.notes_for("- old notes", "fr") == "- old notes"     # anciennes Releases : inchangées
