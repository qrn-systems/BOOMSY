# -*- coding: utf-8 -*-
"""Télécharge la bibliothèque RNNoise précompilée dont Boomsy a besoin pour compiler.

rnnoise.dll (Windows) / librnnoise.so (Linux) n'est pas versionné dans le dépôt :
ce script le récupère dans la roue officielle du projet pyrnnoise sur PyPI
(version épinglée, empreinte SHA-256 vérifiée) et le copie à côté de denoise.py.

    python get_rnnoise.py            # bibliothèque pour la plateforme courante
    python get_rnnoise.py --windows  # forcer rnnoise.dll (ex. depuis Linux)

Licences : RNNoise est sous licence BSD 3 clauses (Xiph.Org / Mozilla), le binaire
de pyrnnoise sous Apache 2.0. Les avis correspondants sont dans
THIRD-PARTY-NOTICES.txt et RNNOISE-LICENSE.txt, qu'il faut livrer avec le binaire.
"""
import argparse
import hashlib
import io
import os
import sys
import urllib.request
import zipfile

VERSION = "0.4.6"
_FILES = "https://files.pythonhosted.org/packages/"
WHEELS = {
    "windows": {
        "url": _FILES + "e3/a0/d15da42873e1a8474c9147de59845345ba91e495e6a2f505dfd30d39cfde/"
               "pyrnnoise-0.4.6-py3-none-win_amd64.whl",
        "sha256": "f34c07815581e110a84e820e7abf452578ad6d2d8af4b4178e2541d247e2d634",
        "member": "pyrnnoise-0.4.6.data/purelib/pyrnnoise/rnnoise.dll",
        "out": "rnnoise.dll",
    },
    "linux": {
        "url": _FILES + "48/61/640fbfdcc3cb140bac9e9e68764d0b9c92719c900f8c5a8e51371cbae26b/"
               "pyrnnoise-0.4.6-py3-none-manylinux1_x86_64.whl",
        "sha256": "60a4819f4f1d1160c853846c3f88dd33d4378fd0cd1b273a35067a62a02a12ce",
        "member": "pyrnnoise-0.4.6.data/purelib/pyrnnoise/librnnoise.so",
        "out": "librnnoise.so",
    },
}

HERE = os.path.dirname(os.path.abspath(__file__))


def fetch(target, force=False):
    w = WHEELS[target]
    out = os.path.join(HERE, w["out"])
    if os.path.exists(out) and not force:
        print(f"{w['out']} déjà présent ({out}), rien à faire. --force pour le retélécharger.")
        return out
    print(f"Téléchargement de pyrnnoise {VERSION} ({target})…")
    with urllib.request.urlopen(w["url"], timeout=120) as r:
        data = r.read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != w["sha256"]:
        sys.exit(f"Empreinte SHA-256 inattendue : {digest} (attendu {w['sha256']}). Abandon.")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        lib = z.read(w["member"])
    tmp = out + ".part"
    with open(tmp, "wb") as f:
        f.write(lib)
    os.replace(tmp, out)
    print(f"OK : {out} ({len(lib) // 1024} Ko)")
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = p.add_mutually_exclusive_group()
    g.add_argument("--windows", action="store_true", help="récupérer rnnoise.dll")
    g.add_argument("--linux", action="store_true", help="récupérer librnnoise.so (x86_64)")
    p.add_argument("--force", action="store_true", help="retélécharger même si le fichier existe")
    a = p.parse_args()
    if a.windows:
        target = "windows"
    elif a.linux:
        target = "linux"
    elif os.name == "nt":
        target = "windows"
    elif sys.platform.startswith("linux"):
        target = "linux"
    else:
        sys.exit("Plateforme non prise en charge : utilise --windows ou --linux.")
    fetch(target, a.force)


if __name__ == "__main__":
    main()
