// Formats de téléchargement. MP3 et WAV sont faits dans l'extension ; les autres demandent l'app Boomsy.
export const LOCAL_FORMATS = ["mp3", "wav"];
export const MIME = { mp3: "audio/mpeg", wav: "audio/wav", ogg: "audio/ogg", flac: "audio/flac", m4a: "audio/mp4" };

const MP3_KBPS = 192;
const FRAME = 1152;                 // échantillons par trame MP3
const FRAMES_PER_TURN = 200;        // on rend la main de temps en temps : la capture continue pendant ce temps

/** Encode des canaux Int16 en MP3 (LAME). Renvoie une liste de morceaux pour un Blob. */
export async function encodeMp3(left, right, sampleRate) {
  const { Mp3Encoder } = await import("./vendor/lame.js");
  const enc = new Mp3Encoder(2, sampleRate, MP3_KBPS);
  const out = [];
  for (let i = 0, n = 1; i < left.length; i += FRAME, n++) {
    const part = enc.encodeBuffer(left.subarray(i, i + FRAME), right.subarray(i, i + FRAME));
    if (part.length) out.push(new Uint8Array(part));
    if (n % FRAMES_PER_TURN === 0) await new Promise((ok) => setTimeout(ok));
  }
  const end = enc.flush();
  if (end.length) out.push(new Uint8Array(end));
  return out;
}

/** Nom de fichier tiré du titre de la page : « (3) Vidéo drôle - YouTube » donne « Vidéo drôle ». */
export function fileName(title, format, now = new Date()) {
  const base = (title || "")
    .replace(/^\(\d+\)\s*/, "")
    .replace(/\s*[-|–]\s*(YouTube|TikTok|Twitch|Twitter|X|Instagram|Facebook|Reddit|Dailymotion|SoundCloud)\s*$/i, "")
    .replace(/[<>:"/\\|?*~%\u0000-\u001f\u007f\u200b-\u200f\u202a-\u202e]/g, " ")
    .replace(/\s+/g, " ").trim().slice(0, 80).replace(/^[. ]+|[. ]+$/g, "");
  const stamp = now.toISOString().slice(0, 19).replace(/[:T]/g, "-");
  return `${base || `capture-${stamp}`}.${format}`;
}
