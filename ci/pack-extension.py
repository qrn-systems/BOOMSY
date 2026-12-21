"""Prépare le zip de Boomsy Clip pour le Chrome Web Store et Microsoft Edge Add-ons.

Vérifie le manifeste, les icônes et les traductions (français et anglais), puis zippe le contenu de
app/extension avec manifest.json à la racine.
Usage : python ci/pack-extension.py [dossier_de_sortie]   ->   Boomsy-Clip-<version>.zip"""
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXT = ROOT / "app" / "extension"
LOCALES = ("en", "fr")


def check():
    """Renvoie le manifeste après vérification. Lève ValueError en cas de problème."""
    m = json.loads((EXT / "manifest.json").read_text(encoding="utf-8"))
    if m.get("manifest_version") != 3:
        raise ValueError("manifest_version doit valoir 3")
    if not re.fullmatch(r"\d+(\.\d+){0,3}", m.get("version", "")):
        raise ValueError(f"version invalide : {m.get('version')!r}")
    for size, rel in m.get("icons", {}).items():
        if not (EXT / rel).is_file():
            raise ValueError(f"icône {size} manquante : {rel}")
    keys = None
    for loc in LOCALES:
        msgs = json.loads((EXT / "_locales" / loc / "messages.json").read_text(encoding="utf-8"))
        if keys is not None and set(msgs) != keys:
            raise ValueError(f"_locales/{loc} n'a pas les mêmes textes que _locales/{LOCALES[0]} : "
                             f"{sorted(set(msgs) ^ keys)}")
        keys = set(msgs)
    used = set(re.findall(r"__MSG_(\w+)__", json.dumps(m)))
    for js in EXT.glob("*.js"):
        used |= set(re.findall(r"""\bt\(\s*["'](\w+)["']""", js.read_text(encoding="utf-8")))
    for html in EXT.glob("*.html"):
        used |= set(re.findall(r'data-i18n(?:-title)?="(\w+)"', html.read_text(encoding="utf-8")))
    missing = sorted(used - keys)
    if missing:
        raise ValueError(f"textes absents des traductions : {missing}")
    if len(m.get("description", "")) > 132 and not m["description"].startswith("__MSG_"):
        raise ValueError("description de plus de 132 caractères (limite du Chrome Web Store)")
    for loc in LOCALES:
        d = json.loads((EXT / "_locales" / loc / "messages.json").read_text(encoding="utf-8"))["extDesc"]["message"]
        if len(d) > 132:
            raise ValueError(f"extDesc ({loc}) dépasse 132 caractères : {len(d)}")
    return m


def files():
    return sorted(p for p in EXT.rglob("*") if p.is_file() and not p.name.startswith(".") and "__pycache__" not in p.parts)


def pack(out_dir):
    m = check()
    out = Path(out_dir) / f"Boomsy-Clip-{m['version']}.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files():
            z.write(p, p.relative_to(EXT).as_posix())
    return out


if __name__ == "__main__":
    try:
        path = pack(sys.argv[1] if len(sys.argv) > 1 else ROOT / "dist")
    except ValueError as ex:
        sys.exit(f"Boomsy Clip : {ex}")
    print(path)
