// Le nœud de sortie reste silencieux. Regrouper les échantillons sans bloquer l'interface.
class VoiceProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.buffer = new Float32Array(Math.round(0.02 * sampleRate));
    this.length = 0;
    this.stopped = false;
    this.port.onmessage = () => { this.stopped = true; };
  }
  process([channels]) {
    if (this.stopped) return false;
    const samples = channels[0];
    if (!samples) return true;
    for (const value of samples) {
      this.buffer[this.length++] = value;
      if (this.length === this.buffer.length) {
        this.port.postMessage(this.buffer);
        this.length = 0;
      }
    }
    return true;
  }
}
registerProcessor("rihla-voice", VoiceProcessor);
