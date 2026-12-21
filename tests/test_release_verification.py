"""Nouveautés de la Release : paragraphe « Vérifier le téléchargement » (SHA-256 et VirusTotal) dans les deux langues."""
import importlib.util
import pathlib

import pytest

import updater

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHA = "ab" * 32


def _rn():
    spec = importlib.util.spec_from_file_location("release_notes", ROOT / "ci" / "release-notes.py")
    rn = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rn)
    return rn


def test_sha256_and_virustotal_in_both_languages():
    body = _rn().build("4.5.0", SHA.upper())
    en, fr = updater.notes_for(body, "en"), updater.notes_for(body, "fr")
    link = f"https://www.virustotal.com/gui/file/{SHA}"
    assert "### Verify the download" in en and link in en and "Vérifier" not in en
    assert "### Vérifier le téléchargement" in fr and link in fr and "Verify the" not in fr


def test_without_sha256_notes_unchanged():
    body = _rn().build("4.5.0")
    assert "virustotal" not in body


def test_invalid_sha256_refused():
    with pytest.raises(SystemExit):
        _rn().build("4.5.0", "pas-une-empreinte")


def test_community_invite_in_both_languages():
    body = _rn().build("4.5.0")
    en, fr = updater.notes_for(body, "en"), updater.notes_for(body, "fr")
    assert en.rstrip().endswith("on Fluxer](https://fluxer.gg/3VUMqnJb)**.") and "Rejoindre" not in en
    assert fr.rstrip().endswith("sur Fluxer](https://fluxer.gg/3VUMqnJb)**.") and "Join the" not in fr
