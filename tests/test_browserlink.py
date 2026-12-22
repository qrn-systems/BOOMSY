# -*- coding: utf-8 -*-
"""Lien avec l'extension navigateur Boomsy Clip : origine, appairage, réception des sons."""
import io
import json
import os
import socket
import urllib.error
import urllib.request

import numpy as np
import pytest

EXT = "chrome-extension://abcdefghijklmnopabcdefghijklmnop"


def _free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close()
    return p


def _wav(seconds=1.0, amp=0.5, sr=48000):
    import soundfile as sf
    t = np.arange(int(sr * seconds)) / sr
    y = np.stack([np.sin(2 * np.pi * 440 * t)] * 2, axis=1).astype(np.float32) * amp
    b = io.BytesIO(); sf.write(b, y, sr, format="WAV", subtype="PCM_16")
    return b.getvalue()


class Actions:
    def __init__(self, allow=True):
        self.allow, self.clips, self.asked = allow, [], []

    def info(self):
        return {"version": "test", "folder": "Captures"}

    def pair(self, browser):
        self.asked.append(browser); return self.allow

    def add_clip(self, path, name, edit):
        self.clips.append((path, name, edit)); return "fav123"


@pytest.fixture
def link(tmp_path):
    import browserlink
    a = Actions()
    srv = browserlink.BrowserLink(a, "token-abcdefghijklmnop", str(tmp_path), ports=(_free_port(),))
    srv.start()
    yield srv, a
    srv.stop()


def _post(srv, path, body=b"{}", origin=EXT, headers=None):
    req = urllib.request.Request(f"http://127.0.0.1:{srv.port}{path}", data=body, method="POST")
    if origin:
        req.add_header("Origin", origin)
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as ex:
        return ex.code, json.load(ex)


def test_only_extensions_are_accepted(link):
    srv, a = link
    assert _post(srv, "/status", origin="https://evil.example")[0] == 403
    assert _post(srv, "/status", origin=None)[0] == 403
    assert _post(srv, "/pair", origin="http://localhost")[0] == 403
    assert a.asked == []
    code, r = _post(srv, "/status")
    assert code == 200 and r["app"] == "Boomsy" and r["paired"] is False
    with pytest.raises(urllib.error.HTTPError) as ex:
        urllib.request.urlopen(f"http://127.0.0.1:{srv.port}/status")
    assert ex.value.code == 405


def test_pairing_gives_the_token_only_when_allowed(link):
    srv, a = link
    a.allow = False
    assert _post(srv, "/pair", json.dumps({"browser": "Chrome"}).encode())[0] == 403
    a.allow = True
    code, r = _post(srv, "/pair", json.dumps({"browser": "Edge"}).encode())
    assert code == 200 and r["token"] == srv.token and a.asked == ["Chrome", "Edge"]
    code, r = _post(srv, "/status", headers={"X-Boomsy-Token": srv.token})
    assert r["paired"] is True


def test_clip_needs_the_token_and_lands_in_sounds(link, tmp_path):
    srv, a = link
    assert _post(srv, "/clip", _wav(), headers={"X-Boomsy-Token": "wrong"})[0] == 401
    code, r = _post(srv, "/clip", _wav(), headers={"X-Boomsy-Token": srv.token, "Content-Type": "audio/wav",
                                                   "X-Boomsy-Name": "Le%20chat%20qui%20crie%20-%20YouTube", "X-Boomsy-Edit": "1"})
    assert code == 200 and r["ok"] and r["id"] == "fav123"
    path, name, edit = a.clips[0]
    assert name == "Le chat qui crie" and edit is True
    assert os.path.dirname(path) == str(tmp_path) and os.path.getsize(path) > 1000


def test_silent_clip_is_refused(link):
    srv, a = link
    code, r = _post(srv, "/clip", _wav(amp=0.0), headers={"X-Boomsy-Token": srv.token})
    assert code == 422 and r["error"] == "silence" and a.clips == []


def test_garbage_is_refused(link):
    srv, a = link
    code, r = _post(srv, "/clip", b"pas du son", headers={"X-Boomsy-Token": srv.token})
    assert code == 400 and a.clips == []


def test_url_must_be_http(link):
    srv, a = link
    body = json.dumps({"url": "file:///C:/Windows/win.ini"}).encode()
    code, r = _post(srv, "/url", body, headers={"X-Boomsy-Token": srv.token})
    assert code == 400 and a.clips == []


def test_clean_name():
    import browserlink
    assert browserlink.clean_name("(3) Fail compilation | TikTok", "x") == "Fail compilation"
    assert browserlink.clean_name("   ", "Capture") == "Capture"
    assert len(browserlink.clean_name("a" * 200, "x")) == 60


def test_next_port_when_busy(tmp_path):
    import browserlink
    busy = socket.socket(); busy.bind(("127.0.0.1", 0)); busy.listen(1)
    p1 = busy.getsockname()[1]; p2 = _free_port()
    srv = browserlink.BrowserLink(Actions(), "token-abcdefghijklmnop", str(tmp_path), ports=(p1, p2))
    try:
        srv.start()
        assert srv.port == p2
    finally:
        srv.stop(); busy.close()


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_app_receives_a_browser_sound(qapp, monkeypatch):
    """Dans l'app : le lien démarre et le son reçu arrive dans « Captures »."""
    import soundfile as sf
    import browserlink
    import main
    from paths import SOUNDS_DIR
    w = main.MainWindow(deferred=True)
    w._save_timer.stop()
    qapp.processEvents()
    monkeypatch.setattr(browserlink, "PORTS", (_free_port(),))
    w.set_browser_link(True)
    try:
        assert w.browserlink is not None and w.browserlink.running and w.cfg["ext_on"]
        w.cfg["ext_edit"] = False
        p = os.path.join(SOUNDS_DIR, "web_test.wav")
        sf.write(p, np.zeros((4800, 2), np.float32) + 0.2, 48000)
        fid = w.add_browser_sound(p, "Mon clip", True)
        fav = w.cfg["favorites"][w.fav_index(fid)]
        assert fav["folder"] == "Captures" and fav["name"] == "Mon clip" and fav["file"] == p
        w.cfg["theme"] = "violet"
        info = w._browser_actions().info()
        assert info["accent"] == "#8b5cf6" and info["accent2"] == "#e879f9"
        w.set_browser_link(False)
        assert w.browserlink is None and w.cfg["ext_on"] is False
    finally:
        if w.browserlink is not None:
            w.browserlink.stop()


def test_convert_returns_the_file_and_keeps_nothing(link, tmp_path):
    srv, a = link
    ok = {"X-Boomsy-Token": srv.token, "X-Boomsy-Format": "flac"}
    assert _post(srv, "/convert", _wav(), headers={"X-Boomsy-Format": "flac"})[0] == 401
    assert _post(srv, "/convert", _wav(), headers={**ok, "X-Boomsy-Format": "../exe"})[0] == 415
    assert _post(srv, "/convert", b"#EXTM3U\nhttp://example.com/a.ts", headers=ok)[0] == 400
    req = urllib.request.Request(f"http://127.0.0.1:{srv.port}/convert", data=_wav(), method="POST",
                                 headers={**ok, "Origin": EXT})
    with urllib.request.urlopen(req, timeout=10) as r:
        assert r.headers["Content-Type"] == "audio/flac"
        assert r.read(4) == b"fLaC"
    assert a.clips == [] and os.listdir(tmp_path) == []
