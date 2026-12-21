# -*- coding: utf-8 -*-
"""Prépare l'environnement des tests : Qt sans écran et dossier de données jetable."""
import os
import sys
import tempfile

_DATA = tempfile.mkdtemp(prefix="boomsy-tests-")
os.environ["APPDATA"] = _DATA           # Windows : %APPDATA%\Boomsy
os.environ["HOME"] = _DATA              # Linux : ~/.boomsy
os.environ["USERPROFILE"] = _DATA
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

APP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
sys.path.insert(0, APP_DIR)
os.environ["BOOMSY_DISCORD_APP_ID"] = ""  # pas de statut Discord pendant les tests
