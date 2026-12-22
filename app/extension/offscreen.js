// Document offscreen : c'est ici que vit la capture de l'onglet (le service worker n'a pas d'audio).
import { encodeWav, Ring } from "./wav.js";
import { LOCAL_FORMATS, MIME, encodeMp3 } from "./formats.js";

const MEMORY_S = 125;          // rewind jusqu'à 60 s, enregistrement jusqu'à 2 min
const RECORD_MAX_S = 120;

let cap = null;   // { stream, ctx, node, ring, tabId, title, recStart }

async function start({ streamId, tabId, title }) {
  await stop();
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { mandatory: { chromeMediaSource: "tab", chromeMediaSourceId: streamId } },
    video: false,
  });
  let ctx = new AudioContext({ latencyHint: "playback" });
  if (ctx.sampleRate > 48000) {                 // carte son en 96 ou 192 kHz : le MP3 s'arrête à 48 kHz
    await ctx.close();
    ctx = new AudioContext({ latencyHint: "playback", sampleRate: 48000 });
  }
  const src = ctx.createMediaStreamSource(stream);
  src.connect(ctx.destination);                 // l'onglet continue de s'entendre normalement
  await ctx.audioWorklet.addModule("tap-worklet.js");
  const node = new AudioWorkletNode(ctx, "boomsy-tap", { numberOfInputs: 1, numberOfOutputs: 1, outputChannelCount: [1] });
  const mute = ctx.createGain(); mute.gain.value = 0;
  src.connect(node); node.connect(mute); mute.connect(ctx.destination);
  const ring = new Ring(MEMORY_S, ctx.sampleRate);
  cap = { stream, ctx, node, ring, tabId, title, recStart: null };
  node.port.onmessage = (e) => {
    ring.write(e.data.l, e.data.r);
    if (cap && cap.recStart !== null && ring.total - cap.recStart >= RECORD_MAX_S * ring.sr) {
      chrome.runtime.sendMessage({ to: "bg", type: "record-full" });
    }
  };
  for (const t of stream.getAudioTracks()) {
    t.onended = () => { stop(); chrome.runtime.sendMessage({ to: "bg", type: "ended" }); };
  }
}

async function stop() {
  if (!cap) return;
  const c = cap; cap = null;
  try { c.stream.getTracks().forEach((t) => t.stop()); } catch (e) {}
  try { await c.ctx.close(); } catch (e) {}
}

function state() {
  if (!cap) return { capturing: false };
  const r = cap.ring;
  return {
    capturing: true, tabId: cap.tabId, title: cap.title,
    buffered: r.frames / r.sr, peak: r.peak,
    recording: cap.recStart !== null,
    recorded: cap.recStart !== null ? (r.total - cap.recStart) / r.sr : 0,
  };
}

/** Le morceau dans le format voulu : MP3 et WAV ici même, OGG, FLAC et M4A par Boomsy. */
async function encode(l, r, sr, format, boomsy, name) {
  if (format === "wav") return new Blob([encodeWav(l, r, sr)], { type: MIME.wav });
  if (format === "mp3") return new Blob(await encodeMp3(l, r, sr), { type: MIME.mp3 });
  if (!boomsy) throw new Error("format-app");
  const res = await fetch(`http://127.0.0.1:${boomsy.port}/convert`, {
    method: "POST",
    headers: {
      "Content-Type": "audio/wav", "X-Boomsy-Token": boomsy.token,
      "X-Boomsy-Name": encodeURIComponent(name || ""), "X-Boomsy-Format": format,
    },
    body: encodeWav(l, r, sr),
  });
  // 404 : version de Boomsy d'avant le convertisseur
  if (!res.ok) throw new Error(res.status === 404 ? "format-old" : String(res.status));
  return new Blob([await res.arrayBuffer()], { type: MIME[format] });
}

/** Prend le morceau voulu et l'envoie à Boomsy. Avec `download`, ou si Boomsy n'est pas joignable, renvoie
 *  une adresse blob à télécharger dans le format choisi. */
async function take({ seconds, fromRecord, boomsy, name, edit, download, format }) {
  if (!cap) throw new Error("no-capture");
  const r = cap.ring;
  const [l, rr] = fromRecord ? r.since(cap.recStart) : r.last(seconds * r.sr);
  let pk = 0;
  for (let i = 0; i < l.length; i += 64) pk = Math.max(pk, Math.abs(l[i]), Math.abs(rr[i]));
  if (fromRecord) cap.recStart = null;
  if (l.length < r.sr * 0.1 || pk < 8) return { ok: false, error: "silence" };
  if (boomsy && !download) {
    try {
      const res = await fetch(`http://127.0.0.1:${boomsy.port}/clip`, {
        method: "POST",
        headers: {
          "Content-Type": "audio/wav", "X-Boomsy-Token": boomsy.token,
          "X-Boomsy-Name": encodeURIComponent(name || ""), "X-Boomsy-Edit": edit ? "1" : "0",
        },
        body: encodeWav(l, rr, r.sr),
      });
      const out = await res.json().catch(() => ({ ok: false, error: String(res.status) }));
      if (out.ok || out.error === "silence" || res.status === 401) return { ...out, sent: true };
    } catch (e) { /* Boomsy fermé entre temps : on télécharge */ }
  }
  let used = download || LOCAL_FORMATS.includes(format) ? format : "mp3";
  let blob;
  try {
    blob = await encode(l, rr, r.sr, used, boomsy, name);
  } catch (e) {
    if (LOCAL_FORMATS.includes(used)) throw e;
    used = "mp3";                        // Boomsy fermé ou trop ancien : la capture n'est pas perdue
    blob = await encode(l, rr, r.sr, used, null, name);
  }
  const url = URL.createObjectURL(blob);
  setTimeout(() => URL.revokeObjectURL(url), 120000);
  return { ok: true, sent: false, url, format: used };
}

chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  if (msg.to !== "offscreen") return false;
  (async () => {
    try {
      if (msg.type === "start") { await start(msg); return reply(state()); }
      if (msg.type === "stop") { await stop(); return reply(state()); }
      if (msg.type === "state") return reply(state());
      if (msg.type === "record") {
        if (!cap) throw new Error("no-capture");
        cap.recStart = msg.on ? cap.ring.total : null;
        return reply(state());
      }
      if (msg.type === "take") return reply(await take(msg));
      reply({ ok: false, error: "unknown" });
    } catch (e) {
      reply({ ok: false, error: String(e && e.message || e) });
    }
  })();
  return true;
});
