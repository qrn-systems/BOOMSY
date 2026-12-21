# -*- coding: utf-8 -*-
"""Tests de fumée : tout ce qui se vérifie sans carte son, sans Discord et sans VB-Cable.

    pip install pytest
    python -m pytest tests

BOOMSY_REQUIRE_RNNOISE=1 fait échouer les tests RNNoise au lieu de les ignorer
quand rnnoise.dll / librnnoise.so est absent (utilisé par la CI).
"""
import importlib
import os
import sys
import zipfile

import numpy as np
import pytest

MODULES = ["paths", "i18n", "i18n_en", "theme", "notify", "tour", "eq", "dsp", "denoise", "engine", "myinstants", "boomsyfile", "backup",
           "tts", "updater", "vbcable", "widgets", "splash", "ui_tools", "setup_wizard", "quick", "combos", "remote", "browserlink", "profiles", "packs", "main"]


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("name", MODULES)
def test_import(name, qapp):
    importlib.import_module(name)


def _noise(seconds=0.5, sr=48000):
    rng = np.random.default_rng(0)
    t = np.arange(int(seconds * sr)) / sr
    return (0.3 * np.sin(2 * np.pi * 220 * t) + 0.05 * rng.standard_normal(t.size)).astype(np.float32)


def test_every_preset_renders():
    import dsp
    x = _noise()
    for name in dsp.PRESETS:
        y = dsp.render(x, dsp.merged_preset(name), tail=0.2)
        assert y.dtype == np.float32, name
        assert y.size > 0, name
        assert np.all(np.isfinite(y)), name


def test_realtime_chain_keeps_block_size():
    import dsp
    fx = dsp.VoiceFX()
    fx.set_params(dsp.merged_preset("Robot" if "Robot" in dsp.PRESETS else "Naturelle"))
    x = _noise(0.2)
    for i in range(0, x.size - 480, 480):
        y = fx.process(x[i:i + 480])
        assert y.shape == (480,)
        assert np.all(np.isfinite(y))


def _require_rnnoise():
    import denoise
    if denoise.available():
        return denoise
    msg = f"bibliothèque RNNoise absente ({denoise._lib_path()}) : lance app/get_rnnoise.py"
    if os.environ.get("BOOMSY_REQUIRE_RNNOISE"):
        pytest.fail(msg)
    pytest.skip(msg)


def test_rnnoise_denoiser():
    denoise = _require_rnnoise()
    d = denoise.Denoiser()
    x = _noise(0.5)
    out = np.concatenate([d.process(x[i:i + 480]) for i in range(0, x.size, 480)])
    assert out.shape == x.shape
    assert np.all(np.isfinite(out))
    assert 0.0 <= d.vad <= 1.0


def test_board_export_import_roundtrip(tmp_path):
    import soundfile as sf
    import boomsyfile
    src = tmp_path / "src"
    src.mkdir()
    wav = src / "bruit.wav"
    sf.write(str(wav), _noise(0.2), 48000)
    favs = [{"name": "Bruit", "file": str(wav), "folder": "Memes", "gain": 1.5, "trim": [0.0, 0.1]}]
    board = tmp_path / "test.boomsy"
    assert boomsyfile.export_board(str(board), favs, "test") == 1
    assert "board.json" in zipfile.ZipFile(board).namelist()
    dst = tmp_path / "dst"
    dst.mkdir()
    new, skipped = boomsyfile.import_board(str(board), str(dst), [])
    assert skipped == 0 and len(new) == 1
    assert new[0]["name"] == "Bruit" and new[0]["folder"] == "Memes"
    assert os.path.exists(new[0]["file"])
    # le même son déjà présent est ignoré
    again, skipped = boomsyfile.import_board(str(board), str(dst), new)
    assert again == [] and skipped == 1


@pytest.mark.skipif(sys.platform != "win32", reason="texte → voix : Windows uniquement (SAPI)")
def test_tts_windows():
    import tts
    voices = tts.list_voices()
    if not voices:
        pytest.skip("aucune voix SAPI installée sur cette machine")
    path = tts.synthesize("Bonjour, ceci est un test de Boomsy.")
    assert os.path.getsize(path) > 1000
