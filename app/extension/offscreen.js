// Document offscreen : c'est ici que vit la capture de l'onglet (le service worker n'a pas d'audio).
import { encodeWav, Ring } from "./wav.js";

const MEMORY_S = 125;          // rewind jusqu'à 60 s, enregistrement jusqu'à 2 min
const RECORD_MAX_S = 120;

let cap = null;   // { stream, ctx, node, ring, tabId, title, recStart }

async function start({ streamId, tabId, title }) {
  await stop();
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { mandatory: { chromeMediaSource: "tab", chromeMediaSourceId: streamId } },
    video: false,
  });
  const ctx = new AudioContext({ latencyHint: "playback" });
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

/** Prend le morceau voulu et l'envoie à Boomsy ; sinon renvoie une adresse blob à télécharger. */
async function take({ seconds, fromRecord, boomsy, name, edit }) {
  if (!cap) throw new Error("no-capture");
  const r = cap.ring;
  const [l, rr] = fromRecord ? r.since(cap.recStart) : r.last(seconds * r.sr);
  if (fromRecord) cap.recStart = null;
  let pk = 0;
  for (let i = 0; i < l.length; i += 64) pk = Math.max(pk, Math.abs(l[i]), Math.abs(rr[i]));
  if (l.length < r.sr * 0.1 || pk < 8) return { ok: false, error: "silence" };
  const wav = encodeWav(l, rr, r.sr);
  if (boomsy) {
    try {
      const res = await fetch(`http://127.0.0.1:${boomsy.port}/clip`, {
        method: "POST",
        headers: {
          "Content-Type": "audio/wav", "X-Boomsy-Token": boomsy.token,
          "X-Boomsy-Name": encodeURIComponent(name || ""), "X-Boomsy-Edit": edit ? "1" : "0",
        },
        body: wav,
      });
      const out = await res.json().catch(() => ({ ok: false, error: String(res.status) }));
      if (out.ok || out.error === "silence" || res.status === 401) return { ...out, sent: true };
    } catch (e) { /* Boomsy fermé entre temps : on télécharge */ }
  }
  const url = URL.createObjectURL(new Blob([wav], { type: "audio/wav" }));
  setTimeout(() => URL.revokeObjectURL(url), 120000);
  return { ok: true, sent: false, url };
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
