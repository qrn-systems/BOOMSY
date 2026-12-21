# -*- coding: utf-8 -*-
"""Journal d'erreurs de Boomsy.

Écrit dans %APPDATA%\\Boomsy\\logs\\boomsy.log (1 Mo max, 3 anciennes copies gardées) :
démarrage, périphériques audio, erreurs affichées à l'utilisateur et exceptions non rattrapées.
Les plantages natifs (pilote audio, Qt…) vont dans crash.log via faulthandler, puis sont recopiés
dans boomsy.log au lancement suivant, avec la date.

Quand un utilisateur signale un bug, il suffit de lui demander le dossier « logs »
(Réglages > Qualité audio > Ouvrir le journal d'erreurs).
"""
import faulthandler
import logging
import logging.handlers
import os
import platform
import sys
import threading

from paths import DATA_DIR

LOG_DIR = os.path.join(DATA_DIR, "logs")
LOG_PATH = os.path.join(LOG_DIR, "boomsy.log")
CRASH_PATH = os.path.join(LOG_DIR, "crash.log")
MAX_BYTES = 1024 * 1024
BACKUPS = 3
MAX_REPEATS = 20        # un même message n'est écrit que 20 fois par session (pas de journal inondé)

log = logging.getLogger("boomsy")
_state = {"done": False, "crash_file": None}


class _RepeatFilter(logging.Filter):
    def __init__(self):
        super().__init__()
        self.seen = {}
        self.lock = threading.Lock()

    def filter(self, record):
        try:
            key = (record.name, record.levelno, record.getMessage()[:300])
        except Exception:
            return True
        with self.lock:
            n = self.seen.get(key, 0) + 1
            if len(self.seen) < 5000 or key in self.seen:
                self.seen[key] = n
        if n == MAX_REPEATS:
            record.msg = str(record.msg) + "  [message répété : les suivants identiques sont masqués]"
        return n <= MAX_REPEATS


def _version_line(version):
    frozen = "exe" if getattr(sys, "frozen", False) else "sources"
    return (f"Boomsy {version} ({frozen}) — {platform.platform()} — Python {sys.version.split()[0]} "
            f"— pid {os.getpid()}")


def _import_previous_crash():
    """Recopie dans le journal le plantage natif de la session précédente, s'il y en a un."""
    try:
        if os.path.getsize(CRASH_PATH) == 0:
            return
        with open(CRASH_PATH, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()[-8000:]
        log.error("Plantage de la session précédente (trace native) :\n%s", text.rstrip())
        open(CRASH_PATH, "w").close()
    except FileNotFoundError:
        pass
    except Exception:
        log.warning("Lecture de crash.log impossible", exc_info=True)


def _enable_faulthandler():
    try:
        f = open(CRASH_PATH, "a", encoding="utf-8")
        faulthandler.enable(file=f, all_threads=True)
        _state["crash_file"] = f          # doit rester ouvert jusqu'à la fin du programme
    except Exception:
        log.warning("faulthandler indisponible", exc_info=True)


def _install_hooks():
    prev_hook = sys.excepthook

    def excepthook(tp, val, tb):
        if not issubclass(tp, KeyboardInterrupt):
            log.critical("Exception non rattrapée", exc_info=(tp, val, tb))
        if prev_hook is not None:
            try:
                prev_hook(tp, val, tb)
            except Exception:
                pass
    sys.excepthook = excepthook

    def thread_hook(args):
        if args.exc_type is SystemExit:
            return
        name = args.thread.name if args.thread is not None else "?"
        log.error("Exception non rattrapée dans le fil « %s »", name,
                  exc_info=(args.exc_type, args.exc_value, args.exc_traceback))
    threading.excepthook = thread_hook


def setup(version="?"):
    """À appeler une fois, au tout début de main(). Ne lève jamais d'exception."""
    if _state["done"]:
        return log
    _state["done"] = True
    log.setLevel(logging.INFO)
    log.propagate = False
    fmt = logging.Formatter("%(asctime)s %(levelname)-8s [%(threadName)s] %(module)s: %(message)s",
                            "%Y-%m-%d %H:%M:%S")
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        fh = logging.handlers.RotatingFileHandler(LOG_PATH, maxBytes=MAX_BYTES, backupCount=BACKUPS,
                                                  encoding="utf-8", delay=True)
        fh.setFormatter(fmt)
        fh.addFilter(_RepeatFilter())
        log.addHandler(fh)
    except Exception:
        log.addHandler(logging.NullHandler())   # dossier non inscriptible : Boomsy marche quand même
    if sys.stderr is not None and not getattr(sys, "frozen", False):
        sh = logging.StreamHandler(sys.stderr)  # en développement, on voit aussi les avertissements
        sh.setLevel(logging.WARNING)
        sh.setFormatter(fmt)
        log.addHandler(sh)
    log.info("—— démarrage : %s", _version_line(version))
    _import_previous_crash()
    _enable_faulthandler()
    _install_hooks()
    return log


def qt_message_handler(mode, context, message):
    """Messages internes de Qt : seuls les avertissements et erreurs vont au journal."""
    try:
        from PySide6.QtCore import QtMsgType
        level = {QtMsgType.QtWarningMsg: logging.WARNING, QtMsgType.QtCriticalMsg: logging.ERROR,
                 QtMsgType.QtFatalMsg: logging.CRITICAL}.get(mode)
        if level is not None:
            log.log(level, "Qt : %s", message)
    except Exception:
        pass
