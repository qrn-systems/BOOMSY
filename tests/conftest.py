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

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _detruit_les_fenetres():
    """Détruit la fenêtre principale ouverte par un test. Fermée mais gardée en mémoire, elle continuait de tourner :
    les tests suivants ralentissaient, jusqu'à plusieurs minutes pour changer de style sur Windows."""
    yield
    main = sys.modules.get("main")
    if main is None or not hasattr(main, "MainWindow"):
        return
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QApplication
    if QApplication.instance() is None:
        return
    for w in QApplication.topLevelWidgets():
        if isinstance(w, main.MainWindow):
            if w.browserlink is not None:
                w.browserlink.stop()
            w.converter.shutdown()
            w.engine.stop_streams()
            w.hide()
            w.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
