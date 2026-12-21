# -*- coding: utf-8 -*-
"""Extension Boomsy Clip disponible dans les Réglages, et visite guidée au premier lancement."""
import os

import pytest


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_extension_disponible(qapp, monkeypatch):
    """La carte « Extension navigateur » est active : interrupteur, installation, lien avec l'app."""
    import main
    import socket
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    w = main.MainWindow(deferred=True)
    w._save_timer.stop()
    qapp.processEvents()
    # port à part : les fenêtres des autres tests gardent les ports par défaut
    monkeypatch.setattr(main.browserlink_mod, "PORTS", (port,))
    w.set_browser_link(True)
    try:
        assert w.browserlink is not None and w.browserlink.port == port
        card = w._browser_card()
        assert hasattr(w, "ext_toggle") and w.ext_toggle.isChecked()
        texts = [b.text() for b in card.findChildren(main.QPushButton)]
        assert any(main._("Installer l'extension") in t for t in texts)
        opened = []
        monkeypatch.setattr(main, "EXTENSION_STORE_URL", "https://chromewebstore.google.com/detail/boomsy-clip/x")
        monkeypatch.setattr(main.webbrowser, "open", opened.append)
        w.install_browser_extension()
        assert opened == ["https://chromewebstore.google.com/detail/boomsy-clip/x"]
        out = os.environ.get("BOOMSY_SHOT")
        if out:
            card.setStyleSheet("background:#111318;"); card.resize(760, card.sizeHint().height()); card.grab().save(out)
    finally:
        if w.browserlink is not None:
            w.browserlink.stop()
        w.close()


def test_visite_guidee_des_l_arrivee():
    """Au démarrage normal (VB-Cable déjà là), la visite guidée se lance dès que l'interface apparaît."""
    import inspect
    import main
    src = inspect.getsource(main)
    i = src.index("w.fade_in()")
    assert "w.start_tour" in src[i:i + 900]
