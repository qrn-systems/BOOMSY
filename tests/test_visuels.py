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
    _pump(qapp, 0.5)
    ind, tab = w.titlebar.indicator, w.nav.button(2)
    assert ind.isVisible()
    assert abs(ind.geometry().center().x() - tab.geometry().center().x()) <= 1
    w.close()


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
