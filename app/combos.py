# -*- coding: utf-8 -*-
"""Combos : un raccourci qui enchaîne plusieurs actions (changer de voix, jouer un son, couper le micro
quelques secondes, attendre…)."""
import uuid

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QMenu, QInputDialog

from i18n import _
from ui_tools import BaseDialog, lbl
from widgets import SURFACE2, SURFACE3, BORDER, TEXT, MUTED, DIM, font, icon, Button

STEP_TYPES = ("sound", "preset", "wait", "mute", "fx", "stop")
MAX_STEPS = 20
MAX_WAIT = 30.0


def clean_combo(c):
    """Combo lu dans la config : None s'il est inutilisable."""
    if not isinstance(c, dict):
        return None
    steps = []
    for st in c.get("steps", []) if isinstance(c.get("steps"), list) else []:
        if not isinstance(st, dict) or st.get("type") not in STEP_TYPES:
            continue
        t = st["type"]
        if t == "sound" and isinstance(st.get("id"), str):
            steps.append({"type": t, "id": st["id"]})
        elif t == "preset" and isinstance(st.get("name"), str):
            steps.append({"type": t, "name": st["name"]})
        elif t in ("wait", "mute"):
            try:
                v = float(st.get("s", 1.0))
            except (TypeError, ValueError):
                continue
            if v == v:
                steps.append({"type": t, "s": max(0.1, min(MAX_WAIT, v))})
        elif t == "fx":
            steps.append({"type": t, "on": st.get("on") is True})
        elif t == "stop":
            steps.append({"type": t})
    return {"id": c["id"] if isinstance(c.get("id"), str) else uuid.uuid4().hex[:10],
            "name": str(c.get("name") or _("Combo"))[:40],
            "hotkey": c.get("hotkey") if isinstance(c.get("hotkey"), str) else None,
            "steps": steps[:MAX_STEPS]}


def describe(win, st):
    t = st["type"]
    if t == "sound":
        i = win.fav_index(st["id"])
        name = win.cfg["favorites"][i]["name"] if i is not None else _("(son supprimé)")
        return _("Jouer « {n} »", n=name)
    if t == "preset":
        from dsp import PRESETS
        return _("Voix : {p}", p=_(st["name"]) if st["name"] in PRESETS else st["name"])
    if t == "wait":
        return _("Attendre {s} s", s=f"{st['s']:g}")
    if t == "mute":
        return _("Couper mon micro {s} s", s=f"{st['s']:g}")
    if t == "fx":
        return _("Effets voix : {a0}", a0=_("activés") if st["on"] else _("désactivés"))
    return _("Couper tous les sons")


class ComboRunner:
    """Joue les étapes d'un combo les unes après les autres, sur le fil de l'interface."""

    def __init__(self, win):
        self.win = win
        self.running = {}       # id du combo -> liste de QTimer en attente

    def run(self, combo):
        self.cancel(combo["id"])
        slots = {}              # instant (ms) -> actions, dans l'ordre du combo
        t = 0.0
        for st in combo["steps"]:
            if st["type"] == "wait":
                t += st["s"]
                continue
            slots.setdefault(int(round(t * 1000)), []).append(lambda s=st: self._do(s))
            if st["type"] == "mute":
                slots.setdefault(int(round((t + st["s"]) * 1000)), []).append(self._unmute)
        # un seul minuteur par instant : deux actions au même moment gardent leur ordre
        self.running[combo["id"]] = [self._at(ms / 1000, lambda fns=fns: [f() for f in fns])
                                     for ms, fns in sorted(slots.items())]
        return True

    def _at(self, seconds, fn):
        tm = QTimer(self.win, singleShot=True, interval=int(seconds * 1000), timeout=fn)
        tm.start()
        return tm

    def cancel(self, cid):
        for tm in self.running.pop(cid, []):
            tm.stop()

    def _do(self, st):
        w, t = self.win, st["type"]
        if t == "sound":
            i = w.fav_index(st["id"])
            if i is not None:
                w.play_fav(w.cfg["favorites"][i])
        elif t == "preset":
            w._hotkey_preset(st["name"])
        elif t == "mute":
            if w.engine.mic_on:
                w.toggle_mic()
        elif t == "fx":
            w.set_fx_enabled(st["on"])
        elif t == "stop":
            w.stop_all()

    def _unmute(self):
        if not self.win.engine.mic_on:
            self.win.toggle_mic()


class ComboDialog(BaseDialog):
    def __init__(self, win, combo=None):
        super().__init__(win, _("Combo"), 620, 560)
        self.win = win
        self.combo = clean_combo(combo or {"name": _("Mon combo"), "steps": []})
        self.lay.addWidget(lbl(_("Un raccourci, plusieurs actions. Exemple : voix « Démon » + rire maléfique + micro coupé 3 s."),
                               9.5, color=MUTED, wrap=True))
        self.name = QLineEdit(self.combo["name"]); self.name.setMaxLength(40)
        self.lay.addWidget(self.name)
        self.list = QListWidget(); self.list.setFont(font(10.5))
        self.list.setStyleSheet(f"QListWidget{{background:{SURFACE2}; border:1px solid {BORDER}; border-radius:12px; padding:6px; color:{TEXT};}}"
                                f"QListWidget::item{{padding:8px; border-radius:8px;}} QListWidget::item:selected{{background:{SURFACE3};}}")
        self.lay.addWidget(self.list, 1)
        row = QHBoxLayout(); row.setSpacing(8)
        add = Button(_("Ajouter une étape"), "plus", "ghost"); add.clicked.connect(lambda: self._add_menu(add))
        up = Button("▲", None, "ghost"); up.setFixedWidth(44); up.clicked.connect(lambda: self._move(-1))
        dn = Button("▼", None, "ghost"); dn.setFixedWidth(44); dn.clicked.connect(lambda: self._move(1))
        rm = Button("", "trash", "ghost"); rm.setFixedWidth(44); rm.clicked.connect(self._remove)
        row.addWidget(add); row.addStretch(1); row.addWidget(up); row.addWidget(dn); row.addWidget(rm)
        self.lay.addLayout(row)
        btns = QHBoxLayout()
        test = Button(_("Essayer"), "play", "ghost"); test.clicked.connect(lambda: self.win.combo_runner.run(self._value()))
        btns.addWidget(test); btns.addStretch(1)
        c = Button(_("Annuler"), None, "ghost"); c.clicked.connect(self.reject)
        ok = Button(_("Enregistrer"), None, "primary"); ok.clicked.connect(self.accept)
        btns.addWidget(c); btns.addWidget(ok)
        self.lay.addLayout(btns)
        self._fill()

    def _fill(self, select=None):
        self.list.clear()
        for st in self.combo["steps"]:
            it = QListWidgetItem(describe(self.win, st))
            self.list.addItem(it)
        if select is not None and 0 <= select < self.list.count():
            self.list.setCurrentRow(select)

    def _add(self, st):
        if len(self.combo["steps"]) >= MAX_STEPS:
            return
        self.combo["steps"].append(st)
        self._fill(len(self.combo["steps"]) - 1)

    def _ask_seconds(self, title):
        v, ok = QInputDialog.getDouble(self, title, _("Durée en secondes :"), 1.0, 0.1, MAX_WAIT, 1)
        return v if ok else None

    def _add_menu(self, btn):
        from dsp import PRESETS
        m = QMenu(self)
        sm = m.addMenu(icon("play", TEXT, 16), _("Jouer un son"))
        for f in self.win.cfg["favorites"]:
            sm.addAction(((f.get("emoji") or "") + "  " + f["name"]).strip(), lambda fid=f["id"]: self._add({"type": "sound", "id": fid}))
        vm = m.addMenu(icon("sparkles", TEXT, 16), _("Changer de voix"))
        for n in list(PRESETS) + [n for n in self.win.cfg.get("user_presets", {}) if n not in PRESETS]:
            vm.addAction(_(n) if n in PRESETS else n, lambda nm=n: self._add({"type": "preset", "name": nm}))
        m.addAction(icon("clock", TEXT, 16), _("Attendre…"),
                    lambda: (lambda v: v is not None and self._add({"type": "wait", "s": v}))(self._ask_seconds(_("Attendre"))))
        m.addAction(icon("micoff", TEXT, 16), _("Couper mon micro pendant…"),
                    lambda: (lambda v: v is not None and self._add({"type": "mute", "s": v}))(self._ask_seconds(_("Couper mon micro"))))
        m.addAction(_("Activer les effets voix"), lambda: self._add({"type": "fx", "on": True}))
        m.addAction(_("Désactiver les effets voix"), lambda: self._add({"type": "fx", "on": False}))
        m.addAction(icon("stop", TEXT, 16), _("Couper tous les sons"), lambda: self._add({"type": "stop"}))
        m.exec(btn.mapToGlobal(btn.rect().bottomLeft()))

    def _move(self, d):
        i = self.list.currentRow()
        j = i + d
        st = self.combo["steps"]
        if 0 <= i < len(st) and 0 <= j < len(st):
            st[i], st[j] = st[j], st[i]
            self._fill(j)

    def _remove(self):
        i = self.list.currentRow()
        if 0 <= i < len(self.combo["steps"]):
            self.combo["steps"].pop(i)
            self._fill(min(i, len(self.combo["steps"]) - 1))

    def _value(self):
        c = dict(self.combo)
        c["name"] = self.name.text().strip() or _("Combo")
        return clean_combo(c)

    def result_combo(self):
        return self._value()
