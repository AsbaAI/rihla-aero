// Deux capsules gauche/droite synchrones, de même gain, autour de l’écran.
// Antenne à visée fixe (broadside) et annulation adaptative des interférences
// par LMS normalisé. La différence bloque une source pile dans l'axe.
// Pour un micro mono ou de géométrie inconnue, conserver le profil système.
export class FrontPair {
  constructor(rate) {
    this.delay = Math.ceil(rate * .0005);
    const length = 2 * this.delay + 1;
    this.weights = new Float32Array(length);
    this.side = new Float32Array(length);
    this.center = new Float32Array(this.delay + 1);
    this.index = this.middle = 0;
    this.power = this.common = 0;
  }
  filter(left, right, output) {
    const { center, side, weights } = this;
    for (let i = 0; i < left.length; i++) {
      const d = (left[i] - right[i]) * .5;
      const m = (left[i] + right[i]) * .5;
      const start = this.index;
      this.power = Math.max(0, this.power + d*d - side[start] ** 2);
      side[start] = d;
      this.index = (start + 1) % side.length;
      center[this.middle] = m;
      this.middle = (this.middle + 1) % center.length;
      const wanted = center[this.middle];
      this.common += .005 * (m*m - this.common);
      let lateral = 0;
      for (let j = 0, k = start; j < weights.length; j++) {
        lateral += weights[j] * side[k];
        if (--k < 0) k = side.length - 1;
      }
      const error = wanted - lateral;
      // Limiter l'apprentissage lorsque la voix centrale domine, et la
      // correction maximale en cas de déphasage ou de gain mal réglé.
      const step = .055 * error / (this.power + side.length * (.000001 + .3 * this.common));
      for (let j = 0, k = start; j < weights.length; j++) {
        weights[j] = .99999 * weights[j] + step * side[k];
        if (--k < 0) k = side.length - 1;
      }
      output[i] = Math.max(-1, Math.min(1, wanted - .85 * lateral));
    }
    let energy = 0;
    for (const w of weights) energy += w*w;
    if (energy > 4) {
      const gain = 2 / Math.sqrt(energy);
      for (let j = 0; j < weights.length; j++) weights[j] *= gain;
    }
  }
}

if (typeof registerProcessor === "function") {
  registerProcessor("nouria-front", class extends AudioWorkletProcessor {
    constructor() {
      super();
      this.pair = new FrontPair(sampleRate);
      this.port.onmessage = () => { this.pair = null; };
    }
    process([[left, right]], [[out]]) {
      if (!this.pair) return false;
      if (!left) return true;
      if (right) this.pair.filter(left, right, out);
      else out.set(left);
      return true;
    }
  });
}
