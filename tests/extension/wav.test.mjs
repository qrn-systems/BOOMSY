// Tests de wav.js (mémoire du rewind et encodage WAV) : node --test tests/extension
import { test } from "node:test";
import assert from "node:assert/strict";
import { encodeWav, Ring } from "../../app/extension/wav.js";

test("le rewind ne garde que les dernières secondes", () => {
  const r = new Ring(1, 10);              // 1 s à 10 Hz = 10 trames
  for (let k = 0; k < 3; k++) {
    const l = Float32Array.from({ length: 7 }, (_, i) => (k * 7 + i) / 100);
    r.write(l, l);
  }
  assert.equal(r.total, 21);
  assert.equal(r.frames, 10);
  const [l] = r.last(4);
  assert.deepEqual(Array.from(l), [17, 18, 19, 20].map((v) => Math.trunc(v / 100 * 32767)));
  assert.equal(r.last(99)[0].length, 10);
});

test("since() rend ce qui a été écrit depuis une position", () => {
  const r = new Ring(2, 10);
  r.write(new Float32Array(5), new Float32Array(5));
  const mark = r.total;
  r.write(new Float32Array(3).fill(0.5), new Float32Array(3).fill(-0.5));
  const [l, rr] = r.since(mark);
  assert.equal(l.length, 3);
  assert.equal(l[0], 16383); assert.equal(rr[0], -16383);
});

test("les valeurs hors [-1, 1] sont écrêtées", () => {
  const r = new Ring(1, 4);
  r.write(Float32Array.of(2, -3), Float32Array.of(0, 0));
  assert.deepEqual(Array.from(r.last(2)[0]), [32767, -32767]);
  assert.equal(r.peak, 1);
});

test("encodeWav écrit un en-tête PCM 16 bits stéréo valide", () => {
  const l = Int16Array.of(1, 2, 3), rr = Int16Array.of(-1, -2, -3);
  const buf = encodeWav(l, rr, 48000);
  const v = new DataView(buf);
  const s = (o) => String.fromCharCode(...new Uint8Array(buf, o, 4));
  assert.equal(s(0), "RIFF"); assert.equal(s(8), "WAVE"); assert.equal(s(36), "data");
  assert.equal(v.getUint16(22, true), 2);
  assert.equal(v.getUint32(24, true), 48000);
  assert.equal(v.getUint32(40, true), 12);
  assert.equal(buf.byteLength, 44 + 12);
  assert.deepEqual(Array.from(new Int16Array(buf, 44)), [1, -1, 2, -2, 3, -3]);
});
