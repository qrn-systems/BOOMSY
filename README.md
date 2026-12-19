<p align="center">
  <img src="brand/logo_wave.png" width="120" alt=""><br>
  <img src="brand/wordmark.png" width="340" alt="Boomsy">
</p>

<p align="center"><b>English</b> · <a href="README.fr.md">Français</a></p>

<p align="center"><b>Real-time soundboard and voice studio for voice chat</b><br>by <b>QRN Systems</b></p>

> 🎉 **Boomsy is out!** **[Download the latest version](https://github.com/qrn-systems/Boomsy/releases/latest)**, free for Windows 10/11.
>
> ⚠️ This is Boomsy's first official release: you may run into a few bugs or some instability. Tell us in **[Boomsy Community on Fluxer](https://fluxer.gg/3VUMqnJb)** or **[report a bug](https://github.com/qrn-systems/Boomsy/issues/new/choose)**, it helps a lot.

<p align="center">
  <a href="https://github.com/qrn-systems/Boomsy/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/qrn-systems/Boomsy?label=release&color=a3d63a"></a>
  <img alt="Windows 10 / 11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6">
  <a href="LICENSE"><img alt="Freeware" src="https://img.shields.io/badge/license-freeware-a3d63a"></a>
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
- [Community](#community)
- [Contributing](#contributing)
- [License](#license)

## Features

**🔊 Soundboard**
- Search and play thousands of sounds in one click, straight into your voice channel
- **Hover preview** in Explore: rest the mouse on a sound to hear it in your headphones only
- Personal board with **folders**, **grid or list view**, and **drag and drop** for your own MP3s
- Pads show each sound's **real waveform**, which moves with the volume while it plays
- **Complete sound editor**: trim, fades, speed, **pitch**, **volume and normalize**, **effects** (echo, reverb, phone, radio, bass boost…), **repeat or stutter**, undo/redo and waveform zoom, with every change heard live
- Save an edit as a **new sound** (variant) or **download it as MP3**
- **Capture PC sound**: record what you hear (a video, a game, a friend) and keep it as a sound
- **Boomsy Clip browser extension** *(coming soon)*: rewind the last 30 seconds of a YouTube, TikTok or Twitch tab and send them straight to your board ([details](docs/EXTENSION.md))
- **Copy for Discord**: paste a sound straight into any Discord channel with Ctrl+V
- **Global hotkeys** that work in-game, **keyboard navigation** in the board, **undo** after deleting a sound
- **Board sharing**: export a `.boomsy` file, your friends open it with a double-click
- **Record your voice** (the waveform draws as you speak), **text-to-speech** with effects

**🎙️ Real-time voice studio**
- 16 presets: Demon, Robot, Chipmunk, Giant, Radio, Alien, **Auto-tune**, **Studio voice**…, sorted into **your own folders**
- **Auto-tune** (key, scale, speed), separate pitch and timbre
- **AI noise removal** (RNNoise) that mutes your mic when you're not talking
- **Mic equalizer**: 7 bands, low cut, live analyzer, a curve you drag by hand and ready-made presets
- Reverb, echo, chorus, distortion, radio filter, compressor
- **Per-preset hotkeys**: switch voices mid-game
- **Ducking**: your sounds get quieter automatically when you talk

**📱 Remote control and streaming**
- **Phone remote**: scan a QR code and your board shows up on your phone
- **Stream Deck** links and an **OBS overlay** of the sound playing
- **Mini player** and **sound wheel** that stay on top of your game
- Play your sounds with an **Xbox / PlayStation controller** or a **USB MIDI pad**
- **Discord status**: your friends see you're using Boomsy (no sound names, can be turned off)
- **My Boomsy recap**: a ready-to-share image of your top sounds and stats

**✨ And also**
- A clean dark design with the **Manrope** font, **English and French** interface
- **Boomsy green** by default, a soft shade that's easy on the eyes, plus other color themes to choose from
- An **animated loading screen**: a line stretches out and reveals the name
- A **dark installer** in Boomsy's colors that asks for your language first (English or French)
- A short **guided tour** on first launch, and **right-click any setting** to reset it
- System tray icon, **signed automatic updates** (the certificate fingerprint is checked before anything is installed)
- **Automatic audio reconnection** when you plug or unplug a mic or headset
- Built-in VB-Cable setup assistant (VB-Cable is VB-Audio's donationware, credited with a link to [vb-cable.com](https://www.vb-cable.com))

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

Boomsy works with any app or game that has voice chat: Discord, Fluxer, TeamSpeak, Steam, Fortnite, and more. One time only (Boomsy shows these steps in **Settings** → **Voice chat**):

1. **Windows** → Sound settings → More sound settings: set **CABLE Input** (Playback) and **CABLE Output** (Recording) to **48000 Hz** (Advanced tab).
2. **Boomsy** → Settings → Audio devices: set "Output to voice chat" to **CABLE Input**, and pick your real mic.
3. **Your voice chat** → voice or audio settings: pick **CABLE Output (VB-Audio Virtual Cable)** as the microphone (input device). For example, in Discord → User Settings → Voice & Video:

| Discord setting | Value |
|---|---|
| Input device | **CABLE Output (VB-Audio Virtual Cable)** |
| Noise suppression | **None** (not Krisp), otherwise Discord treats your sounds as noise |
| Echo cancellation, automatic gain control | **off** |
| Input sensitivity | automatic off, slider fairly low (push-to-talk works too) |

In other apps, turn off noise suppression and automatic gain the same way. On a Discord server, raise the voice channel **bitrate** to the maximum (96 kbps without boost). The default 64 kbps is too low for sounds.

## FAQ

<details>
<summary><b>My friends can't hear anything</b></summary>

Check that your voice chat (Discord, Fluxer, a game…) uses **CABLE Output** as its microphone, that Boomsy sends to **CABLE Input** (Settings → Output to voice chat), and that the app's noise suppression is turned off. The **Voice** and **Mic** indicators at the top of the window show whether both are active.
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

## Community

Join **Boomsy Community** on Fluxer to follow announcements and development updates, get help, share your sounds and soundboards, and try new versions first: **[fluxer.gg/3VUMqnJb](https://fluxer.gg/3VUMqnJb)**.
The server has an English and a French side: pick your language when you arrive.

Bugs and feature ideas still go in the [GitHub issues](https://github.com/qrn-systems/Boomsy/issues/new/choose), so nothing gets lost.

## Contributing

Bug reports and ideas are welcome in the [issues](https://github.com/qrn-systems/Boomsy/issues/new/choose).For a security issue, follow **[SECURITY.md](SECURITY.md)** instead.

## License

© 2026 QRN Systems. The Boomsy name, logo and visual identity belong to QRN Systems.

Boomsy is free to use but its code is not open source: see the [license agreement](LICENSE).
Open-source components (Qt / PySide6 and libsndfile under LGPL, RNNoise under BSD, the pyrnnoise binary under Apache 2.0…) keep their own licenses: notices are in [`app/THIRD-PARTY-NOTICES.txt`](app/THIRD-PARTY-NOTICES.txt) and [`app/RNNOISE-LICENSE.txt`](app/RNNOISE-LICENSE.txt), shipped with the exe.
Sounds: myinstants.com (owned by their authors). VB-Cable: VB-Audio Software. Boomsy is not affiliated with Discord, MyInstants or VB-Audio. Use of Boomsy is subject to the [terms of use](TERMS.md).
