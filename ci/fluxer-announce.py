"""Annonce une version de Boomsy sur le serveur Fluxer « Boomsy Community » (bot Boomsy).

Salons #announcements / #annonces et #changelog / #notes-de-version, avec la mention des abonnés aux versions.
Les nouveautés viennent de CHANGELOG.md (anglais) et CHANGELOG.fr.md (français).
Sans FLUXER_BOT_TOKEN, ne fait rien (avertissement). --dry-run affiche les messages sans les envoyer.
Usage : python ci/fluxer-announce.py 4.5.0 https://github.com/.../releases/tag/v4.5.0 [--dry-run]"""
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = os.environ.get("FLUXER_API", "https://fluxer.com/api/v1")
COLOR = 13041469
FOOTER = {"text": "Boomsy · QRN Systems"}

# salons et rôles du serveur (identifiants publics, pas des secrets)
EN, FR = "en", "fr"
CHANNELS = {EN: ["1582179380241641473", "1582179475305537538"], FR: ["1582739298065584128", "1582739120197738498"]}
ROLES = {EN: "1582722886358016000", FR: "1582746374238117891"}            # Release Notifications / Versions FR
DOWNLOAD = {EN: "1582399897456353282", FR: "1582739121581854722"}         # #download / #téléchargement

TEXT = {
    EN: {"title": "Boomsy {v} is out",
         "intro": "A new version of Boomsy is out, free for Windows 10/11. Installed apps offer the update on their own; new here? Grab it in <#{dl}>.",
         "download": "Download"},
    FR: {"title": "Boomsy {v} est disponible",
         "intro": "Une nouvelle version de Boomsy est sortie, gratuite pour Windows 10/11. Les apps installées proposent la mise à jour toutes seules ; nouveau ici ? Téléchargez-la dans <#{dl}>.",
         "download": "Télécharger"},
}


def changes(name, version):
    """Section « ## Boomsy x.y.z » du CHANGELOG."""
    text = ROOT.joinpath(name).read_text(encoding="utf-8")
    for v in (version,):
        m = re.search(rf"^## Boomsy {re.escape(v)}[ \t]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
        if m and m.group(1).strip():
            return m.group(1).strip()
    return ""


def shorten(md, limit=3000):
    """Titres ### en gras, liste raccourcie proprement à la limite d'un embed."""
    md = re.sub(r"^### (.+)$", r"**\1**", md, flags=re.M)
    if len(md) <= limit:
        return md
    cut = md[:limit].rsplit("\n", 1)[0]
    return cut + "\n…"


def messages(version, url):
    out = []
    for lang, name in ((EN, "CHANGELOG.md"), (FR, "CHANGELOG.fr.md")):
        t = TEXT[lang]
        intro = t["intro"].format(dl=DOWNLOAD[lang])
        body = intro + "\n\n" + shorten(changes(name, version)) + f"\n\n**[{t['download']}]({url})**"
        payload = {
            "content": f"<@&{ROLES[lang]}>",
            "allowed_mentions": {"roles": [ROLES[lang]]},
            "embeds": [{"title": t["title"].format(v=version), "url": url, "description": body,
                        "color": COLOR, "footer": FOOTER}],
        }
        for ch in CHANNELS[lang]:
            out.append((ch, payload))
    return out


def post(token, channel, payload):
    req = urllib.request.Request(f"{API}/channels/{channel}/messages", data=json.dumps(payload).encode(),
                                 headers={"Authorization": f"Bot {token}", "Content-Type": "application/json",
                                          "User-Agent": "Boomsy-Release"}, method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.status


def main(argv):
    version, url = argv[1], argv[2]
    dry = "--dry-run" in argv
    token = os.environ.get("FLUXER_BOT_TOKEN", "").strip()
    if not dry and not token:
        print("::warning::FLUXER_BOT_TOKEN absent : pas d'annonce sur Fluxer (voir docs/PUBLIER-UNE-MISE-A-JOUR.md)")
        return 0
    for ch, payload in messages(version, url):
        if dry:
            print(ch, json.dumps(payload, ensure_ascii=False, indent=1))
            continue
        try:
            print(f"salon {ch} : {post(token, ch, payload)}")
        except Exception as ex:          # une annonce ratée ne doit pas faire échouer la Release publiée
            print(f"::warning::annonce Fluxer ratée dans le salon {ch} : {ex}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
