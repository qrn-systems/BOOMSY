# Building Boomsy from source

This guide covers running Boomsy in development, building the executable and the installer, and running the tests.
To simply use Boomsy, download the [latest release](https://github.com/qrn-systems/Boomsy/releases/latest) instead.

## Requirements

- Windows 10 or 11, 64-bit
- [Python 3.12](https://www.python.org/downloads/) (the version used by continuous integration)
- [NSIS](https://nsis.sourceforge.io/) to build the installer (`choco install nsis`)

## Repository layout

| Folder | Contents |
|---|---|
| `app/` | Application code (PySide6) and resources bundled into the exe |
| `brand/` | High-resolution logo and wordmark (visual identity sources) |
| `installer/` | NSIS installer script, images, licenses and signing scripts |
| `ci/` | Scripts used by GitHub Actions (exe self-test, signature check, release notes) |
| `tests/` | Automated tests (pytest) |
| `docs/` | Documentation and README screenshots |
| `.github/` | GitHub Actions workflows, issue and pull request templates |

## Running Boomsy in development

```bat
cd app
pip install -r requirements.txt
python get_rnnoise.py
python main.py
```

`rnnoise.dll` (RNNoise noise suppression) is not checked into the repository. `get_rnnoise.py` downloads it
from the official [pyrnnoise](https://pypi.org/project/pyrnnoise/) wheel on PyPI (pinned version,
SHA-256 checked) and puts it in `app/`. On Linux it fetches `librnnoise.so` instead.
RNNoise is BSD-licensed and the pyrnnoise binary is Apache 2.0: notices are in
`app/THIRD-PARTY-NOTICES.txt` and `app/RNNOISE-LICENSE.txt`, shipped with the exe.

The interface follows the Windows language (French or English) and can be changed in Settings → Appearance & language.
UI strings are written in French in the code with `_("…")`; English translations live in `app/i18n_en.py`.

## Building the executable (PyInstaller)

```bat
cd app
pyinstaller --onedir --windowed --name Boomsy --icon icon.ico ^
  --add-data "icon.png;." --add-data "logo_S.png;." --add-data "wordmark.png;." ^
  --add-data "tray_32.png;." --add-data "tray_64.png;." --add-data "tray_muted_32.png;." --add-data "tray_muted_64.png;." ^
  --add-binary "rnnoise.dll;." --add-data "THIRD-PARTY-NOTICES.txt;." --add-data "RNNOISE-LICENSE.txt;." ^
  --add-data "fonts;fonts" --add-data "extension;extension" ^
  main.py
```

The built app is in `app\dist\Boomsy\`.

## Building the installer (NSIS)

From the repository root:

```bat
makensis -INPUTCHARSET UTF8 -DSRC=app\dist\Boomsy installer\Boomsy.nsi
```

The resulting `installer\Boomsy-Setup-<version>.exe` is not signed. Automatic updates reject any Setup that isn't
signed by QRN Systems, so only the official release pipeline (below) produces a Setup that can be installed as an update.

## Tests

```bat
pip install pytest
python -m pytest tests
```

On every pull request and every push to `main`, GitHub Actions ([`windows.yml`](../.github/workflows/windows.yml))
runs the whole chain on a hosted Windows machine: tests, PyInstaller build, NSIS installer (unsigned), silent install,
app launch in self-test mode, uninstall. Screenshots and the test installer are attached to the run as artifacts.
Real audio (mic, VB-Cable, voice chat) is not tested.

## Publishing an update

The [`release.yml`](../.github/workflows/release.yml) workflow builds, signs with the QRN Systems certificate,
checks the signature and creates the GitHub Release with notes taken from [`CHANGELOG.md`](../CHANGELOG.md).
The full procedure (in French) is in **[PUBLIER-UNE-MISE-A-JOUR.md](PUBLIER-UNE-MISE-A-JOUR.md)**.
