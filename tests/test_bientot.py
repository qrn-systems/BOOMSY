# -*- coding: utf-8 -*-
"""L'extension Boomsy Clip est « Bientôt disponible » : pas de serveur lancé, pas de bouton d'installation."""
import os

import pytest


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_extension_bientot_disponible(qapp):
    import main
    from i18n_en import EN
    assert main.EXTENSION_READY is False
    w = main.MainWindow(deferred=True)
    w._save_timer.stop()
    qapp.processEvents()
    assert w.browserlink is None
    card = w._browser_card()
    texts = [c.text() for c in card.findChildren(main.QLabel)]
    assert main._("Bientôt disponible") in texts
    assert not hasattr(w, "ext_toggle")
    assert EN["Bientôt disponible"] == "Coming soon"
    out = os.environ.get("BOOMSY_SHOT")
    if out:
        card.setStyleSheet("background:#111318;"); card.resize(760, card.sizeHint().height()); card.grab().save(out)
    w.close()


def test_visite_guidee_des_l_arrivee():
    """Au démarrage normal (VB-Cable déjà là), la visite guidée se lance dès que l'interface apparaît."""
    import inspect
    import main
    src = inspect.getsource(main)
    i = src.index("w.fade_in()")
    assert "w.start_tour" in src[i:i + 900]
