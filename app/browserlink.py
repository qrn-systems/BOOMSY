# -*- coding: utf-8 -*-
"""Lien avec l'extension navigateur « Boomsy Clip ».

L'extension capte le son d'un onglet (YouTube, TikTok, Twitch…) et envoie le morceau gardé à Boomsy,
qui le range dans le dossier « Captures » du board. Elle peut aussi envoyer l'adresse d'un fichier audio
(clic droit → « Ajouter à Boomsy »).

Sécurité :
- le serveur n'écoute que sur 127.0.0.1 (jamais sur le réseau) ;
- seules les requêtes venant d'une extension (en-tête Origin chrome-extension:// ou moz-extension://)
  sont acceptées : une page web ne peut pas forger cet en-tête ;
- l'envoi de sons demande un jeton, donné à l'extension seulement après un « Autoriser » dans Boomsy."""
import hmac
import io
import json
import logging
import os
import re
import secrets
import tempfile
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

import numpy as np

log = logging.getLogger("boomsy.browserlink")

PORTS = (8788, 8789, 8790, 8791)       # l'extension essaie ces ports dans cet ordre
MAX_CLIP_BYTES = 60 * 1024 * 1024      # ~5 min de WAV stéréo 48 kHz 16 bits
MAX_URL_BYTES = 30 * 1024 * 1024
EXT_ORIGINS = ("chrome-extension://", "moz-extension://")   # Chrome, Edge, Brave, Opera / Firefox
AUDIO_EXT = {"audio/mpeg": ".mp3", "audio/mp3": ".mp3", "audio/wav": ".wav", "audio/x-wav": ".wav",
             "audio/wave": ".wav", "audio/ogg": ".ogg", "audio/flac": ".flac", "audio/x-flac": ".flac"}


def new_token():
    return secrets.token_urlsafe(18)


def clean_name(s, default):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    # « Vidéo drôle - YouTube » → « Vidéo drôle »
    s = re.sub(r"\s*[-|–]\s*(YouTube|TikTok|Twitch|Twitter|X|Instagram|Facebook|Reddit|Dailymotion|SoundCloud)\s*$", "", s, flags=re.I)
    s = re.sub(r"^\(\d+\)\s*", "", s)     # « (3) Titre » : compteur de notifications
    return s[:60] or default


def is_extension_origin(origin):
    return bool(origin) and origin.startswith(EXT_ORIGINS)


def decode_wav(data):
    """Octets WAV → tableau (trames × 2) float32 et fréquence. Lève ValueError si illisible."""
    import soundfile as sf
    try:
        y, sr = sf.read(io.BytesIO(data), dtype="float32", always_2d=True)
    except Exception as ex:
        raise ValueError(f"audio illisible ({ex})") from ex
    if y.shape[1] == 1:
        y = np.repeat(y, 2, axis=1)
    elif y.shape[1] > 2:
        y = y[:, :2]
    return y, sr


class BrowserLink:
    """`actions` : objet avec
    - pair(browser) -> bool : demande à l'utilisateur d'autoriser l'extension (bloquant) ;
    - add_clip(path, name, edit) -> id du son ou None ;
    - info() -> dict (version, dossier…).
    Ses méthodes sont appelées depuis les fils du serveur."""

    def __init__(self, actions, token, sounds_dir, ports=None):
        self.actions, self.token, self.sounds_dir = actions, token, sounds_dir
        self.ports = tuple(ports or PORTS)
        self.port = None
        self.httpd = None
        self._pair_lock = threading.Lock()

    @property
    def running(self):
        return self.httpd is not None

    def start(self):
        """Démarre sur le premier port libre. Lève OSError si aucun ne l'est."""
        if self.httpd:
            return
        handler = self._handler()
        last = None
        for p in self.ports:
            try:
                self.httpd = ThreadingHTTPServer(("127.0.0.1", p), handler)
                self.port = p
                break
            except OSError as ex:
                last = ex
        if self.httpd is None:
            raise last or OSError("aucun port libre")
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True, name="boomsy-browserlink").start()
        log.info("Lien extension navigateur actif sur 127.0.0.1:%d", self.port)

    def stop(self):
        if not self.httpd:
            return
        h, self.httpd = self.httpd, None
        try:
            h.shutdown(); h.server_close()
        except Exception:
            log.warning("Arrêt du lien extension", exc_info=True)

    # ------------------------------------------------------------------ actions
    def _check_token(self, given):
        return bool(self.token) and hmac.compare_digest(str(given or ""), self.token)

    def save_clip(self, data, name, edit):
        """WAV reçu → fichier dans le dossier des sons, ajouté au board. Renvoie (code, réponse)."""
        from pccapture import trim_silence
        y, sr = decode_wav(data)
        y = trim_silence(y, sr)
        if len(y) < sr * 0.1 or float(np.abs(y).max()) < 1e-4:
            return 422, {"ok": False, "error": "silence"}
        import soundfile as sf
        os.makedirs(self.sounds_dir, exist_ok=True)
        path = os.path.join(self.sounds_dir, f"web_{uuid.uuid4().hex[:8]}.wav")
        sf.write(path, y, sr, subtype="PCM_16")
        fid = self.actions.add_clip(path, name, edit)
        if not fid:
            return 500, {"ok": False, "error": "add"}
        return 200, {"ok": True, "id": fid, "seconds": round(len(y) / sr, 2)}

    def save_url(self, url, name, edit):
        u = urlparse(url or "")
        if u.scheme not in ("http", "https") or not u.netloc:
            return 400, {"ok": False, "error": "url"}
        import requests
        with requests.get(url, stream=True, timeout=(5, 20), headers={"User-Agent": "Boomsy"}) as r:
            r.raise_for_status()
            ctype = r.headers.get("Content-Type", "").split(";")[0].strip().lower()
            ext = os.path.splitext(u.path)[1].lower()
            ext = ext if ext in (".mp3", ".wav", ".ogg", ".flac") else AUDIO_EXT.get(ctype)
            if not ext:
                return 415, {"ok": False, "error": "type"}
            buf = bytearray()
            for chunk in r.iter_content(65536):
                buf += chunk
                if len(buf) > MAX_URL_BYTES:
                    return 413, {"ok": False, "error": "size"}
        os.makedirs(self.sounds_dir, exist_ok=True)
        path = os.path.join(self.sounds_dir, f"web_{uuid.uuid4().hex[:8]}{ext}")
        with open(path, "wb") as f:
            f.write(buf)
        default = unquote(os.path.splitext(os.path.basename(u.path))[0]) or "Son du web"
        fid = self.actions.add_clip(path, clean_name(name, default) if name else clean_name(default, "Son du web"), edit)
        if not fid:
            try:
                os.remove(path)
            except OSError:
                pass
            return 422, {"ok": False, "error": "decode"}
        return 200, {"ok": True, "id": fid}

    def convert_clip(self, data, name, fmt):
        """WAV reçu → octets dans le format demandé (rien n'est gardé dans Boomsy). Renvoie (code, octets ou réponse)."""
        import convert
        if fmt not in convert.FORMATS:
            return 415, {"ok": False, "error": "format"}
        decode_wav(data)                       # l'extension n'envoie que du WAV : tout autre contenu est refusé
        with tempfile.TemporaryDirectory(prefix="boomsy-convert-") as td:
            dst = os.path.join(td, "clip." + fmt)
            convert.convert(io.BytesIO(data), dst, fmt, title=name)
            with open(dst, "rb") as f:
                return 200, f.read()

    # ------------------------------------------------------------------ HTTP
    def _handler(self):
        link = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "Boomsy"

            def log_message(self, fmt, *args):
                log.debug("%s", fmt % args)

            def _json(self, obj, code=200):
                self._send(json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", code)

            def _send(self, data, ctype, code=200):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(data)

            def _body(self, limit):
                n = int(self.headers.get("Content-Length") or 0)
                if n <= 0 or n > limit:
                    return None
                return self.rfile.read(n)

            def do_GET(self):
                # rien n'est servi aux navigateurs : toutes les actions passent par POST depuis l'extension
                self._json({"ok": False, "error": "method"}, 405)

            do_OPTIONS = do_GET

            def do_POST(self):
                if not is_extension_origin(self.headers.get("Origin", "")):
                    return self._json({"ok": False, "error": "origin"}, 403)
                path = urlparse(self.path).path
                token_ok = link._check_token(self.headers.get("X-Boomsy-Token"))
                try:
                    if path == "/status":
                        info = dict(link.actions.info() or {})
                        info.update(app="Boomsy", ok=True, paired=token_ok)
                        return self._json(info)
                    if path == "/pair":
                        if token_ok:
                            return self._json({"ok": True, "token": link.token})
                        if not link._pair_lock.acquire(blocking=False):
                            return self._json({"ok": False, "error": "busy"}, 429)
                        try:
                            raw = self._body(4096) or b"{}"
                            browser = str(json.loads(raw).get("browser") or "")[:40]
                            if not link.actions.pair(browser):
                                return self._json({"ok": False, "error": "denied"}, 403)
                            return self._json({"ok": True, "token": link.token})
                        finally:
                            link._pair_lock.release()
                    if not token_ok:
                        return self._json({"ok": False, "error": "token"}, 401)
                    edit = self.headers.get("X-Boomsy-Edit") == "1"
                    if path == "/clip":
                        data = self._body(MAX_CLIP_BYTES)
                        if data is None:
                            return self._json({"ok": False, "error": "size"}, 413)
                        name = clean_name(unquote(self.headers.get("X-Boomsy-Name") or ""), "Capture")
                        code, obj = link.save_clip(data, name, edit)
                        return self._json(obj, code)
                    if path == "/convert":
                        data = self._body(MAX_CLIP_BYTES)
                        if data is None:
                            return self._json({"ok": False, "error": "size"}, 413)
                        fmt = str(self.headers.get("X-Boomsy-Format") or "").lower()
                        name = clean_name(unquote(self.headers.get("X-Boomsy-Name") or ""), "Capture")
                        code, out = link.convert_clip(data, name, fmt)
                        if code != 200:
                            return self._json(out, code)
                        from convert import MIME
                        return self._send(out, MIME[fmt])
                    if path == "/url":
                        raw = self._body(16384)
                        req = json.loads(raw or b"{}")
                        code, obj = link.save_url(str(req.get("url") or ""), str(req.get("name") or ""),
                                                  bool(req.get("edit")))
                        return self._json(obj, code)
                except ValueError as ex:
                    return self._json({"ok": False, "error": str(ex)}, 400)
                except Exception as ex:
                    log.warning("Extension navigateur : %s en erreur", path, exc_info=True)
                    return self._json({"ok": False, "error": str(ex)}, 500)
                return self._json({"ok": False, "error": "not found"}, 404)

        return Handler
