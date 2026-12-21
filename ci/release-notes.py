"""Construit la description de la Release GitHub à partir de CHANGELOG.md (anglais) et CHANGELOG.fr.md (français).

La version anglaise est affichée en premier ; la française suit dans un bloc repliable, après le repère
<!-- boomsy:fr --> que Boomsy utilise pour montrer les nouveautés dans la langue choisie (updater.notes_for).
Avec --sha256 <empreinte>, un paragraphe « Vérifier le téléchargement » (empreinte SHA-256 et lien VirusTotal)
est ajouté à la fin de chaque langue. Chaque langue se termine par l'invitation à Boomsy Community (Fluxer).
Usage : python ci/release-notes.py 4.3.0 sortie.md [--sha256 <empreinte>]"""
import re
import sys
from pathlib import Path

FR_MARK = "<!-- boomsy:fr -->"
COMMUNITY = "https://fluxer.gg/3VUMqnJb"
ROOT = Path(__file__).resolve().parent.parent


def section(name, version):
    text = ROOT.joinpath(name).read_text(encoding="utf-8")
    m = re.search(rf"^## Boomsy {re.escape(version)}[ \t]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m or not m.group(1).strip():
        sys.exit(f"Aucune section « ## Boomsy {version} » dans {name} : ajoute les nouveautés avant de publier.")
    return m.group(1).strip()


def build(version, sha256=None):
    en, fr = section("CHANGELOG.md", version), section("CHANGELOG.fr.md", version)
    if sha256:
        ven, vfr = verification(sha256)
        en, fr = f"{en}\n\n{ven}", f"{fr}\n\n{vfr}"
    cen, cfr = community()
    en, fr = f"{en}\n\n{cen}", f"{fr}\n\n{cfr}"
    return f"{en}\n\n<details>\n<summary>Version française</summary>\n\n{FR_MARK}\n\n{fr}\n\n</details>\n"


def community():
    """Paragraphes anglais et français qui invitent à rejoindre Boomsy Community sur Fluxer."""
    en = ("### Join the community\n"
          f"Help, sound sharing, new versions first: join **[Boomsy Community on Fluxer]({COMMUNITY})**.")
    fr = ("### Rejoindre la communauté\n"
          f"Aide, partage de sons, nouvelles versions en premier : rejoins **[Boomsy Community sur Fluxer]({COMMUNITY})**.")
    return en, fr


def verification(sha256):
    """Paragraphes anglais et français pour vérifier le Setup : empreinte SHA-256 et analyse VirusTotal."""
    sha256 = sha256.strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", sha256):
        sys.exit(f"Empreinte SHA-256 invalide : {sha256!r}")
    url = f"https://www.virustotal.com/gui/file/{sha256}"
    en = ("### Verify the download\n"
          f"- SHA-256 of `Boomsy-Setup`: `{sha256}`\n"
          f"- [VirusTotal scan of this installer]({url})")
    fr = ("### Vérifier le téléchargement\n"
          f"- SHA-256 de `Boomsy-Setup` : `{sha256}`\n"
          f"- [Analyse VirusTotal de cet installateur]({url})")
    return en, fr




if __name__ == "__main__":
    version, out = sys.argv[1], sys.argv[2]
    sha256 = sys.argv[sys.argv.index("--sha256") + 1] if "--sha256" in sys.argv else None
    body = build(version, sha256)
    Path(out).write_text(body, encoding="utf-8")
    print(body)
