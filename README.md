<p align="center">
  <img src="brand/logo_wave.png" width="120" alt=""><br>
  <img src="brand/wordmark.png" width="340" alt="Boomsy">
</p>

<p align="center"><b>English</b> · <a href="README.fr.md">Français</a></p>

<p align="center"><b>Free and open-source real-time soundboard and voice studio for voice chat</b><br>by <b>QRN Systems</b></p>

> 🎉 **Boomsy is out!** **[Download the latest version](https://github.com/qrn-systems/Boomsy/releases/latest)**, free for Windows 10/11.
>
> 💚 **Boomsy is now open source** under the [GNU GPL v3](LICENSE): read the code, build it yourself and [contribute](CONTRIBUTING.md)!
>
> ⚠️ This is Boomsy's first official release: you may run into a few bugs or some instability. Tell us in **[Boomsy Community on Fluxer](https://fluxer.gg/3VUMqnJb)** or **[report a bug](https://github.com/qrn-systems/Boomsy/issues/new/choose)**, it helps a lot.

<p align="center">
  <a href="https://github.com/qrn-systems/Boomsy/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/qrn-systems/Boomsy?label=release&color=a3d63a"></a>
  <a href="https://github.com/qrn-systems/Boomsy/actions/workflows/windows.yml"><img alt="Windows build" src="https://github.com/qrn-systems/Boomsy/actions/workflows/windows.yml/badge.svg?branch=main"></a>
  <img alt="Windows 10 / 11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6">
  <a href="LICENSE"><img alt="License: GPL v3" src="https://img.shields.io/badge/license-GPL%20v3-a3d63a"></a>
  <a href="CONTRIBUTING.md"><img alt="Contributions welcome" src="https://img.shields.io/badge/contributions-welcome-a3d63a"></a>
</p>

<p align="center">
  <a href="https://github.com/qrn-systems/Boomsy/releases/latest"><b>⬇️ Download</b></a>
  &nbsp;·&nbsp; <a href="#features">Features</a>
  &nbsp;·&nbsp; <a href="CHANGELOG.md">What's new</a>
  &nbsp;·&nbsp; <a href="https://github.com/qrn-systems/Boomsy/issues/new/choose">Report a bug</a>
  &nbsp;·&nbsp; <a href="https://fluxer.gg/3VUMqnJb">💬 Community</a>
</p>

<p align="center">
  <img src="docs/images/board.png" width="860" alt="Boomsy board: sound pads with their real waveforms, folders and keyboard shortcuts">
</p>

---

## Contents

- [Features](#features)
- [Screenshots](#screenshots)
- [Installation](#installation)
- [Voice chat setup](#voice-chat-setup)
- [FAQ](#faq)
- [Building from source](#building-from-source)
- [Community](#community)
- [Contributing](#contributing)
- [License](#license)

## Features

**🔊 Soundboard**
- **Thousands of sounds** to search and play in one click, straight into your voice chat (Fluxer, TeamSpeak, games…)
- Your own **board** with folders, drag and drop for your MP3s, and **global hotkeys** that work in-game
- A **complete sound editor**: trim, pitch, speed, effects, repeat, heard live
- **Capture PC sound**: record what you hear (a video, a game, a friend) and keep it as a sound
- **Board sharing**: export a `.boomsy` file, your friends open it with a double-click

**🎙️ Real-time voice studio**
- **16 voice presets** (Demon, Robot, Chipmunk, Radio…) and **auto-tune**, switchable mid-game with a hotkey
- **Smart noise removal** that cuts keyboard and fan noise and mutes your mic when you're not talking
- **Mic equalizer** and a full effects chain: reverb, echo, distortion, compressor…

**📱 Remote control and streaming**
- **Phone remote**: scan a QR code and your board shows up on your phone
- **Stream Deck**, **OBS overlay**, controller and **MIDI pad** support
- **Mini player** and **sound wheel** that stay on top of your game

**✨ And also**
- **Free and open source** (GNU GPL v3): all the code is on GitHub, you can build Boomsy yourself and contribute
- **English and French** interface, built-in **VB-Cable** setup assistant (VB-Audio donationware, [vb-cable.com](https://www.vb-cable.com))
- **Signed automatic updates**: the certificate is checked before anything is installed

## Screenshots

<table>
  <tr>
    <td width="50%"><img src="docs/images/studio.png" alt="Voice studio with the Demon preset active"></td>
    <td width="50%"><img src="docs/images/explore.png" alt="Explore: thousands of sounds and ready-made packs"></td>
  </tr>
  <tr>
    <td align="center"><sub>Voice studio: presets, live view of your voice, effects chain</sub></td>
    <td align="center"><sub>Explore: search, categories and packs</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/equalizer.png" alt="Mic equalizer with curve and live analyzer"></td>
    <td width="50%"><img src="docs/images/editor.png" alt="Sound editor with pitch, effects, repeat and result preview"></td>
  </tr>
  <tr>
    <td align="center"><sub>Mic equalizer</sub></td>
    <td align="center"><sub>Sound editor</sub></td>
  </tr>
  <tr>
    <td width="50%" align="center"><img src="docs/images/mini.png" width="200" alt="Mini player"></td>
    <td width="50%"><img src="docs/images/splash.png" alt="Boomsy splash screen"></td>
  </tr>
  <tr>
    <td align="center"><sub>Mini player, always on top</sub></td>
    <td align="center"><sub>Splash screen</sub></td>
  </tr>
  <tr>
    <td colspan="2"><img src="docs/images/extension-popup-en.png" alt="Boomsy Clip browser extension: turn on rewind, keep the last seconds, record"></td>
  </tr>
  <tr>
    <td colspan="2" align="center"><sub>Boomsy Clip browser extension (coming soon): rewind and record a YouTube, TikTok or Twitch tab</sub></td>
  </tr>
</table>

## Installation

1. Download `Boomsy-Setup-x.y.z.exe` from the **[latest release](https://github.com/qrn-systems/Boomsy/releases/latest)** and run it. Each release gives the installer's SHA-256 and a link to its **VirusTotal** scan, under *Verify the download*.
2. On first launch, Boomsy offers to install **VB-Cable** (free) for you, then asks you to restart your PC.
3. [Set up your voice chat](#voice-chat-setup) and you're good to go.

**Requirements:** Windows 10 or 11, 64-bit.

See what changed in each version in the **[changelog](CHANGELOG.md)**. Boomsy's [privacy policy](PRIVACY.md) and [terms of use](TERMS.md) are short and in plain language.

The installer is signed by **QRN Systems**. Once installed, Boomsy checks for updates at startup and every 6 hours. Nothing is installed without your approval, and only files signed by QRN Systems are accepted.

## Voice chat setup

Boomsy works with any app or game that has voice chat: Fluxer, TeamSpeak, Steam, Fortnite, and more. One time only (Boomsy shows these steps in **Settings** → **Voice chat**):

1. **Windows** → Sound settings → More sound settings: set **CABLE Input** (Playback) and **CABLE Output** (Recording) to **48000 Hz** (Advanced tab).
2. **Boomsy** → Settings → Audio devices: set "Output to voice chat" to **CABLE Input**, and pick your real mic.
3. **Your voice chat** → voice or audio settings: pick **CABLE Output (VB-Audio Virtual Cable)** as the microphone (input device). For example, in Fluxer's voice settings:

| Fluxer setting | Value |
|---|---|
| Input device | **CABLE Output (VB-Audio Virtual Cable)** |
| Voice processing | **Custom**, with noise suppression set to **None**: the default *Focused voice* mode treats your sounds as noise |
| Echo cancellation, automatic gain control | **off** |
| Input sensitivity | automatic off, slider fairly low (push-to-talk works too) |

In other apps, turn off noise suppression and automatic gain the same way. If your server lets you, raise the voice channel **bitrate**: a low bitrate is too little for sounds.

## FAQ

<details>
<summary><b>My friends can't hear anything</b></summary>

Check that your voice chat (Fluxer, a game…) uses **CABLE Output** as its microphone, that Boomsy sends to **CABLE Input** (Settings → Output to voice chat), and that the app's noise suppression is turned off. The **Voice** and **Mic** indicators at the top of the window show whether both are active.
</details>

<details>
<summary><b>The sound crackles or cuts out</b></summary>

Raise the **audio buffer** in Settings → Audio quality (80 ms, or 120 ms if your PC is under heavy load). The dropout counter just below tells you whether it helps.
</details>

<details>
<summary><b>Windows shows a SmartScreen warning</b></summary>

This is common for recent software, even when it's signed. Click **More info**, then **Run anyway**. You can check in the file's properties (*Digital Signatures* tab) that it is signed by QRN Systems.
</details>

<details>
<summary><b>Where are my sounds and settings?</b></summary>

In `%APPDATA%\Boomsy`. To keep your sounds when you switch PCs, export your board as a `.boomsy` file (board folder button → *Export whole board*).
</details>

<details>
<summary><b>The phone remote won't open on my phone</b></summary>

Your phone must be on the **same Wi-Fi** as the PC (not 4G/5G, not a guest network). If Windows asked to allow Boomsy and you said no, or your Wi-Fi is set to *Public*, allow Boomsy in the Windows firewall: Settings → Remote and OBS → **Won't open?** opens the right page. If your PC has a VPN or a virtual machine, pick another **PC address** and scan again.
</details>

<details>
<summary><b>I found a bug</b></summary>

[Open an issue](https://github.com/qrn-systems/Boomsy/issues/new/choose) and attach your `boomsy.log` file (Settings → Audio quality → **Open error log**).
</details>

## Building from source

You need Python 3.12 on Windows.

```bat
cd app
pip install -r requirements.txt
python get_rnnoise.py
python main.py
```

`get_rnnoise.py` downloads `rnnoise.dll` (RNNoise noise suppression), which is not checked into the repository, from the official [pyrnnoise](https://pypi.org/project/pyrnnoise/) wheel on PyPI: pinned version, SHA-256 checked. On Linux it fetches `librnnoise.so` so you can run the app for development.

Building the executable (PyInstaller) and the installer (NSIS), running the tests and publishing updates are covered in **[docs/BUILDING.md](docs/BUILDING.md)**.

## Community

Join **Boomsy Community** on Fluxer to follow announcements and development updates, get help, share your sounds and soundboards, and try new versions first: **[fluxer.gg/3VUMqnJb](https://fluxer.gg/3VUMqnJb)**.
The server has an English and a French side: pick your language when you arrive.

Bugs and feature ideas still go in the [GitHub issues](https://github.com/qrn-systems/Boomsy/issues/new/choose), so nothing gets lost.

## Contributing

Bug reports and ideas are welcome in the [issues](https://github.com/qrn-systems/Boomsy/issues/new/choose). To contribute code, read **[CONTRIBUTING.md](CONTRIBUTING.md)** and the [code of conduct](CODE_OF_CONDUCT.md). Pull requests are welcome: GitHub builds and tests each one on Windows. For a security issue, follow **[SECURITY.md](SECURITY.md)** instead.

## License

© 2026 QRN Systems. The Boomsy name, logo and visual identity belong to QRN Systems.

Boomsy is free and open-source software, released under the **[GNU General Public License v3](LICENSE)**: you can use, study, modify and redistribute it, as long as modified versions stay under the same license. The license covers the code, not the brand: a fork you redistribute must use a different name and logo.
Open-source components (Qt / PySide6 and libsndfile under LGPL, RNNoise under BSD, the pyrnnoise binary under Apache 2.0…) keep their own licenses: notices are in [`app/THIRD-PARTY-NOTICES.txt`](app/THIRD-PARTY-NOTICES.txt) and [`app/RNNOISE-LICENSE.txt`](app/RNNOISE-LICENSE.txt), shipped with the exe.
Sounds: myinstants.com (owned by their authors). VB-Cable: VB-Audio Software. Boomsy is not affiliated with Fluxer, Discord, MyInstants or VB-Audio. Use of Boomsy is subject to the [terms of use](TERMS.md).
