# -*- coding: utf-8 -*-
"""Page « Convertir » : fichiers audio ou vidéo → MP3, WAV, OGG, FLAC ou M4A, enregistrés ou ajoutés au board."""
import logging
import os
import threading

from PySide6.QtCore import Qt, QSize, QStandardPaths
from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtWidgets import (QFileDialog, QFrame, QHBoxLayout, QLabel, QProgressBar, QScrollArea, QSizePolicy,
                               QStackedWidget, QVBoxLayout, QWidget)

import convert
from i18n import _
from ui_tools import lbl
from widgets import ACCENT, DANGER, MUTED, OK, SURFACE2, BORDER, Button, Segmented, font, icon_pixmap

log = logging.getLogger("boomsy.convert")

BOARD_MAX_S = 600          # au-delà, un son du board prendrait trop de mémoire
FORMAT_HINT = {
    "mp3": "Le plus compatible : lu partout.", "wav": "Sans perte, mais gros fichier.",
    "ogg": "Petit fichier, bonne qualité.", "flac": "Sans perte, plus petit que le WAV.",
    "m4a": "Format d'Apple, lu par la plupart des appareils.",
}


def _clock(seconds):
    s = int(round(seconds))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def _size(path):
    try:
        n = os.path.getsize(path)
    except OSError:
        return ""
    return _("{n} Ko", n=max(1, n // 1024)) if n < 1024 * 1024 else _("{n} Mo", n=f"{n / 1024 / 1024:.1f}")


class _Name(QLabel):
    """Nom de fichier coupé au milieu quand il est trop long."""

    def __init__(self, text):
        super().__init__()
        self.full = text
        self.setFont(font(10.5, QFont.DemiBold)); self.setToolTip(text)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

    def set_full(self, text):
        self.full = text
        self.setToolTip(text)
        self._elide()

    def _elide(self):
        self.setText(QFontMetrics(self.font()).elidedText(self.full, Qt.ElideMiddle, self.width()))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._elide()


class FileRow(QFrame):
    """Un fichier de la liste. state : ready, run, done ou error."""

    def __init__(self, page, path):
        super().__init__()
        self.page, self.path = page, path
        self.out, self.seconds, self.state = None, 0.0, "ready"
        self.setObjectName("convrow")
        self.setStyleSheet(f"QFrame#convrow{{background:{SURFACE2}; border:1px solid {BORDER}; border-radius:10px;}}")
        self.setFixedHeight(66)
        h = QHBoxLayout(self); h.setContentsMargins(16, 8, 10, 8); h.setSpacing(12)
        ic = QLabel()
        ic.setPixmap(icon_pixmap("monitor" if path.lower().endswith(convert.VIDEO_EXT) else "wave", MUTED, 20))
        h.addWidget(ic)
        col = QVBoxLayout(); col.setSpacing(3)
        col.addStretch(1)
        col.addWidget(_Name(os.path.basename(path)))
        self.info = lbl("", 9, color=MUTED); col.addWidget(self.info)
        self.bar = QProgressBar(); self.bar.setRange(0, 100); self.bar.setTextVisible(False); self.bar.hide()
        col.addWidget(self.bar)
        col.addStretch(1)
        h.addLayout(col, 1)
        self.add_btn = Button(_("Ajouter au board"), "plus", "ghost", size=9.5)
        self.add_btn.clicked.connect(lambda: page.add_to_board(self))
        h.addWidget(self.add_btn)
        self.del_btn = Button("", "close", "flat"); self.del_btn.setFixedWidth(34); self.del_btn.setIconSize(QSize(14, 14))
        self.del_btn.setToolTip(_("Retirer de la liste"))
        self.del_btn.clicked.connect(lambda: page.remove(self))
        h.addWidget(self.del_btn)
        self.set_state("ready")

    def source_text(self):
        parts = [os.path.splitext(self.path)[1][1:].upper(), _clock(self.seconds) if self.seconds else "", _size(self.path)]
        return " • ".join(p for p in parts if p)

    def set_state(self, state, text=None):
        self.state = state
        color = {"done": OK, "error": DANGER}.get(state, MUTED)
        self.info.setText(self.source_text() if text is None else text)
        self.info.setStyleSheet(f"color:{color};")
        self.bar.setVisible(state == "run")
        self.add_btn.setVisible(state == "done")
        self.del_btn.setEnabled(state != "run")
        if state != "done":
            self.add_btn.setEnabled(True)


class DropZone(QFrame):
    """Zone vide : invite à déposer des fichiers. Le dépôt lui-même est reçu par la fenêtre principale."""

    def __init__(self, page):
        super().__init__()
        self.setObjectName("convdrop")
        self.setStyleSheet("QFrame#convdrop{background:transparent; border:2px dashed #30343e; border-radius:12px;}")
        v = QVBoxLayout(self); v.setSpacing(8)
        v.addStretch(1)
        ic = QLabel(); ic.setPixmap(icon_pixmap("download", ACCENT, 40)); v.addWidget(ic, 0, Qt.AlignHCenter)
        v.addSpacing(4)
        v.addWidget(lbl(_("Glisse tes fichiers audio ou vidéo ici"), 13, QFont.Bold), 0, Qt.AlignHCenter)
        v.addWidget(lbl(_("MP3, WAV, OGG, FLAC, M4A, MP4, MKV, WebM, MOV… D'une vidéo, seul le son est gardé."), 9.5, color=MUTED),
                    0, Qt.AlignHCenter)
        v.addSpacing(8)
        b = Button(_("Choisir des fichiers"), "folder", "primary"); b.clicked.connect(page.pick_files)
        v.addWidget(b, 0, Qt.AlignHCenter)
        v.addStretch(1)


class ConverterPanel(QWidget):
    """Contenu de la page : liste de fichiers à gauche, réglages à droite."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.rows = []
        self.running = False
        self._stop = threading.Event()
        self._thread = None
        h = QHBoxLayout(self); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(20)

        self.stack = QStackedWidget()
        self.stack.addWidget(DropZone(self))
        listing = QWidget(); lv = QVBoxLayout(listing); lv.setContentsMargins(0, 0, 0, 0); lv.setSpacing(10)
        top = QHBoxLayout(); top.setSpacing(8)
        self.count = lbl("", 10, QFont.DemiBold, MUTED); top.addWidget(self.count); top.addStretch(1)
        self.clear_btn = Button(_("Vider la liste"), "trash", "ghost", size=9.5); self.clear_btn.clicked.connect(self.clear)
        self.more_btn = Button(_("Ajouter des fichiers"), "plus", "ghost", size=9.5); self.more_btn.clicked.connect(self.pick_files)
        top.addWidget(self.clear_btn); top.addWidget(self.more_btn)
        lv.addLayout(top)
        inner = QWidget(); self.list_lay = QVBoxLayout(inner)
        self.list_lay.setContentsMargins(0, 0, 8, 0); self.list_lay.setSpacing(8); self.list_lay.addStretch(1)
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setFrameShape(QFrame.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); sc.setWidget(inner)
        lv.addWidget(sc, 1)
        self.stack.addWidget(listing)
        h.addWidget(self.stack, 1)

        side = QFrame(); side.setObjectName("card"); side.setFixedWidth(320)
        v = QVBoxLayout(side); v.setContentsMargins(20, 18, 20, 20); v.setSpacing(8)
        v.addWidget(lbl(_("Convertir en"), 11.5, QFont.Bold))
        fmt = win.cfg["convert_format"]
        self.fmt_seg = Segmented([f.upper() for f in convert.FORMATS], convert.FORMATS.index(fmt))
        self.fmt_seg.changed.connect(self._settings_changed)
        v.addWidget(self.fmt_seg)
        self.fmt_hint = lbl("", 9, color=MUTED, wrap=True); v.addWidget(self.fmt_hint)
        self.quality_box = QWidget(); qv = QVBoxLayout(self.quality_box); qv.setContentsMargins(0, 10, 0, 0); qv.setSpacing(8)
        qv.addWidget(lbl(_("Qualité"), 11.5, QFont.Bold))
        self.q_seg = Segmented([_("Légère"), _("Standard"), _("Haute")], convert.QUALITIES.index(win.cfg["convert_quality"]))
        self.q_seg.changed.connect(self._settings_changed)
        qv.addWidget(self.q_seg)
        self.q_hint = lbl("", 9, color=MUTED); qv.addWidget(self.q_hint)
        v.addWidget(self.quality_box)
        v.addSpacing(10)
        v.addWidget(lbl(_("Enregistrer dans"), 11.5, QFont.Bold))
        self.dir_lbl = _Name(""); self.dir_lbl.setFont(font(9.5)); self.dir_lbl.setStyleSheet(f"color:{MUTED};")
        v.addWidget(self.dir_lbl)
        dr = QHBoxLayout(); dr.setSpacing(8)
        self.dir_btn = Button(_("Changer"), None, "ghost", size=9.5); self.dir_btn.clicked.connect(self.pick_dir)
        op = Button(_("Ouvrir le dossier"), "folder", "ghost", size=9.5); op.clicked.connect(self.open_dir)
        dr.addWidget(self.dir_btn); dr.addWidget(op, 1)
        v.addLayout(dr)
        v.addSpacing(14)
        self.go_btn = Button(_("Convertir"), "refresh", "primary"); self.go_btn.setMinimumHeight(44)
        self.go_btn.clicked.connect(self.start)
        self.stop_btn = Button(_("Arrêter"), "stop", "danger"); self.stop_btn.setMinimumHeight(44)
        self.stop_btn.clicked.connect(self._stop.set)
        v.addWidget(self.go_btn); v.addWidget(self.stop_btn)
        v.addWidget(lbl(_("Tout se fait sur ton PC. Convertis seulement ce que tu as le droit d'utiliser."), 8.5, color=MUTED, wrap=True))
        # petite fenêtre : les réglages défilent au lieu de se tasser
        hold = QWidget(); hv = QVBoxLayout(hold); hv.setContentsMargins(0, 0, 0, 0)
        hv.addWidget(side); hv.addStretch(1)
        ss = QScrollArea(); ss.setWidgetResizable(True); ss.setFrameShape(QFrame.NoFrame); ss.setFixedWidth(332)
        ss.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); ss.setWidget(hold)
        h.addWidget(ss)
        self._show_dir()
        self._sync()

    # --- réglages
    @property
    def fmt(self):
        return convert.FORMATS[self.fmt_seg.index]

    @property
    def quality(self):
        return convert.QUALITIES[self.q_seg.index]

    @property
    def folder(self):
        music = QStandardPaths.writableLocation(QStandardPaths.MusicLocation) or os.path.expanduser("~")
        return self.win.cfg.get("convert_dir") or os.path.join(music, "Boomsy")

    def _show_dir(self):
        self.dir_lbl.set_full(os.path.normpath(self.folder))

    def _settings_changed(self, _i):
        self.win.cfg["convert_format"], self.win.cfg["convert_quality"] = self.fmt, self.quality
        self.win.save_later()
        for r in self.rows:               # un fichier déjà converti peut l'être de nouveau avec ces réglages
            if r.state == "done":
                r.set_state("ready")
        self._sync()

    def pick_dir(self):
        d = QFileDialog.getExistingDirectory(self.win, _("Enregistrer dans"), self.folder)
        if d:
            self.win.cfg["convert_dir"] = d
            self.win.save_later(); self._show_dir()

    def open_dir(self):
        try:
            os.makedirs(self.folder, exist_ok=True)
        except OSError as ex:
            self.win.toast(_("Dossier inaccessible : {e}", e=ex), True)
            return
        self.win.open_folder(self.folder)

    def _sync(self):
        """Met l'écran d'accord avec la liste, les réglages et la conversion en cours."""
        self.stack.setCurrentIndex(1 if self.rows else 0)
        self.count.setText(_("1 fichier") if len(self.rows) == 1 else _("{n} fichiers", n=len(self.rows)))
        self.fmt_hint.setText(_(FORMAT_HINT[self.fmt]))
        self.quality_box.setVisible(self.fmt in convert.LOSSY)
        self.q_hint.setText(_("Environ {n} kbit/s", n=self.quality))
        for w in (self.fmt_seg, self.q_seg, self.dir_btn, self.clear_btn, self.more_btn):
            w.setEnabled(not self.running)
        self.go_btn.setVisible(not self.running); self.stop_btn.setVisible(self.running)
        self.go_btn.setEnabled(any(r.state != "done" for r in self.rows))

    # --- liste
    def pick_files(self):
        pat = " ".join("*" + e for e in convert.INPUT_EXT)
        paths, _f = QFileDialog.getOpenFileNames(self.win, _("Choisir des fichiers"), "", _("Audio et vidéo") + f" ({pat})")
        self.add_files(paths)

    def add_files(self, paths):
        if self.running:
            self.win.toast(_("Attends la fin de la conversion en cours"), True)
            return
        known = {r.path for r in self.rows}
        for p in map(os.path.abspath, paths):
            if p in known or not os.path.isfile(p):
                continue
            known.add(p)
            r = FileRow(self, p)
            self.rows.append(r)
            self.list_lay.insertWidget(self.list_lay.count() - 1, r)
            self.win.bg(self._probe, r)
        self._sync()

    def _probe(self, row):
        try:
            sec = convert.probe(row.path)["seconds"]
        except Exception:
            return                        # l'erreur sera expliquée à la conversion

        def show():
            row.seconds = sec
            if row in self.rows and row.state == "ready":
                row.set_state("ready")
        self.win.ui(show)

    def remove(self, row):
        self.rows.remove(row)
        row.hide(); row.deleteLater()
        self._sync()

    def clear(self):
        for r in list(self.rows):
            self.remove(r)

    # --- conversion
    def start(self):
        todo = [r for r in self.rows if r.state != "done"]
        if self.running or not todo:
            return
        try:
            os.makedirs(self.folder, exist_ok=True)
        except OSError as ex:
            self.win.toast(_("Dossier inaccessible : {e}", e=ex), True)
            return
        self.running = True
        self._stop.clear()
        for r in todo:
            r.set_state("ready")
        self._sync()
        self._thread = threading.Thread(target=self._run, args=(todo, self.fmt, self.quality, self.folder), daemon=True)
        self._thread.start()

    def _run(self, todo, fmt, quality, folder):
        ui, ok, failed = self.win.ui, 0, 0
        for r in todo:
            if self._stop.is_set():
                break
            ui(lambda r=r: (r.bar.setValue(0), r.set_state("run", _("Conversion…"))))
            last = [-1]

            def progress(x, r=r, last=last):
                pct = int(x * 100)
                if pct != last[0]:
                    last[0] = pct
                    ui(lambda: r.bar.setValue(pct))
            try:
                dst = convert.unique_path(folder, os.path.splitext(os.path.basename(r.path))[0], fmt)
                sec = convert.convert(r.path, dst, fmt, quality, progress, self._stop.is_set)
            except convert.Cancelled:
                ui(lambda r=r: r.set_state("ready"))
                break
            except convert.NoAudio:
                failed += 1
                ui(lambda r=r: r.set_state("error", _("Ce fichier ne contient pas de son")))
            except Exception as ex:
                failed += 1
                log.warning("Conversion impossible : %s", r.path, exc_info=True)
                msg = _("Conversion impossible : {e}", e=getattr(ex, "strerror", None) or ex)
                ui(lambda r=r, msg=msg: r.set_state("error", msg))
            else:
                ok += 1

                def finished(r=r, dst=dst, sec=sec):
                    r.out, r.seconds = dst, sec
                    r.set_state("done", "✓ " + " • ".join((os.path.basename(dst), _clock(sec), _size(dst))))
                ui(finished)
        ui(lambda: self._finished(ok, failed))

    def _finished(self, ok, failed):
        self.running = False
        self._sync()
        if ok:
            msg = _("1 fichier converti") if ok == 1 else _("{n} fichiers convertis", n=ok)
            self.win.toastw.show_msg(msg, action=(_("Ouvrir le dossier"), self.open_dir))
        elif failed:
            self.win.toast(_("Aucun fichier converti : regarde la raison dans la liste"), True)

    def shutdown(self):
        """À la fermeture de Boomsy : arrête la conversion et laisse le temps d'effacer le fichier incomplet."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join(2)

    def add_to_board(self, row):
        if row.seconds > BOARD_MAX_S:
            self.win.toast(_("Trop long pour le board : 10 minutes au plus"), True)
            return
        if not row.out or not os.path.isfile(row.out):
            self.win.toast(_("Fichier introuvable : convertis-le de nouveau"), True)
            row.set_state("ready"); self._sync()
            return
        if self.win.add_local_sound(row.out):
            row.add_btn.setEnabled(False)
