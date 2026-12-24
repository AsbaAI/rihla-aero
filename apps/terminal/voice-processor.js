// Le nœud de sortie reste silencieux. Regrouper les échantillons sans bloquer l'interface.
class VoiceProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.buffer = new Float32Array(2048);
    this.length = 0;
  }
  process([channels]) {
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
