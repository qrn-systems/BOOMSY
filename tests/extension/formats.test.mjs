// Tests de formats.js (MP3 et noms de fichiers) : node --test tests/extension/formats.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { encodeMp3, fileName } from "../../app/extension/formats.js";

test("encodeMp3 donne un MP3 à 192 kbit/s de la bonne durée", async () => {
  const sr = 48000, n = sr * 2;
  const x = Int16Array.from({ length: n }, (_, i) => 12000 * Math.sin(2 * Math.PI * 440 * i / sr));
  const parts = await encodeMp3(x, x, sr);
  const bytes = parts.reduce((s, p) => s + p.length, 0);
  assert.equal(parts[0][0], 0xff);
  assert.equal(parts[0][1] & 0xe0, 0xe0);                      // début d'une trame MPEG
  assert.ok(Math.abs(bytes / (192000 / 8) - 2) < 0.1, `durée : ${bytes / 24000} s`);
});

test("le nom du fichier vient du titre de la page", () => {
  assert.equal(fileName("(3) Vidéo drôle - YouTube", "mp3"), "Vidéo drôle.mp3");
  assert.equal(fileName('a/b\\c: "d" <e>?*|', "wav"), "a b c d e.wav");
  assert.equal(fileName("../../secret", "ogg"), "secret.ogg");
  assert.equal(fileName("", "mp3", new Date("2026-01-02T03:04:05Z")), "capture-2026-01-02-03-04-05.mp3");
});
