# -*- coding: utf-8 -*-
"""Studio et éditeur de son : retouches, profils par jeu, statistiques, mode simple."""
import numpy as np
import pytest

SR = 48000


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _ramp(n=SR):
    x = np.linspace(0, 1, n, dtype=np.float32)
    return np.stack([x, x], 1)


def test_apply_edits():
    import engine
    x = _ramp()
    assert engine.apply_edits(x, None) is x
    y = engine.apply_edits(x, {"speed": 2.0})
    assert abs(len(y) - SR // 2) <= 1                       # deux fois plus court
    y = engine.apply_edits(x, {"reverse": True})
    assert y[0, 0] == pytest.approx(1.0) and y[-1, 0] == pytest.approx(0.0)
    y = engine.apply_edits(np.ones((SR, 2), np.float32), {"fade_in": 0.5, "fade_out": 0.5})
    assert y[0, 0] == 0 and y[-1, 0] == 0 and y[SR // 2, 0] == pytest.approx(1.0, abs=0.01)
    y = engine.apply_edits(_ramp(SR // 2) * 0.3, {"voice": "Robot"})
    assert y.shape[1] == 2 and np.all(np.isfinite(y)) and np.abs(y).max() <= 1.0


def test_clean_edits():
    import boomsyfile
    assert boomsyfile.clean_edits({"speed": 1.0, "fade_in": 0}) is None
    assert boomsyfile.clean_edits({"speed": 3.3, "fade_out": 99, "reverse": "yes", "voice": "Démon"}) == \
        {"fade_out": 10.0, "speed": 2.0, "voice": "Démon"}   # vitesse ramenée à 2x maximum


def test_profiles():
    import profiles
    profs = [profiles.clean_profile(p) for p in ({"exe": "C:\\Games\\VALORANT.exe", "folder": "Rage"}, {"exe": ""}, 3)]
    assert profs[0] == {"exe": "valorant.exe", "folder": "Rage", "preset": None} and profs[1] is None and profs[2] is None
    assert profiles.pick_profile([profs[0]], "valorant.exe") is profs[0]
    assert profiles.pick_profile([profs[0]], "boomsy.exe") is None


def _window():
    import main
    w = main.MainWindow(deferred=True)
    w._save_timer.stop()
    w.cfg["folders"] = ["Général", "Rage"]
    w.cfg["favorites"] = [{"id": f"s{i}", "name": f"Son {i}", "file": None, "url": None, "folder": "Général",
                           "hotkey": None, "gain": 1.0, "plays": p} for i, p in enumerate([3, 0, 9])]
    w.refresh_board()
    return w


def test_game_profile_switches_folder_and_voice(qapp):
    w = _window()
    voices = []
    w._hotkey_preset = lambda n: voices.append(n)
    prof = w.add_game_profile("valorant.exe")
    prof.update(folder="Rage", preset="Démon")
    w._profile_tick("valorant.exe")
    assert w.cfg["current_folder"] == "Rage" and voices == ["Démon"]
    w._profile_tick("valorant.exe")                         # même jeu : rien de plus
    assert voices == ["Démon"]
    w.close()


def test_stats_and_studio_mode(qapp):
    import profiles
    w = _window()
    assert [f["id"] for f in profiles.top_sounds(w.cfg["favorites"])] == ["s2", "s0"]
    assert "Son 2" in profiles.share_text(w.cfg["favorites"]).splitlines()[1]
    d = profiles.StatsDialog(w); d.close()
    w.set_studio_simple(True)
    assert w.studio_advanced[0].isHidden() and w.cfg["studio_simple"]
    w.set_studio_simple(False)
    assert not w.studio_advanced[0].isHidden()
    w.close()
