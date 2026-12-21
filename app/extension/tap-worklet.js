// Copie le son de l'onglet vers le document offscreen, par blocs d'environ 85 ms.
class BoomsyTap extends AudioWorkletProcessor {
  constructor() {
    super();
    this.size = 4096;
    this.l = new Float32Array(this.size);
    this.r = new Float32Array(this.size);
    this.n = 0;
  }

  process(inputs) {
    const input = inputs[0];
    if (input && input.length) {
      const a = input[0];
      const b = input[1] || input[0];
      for (let i = 0; i < a.length; i++) {
        this.l[this.n] = a[i];
        this.r[this.n] = b[i];
        if (++this.n === this.size) {
          this.port.postMessage({ l: this.l, r: this.r }, [this.l.buffer, this.r.buffer]);
          this.l = new Float32Array(this.size);
          this.r = new Float32Array(this.size);
          this.n = 0;
        }
      }
    }
    return true;
  }
}

registerProcessor("boomsy-tap", BoomsyTap);
