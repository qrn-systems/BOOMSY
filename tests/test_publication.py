# -*- coding: utf-8 -*-
"""Publication : seules les Releases normales sont proposées, annonce Fluxer, version de l'installateur."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class _Resp:
    status_code = 200

    def __init__(self, rel):
        self.rel = rel

    def raise_for_status(self):
        pass

    def json(self):
        return self.rel


def test_updater_ignores_a_prerelease(monkeypatch):
    import updater
    rel = {"tag_name": "v99.0.0", "name": "Boomsy 99.0.0", "body": "", "html_url": "x", "prerelease": True,
           "assets": [{"name": "Boomsy-Setup-99.0.0.exe", "browser_download_url": "https://dl/x", "size": 1}]}
    monkeypatch.setattr(updater.requests, "get", lambda *a, **k: _Resp(rel))
    assert updater.check("4.5.0") is None
    rel["prerelease"] = False
    assert updater.check("4.5.0")["version"] == "99.0.0"


def test_release_workflow_announces_on_fluxer():
    wf = ROOT.joinpath(".github", "workflows", "release.yml").read_text(encoding="utf-8")
    assert "ci/fluxer-announce.py" in wf and wf.count("--latest `") == 2


def test_fluxer_announcements(monkeypatch):
    import importlib.util
    monkeypatch.delenv("FLUXER_BOT_TOKEN", raising=False)
    spec = importlib.util.spec_from_file_location("fluxer_announce", ROOT / "ci" / "fluxer-announce.py")
    fa = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fa)
    msgs = fa.messages("4.5.0", "https://x")
    assert [c for c, _p in msgs] == fa.CHANNELS["en"] + fa.CHANNELS["fr"]
    assert all(len(p["embeds"][0]["description"]) <= 4096 for _c, p in msgs)
    assert msgs[0][1]["embeds"][0]["title"] == "Boomsy 4.5.0 is out"
    assert fa.main(["x", "4.5.0", "https://x"]) == 0          # sans jeton : rien n'est envoyé


def test_boomsy_does_not_take_itself_for_a_game():
    import profiles
    assert "boomsy.exe" in profiles.IGNORED_EXES
