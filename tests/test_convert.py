# -*- coding: utf-8 -*-
"""Convertisseur : formats, vidéo, annulation, page « Convertir » et demandes de l'extension."""
import os
import time

import numpy as np
import pytest
import soundfile as sf

import convert


def _tone(sr=48000, seconds=2.0, ch=2):
    t = np.arange(int(sr * seconds)) / sr
    return np.stack([0.4 * np.sin(2 * np.pi * 440 * t)] * ch, 1).astype(np.float32)


def _pitch(y, sr):
    """Fréquence dominante."""
    m = y.mean(axis=1)
    return np.argmax(np.abs(np.fft.rfft(m * np.hanning(len(m))))) * sr / len(m)


def _video(path, sound=True):
    """Petite vidéo MP4, avec ou sans piste son."""
    import av
    with av.open(str(path), "w", format="mp4") as c:
        v = c.add_stream("mpeg4", rate=10); v.width = v.height = 64; v.pix_fmt = "yuv420p"
        a = c.add_stream("aac", rate=44100, layout="stereo") if sound else None
        for i in range(20):
            c.mux(v.encode(av.VideoFrame.from_ndarray(np.full((64, 64, 3), i * 10, np.uint8), format="rgb24")))
        c.mux(v.encode(None))
        if a:
            f = av.AudioFrame.from_ndarray(_tone(44100).T.copy(), format="fltp", layout="stereo"); f.sample_rate = 44100
            c.mux(a.encode(f)); c.mux(a.encode(None))


@pytest.fixture
def wav(tmp_path):
    p = tmp_path / "Été 100%d.wav"             # accents et « %d » : ne doit pas être lu comme un motif
    sf.write(p, _tone(), 48000)
    return str(p)


@pytest.mark.parametrize("fmt", convert.FORMATS)
def test_every_format_keeps_the_sound(tmp_path, wav, fmt):
    out = str(tmp_path / f"o.{fmt}")
    seen = []
    assert convert.convert(wav, out, fmt, progress=seen.append) == pytest.approx(2.0, abs=0.01)
    assert seen[-1] == pytest.approx(1.0) and seen == sorted(seen)
    y, sr = convert.decode(out)
    assert sr == 48000 and y.shape[1] == 2 and len(y) / sr == pytest.approx(2.0, abs=0.08)
    assert _pitch(y, sr) == pytest.approx(440, abs=2)
    from engine import decode_file
    assert len(decode_file(out)) == pytest.approx(96000, abs=4000)      # lisible par le board, M4A compris


def test_video_gives_its_sound(tmp_path):
    v = tmp_path / "clip.mp4"; _video(v)
    assert convert.probe(str(v))["codec"] == "aac"
    out = str(tmp_path / "clip.mp3")
    convert.convert(str(v), out, "mp3")
    y, sr = sf.read(out, always_2d=True)
    assert sr == 44100 and _pitch(y, sr) == pytest.approx(440, abs=2)


def test_quality_changes_the_size(tmp_path, wav):
    for fmt in convert.LOSSY:
        sizes = []
        for q in convert.QUALITIES:
            out = str(tmp_path / f"{q}.{fmt}"); convert.convert(wav, out, fmt, q); sizes.append(os.path.getsize(out))
        assert sizes[0] < sizes[2], fmt


def test_unusual_sources(tmp_path):
    p, o = str(tmp_path / "a.wav"), str(tmp_path / "a.mp3")
    sf.write(p, _tone(96000, 1), 96000, subtype="PCM_24")
    convert.convert(p, o, "mp3"); assert sf.info(o).samplerate == 48000
    f = str(tmp_path / "a.flac"); convert.convert(p, f, "flac")
    assert sf.info(f).samplerate == 96000 and sf.info(f).subtype == "PCM_24"     # rien n'est perdu
    sf.write(p, _tone(22050, 1, 1), 22050)
    convert.convert(p, o, "mp3"); assert (sf.info(o).samplerate, sf.info(o).channels) == (44100, 1)


def test_failures_leave_nothing_behind(tmp_path, wav):
    mute, junk, out = tmp_path / "mute.mp4", tmp_path / "x.mp3", str(tmp_path / "out.mp3")
    _video(mute, sound=False); junk.write_bytes(b"pas du son" * 100)
    before = set(os.listdir(tmp_path))
    with pytest.raises(convert.NoAudio):
        convert.convert(str(mute), out, "mp3")
    with pytest.raises(Exception):
        convert.convert(str(junk), out, "mp3")
    with pytest.raises(convert.Cancelled):
        convert.convert(wav, out, "mp3", cancelled=lambda: True)
    assert set(os.listdir(tmp_path)) == before


def test_files_are_never_overwritten(tmp_path):
    p = convert.unique_path(str(tmp_path), 'a/b:c?', "mp3")
    assert os.path.basename(p) == "a_b_c_.mp3"
    open(p, "w").close()
    assert convert.unique_path(str(tmp_path), 'a/b:c?', "mp3").endswith("a_b_c_ (2).mp3")


# ------------------------------------------------------------------ page « Convertir »
@pytest.fixture
def win(tmp_path):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import main
    w = main.MainWindow(deferred=True); w._save_timer.stop()
    w.cfg["convert_dir"] = str(tmp_path / "sortie")
    yield w, app
    w.converter.shutdown(); w.close()


def _wait(app, cond, seconds=15):
    end = time.time() + seconds
    while not cond() and time.time() < end:
        app.processEvents(); time.sleep(0.01)
    assert cond()


def test_page_converts_then_adds_to_board(win, tmp_path, wav):
    import main
    w, app = win
    mute = tmp_path / "muet.mp4"; _video(mute, sound=False)
    w.go(main.PAGE_CONVERT)
    c = w.converter
    assert not c.go_btn.isEnabled() and c.stack.currentIndex() == 0
    c.add_files([wav, wav, str(mute)])                       # un doublon est ignoré
    assert len(c.rows) == 2
    c.fmt_seg.setIndex(convert.FORMATS.index("m4a"), emit=True)
    assert w.cfg["convert_format"] == "m4a"
    c.start()
    assert c.running
    _wait(app, lambda: not c.running)
    done, bad = c.rows
    assert (done.state, bad.state) == ("done", "error")
    assert os.listdir(tmp_path / "sortie") == ["Été 100%d.m4a"]
    n = len(w.cfg["favorites"])
    c.add_to_board(done)
    assert len(w.cfg["favorites"]) == n + 1 and not done.add_btn.isEnabled()
    c.fmt_seg.setIndex(0, emit=True)                         # autre format : à convertir de nouveau
    assert done.state == "ready" and c.go_btn.isEnabled()
    done.seconds, done.state = 3600, "done"
    c.add_to_board(done)
    assert len(w.cfg["favorites"]) == n + 1                  # trop long pour le board


def test_dropped_files_go_to_the_right_page(win, tmp_path, wav):
    import main
    from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
    from PySide6.QtGui import QDropEvent
    w, app = win
    v = tmp_path / "clip.mp4"; _video(v)

    def drop(*paths):
        m = QMimeData(); m.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
        w.dropEvent(QDropEvent(QPointF(5, 5), Qt.CopyAction, m, Qt.LeftButton, Qt.NoModifier))
    n = len(w.cfg["favorites"])
    drop(wav)
    assert len(w.cfg["favorites"]) == n + 1 and not w.converter.rows       # un son sur le board : comme avant
    drop(v)
    assert w.stack.currentIndex() == main.PAGE_CONVERT and len(w.converter.rows) == 1
    drop(wav)
    assert len(w.converter.rows) == 2 and len(w.cfg["favorites"]) == n + 1


def test_bad_settings_are_repaired():
    import copy
    import main
    cfg = copy.deepcopy(main.DEFAULT_CFG)
    cfg.update(convert_format="exe", convert_quality=7, convert_dir=3)
    main._sanitize_config(cfg)
    assert (cfg["convert_format"], cfg["convert_quality"], cfg["convert_dir"]) == ("mp3", 192, None)
