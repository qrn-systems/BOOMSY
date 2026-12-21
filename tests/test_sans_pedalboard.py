# -*- coding: utf-8 -*-
"""Remplacement de Pedalboard (GPL) : ces fonctions doivent marcher sans lui."""
import sys

import numpy as np
import pytest
import soundfile as sf


@pytest.fixture
def no_pedalboard(monkeypatch):
    monkeypatch.setitem(sys.modules, "pedalboard", None)
    monkeypatch.setitem(sys.modules, "pedalboard.io", None)


def _tone(sr, secs=1.0):
    t = np.arange(int(sr * secs)) / sr
    return np.stack([0.4 * np.sin(2 * np.pi * 440 * t), 0.3 * np.sin(2 * np.pi * 1000 * t)], 1).astype(np.float32)


def _peak_hz(x, sr):
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    return np.fft.rfftfreq(len(x), 1 / sr)[int(np.argmax(spec))]


def test_mp3_44k_decode_et_reechantillonne(tmp_path, no_pedalboard):
    import engine
    p = tmp_path / "s.mp3"
    sf.write(p, _tone(44100), 44100, format="MP3")
    x = engine.decode_file(str(p), normalize=False)
    assert x.dtype == np.float32 and x.shape[1] == 2
    assert abs(len(x) - engine.SR) < engine.SR * 0.02          # 1 s à 48 kHz, sans délai ajouté
    assert abs(_peak_hz(x[4800:4800 + 24000, 0], engine.SR) - 440) < 3
    assert abs(_peak_hz(x[4800:4800 + 24000, 1], engine.SR) - 1000) < 3


def test_reechantillonnage_sans_aliasing():
    import engine
    sr = 44100
    t = np.arange(sr) / sr
    x = (0.5 * np.sin(2 * np.pi * 23000 * t)).astype(np.float32)[:, None]
    y = engine.resample_hq(np.repeat(x, 2, 1), sr, 16000)                # 23 kHz doit disparaître à 16 kHz
    assert float(np.sqrt(np.mean(y ** 2))) < 1e-3


def test_export_mp3(tmp_path, no_pedalboard):
    import engine
    x = np.repeat(_tone(engine.SR)[:, :1], 2, 1)
    p = tmp_path / "out.mp3"
    dur = engine.export_mp3(str(p), x)
    y, sr = sf.read(p, always_2d=True)
    assert sr == engine.SR and y.shape[1] == 2 and abs(dur - 1.0) < 0.01
    assert abs(_peak_hz(y[4800:4800 + 24000, 0], sr) - 440) < 3


def _chunks(fx, x, sr, n=480):
    return np.concatenate([fx.process(x[:, i:i + n], sr, reset=False) for i in range(0, x.shape[1], n)], 1)


@pytest.mark.parametrize("make", [
    lambda a: a.HighpassFilter(300), lambda a: a.LowShelfFilter(110, 12, 0.7), lambda a: a.PeakFilter(1100, -6, 0.8),
    lambda a: a.Compressor(-20, 4, 5, 120), lambda a: a.Limiter(-1, 60), lambda a: a.NoiseGate(-40, 10, 1, 120),
    lambda a: a.Delay(0.05, 0.4, 0.4), lambda a: a.Chorus(1.2, 0.35, mix=0.5), lambda a: a.Reverb(0.8, 0.3, 0.4, 0.7),
])
def test_effets_par_blocs_identiques_au_traitement_entier(make):
    import audiofx as a
    sr = 48000
    rng = np.random.default_rng(0)
    x = (rng.standard_normal((2, sr)) * 0.3).astype(np.float32)
    whole = make(a)(x, sr)
    parts = _chunks(make(a), x, sr)
    assert whole.shape == x.shape and np.isfinite(whole).all()
    assert np.allclose(whole, parts, atol=1e-5)


def test_limiteur_et_filtres():
    import audiofx as a
    sr = 48000
    t = np.arange(sr) / sr
    loud = (1.5 * np.sin(2 * np.pi * 200 * t))[None, :].astype(np.float32)
    assert float(np.abs(a.Limiter(-1, 60)(loud, sr)).max()) <= 1.0
    low = (0.5 * np.sin(2 * np.pi * 50 * t))[None, :].astype(np.float32)
    y = a.HighpassFilter(1000)(low, sr)
    assert float(np.abs(y[:, sr // 2:]).max()) < 0.05
    tail = np.zeros((1, sr), np.float32); tail[0, 0] = 1.0
    r = a.Reverb(0.9, 0.2, 0.5, 0.0)(tail, sr)
    assert float(np.abs(r[0, sr // 2:]).max()) > 1e-4                 # la réverb sonne encore 0,5 s après


def test_hauteur_sans_changer_la_duree():
    import engine
    sr = engine.SR
    x = np.repeat(_tone(sr)[:, :1], 2, 1)
    y = engine.apply_pitch(x, 12)
    assert len(y) == len(x)
    assert abs(_peak_hz(y[4800:4800 + 24000, 0], sr) - 880) < 6
