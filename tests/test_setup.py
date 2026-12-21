# -*- coding: utf-8 -*-
"""Assistant de configuration : détection du carillon de test et test « mes amis m'entendent ? »."""
import threading
import time
import types

import numpy as np
import pytest

SR = 48000


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_tone_level_finds_the_chime_not_noise():
    import engine
    e = engine.AudioEngine()
    chime = e.test_chime()[:, 0] * 0.3
    rng = np.random.default_rng(1)
    noise = 0.05 * rng.standard_normal(SR).astype(np.float32)
    assert engine.tone_level(chime + noise[:len(chime)], e.TEST_FREQS) > 0.05
    assert engine.tone_level(noise, e.TEST_FREQS) < 0.02
    assert engine.tone_level(np.zeros(10), e.TEST_FREQS) == 0.0


def test_cable_record_name():
    import engine
    ins = ["Microphone (Realtek(R) Audio)", "CABLE Output (VB-Audio Virtual Cable)"]
    assert engine.cable_record_name("CABLE Input (VB-Audio Virtual Cable)", ins) == ins[1]
    assert engine.cable_record_name("CABLE Input (VB-Audio Virtual C", ins) == ins[1]   # nom MME tronqué
    assert engine.cable_record_name("Voicemeeter Input", ins[:1]) is None
    assert engine.cable_record_name(None, ins) is None


def test_judge_test():
    import setup_wizard as sw
    assert sw.judge_test(0.1, 0.001, 0.6)[0]
    assert not sw.judge_test(0.1, 0.05, 0.6)[0]       # noyé dans le bruit
    ok, msg = sw.judge_test(0.0, 0.0, 0.0)
    assert not ok and msg != sw.judge_test(0.0, 0.0, 0.6)[1]   # message « volume à zéro »


class _LoopbackCable:
    """Faux VB-Cable : ce que la sortie « cable » joue ressort à l'entrée « CABLE Output »."""

    def __init__(self, e, broken=False):
        self.e, self.broken = e, broken
        self.bus = types.SimpleNamespace(kind="cable", voices=[], device_name="CABLE Input (VB-Audio Virtual Cable)",
                                         device_sr=SR)
        e.buses = [self.bus]
        self.stop_evt = threading.Event()

    def open_stream(self, cls, device, channels, cb, latency=0.04):
        cable = self

        class S:
            def __init__(self):
                self.t = threading.Thread(target=self.run, daemon=True); self.t.start()

            def run(self):
                while not cable.stop_evt.is_set():
                    out = np.zeros((480, 2), np.float32)
                    with cable.e.lock:
                        cable.bus.voices = [v for v in cable.bus.voices if v.mix_into(out, 480)]
                    out *= cable.e.sound_vol
                    if cable.broken:
                        out[:] = 0
                    cb(out[:, :1].copy(), 480, None, None)
                    time.sleep(0.002)

            def stop(self):
                cable.stop_evt.set(); self.t.join(1)

            def close(self):
                pass
        return S()


@pytest.mark.parametrize("broken", [False, True])
def test_cable_loopback(monkeypatch, broken):
    import engine
    import setup_wizard as sw
    e = engine.AudioEngine()
    fake = _LoopbackCable(e, broken)
    monkeypatch.setattr(engine, "open_stream", fake.open_stream)
    monkeypatch.setattr(engine, "candidates", lambda name, kind: [7])
    monkeypatch.setattr(engine, "sd", types.SimpleNamespace(InputStream=object))
    level, noise = e.cable_loopback_test("CABLE Output (VB-Audio Virtual Cable)", seconds=0.6)
    assert sw.judge_test(level, noise, e.sound_vol)[0] is (not broken)


def test_wizard_opens_on_each_step(qapp):
    import main
    w = main.MainWindow(deferred=True)
    w._save_timer.stop()
    d = w.open_setup(0)
    for i in range(4):
        d.show_step(i)
        assert d.stack.currentIndex() == i
    d.run_test()                     # pas de câble ici : message clair, pas d'exception
    assert not d.test_status.isHidden()
    d.close(); w.close()
