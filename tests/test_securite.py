# -*- coding: utf-8 -*-
"""Renforcements de sécurité : signature des mises à jour, jetons hors des sauvegardes,
outils Windows par chemin complet, éditeur de VB-Cable."""
import json
import os

import pytest

import backup
import updater
import vbcable
import winpaths

PINNED = next(iter(updater.PINNED_THUMBPRINTS))


@pytest.fixture
def setup_exe(tmp_path):
    p = tmp_path / "Boomsy-Setup-9.9.9.exe"
    p.write_bytes(b"MZ setup")
    yield str(p)
    updater._unlock_file(str(p))


def test_update_accepts_pinned_certificate(setup_exe):
    ok = lambda _p: ("NotTrusted", PINNED, "CN=QRN Systems, O=QRN Systems")
    assert updater.verify_signature(setup_exe, checker=ok) is True


def test_update_rejects_other_certificate_with_same_name(setup_exe):
    """Un certificat reconnu par Windows mais au nom d'une autre société « QRN Systems » est refusé."""
    other = lambda _p: ("Valid", "AB" * 20, "CN=QRN Systems, O=QRN Systems, C=US")
    with pytest.raises(updater.UpdateError):
        updater.verify_signature(setup_exe, checker=other)
    assert setup_exe not in updater._LOCKS        # fichier refusé : plus verrouillé


def test_update_rejects_unsigned_or_modified(setup_exe):
    for st in ("NotSigned", "HashMismatch"):
        with pytest.raises(updater.UpdateError):
            updater.verify_signature(setup_exe, checker=lambda _p, st=st: (st, PINNED if st != "NotSigned" else "", ""))


@pytest.mark.skipif(os.name != "nt", reason="verrou Windows")
def test_verified_setup_cannot_be_replaced(setup_exe):
    ok = lambda _p: ("Valid", PINNED, "O=QRN Systems")
    updater.verify_signature(setup_exe, checker=ok)
    with pytest.raises(OSError):
        with open(setup_exe, "ab") as f:
            f.write(b"piege")
    with pytest.raises(OSError):
        os.replace(setup_exe, setup_exe + ".old")
    with open(setup_exe, "rb") as f:          # la lecture (vérification, lancement) reste possible
        assert f.read() == b"MZ setup"


def test_backup_keeps_extension_token_on_this_pc(tmp_path):
    sons = tmp_path / "sons"
    sons.mkdir()
    cfg = {"favorites": [], "ext_token": "jeton-extension-du-pc", "ext_paired": True,
           "remote_token": "jeton-tele", "theme": "violet"}
    path = str(tmp_path / "a.boomsybackup")
    backup.create_backup(path, cfg, str(sons), "test")
    import zipfile
    with zipfile.ZipFile(path) as z:
        saved = json.loads(z.read("config.json"))
    for k in ("ext_token", "ext_paired", "remote_token"):
        assert k not in saved
    # sauvegarde piégée qui impose un jeton connu : ignoré, le PC garde le sien
    evil = str(tmp_path / "piege.boomsybackup")
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(evil, "w") as dst:
        dst.writestr("manifest.json", src.read("manifest.json"))
        dst.writestr("config.json", json.dumps({"favorites": [], "ext_token": "jeton-de-l-attaquant", "ext_paired": True}))
    data, _stats = backup.restore_backup(evil, str(tmp_path / "pc2"), {"ext_token": "jeton-local"})
    assert data["ext_token"] == "jeton-local"
    assert "ext_paired" not in data


def test_vbcable_publisher():
    assert vbcable.publisher_ok("CN=Vincent Burel, O=Vincent Burel, L=Paris, C=FR")
    assert vbcable.publisher_ok('CN="VB-Audio Software", O="VB-Audio Software"')
    assert not vbcable.publisher_ok("CN=Some Other Company, O=Some Other Company")
    assert not vbcable.publisher_ok("")


@pytest.mark.skipif(os.name != "nt", reason="chemins Windows")
def test_windows_tools_use_full_paths():
    for p in (winpaths.powershell(), winpaths.control(), winpaths.rundll32()):
        assert os.path.isabs(p) and os.path.isfile(p), p
