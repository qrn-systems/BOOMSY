# -*- coding: utf-8 -*-
"""Accès rapide : palette Ctrl+K, mini-lecteur, roue de sons."""
import pytest


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_match_score():
    import quick
    assert quick.match_score("vine", "Vine boom") is not None
    assert quick.match_score("boom vine", "Vine boom") is not None     # ordre des mots libre
    assert quick.match_score("demon", "Démon") is not None              # accents ignorés
    assert quick.match_score("xyz", "Vine boom") is None
    assert quick.match_score("bo", "Vine boom") < quick.match_score("oo", "Vine boom")   # début de mot d'abord


def test_wheel_slot():
    import quick
    assert quick.wheel_slot(0, 0) is None            # zone morte au centre
    assert quick.wheel_slot(0, -100) == 0            # en haut
    assert quick.wheel_slot(100, 0) == 2             # à droite
    assert quick.wheel_slot(0, 100) == 4             # en bas
    assert quick.wheel_slot(-100, 0) == 6            # à gauche
    assert quick.wheel_slot(70, -70) == 1            # en haut à droite


def _window():
    import main
    w = main.MainWindow(deferred=True)
    w._save_timer.stop()
    w.cfg["favorites"] = [{"id": f"s{i}", "name": n, "file": None, "url": None, "folder": "Général",
                           "hotkey": None, "gain": 1.0, "pinned": i == 2}
                          for i, n in enumerate(["Bruh", "Vine boom", "Airhorn", "Sad violin"])]
    w.refresh_board()
    return w


def test_palette_runs_a_command(qapp):
    import quick
    w = _window()
    played = []
    w.play_fav = lambda f, preview=False: played.append(f["id"])
    cmds = quick.build_commands(w)
    hits = quick.filter_commands(cmds, "vine")
    assert hits and hits[0].title == "Vine boom"
    hits[0].run()
    assert played == ["s1"]
    assert any(c.kind == quick._("Voix") for c in quick.filter_commands(cmds, "robot"))
    w.palette.open()
    w.palette.q.setText(quick._("Réglages"))
    assert w.palette.list.count() >= 1
    w.palette.hide(); w.close()


def test_mini_player_and_wheel_order(qapp):
    w = _window()
    w.cfg["favorites"][3]["last_played"] = 5.0
    w.mini.toggle()
    assert [f["id"] for f in w.mini.favs()][:2] == ["s2", "s3"]       # épinglés, puis récents
    w.mini.q.setText("bruh")
    assert [f["id"] for f in w.mini.favs()] == ["s0"]
    w.mini.hide()
    assert w.wheel.wheel_favs()[0]["id"] == "s2"
    w.close()
