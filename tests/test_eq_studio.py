# -*- coding: utf-8 -*-
"""Égaliseur du micro, dossiers de presets, éditeur animé, enregistreur en direct."""
import numpy as np
import pytest


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_mic_eq_curve_and_processing():
    import dsp
    eq = dsp.mic_eq_preset("Plat")
    f = np.array([30.0, 1000.0, 10000.0])
    assert np.allclose(dsp.mic_eq_curve(eq, f), 0, atol=1e-6)
    eq["bands"][0]["g"] = 6.0; eq["on"] = True
    c = dsp.mic_eq_curve(eq, f)
    assert c[0] > 4 and abs(c[2]) < 0.5
    bad = dsp.clean_mic_eq({"on": 1, "hp": "x", "bands": [{"f": 1e9, "g": 99}]})
    assert bad["bands"][0]["f"] == dsp.MIC_EQ_BANDS[0][4] and bad["bands"][0]["g"] == 15.0
    if dsp.pb is None:
        return
    m = dsp.MicEQ()
    x = (np.sin(2 * np.pi * 80 * np.arange(4800) / dsp.SR) * 0.1).astype(np.float32)
    assert np.allclose(m.process(x), x)                  # désactivé : rien ne change
    m.set_params(eq)
    y = np.concatenate([m.process(x[i:i + 480]) for i in range(0, len(x), 480)])
    assert np.abs(y[2400:]).max() > np.abs(x[2400:]).max() * 1.4


def _window():
    import main
    w = main.MainWindow(deferred=True)
    w._save_timer.stop()
    return w


def test_preset_folders(qapp):
    w = _window()
    w.cfg["preset_folders"] = [{"name": "Trolls", "presets": ["Démon", "Inconnu"], "open": True}]
    w.refresh_presets()
    assert w._preset_folders()[0]["presets"] == ["Démon"]
    w.move_preset_to_folder("Robot", "Trolls")
    assert w.cfg["preset_folders"][0]["presets"] == ["Démon", "Robot"]
    w.move_preset_to_folder("Robot", None)
    assert w.cfg["preset_folders"][0]["presets"] == ["Démon"]
    w.delete_preset_folder("Trolls")
    assert w.cfg["preset_folders"] == []
    w.close()


def test_equalizer_dialog_live_and_cancel(qapp):
    import eq as eq_mod
    w = _window()
    d = eq_mod.EqualizerDialog(w)
    d.apply_preset("Voix claire")
    assert w.engine.mic_eq.params["preset"] == "Voix claire" and w.engine.mic_eq.params["on"]
    d.reject()                                           # annuler : on revient au réglage d'avant
    assert w.engine.mic_eq.params["on"] is False
    d = eq_mod.EqualizerDialog(w)
    d.sliders[0].setValue(5.0)
    d.accept()
    assert w.cfg["mic_eq"]["bands"][0]["g"] == 5.0 and w.cfg["mic_eq"]["on"]
    assert w.eq_btn.text() in ("Égaliseur · activé", "Equalizer · on")
    w.close()


def test_waveform_edits_and_live(qapp):
    from ui_tools import Waveform
    wf = Waveform(np.ones(48000, np.float32), result_lane=True)
    wf.set_edits(0.25, 0.0, 1.0, False, animate=False)
    assert wf._gain_at(0.0) == 0.0 and wf._gain_at(0.5) == 1.0
    # à l'envers : le fondu d'entrée est au début du résultat, donc à la fin de l'original
    wf.set_edits(0.25, 0.0, 2.0, True, animate=False)
    assert wf.shown["flip"] == -1.0 and wf.shown["speed"] == 2.0
    assert wf._gain_at(1.0) == 0.0 and wf._gain_at(0.0) == 1.0 and 0 < wf._gain_at(0.8) < 1
    wf.resize(600, 260); wf.grab()                       # dessin sans erreur
    wf.set_live([0.1, 0.5, 0.9]); wf.grab()
    assert wf.live == [0.1, 0.5, 0.9]


def test_remote_ip_rank_and_self_test():
    import remote
    assert remote._ip_rank("192.168.1.20") < remote._ip_rank("10.8.0.2") < remote._ip_rank("26.10.0.1")
    assert remote._ip_rank("127.0.0.1") == 99 and remote.lan_ips()
    acts = type("A", (), {"state": lambda self: {"sounds": []}})()
    srv = remote.RemoteServer(acts, "tok", port=0, host="127.0.0.1")
    srv.start()
    try:
        srv.port = srv.httpd.server_address[1]
        assert srv.self_test()
    finally:
        srv.stop()
    assert not srv.self_test(timeout=0.5)             # serveur arrêté : pas de réponse


def test_setup_language_choice():
    import i18n
    # nouveau choix dans le setup : il l'emporte sur l'ancien réglage
    assert i18n._pick_lang({"lang": "fr"}, "en", "fr") == "en"
    # même setup déjà vu : le choix fait ensuite dans les Réglages reste
    assert i18n._pick_lang({"lang": "fr", "setup_lang": "en"}, "en", "en") == "fr"
    # pas de setup : réglage puis langue de Windows
    assert i18n._pick_lang({}, None, "en") == "en"
    assert i18n._pick_lang({"lang": "fr"}, None, "en") == "fr"
    assert i18n._pick_lang({}, "en", "fr") == "en"


def test_export_mp3(tmp_path):
    import numpy as np
    from engine import export_mp3, render_sound, SR
    t = np.linspace(0, 2, 2 * SR, endpoint=False)
    arr = np.repeat((0.5 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)[:, None], 2, axis=1)
    # découpe 0,5 → 1,5 s, vitesse x2 : 0,5 s de son
    x = render_sound(arr, (0.5, 1.5), {"speed": 2.0, "fade_out": 0.1}, gain=3.0)
    assert abs(len(x) / SR - 0.5) < 0.02
    assert float(np.abs(x).max()) <= 0.99 + 1e-6
    p = tmp_path / "son.mp3"
    dur = export_mp3(str(p), arr, (0.5, 1.5), {"speed": 2.0})
    assert p.exists() and p.stat().st_size > 1000
    import soundfile as sf
    info = sf.info(str(p))
    assert abs(info.frames / info.samplerate - dur) < 0.1
