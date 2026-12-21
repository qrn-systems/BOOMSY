# -*- coding: utf-8 -*-
"""L'ancien nom de l'app ne doit plus apparaître nulle part dans le dépôt."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OLD = "so" + "niq"          # écrit en deux morceaux pour que ce test ne se trouve pas lui-même


def test_old_name_is_gone():
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    hits = []
    for f in files:
        if OLD in f.lower():
            hits.append(f)
            continue
        try:
            text = (ROOT / f).read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
            continue
        if OLD in text.lower():
            hits.append(f)
    assert not hits, f"ancien nom encore présent dans : {hits}"
