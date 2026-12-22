# Boomsy changelog

The text under each version heading goes into the GitHub Release description, followed by the French version from [CHANGELOG.fr.md](CHANGELOG.fr.md). The app's update window shows the one that matches the user's language.

## Boomsy 4.6.0

### Converter
- **New Convert tab**: drop your audio or video files, pick MP3, WAV, OGG, FLAC or M4A and the quality, and Boomsy saves them in your Music folder (or the one you choose). From a video, it keeps only the sound. Everything happens on your PC, and no file is ever overwritten.
- Add a converted sound to your board in one click (10 minutes at most). Dropping a video or an M4A on the window opens the converter directly.
- The installer is about 30 MB larger: it now includes FFmpeg, which reads videos.

### Boomsy Clip 1.1.0
- **Download**: next to Keep, download the rewind or the recording as MP3, WAV, OGG, FLAC or M4A, named after the page. MP3 and WAV work even when Boomsy is closed; the app converts the other formats.
- **Get Boomsy**: if you have the extension but not the app yet, a button opens the download page.
- When Boomsy is closed, the capture is now saved as an MP3 instead of a WAV (unless you picked WAV).

## Boomsy 4.5.2

### New
- **Interface sounds**: Boomsy now answers with small round sounds when you click, flip a switch, add a sound to the board, change voice or record. Mic muted: two notes going down; mic back on: the same two going up, so you know where you stand without taking your eyes off your game.
- They only play in your headphones, never in voice chat. Volume and on/off switch in Settings → General → Interface sounds.

### Explore
- **Sounds from around the world**: trending sounds are no longer limited to France, they mix the charts of 18 countries. The "Trending FR" and "French memes" categories are now **Trending** and **Memes**.

### Boomsy Clip 1.0.1
- **Easier to use**: opening Boomsy Clip on a video now starts rewind right away, so **Keep** and **Record** are there in one click, without knowing the Alt+Shift+S shortcut. You can turn it off with *Rewind as soon as I open it*.
- On a browser page (new tab, settings…), Boomsy Clip now explains what to do: go to your YouTube, TikTok or Twitch video and click its icon. The buttons it will offer are shown.

### Interface
- **Sharp, complete logo**: the Boomsy logo is no longer cut off on the left or jagged, in the top bar, the About window, the update window, the quick panel, the setup wizard and notifications.
- **Community easier to find**: the top bar button now shows the Fluxer logo in color with the word *Community*, and the About window has a **Join the community** card.
- In the About window, the bottom buttons are no longer cut off: the button is now simply called **Update**.

## Boomsy 4.5.1

### New
- **Join the community**: a button with the Fluxer logo in the top bar (next to About) and in the About window opens the Boomsy Community server on Fluxer, for help, presets and news. No account is needed to use Boomsy.

### Open source
- **Boomsy is open source again**, under the GNU GPL v3. All the code is now on GitHub (https://github.com/qrn-systems/Boomsy): you can read it, build Boomsy yourself, and propose improvements with a pull request. Boomsy stays free, and official installers are still signed by QRN Systems.
- The installer shows the new license, and the About window and loading screen mention it, with a link to the source code.
- New guides to take part: how to contribute (CONTRIBUTING.md) and the code of conduct, in English and French.
- The noise removal module is now called **Smart noise removal**.

### Boomsy Clip browser extension
- **Boomsy Clip is available** (Chrome, Edge, Brave, Opera): Settings → Remote and OBS → Browser extension → Install the extension. Turn on rewind for a YouTube, TikTok or Twitch tab, then click **Keep** (Alt+Shift+S) right after the funny moment: the last 10 to 60 seconds land by themselves in the **Captures** folder and open in the editor. Also: Record / Stop and send, and right-click → Add to Boomsy on audio links.
- Only the tab's sound is captured, never your voice chat. The sound goes from your browser to Boomsy on your own PC, never over the Internet (see the privacy policy).
- Each release now includes the extension's zip (`Boomsy-Clip-<version>.zip`), ready for the Chrome Web Store and Edge Add-ons.

### Fluxer first
- Boomsy now uses **Fluxer** as its example voice chat everywhere: setup assistant, Settings → Voice chat, installer and README. The Fluxer voice settings are explained (Voice processing → Custom, noise suppression off).
- **Copy for Discord** becomes **Copy for Fluxer**: paste a sound or your recap image into Fluxer with Ctrl+V.
- The setup assistant button now opens Fluxer.

## Boomsy 4.5.0

**First official release of Boomsy.** It's brand new, so you may run into a few bugs or some instability: tell us on the Boomsy Community server on Fluxer (https://fluxer.gg/3VUMqnJb) or report a bug on GitHub. Thank you!

### New look
- **New logo and icon** for Boomsy: the round wave logo, now the same everywhere (app, Windows icon, tray, installer, browser extension).
- **Animated loading screen**: a line stretches out from the center, Boomsy rises above it and the tagline slides down below it.
- **New default color: Boomsy green**, a soft green that matches the logo without tiring your eyes (dark text on green buttons). If you prefer blue, it is in Settings → General → Theme color. Boomsy Clip, the phone remote and the OBS overlay use it too.

### Changes
- **Made for every voice chat**: Boomsy is no longer presented as Discord-only. The interface, setup assistant and installer now talk about your voice chat (Discord, Fluxer, TeamSpeak, Steam, games…). Settings → Voice chat replaces Set up Discord, and the top indicator now reads Voice. Copy for Discord and the Discord status stay as they are.
- **New audio engine for effects**: the voice effects, the editor effects and sound import now run on Boomsy's own audio code. They sound the same as before; imported MP3s no longer start with a short silence.
- **New license**: Boomsy stays free, but its code is no longer open source. See the license agreement shown during installation.
- **Verifiable download**: each release gives the installer's SHA-256 and a link to its VirusTotal scan.
- **Boomsy Clip browser extension: coming soon.** It will arrive on the Chrome Web Store; until then, Settings shows it as coming soon.
- **Security**: stronger update verification, connection tokens no longer included in backups, and other security improvements. Please update.

### Fixes
- Game profiles no longer mistake Boomsy itself for a game when its window is in front.
- The "My Boomsy recap" image is now saved as `bilan-boomsy.png` by default.
- The guided tour now shows up as soon as you reach the interface on first launch (it used to appear only after the setup assistant).

## Boomsy 4.4.0

### New
- **Full backup**: Settings → General → Backup and transfer (or the board's ⋯ menu). One `.boomsybackup` file with all your sounds, board, folders, presets, combos, shortcuts and settings. To move to a new PC or get everything back after reinstalling Windows: **Restore a backup**, or double-click the file. Nothing is deleted during a restore.
- **Boomsy Clip browser extension** (Chrome, Edge, Brave, Opera): turn on rewind for a YouTube, TikTok or Twitch tab, then click Keep (Alt+Shift+S) right after the funny moment. Only the tab's sound is captured, never your Discord voices. The sound lands by itself in the Captures folder and opens in the editor. Also: Record / Stop and send, and right-click → Add to Boomsy on audio links. Install it from Settings → Remote and OBS → Browser extension. It follows your color theme.

### Smoother, more consistent interface
- **Transitions**: crossfade between pages, Settings sections, board folders, grid and list views, and the studio's Simple / Advanced modes.
- The **active tab underline slides** from tab to tab; switches (Grid / List, Simple / Advanced…) slide their selection.
- **Smooth hovers** on tabs, window buttons, folders, categories and presets.
- Studio **effects unfold** smoothly instead of popping in; dialogs, the Ctrl+K palette and the mini player fade in; the notification slides into place.
- Fix: a faded-out notification stayed invisible in front of the sounds at the bottom right and **blocked clicks**.
- Fix: the **window outline** now goes all the way around (it was hidden behind the title bar and the player bar).
- Fix: the border of **active effects** follows the theme color (it stayed blue).
- Aligned heights: the board filter, Explore search, Simple / Advanced switch and text fields now match the buttons next to them; the left column has the same width in the board, studio and Settings.

### Polished setup and uninstall
- Shorter, friendlier setup texts, in the same tone as the app: no more stock Windows wording.
- When Boomsy is already installed, setup says so: **"Update Boomsy"** (or "Reinstall Boomsy" for the same version), and reminds you that your sounds, board and settings are kept.
- The final message is no longer cut off when VB-Cable is missing.
- English setup: the side image now reads **"Soundboard • Voice studio"** instead of the French text.
- Uninstall: the welcome page says what is kept, the "Also delete my sounds…" checkbox can no longer cover the text, and the last page clearly says whether your sounds are **still there** or **deleted**.
- Uninstall also removes Boomsy's temporary files (downloaded updates, spoken text, VB-Cable installer) and its log.
- In Settings → Apps, Boomsy now has its help and update links.

## Boomsy 4.3.0

### New setup
- **Dark setup** in Boomsy's colors, from the first screen to the last, with the same rounded buttons and checkboxes as the app.
- **Choose your language** when the setup starts (English or French): the whole setup, the uninstaller and Boomsy itself follow your choice.
- Boomsy now **closes properly** during an update or uninstall, so no setting is lost.

### Uninstall
- Same dark look, and a clear **"Also delete my sounds, board and settings"** checkbox instead of a Windows pop-up.
- A **"Tell us why you're leaving"** link on the last page.

### App
- **Capture PC sound**: record what you hear on your PC (a YouTube video, a game, a friend on Discord) and keep it as a sound. In Record → PC sound, or Import → Capture PC sound.
- **Discord status**: your friends see "Playing Boomsy" on your Discord profile, with a button to download it. No sound names are shown, and you can turn it off in Settings.
- **Copy for Discord**: right-click a sound → Copy for Discord, then Ctrl+V in any Discord channel to send it as a file.
- **Controllers and MIDI**: play your sounds with an Xbox or PlayStation controller, or a USB MIDI pad. Right-click a sound → Bind to a controller or MIDI pad.
- **My Boomsy recap**: a ready-to-share image of your top 3, your total plays and your favorite folder (Import → My Boomsy recap).
- **Complete sound editor**:
  - **Pitch** from −12 to +12 semitones, without changing the speed.
  - **Volume** and a one-click **Normalize**, with the waveform growing live.
  - **Sound effects**: echo, reverb, cathedral, phone, old radio, bass boost, and a capped earrape.
  - **Repeat** the sound 2, 3 or 4 times, or **stutter** it.
  - **Undo / Redo** (Ctrl+Z / Ctrl+Y) and **zoom** on the waveform with the mouse wheel (double-click to see it all).
  - **New sound**: save your edit as a variant and keep the original.
  - Every change is heard **live** on the sound that's playing.
- **Download as MP3** from the sound editor: save the sound exactly as you edited it (trim, fades, speed, effect) to your computer.
- **Explore**: a color dot next to each sound, like in My board, and the **Packs** panel unfolds when you click it.
- **Voice studio**: the preset list can be folded away, and it no longer moves while you tweak an effect. In the equalizer, scrolling up now widens the curve.
- **My board**: switching folders scrolls back to the top of the list.
- Cleaner texts in Explore and on the start screen (credits are still in About).

## Boomsy 4.2.0

### New look
- **A calmer, cleaner design** everywhere, with the **Manrope** font: flat colors, dark pads with a colored dot and a waveform that moves while the sound plays.
- **My board**: folders in a column on the left, and a **grid / list** switch.
- **Explore**: results as a list, quick categories, and the **Packs** next to them.
- **Voice studio**: presets on the left, a live view of your voice, and the effects as a chain you open one by one. Simple mode shows the presets as tiles.
- **Settings** split into sections, a two-column setup assistant, and Boomsy's own notifications instead of the Windows bubbles.
- The phone remote and the OBS overlay get the same look.
- **Real waveforms** on the pads, drawn from the sound itself, with bars that follow the sound's volume while it plays.
- Clearer buttons and labels, a friendlier empty board, and a short **guided tour** on first launch (replay it from Import → Replay the guided tour).
- **Smoother text on Windows**: hinted Manrope fonts and the DirectWrite engine.

### New in this version
- **Mic equalizer** (Voice studio → Equalizer): 7 bands, low cut, live analyzer of your voice, a curve you drag by hand, and presets (Warm voice, Pro radio, Headset mic…).
- **Sound editor** redesigned: the waveform follows fades, speed and reverse live, with a *Result* lane showing the final sound.
- **Record my voice**: the waveform draws as you speak, and you can create a folder right from the folder list.
- **Hover preview** in Explore: rest the mouse on a sound to hear it in your headphones only (can be turned off).
- **Folders for voice presets**, and **right-click any setting** to reset it to its default.
- **Undo** right after deleting a sound, and **keyboard** in the board: arrows to pick a sound, Enter to play it, Delete to remove it.
- **Phone remote**: Boomsy picks the right network address (not a VPN or virtual machine), lets you choose another one, has a **Test** button and a **Won't open?** guide.

### Board
- **Playback modes** for each sound (right-click → Playback mode): restart it, play it again on top, or stop the other sounds. Plus **loop** for background music.
- **Fade-out**: stopping a sound no longer cuts it off abruptly.
- **Color** for each sound (right-click → Color). It is kept in `.boomsy` files.
- **Drag a pad** to reorder your board, or drop it on a folder to move it there.
- **Pinned** and **Recent** tabs: your go-to sounds always within reach.
- **Random sound** button, with its own global shortcut (Settings).
- **Listen alone**: Shift+click (or right-click) plays a sound in your headphones only, on your board and in Explore.
- Playing pads fill up and show the **time left**.
- **Pad size**: small, medium or large (board folder button).

### Setup
- **New setup assistant** in 4 steps: virtual cable, Boomsy devices (with the 48000 Hz check), Discord settings checklist, and a test.
- **"Can my friends hear me?" test**: Boomsy plays a short chime into the cable and checks that it reaches the other end, where Discord listens.
- The **Discord** and **Mic** indicators at the top of the window now open the assistant.

### Quick access
- **Ctrl+K**: search everything from one box (sounds, voices, pages, actions) and run it with Enter.
- **Mini player**: a small window that stays on top of your game (Ctrl+Alt+O, or from the tray icon), with search, pinned and recent sounds.
- **Sound wheel**: hold a shortcut, aim at one of 8 sounds with the mouse, release to play (set the shortcut in Settings).

### Remote, Stream Deck, OBS
- **Phone remote**: turn it on in Settings, scan the QR code, and your board shows up on your phone (same Wi-Fi). Play sounds, switch voices, mute your mic.
- **Stream Deck**: right-click a sound → "Copy Stream Deck link", and use it in a "Website" action.
- **OBS**: a browser source that shows the sound playing, with its emoji and color.

### Create
- **Replay**: keep the last 30 seconds of what your friends heard from you (voice + sounds) as a new sound, with a shortcut or from the board folder button.
- **Combos**: one shortcut that chains several actions, for example "Demon" voice + evil laugh + mic muted for 3 seconds (Settings → Combos).
- **Sound editor** (right-click → Edit sound): on top of trimming, add a fade-in, a fade-out, change the speed, play it backwards or apply a voice effect. Your file is never modified.
- **Game profiles**: when you switch to a game, Boomsy shows its folder and switches to its voice (Settings → Game profiles).
- **My stats**: your top 10 sounds, and a button to copy your top 5 for Discord.

### Voice studio
- **Live waveform** of your voice, before and after effects.
- **Hear it on my voice**: record 4 seconds once, then hear each preset on your own voice in your headphones.
- **Simple / Advanced** switch: Simple shows only the presets.
- **Modern Windows voices** in text-to-speech: the Windows 10/11 voices (marked ★) sound much more natural than the old ones.
- **Push-to-talk**: set a key in Settings and your voice only goes out while you hold it. Your sounds still play.

### Automatic and community
- **Automatic reactions**: pick a sound that plays on its own when you mute or unmute your mic, or when you switch to a game from your profiles (Settings).
- **Sound packs** (Explore → Packs): ready-made selections installed in one click, each in its own folder. The list is updated from GitHub, so new packs show up without updating Boomsy.

### Fixes
- Switches in the voice studio no longer jump to the top-left corner of their card when clicked.
- Scrolling with the mouse wheel no longer turns the voice studio knobs or changes the lists in Settings that the pointer passes over: the page scrolls.

## Boomsy 4.1.0

### New
- **Automatic audio reconnection**: if you plug or unplug a mic, headset or VB-Cable while Boomsy is running, sound comes back on its own within a few seconds, no restart needed. Your preferred device is picked up again as soon as it's plugged back in, and a short message tells you what changed.
- The **"Refresh"** button in Settings now shows devices plugged in after launch.
- **Error log**: Boomsy records the problems it runs into in `%APPDATA%\Boomsy\logs`. If you hit a bug, open it with the "Open error log" button (Settings › Audio quality) and attach `boomsy.log` to your report.

### Important fixes
- **Your boards are protected**: if the settings file gets damaged (power cut, full disk…), Boomsy automatically restores the latest backup instead of wiping everything. The old file is set aside and a message explains what happened.
- **Closing the window really quits Boomsy** when the "Keep Boomsy running next to the clock when I close the window" option is turned off.
- **Your audio devices are remembered**: if your headset, USB mic or VB-Cable is unplugged at startup, Boomsy uses another one for the session and switches back as soon as it returns.
- An update can no longer be started twice in a row.
- The voice recorder now stops properly when you add the sound or close the window.

### Other fixes
- Uninstall: "Also delete your sounds" now really deletes the `%APPDATA%\Boomsy` folder.
- `.boomsy` files: two trims of the same sound are now both exported and re-imported, and a tampered file can no longer cause an error or a 300% volume.
- Hotkeys: a sound can no longer take a global feature's hotkey, and vice versa.
- Memory use for cached sounds is now capped.
- Stricter signature check for updates.
- A custom preset can no longer use the name of a built-in preset.
- Voice studio: the mode selector no longer slides under the toggle.
- English translations fixed in several places.

### Behind the scenes
- Every change is now tested automatically on Windows (build, install, uninstall).
- The installer's signature now links to the Boomsy page.

## Boomsy 4.0.0

### Soundboard
- **Folders**: sort your sounds into tabs (Memes, Rage, Music…).
- **Drag and drop**: drop your MP3/WAV files straight into the window.
- **Trim**: pick the start and end of a sound on its waveform (right-click → Trim sound).
- **Board sharing**: export a `.boomsy` file and send it to your friends, they open it with a double-click.
- **Record your voice** as a new sound, with or without your effects.
- **Text-to-speech**: type a sentence and Boomsy says it in the voice channel (with the Demon, Robot… effect).

### Voice studio
- **Auto-tune**: key, major/minor scale, speed (instant = robot singer effect).
- **Smart noise removal**: removes keyboard, fan, hiss… and mutes your mic when you're not talking.
- Bass / mid / treble **equalizer**.
- New **Auto-tune** and **Studio voice** presets.
- **Per-preset hotkeys**: right-click a preset → switch voices mid-game.

### And also
- **Ducking**: your sounds get quieter automatically when you talk (Settings → Sounds).
- **5 color themes** and an **English version** (Settings → Appearance & language).
- **VB-Cable assistant**: Boomsy downloads it from the official site and starts the installation for you.
- The installer is now available in French and English.

## Boomsy 3.2.0

First release published on GitHub (no detailed notes).
