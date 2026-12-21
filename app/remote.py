# -*- coding: utf-8 -*-
"""Télécommande et API locale.

Boomsy sert une petite page web sur le réseau local : on scanne un QR code avec son téléphone et le
board s'affiche dessus. Les mêmes adresses servent à Stream Deck (action « Website » / requête HTTP)
et à OBS (source navigateur /obs qui affiche le son en cours).

Toutes les adresses demandent le jeton secret `t` (dans le QR code). Désactivé par défaut."""
import hmac
import json
import logging
import secrets
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

log = logging.getLogger("boomsy.remote")

DEFAULT_PORT = 8787


def new_token():
    return secrets.token_urlsafe(12)


def lan_ip():
    """Adresse de ce PC sur le réseau local (aucun paquet n'est envoyé)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.168.255.255", 1))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


def _ip_rank(ip):
    """Plus petit = plus probable que le téléphone puisse joindre cette adresse."""
    if ip.startswith(("127.", "169.254.", "0.")):
        return 99                                   # boucle locale, réseau non configuré
    if ip.startswith(("25.", "26.")) or ip.startswith("100.") and 64 <= int(ip.split(".")[1]) <= 127:
        return 50                                   # Hamachi, Radmin, Tailscale… (VPN de jeu)
    if ip.startswith("192.168.56.") or ip.startswith("192.168.99."):
        return 40                                   # VirtualBox
    if ip.startswith("192.168."):
        return 0                                    # box internet classique
    if ip.startswith("10."):
        return 5
    if ip.startswith("172."):
        b = int(ip.split(".")[1])
        return 30 if 16 <= b <= 31 else 60          # souvent Hyper-V / WSL / Docker
    return 20


def lan_ips():
    """Toutes les adresses IPv4 de ce PC, de la plus probable à la moins probable pour un téléphone en Wi-Fi."""
    ips = []
    default = lan_ip()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.append(info[4][0])
    except OSError:
        pass
    ips.append(default)
    seen, out = set(), []
    for ip in ips:
        if ip not in seen and _ip_rank(ip) < 99:
            seen.add(ip); out.append(ip)
    # à rang égal, l'adresse de la route par défaut passe devant
    out.sort(key=lambda ip: (_ip_rank(ip), ip != default))
    return out or ["127.0.0.1"]


class RemoteServer:
    """`actions` : objet avec state(), play(id), stop(), random(), preset(name), mic(), combo(id).
    Ses méthodes sont appelées depuis les fils du serveur : à elles de repasser sur le fil de l'interface."""

    def __init__(self, actions, token, port=DEFAULT_PORT, host="0.0.0.0"):
        self.actions, self.token, self.port, self.host = actions, token, port, host
        self.ip = None              # adresse affichée dans le lien / QR code (None : la plus probable)
        self.httpd = None
        self.thread = None

    @property
    def running(self):
        return self.httpd is not None

    def url(self, path="/"):
        host = (self.ip or lan_ips()[0]) if self.host in ("0.0.0.0", "") else self.host
        return f"http://{host}:{self.port}{path}?t={self.token}"

    def start(self):
        if self.httpd:
            return
        srv = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "Boomsy"

            def log_message(self, fmt, *args):
                log.debug("%s %s", self.address_string(), fmt % args)

            def _send(self, code, body, ctype="application/json; charset=utf-8"):
                data = body.encode("utf-8") if isinstance(body, str) else body
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.end_headers()
                self.wfile.write(data)

            def _json(self, obj, code=200):
                self._send(code, json.dumps(obj, ensure_ascii=False))

            def _route(self):
                u = urlparse(self.path)
                q = {k: v[0] for k, v in parse_qs(u.query).items()}
                if not hmac.compare_digest(q.get("t", ""), srv.token):
                    if u.path in ("/", "/obs"):
                        return self._send(403, PAGE_FORBIDDEN, "text/html; charset=utf-8")
                    return self._json({"ok": False, "error": "token"}, 403)
                a = srv.actions
                try:
                    if u.path == "/":
                        return self._send(200, PAGE_REMOTE, "text/html; charset=utf-8")
                    if u.path == "/obs":
                        return self._send(200, PAGE_OBS, "text/html; charset=utf-8")
                    if u.path in ("/logo.png", "/wordmark.png"):
                        return self._send(200, _asset(u.path[1:]), "image/png")
                    if u.path == "/api/state":
                        return self._json(a.state())
                    if u.path == "/api/play":
                        return self._json({"ok": bool(a.play(q.get("id", "")))})
                    if u.path == "/api/stop":
                        a.stop(); return self._json({"ok": True})
                    if u.path == "/api/random":
                        a.random(); return self._json({"ok": True})
                    if u.path == "/api/preset":
                        return self._json({"ok": bool(a.preset(q.get("name", "")))})
                    if u.path == "/api/mic":
                        return self._json({"ok": True, "mic_on": a.mic()})
                    if u.path == "/api/combo":
                        return self._json({"ok": bool(a.combo(q.get("id", "")))})
                except Exception as ex:
                    log.warning("Télécommande : %s en erreur", u.path, exc_info=True)
                    return self._json({"ok": False, "error": str(ex)}, 500)
                return self._json({"ok": False, "error": "not found"}, 404)

            do_GET = _route
            do_POST = _route

        self.httpd = ThreadingHTTPServer((self.host, self.port), Handler)
        self.httpd.daemon_threads = True
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True, name="boomsy-remote")
        self.thread.start()
        log.info("Télécommande active sur le port %d", self.port)

    def self_test(self, timeout=2.0):
        """Vérifie depuis ce PC que la télécommande répond sur l'adresse du QR code."""
        import urllib.request
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # jamais via un proxy
        try:
            with opener.open(self.url("/api/state"), timeout=timeout) as r:
                return r.status == 200
        except Exception:
            return False

    def stop(self):
        if not self.httpd:
            return
        h, self.httpd = self.httpd, None
        try:
            h.shutdown(); h.server_close()
        except Exception:
            log.warning("Arrêt de la télécommande", exc_info=True)
        log.info("Télécommande arrêtée")


PAGE_FORBIDDEN = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Boomsy</title><body style="background:#0c0d11;color:#f2f4f8;font-family:system-ui,sans-serif;display:grid;place-items:center;height:90vh;text-align:center">
<div><h2>Boomsy</h2><p>Lien invalide ou expiré.<br>Rescanne le QR code dans Boomsy (Réglages → Télécommande).</p>
<p style="color:#8a909c">Invalid or expired link. Scan the QR code again in Boomsy (Settings → Remote).</p></div>"""

def _asset(name):
    """Logo de Boomsy pour les pages web (lu une fois, puis gardé en mémoire)."""
    if name not in _ASSETS:
        import os
        import sys
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        try:
            with open(os.path.join(base, name), "rb") as f:
                _ASSETS[name] = f.read()
        except OSError:
            _ASSETS[name] = b""
    return _ASSETS[name]


_ASSETS = {}

PAGE_REMOTE = r"""<!doctype html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<meta name="theme-color" content="#0c0d11"><title>Boomsy</title>
<style>
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{margin:0;background:#0c0d11;color:#f2f4f8;font-family:Manrope,system-ui,-apple-system,"Segoe UI",sans-serif;padding-bottom:84px}
header{position:sticky;top:0;background:#0c0d11f0;backdrop-filter:blur(8px);padding:12px 14px 8px;display:flex;gap:8px;align-items:center;z-index:2}
.brand{display:flex;align-items:center;gap:6px;margin-right:auto}.brand img{height:22px}.brand img+img{height:13px}
button{font:inherit;font-weight:600;color:inherit;border:1px solid #22252d;background:#14161b;border-radius:8px;padding:8px 12px}
.ic{width:36px;height:36px;padding:0;display:grid;place-items:center}.ic svg{width:17px;height:17px}
#mic.off{background:#2a1117;border-color:#5a1c2a;color:#ff5470}
nav{display:flex;gap:6px;padding:4px 14px 10px;overflow-x:auto;position:sticky;top:56px;background:#0c0d11f0;z-index:2}
nav button{white-space:nowrap;font-size:13px;padding:7px 11px}
nav button.on{background:#eef0f4;color:#0b0c10;border-color:#eef0f4}
#grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:8px;padding:2px 14px 16px}
.pad{position:relative;min-height:58px;border-radius:8px;background:#111318;border:1px solid #23262e;padding:10px 10px 10px 14px;
text-align:left;font-size:14px;overflow:hidden;display:flex;align-items:center;gap:9px}
.pad:before{content:"";position:absolute;left:0;top:0;bottom:0;width:3px;background:var(--c)}
.pad .d{width:7px;height:7px;border-radius:50%;background:var(--c);flex:none}
.pad .p{position:absolute;left:0;top:0;bottom:0;background:var(--c);opacity:.14;width:0;transition:width .3s linear}
.pad.on{border-color:var(--c)}
.pad:active{transform:scale(.97)}
.voices{padding:0 14px 16px}
.voice{display:flex;width:100%;align-items:center;justify-content:space-between;text-align:left;background:none;border:0;
border-bottom:1px solid #1a1d23;border-radius:0;padding:12px 4px}
.voice b{display:block;font-size:15px}.voice small{color:#8a909c;font-weight:400;font-size:12px}
.voice i{color:#a3d63a;font-style:normal;visibility:hidden}.voice.on i{visibility:visible}
#msg{color:#8a909c;text-align:center;padding:30px}
footer{position:fixed;left:12px;right:12px;bottom:12px;background:#0d0e12;border:1px solid #22252d;border-radius:12px;
padding:10px 10px 10px 14px;display:flex;align-items:center;gap:10px}
footer div{flex:1;min-width:0}footer b{display:block;font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
footer small{color:#8a909c;font-size:12px}
#stop{background:#2a1117;border-color:#5a1c2a;color:#ff5470}
</style></head><body>
<header><span class="brand"><img id="lg" alt=""><img id="wm" alt="Boomsy"></span>
<button id="mic" class="ic" aria-label="Micro"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg></button>
<button id="rnd" class="ic" aria-label="Hasard"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="4" width="16" height="16" rx="3.5"/><circle cx="9" cy="9" r="1.3" fill="currentColor"/><circle cx="15" cy="9" r="1.3" fill="currentColor"/><circle cx="9" cy="15" r="1.3" fill="currentColor"/><circle cx="15" cy="15" r="1.3" fill="currentColor"/></svg></button></header>
<nav id="tabs"></nav><div id="grid"></div><div id="msg"></div>
<footer><div><b id="np"></b><small id="sub"></small></div><button id="stop">&#9632; <span id="stopt">Stop</span></button></footer>
<script>
const T=new URLSearchParams(location.search).get("t");
document.getElementById("lg").src="/logo.png?t="+encodeURIComponent(T);document.getElementById("wm").src="/wordmark.png?t="+encodeURIComponent(T);
const G=["#38d5ff","#0a84ff","#2fe0a0","#ff6b3d","#7c3aed","#06b6d4","#facc15","#a855f7","#84cc16","#64748b"];
let S=null,tab="__all__",built="";
const api=(p,q={})=>fetch("/api/"+p+"?"+new URLSearchParams({...q,t:T}),{method:"POST"}).then(r=>r.json());
function tabs(){const t=[["__all__",S.labels.all]];if(S.sounds.some(s=>s.pinned))t.push(["__pinned__",S.labels.pinned]);
S.folders.forEach(f=>t.push([f,f]));t.push(["__voices__",S.labels.voices]);return t}
function render(){const key=JSON.stringify([tab,S.sounds.map(s=>[s.id,s.name,s.color]),S.presets,S.folders]);
if(key===built)return update();built=key;
const nav=document.getElementById("tabs");nav.innerHTML="";for(const [k,l] of tabs()){const b=document.createElement("button");b.textContent=l;if(k===tab)b.className="on";b.onclick=()=>{tab=k;render()};nav.append(b)}
const g=document.getElementById("grid");g.innerHTML="";g.className="";document.getElementById("msg").textContent="";
if(tab==="__voices__"){g.className="voices";for(const p of S.presets){const b=document.createElement("button");b.className="voice";b.dataset.preset=p.name;
b.innerHTML="<span><b></b><small></small></span><i>&#10003;</i>";b.querySelector("b").textContent=p.label;b.querySelector("small").textContent=p.desc||"";
b.onclick=()=>api("preset",{name:p.name}).then(poll);g.append(b)}}
else{const list=S.sounds.filter(s=>tab==="__all__"||(tab==="__pinned__"?s.pinned:s.folder===tab));
document.getElementById("msg").textContent=list.length?"":S.labels.empty;
list.forEach(s=>{const b=document.createElement("button");b.className="pad";b.dataset.id=s.id;b.style.setProperty("--c",G[(s.color??s.index)%G.length]);
b.innerHTML=`<span class="p"></span><span class="d"></span><span class="n"></span>`;b.querySelector(".n").textContent=s.name;
b.onclick=()=>{navigator.vibrate&&navigator.vibrate(15);api("play",{id:s.id})};g.append(b)})}
update()}
function update(){document.getElementById("mic").className="ic"+(S.mic_on?"":" off");
document.querySelectorAll(".pad[data-id]").forEach(b=>{const p=S.playing[b.dataset.id];b.classList.toggle("on",p!==undefined);b.querySelector(".p").style.width=p===undefined?"0":(p*100)+"%"});
document.querySelectorAll(".voice").forEach(b=>b.classList.toggle("on",b.dataset.preset===S.preset));
const ids=Object.keys(S.playing);const snd=ids.length?S.sounds.find(x=>x.id===ids[ids.length-1]):null;
document.getElementById("np").textContent=snd?snd.name:S.labels.ready;
const pr=S.presets.find(p=>p.name===S.preset);
document.getElementById("sub").textContent=pr&&S.preset!=="Naturelle"?S.labels.voice.replace("{p}",pr.label):S.labels.connected;
document.getElementById("stopt").textContent=S.labels.stop}
function poll(){fetch("/api/state?t="+encodeURIComponent(T)).then(r=>r.json()).then(s=>{S=s;render()}).catch(()=>{document.getElementById("msg").textContent="Boomsy ?"})}
document.getElementById("stop").onclick=()=>api("stop");document.getElementById("rnd").onclick=()=>api("random");
document.getElementById("mic").onclick=()=>api("mic").then(poll);
poll();setInterval(poll,1000);
</script></body></html>"""

PAGE_OBS = r"""<!doctype html>
<html><head><meta charset="utf-8"><title>Boomsy OBS</title>
<style>
html,body{margin:0;background:transparent;font-family:Manrope,"Segoe UI",system-ui,sans-serif}
#np{position:relative;display:inline-flex;align-items:center;gap:14px;margin:16px;padding:14px 20px 16px 16px;border-radius:12px;color:#f2f4f8;
background:#0d0e12f2;border:1px solid #2a2e37;box-shadow:0 10px 30px #0009;opacity:0;transform:translateY(10px);transition:all .25s;overflow:hidden;min-width:300px}
#np.on{opacity:1;transform:none}
#lg{width:38px;height:38px}
#t small{display:block;font-size:12px;font-weight:700;letter-spacing:1px;text-transform:uppercase;color:var(--c,#a3d63a)}
#t b{display:block;font-size:24px;font-weight:700;max-width:520px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#w{display:flex;align-items:center;gap:3px;height:34px;margin-left:auto;padding-left:12px}
#w i{display:block;width:3px;border-radius:2px;background:var(--c,#a3d63a);animation:b .8s ease-in-out infinite alternate}
@keyframes b{from{height:6px}to{height:30px}}
#bar{position:absolute;left:0;bottom:0;height:3px;background:var(--c,#a3d63a);width:0;transition:width .3s linear}
</style></head><body><div id="np"><img id="lg" alt=""><div id="t"><small id="lab"></small><b id="n"></b></div><div id="w"></div><div id="bar"></div></div>
<script>
const T=new URLSearchParams(location.search).get("t");document.getElementById("lg").src="/logo.png?t="+encodeURIComponent(T);
const G=["#38d5ff","#0a84ff","#2fe0a0","#ff6b3d","#7c3aed","#06b6d4","#facc15","#a855f7","#84cc16","#64748b"];
const W=document.getElementById("w");for(let i=0;i<12;i++){const e=document.createElement("i");e.style.animationDelay=(-(i*37%100)/100)+"s";e.style.animationDuration=(.5+(i*53%50)/100)+"s";W.append(e)}
function poll(){fetch("/api/state?t="+encodeURIComponent(T)).then(r=>r.json()).then(s=>{const ids=Object.keys(s.playing);const np=document.getElementById("np");
if(!ids.length){np.className="";return}const id=ids[ids.length-1];const snd=s.sounds.find(x=>x.id===id);if(!snd)return;
np.style.setProperty("--c",G[(snd.color??snd.index)%G.length]);document.getElementById("lab").textContent=(s.labels&&s.labels.now)||"";
document.getElementById("n").textContent=snd.name;document.getElementById("bar").style.width=(s.playing[id]*100)+"%";np.className="on"}).catch(()=>{})}
poll();setInterval(poll,300);
</script></body></html>"""
