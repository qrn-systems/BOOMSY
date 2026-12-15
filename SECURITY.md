# Security policy

## Supported versions

Only the [latest release](https://github.com/qrn-systems/Boomsy/releases/latest) receives fixes.
Boomsy offers every new version to you: keep "Check automatically" turned on (Settings → Updates).

## Reporting a vulnerability

**Please don't open a public issue for a security vulnerability.**

Use GitHub's private reporting: the repository's **Security** tab → **Report a vulnerability**
([direct link](https://github.com/qrn-systems/Boomsy/security/advisories/new)).

If possible, include:
- the Boomsy and Windows versions affected;
- steps to reproduce the problem;
- the possible impact (for example: code execution, a malicious `.boomsy` file, bypassing update verification).

You'll get an answer as soon as possible. Please allow time for a fix to be released before any public disclosure.

## Signed updates

Official installers are signed with the **QRN Systems** certificate. The app checks this signature
(and the certificate fingerprint) before installing an update, and rejects any file that doesn't carry it.
If you come across a Boomsy installer that isn't signed by QRN Systems, don't run it, and please report it.
