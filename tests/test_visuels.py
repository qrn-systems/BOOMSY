# -*- coding: utf-8 -*-
"""Transitions et cohérence visuelle : les animations ne retardent jamais un changement d'état."""
import time

import pytest


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _pump(app, s):
    t = time.time()
    while time.time() - t < s:
        app.processEvents()


def _window(app):
    import main
    w = main.MainWindow(deferred=True)
    w._save_timer.stop()
    w.resize(1280, 820)
    w.show()
    _pump(app, 0.2)
    return w


def test_toast_is_really_hidden_after_fading(qapp):
    """Effacée mais encore affichée, la notification captait les clics sur les sons placés dessous."""
    w = _window(qapp)
    w.toastw.show_msg("Bonjour")
    _pump(qapp, 0.4)
    assert w.toastw.isVisible()
    w.toastw._hide()
    _pump(qapp, 0.6)
    assert not w.toastw.isVisible()
    w.close()


def test_page_switch_is_immediate_and_overlay_goes_away(qapp):
    w = _window(qapp)
    for i in (2, 3, 1, 0):
        w.go(i)
        assert w.stack.currentIndex() == i                # changement immédiat, le fondu n'est qu'un dessin
    tr = getattr(w.stack, "_boomsy_tr", None)
    assert tr is not None
    _pump(qapp, 0.5)
    assert not tr.isVisible()
    w.settings_section(4)
    assert w.settings_stack.currentIndex() == 4
    w.close()


def test_tab_indicator_follows_the_current_tab(qapp):
    w = _window(qapp)
    w.go(2)
    ind, tab = w.titlebar.indicator, w.nav.button(2)
    end = time.time() + 10                          # machine lente : on attend la fin du glissement
    _pump(qapp, 0.05)
    while ind.anim.state() == ind.anim.State.Running and time.time() < end:
        _pump(qapp, 0.05)
    assert ind.isVisible()
    assert abs(ind.geometry().center().x() - tab.geometry().center().x()) <= 1
    w.close()


def test_tab_indicator_follows_moved_tabs(qapp):
    """Les onglets peuvent être resserrés ou décalés sans que la fenêtre change de taille (pastille de mise à jour) :
    le soulignement suit."""
    w = _window(qapp)
    w.resize(980, 820); w.go(3); _pump(qapp, 0.5)
    bar, tab = w.titlebar, w.nav.button(3)

    def aligned():
        return abs(bar.indicator.geometry().center().x() - tab.geometry().center().x()) <= 1
    bar.upd.set_version("10.10.10"); _pump(qapp, 0.2)
    assert aligned()
    w.resize(1500, 820); _pump(qapp, 0.2)                   # assez large pour que la fenêtre ne bouge pas
    before = tab.geometry()
    bar.layout().insertSpacing(0, 10); _pump(qapp, 0.2)     # décalés, même largeur
    assert tab.x() != before.x() and w.width() == 1500 and aligned()


def test_studio_module_unfolds_and_folds(qapp):
    w = _window(qapp)
    w.go(2)
    w.set_studio_simple(False, save=False)
    _pump(qapp, 0.4)
    body = w.mod_bodies["autotune"][0]
    w._set_mod_open("autotune", True, save=False)
    _pump(qapp, 0.5)
    assert body.isVisible() and body.height() > 20
    w._set_mod_open("autotune", False, save=False)
    _pump(qapp, 0.5)
    assert body.isHidden()
    w.close()


def test_segmented_index_changes_at_once(qapp):
    from widgets import Segmented
    s = Segmented(["A", "B", "C"], 0)
    s.show()
    s.setIndex(2)
    assert s.index == 2
    _pump(qapp, 0.4)
    assert abs(s._pos - 2) < 1e-6


def test_header_controls_share_one_height(qapp):
    w = _window(qapp)
    assert w.board_filter.height() == 36
    assert w.studio_mode.height() == 36
    w.go(1)
    _pump(qapp, 0.3)
    assert w.q.height() == 44
    w.close()


def test_active_effect_border_follows_theme_accent():
    import widgets
    assert widgets.accent_border() != "#2b4a7a"
    assert widgets.mix("#000000", "#ffffff", 0.5).red() in (127, 128)


@pytest.mark.parametrize("lang", ["fr", "en"])
def test_about_buttons_are_not_cut(qapp, monkeypatch, lang):
    """Les textes des boutons de la fenêtre À propos tiennent en entier, en français et en anglais."""
    import i18n
    import main
    from PySide6.QtWidgets import QPushButton
    monkeypatch.setattr(i18n, "LANG", lang)
    main.apply_app_style(qapp)
    w = _window(qapp)
    d = main.AboutDialog(w)
    try:
        d.show(); _pump(qapp, 0.1)
        assert d.minimumSizeHint().width() <= d.width() and d.minimumSizeHint().height() <= d.height()
        for b in d.findChildren(QPushButton):
            assert b.width() >= b.sizeHint().width() or not b.text(), b.text()
    finally:
        d.close(); w.hide()


@pytest.mark.parametrize("update", [False, True])
def test_title_bar_fits_at_every_width(qapp, update):
    """Barre du haut : le bouton communauté et les voyants se réduisent avant que quelque chose soit coupé."""
    w = _window(qapp)
    bar = w.titlebar
    try:
        if update:
            bar.upd.set_version("10.10.10")
        for width in (980, 1100, 1200, 1280, 1500):
            w.resize(width, 820); _pump(qapp, 0.05)
            assert bar.layout().sizeHint().width() <= bar.width(), width
        assert not bar.comm.compact and not bar.dots[0].compact
    finally:
        w.hide()


def test_logo_is_whole_and_smooth(qapp):
    """Le logo réduit garde ses quatre bords et correspond à une vraie moyenne de l'image d'origine."""
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QImage, QPainter
    from splash import draw_pix
    img = QImage(44, 44, QImage.Format_ARGB32_Premultiplied); img.fill(Qt.transparent)
    p = QPainter(img); draw_pix(p, "logo_S.png", QRectF(0, 0, 44, 44)); p.end()
    a = [[img.pixelColor(x, y).alpha() for x in range(44)] for y in range(44)]
    assert max(a[0]) < 128 and max(a[-1]) < 128 and max(r[0] for r in a) < 128 and max(r[-1] for r in a) < 128
    partial = sum(0 < v < 255 for r in a for v in r)
    assert partial > 150          # contours adoucis (lissage), pas de marches d'escalier
