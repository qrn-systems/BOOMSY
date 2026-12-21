// Petits outils audio partagés (document offscreen et tests).

/** Encode des canaux Int16 (même longueur) en fichier WAV PCM 16 bits entrelacé. */
export function encodeWav(left, right, sampleRate) {
  const n = left.length;
  const buf = new ArrayBuffer(44 + n * 4);
  const v = new DataView(buf);
  const str = (o, s) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); };
  str(0, "RIFF"); v.setUint32(4, 36 + n * 4, true); str(8, "WAVE");
  str(12, "fmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 2, true);
  v.setUint32(24, sampleRate, true); v.setUint32(28, sampleRate * 4, true); v.setUint16(32, 4, true); v.setUint16(34, 16, true);
  str(36, "data"); v.setUint32(40, n * 4, true);
  const out = new Int16Array(buf, 44);
  for (let i = 0; i < n; i++) { out[2 * i] = left[i]; out[2 * i + 1] = right[i]; }
  return buf;
}

/** Mémoire circulaire stéréo en Int16 : garde les `seconds` dernières secondes. */
export class Ring {
  constructor(seconds, sampleRate) {
    this.sr = sampleRate;
    this.cap = Math.round(seconds * sampleRate);
    this.l = new Int16Array(this.cap);
    this.r = new Int16Array(this.cap);
    this.total = 0;      // trames écrites depuis le début
    this.peak = 0;
  }

  write(l, r) {
    let pk = 0;
    for (let i = 0; i < l.length; i++) {
      const a = Math.max(-1, Math.min(1, l[i])), b = Math.max(-1, Math.min(1, r[i]));
      const j = (this.total + i) % this.cap;
      this.l[j] = a * 32767; this.r[j] = b * 32767;
      pk = Math.max(pk, Math.abs(a), Math.abs(b));
    }
    this.total += l.length;
    this.peak = pk;
  }

  get frames() { return Math.min(this.total, this.cap); }

  /** Les `n` dernières trames (au plus ce qui est en mémoire), dans l'ordre. */
  last(n) {
    n = Math.max(0, Math.min(Math.floor(n), this.frames));
    const l = new Int16Array(n), r = new Int16Array(n);
    const start = this.total - n;
    for (let i = 0; i < n; i++) {
      const j = (start + i) % this.cap;
      l[i] = this.l[j]; r[i] = this.r[j];
    }
    return [l, r];
  }

  /** Trames écrites depuis la position `since` (valeur de `total`). */
  since(since) { return this.last(this.total - since); }
}
