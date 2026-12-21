# -*- coding: utf-8 -*-
"""Sauvegarde complète (.boomsybackup) : aller-retour vers un autre PC, chemins, sécurité du zip."""
import json
import os
import zipfile

import pytest


def _write(path, data=b"RIFF....WAVEfmt "):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    return path


def _cfg(pc):
    """Board d'un « PC » : un son dans le dossier des sons, un sous-dossier, un son rangé ailleurs."""
    sons = os.path.join(pc, "Boomsy", "sons")
    a = _write(os.path.join(sons, "bruh.mp3"), b"son-a")
    b = _write(os.path.join(sons, "replays", "replay_1.wav"), b"son-b")
    ext = _write(os.path.join(pc, "Musique", "intro.mp3"), b"son-externe")
    _write(os.path.join(sons, "pas_dans_le_board.ogg"), b"son-libre")
    _write(os.path.join(sons, "telechargement.mp3.part"), b"incomplet")
    cfg = {
        "theme": "violet", "lang": "en", "remote_token": "secret-du-pc-1", "remote_ip": "192.168.1.10",
        "folders": ["Memes", "Intro"], "user_presets": {"Ma voix": {"pitch": {"on": True}}},
        "hotkeys": {"stop": "ctrl+alt+s"},
        "combos": [{"id": "c1", "name": "Combo", "steps": [{"type": "sound", "id": "f1"}]}],
        "favorites": [
            {"id": "f1", "name": "Bruh", "file": a, "folder": "Memes", "gain": 1.2, "trim": [0.1, 0.5]},
            {"id": "f2", "name": "Replay", "file": b, "folder": "Memes"},
            {"id": "f3", "name": "Intro", "file": ext, "folder": "Intro"},
            {"id": "f4", "name": "En ligne", "file": None, "url": "https://example.com/x.mp3", "folder": "Memes"},
        ],
    }
    return cfg, sons


def test_roundtrip_to_another_pc(tmp_path):
    import backup
    cfg, sons = _cfg(str(tmp_path / "pc1"))
    out = str(tmp_path / ("Boomsy" + backup.EXT))
    seen = []
    res = backup.create_backup(out, cfg, sons, "test", seen.append)
    assert res["sounds"] == 4 and res["favorites"] == 4
    assert seen and seen[-1] == pytest.approx(1.0)
    assert not os.path.exists(out + ".part")

    with zipfile.ZipFile(out) as z:
        names = set(z.namelist())
        saved = json.loads(z.read("config.json"))
    assert {"manifest.json", "config.json", "sons/bruh.mp3", "sons/replays/replay_1.wav",
            "sons/pas_dans_le_board.ogg", "sons/externes/intro.mp3"} <= names
    assert not any(n.endswith(".part") for n in names)
    # les chemins de ce PC ne partent pas dans le fichier, ni le jeton de la télécommande
    assert "remote_token" not in saved and "remote_ip" not in saved
    assert str(tmp_path) not in json.dumps(saved)
    assert backup.read_manifest(out)["favorites"] == 4

    sons2 = str(tmp_path / "pc2" / "Boomsy" / "sons")
    data, stats = backup.restore_backup(out, sons2, {"remote_token": "jeton-du-pc-2"})
    assert stats == {"written": 4, "kept": 0, "missing": 0}
    favs = {f["id"]: f for f in data["favorites"]}
    assert favs["f1"]["file"] == os.path.join(sons2, "bruh.mp3")
    assert favs["f2"]["file"] == os.path.join(sons2, "replays", "replay_1.wav")
    assert favs["f3"]["file"] == os.path.join(sons2, "externes", "intro.mp3")
    assert favs["f4"]["file"] is None and favs["f4"]["url"]
    for f in ("f1", "f2", "f3"):
        assert os.path.isfile(favs[f]["file"])
    with open(favs["f3"]["file"], "rb") as fh:
        assert fh.read() == b"son-externe"
    assert os.path.isfile(os.path.join(sons2, "pas_dans_le_board.ogg"))
    assert favs["f1"]["trim"] == [0.1, 0.5] and favs["f1"]["gain"] == 1.2
    assert data["theme"] == "violet" and data["user_presets"] and data["combos"][0]["id"] == "c1"
    assert data["remote_token"] == "jeton-du-pc-2" and "remote_ip" not in data

    # restaurer une deuxième fois : rien n'est recopié
    _data, stats = backup.restore_backup(out, sons2, {})
    assert stats["written"] == 0 and stats["kept"] == 4


def test_restore_keeps_a_different_sound_with_the_same_name(tmp_path):
    import backup
    cfg, sons = _cfg(str(tmp_path / "pc1"))
    out = str(tmp_path / ("b" + backup.EXT))
    backup.create_backup(out, cfg, sons, "test")
    sons2 = str(tmp_path / "pc2")
    _write(os.path.join(sons2, "bruh.mp3"), b"un-autre-son")
    data, stats = backup.restore_backup(out, sons2)
    f1 = next(f for f in data["favorites"] if f["id"] == "f1")
    assert f1["file"] == os.path.join(sons2, "bruh-2.mp3")
    with open(os.path.join(sons2, "bruh.mp3"), "rb") as fh:
        assert fh.read() == b"un-autre-son"          # le son déjà là n'est pas écrasé


def _fake_backup(path, members, config=None, manifest=None):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("manifest.json", json.dumps(manifest or {"format": "boomsy-backup", "version": 1}))
        z.writestr("config.json", json.dumps(config or {"favorites": []}))
        for name, data in members.items():
            z.writestr(name, data)


def test_restore_ignores_paths_outside_the_sounds_folder(tmp_path):
    import backup
    out = str(tmp_path / ("x" + backup.EXT))
    evil = ["sons/../../evil.mp3", "/sons/abs.mp3", "sons/C:/win.mp3", "sons\\..\\back.mp3", "autre/x.mp3",
            "sons/script.exe", "sons/./a.mp3"]
    _fake_backup(out, {**{n: b"x" for n in evil}, "sons/ok.mp3": b"ok"},
                 {"favorites": [{"id": "a", "name": "A", "file": "sons/../../evil.mp3"},
                                {"id": "b", "name": "B", "file": "sons/ok.mp3"}]})
    sons = str(tmp_path / "pc" / "sons")
    data, stats = backup.restore_backup(out, sons)
    assert stats["written"] == 1
    assert sorted(os.listdir(sons)) == ["ok.mp3"]
    assert not os.path.exists(str(tmp_path / "evil.mp3")) and not os.path.exists(str(tmp_path / "pc" / "evil.mp3"))
    assert data["favorites"][0]["file"] is None and stats["missing"] == 1
    assert data["favorites"][1]["file"] == os.path.join(sons, "ok.mp3")


def test_rejects_other_files(tmp_path):
    import backup
    import boomsyfile
    board = str(tmp_path / "board.boomsy")
    boomsyfile.export_board(board, [], "test")
    newer = str(tmp_path / ("n" + backup.EXT))
    _fake_backup(newer, {}, manifest={"format": "boomsy-backup", "version": 99})
    junk = str(tmp_path / ("j" + backup.EXT))
    with open(junk, "wb") as f:
        f.write(b"pas un zip")
    for p in (board, junk):
        with pytest.raises(ValueError):
            backup.read_manifest(p)
    with pytest.raises(ValueError, match="récente|newer"):
        backup.restore_backup(newer, str(tmp_path / "s"))
    assert not os.path.exists(str(tmp_path / "s"))


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _wait(qapp, cond, timeout=10):
    import time
    end = time.time() + timeout
    while not cond() and time.time() < end:
        qapp.processEvents()
        time.sleep(0.01)
    assert cond()


def test_settings_buttons_backup_then_restore(qapp, tmp_path, monkeypatch):
    """Dans l'app : « Sauvegarder tout » écrit le fichier, « Restaurer » remplace le board puis redémarre."""
    import main
    from PySide6.QtWidgets import QFileDialog, QMessageBox
    w = main.MainWindow(deferred=True)
    w._save_timer.stop()
    snd = os.path.join(main.SOUNDS_DIR, "test_backup_boom.wav")
    _write(snd, b"boom")
    w.cfg["favorites"] = [{"id": "b1", "name": "Boom", "file": snd, "url": None, "folder": "Général",
                           "hotkey": None, "gain": 1.0}]
    w.cfg["theme"] = "rose"
    toasts = []
    monkeypatch.setattr(w, "toast", lambda msg, err=False: toasts.append((msg, err)))
    out = str(tmp_path / ("tout" + main.backup_mod.EXT))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (out[:-len(main.backup_mod.EXT)], ""))
    w.backup_all()
    _wait(qapp, lambda: toasts)
    assert toasts[-1][1] is False and os.path.isfile(out)

    # on change tout, puis on restaure
    w.cfg["favorites"] = []
    w.cfg["theme"] = "bleu"
    restarted = []
    monkeypatch.setattr(w, "restart_app", lambda: restarted.append(True))
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    w.import_board_file(out)        # un .boomsybackup glissé ou ouvert passe par la restauration
    _wait(qapp, lambda: restarted)
    assert w.cfg["theme"] == "rose"
    assert [f["name"] for f in w.cfg["favorites"]] == ["Boom"]
    assert w.cfg["favorites"][0]["file"] == snd
    assert os.path.isfile(os.path.join(main.DATA_DIR, "config.avant-restauration.json"))
    # au redémarrage, un message confirme la restauration
    toasts.clear()
    w.notify_config_issue()
    assert toasts and "1" in toasts[0][0] and "backup_restored" not in w.cfg
