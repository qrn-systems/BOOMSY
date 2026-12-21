# -*- coding: utf-8 -*-
"""Zip de Boomsy Clip pour le Chrome Web Store : manifeste, icônes, traductions."""
import importlib.util
import json
import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _pack():
    spec = importlib.util.spec_from_file_location("pack_extension", os.path.join(ROOT, "ci", "pack-extension.py"))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


def test_extension_zip_is_store_ready(tmp_path):
    mod = _pack()
    out = mod.pack(tmp_path)
    m = json.load(open(os.path.join(ROOT, "app", "extension", "manifest.json"), encoding="utf-8"))
    assert out.name == f"Boomsy-Clip-{m['version']}.zip"
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
        assert "manifest.json" in names                       # à la racine, pas dans un sous-dossier
        assert "_locales/fr/messages.json" in names and "_locales/en/messages.json" in names
        assert not any(n.endswith((".py", ".pyc", ".md")) or n.startswith(".") for n in names)
        assert json.loads(z.read("manifest.json"))["version"] == m["version"]


def test_store_permissions_are_justified():
    """Chaque permission du manifeste a sa justification dans la fiche du Store (FR et EN)."""
    m = json.load(open(os.path.join(ROOT, "app", "extension", "manifest.json"), encoding="utf-8"))
    doc = open(os.path.join(ROOT, "docs", "CHROME-WEB-STORE.md"), encoding="utf-8").read()
    for perm in m["permissions"] + ["127.0.0.1"]:
        assert doc.count(f"`{perm}`") >= 2, perm
