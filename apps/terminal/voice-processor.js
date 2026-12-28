import { noiseFilter } from "./noise-processor.js";

// Les mêmes échantillons filtrés alimentent la VAD, le repli Whisper et
// la piste WebRTC. La sortie locale des haut-parleurs reste silencieuse.
class VoiceProcessor extends AudioWorkletProcessor {
  constructor({ processorOptions } = {}) {
    super();
    this.buffer = new Float32Array(Math.round(0.02 * sampleRate));
    this.length = 0;
    this.stopped = false;
    this.transmit = processorOptions?.transmit;
    if (processorOptions?.module) {
      try {
        this.filter = noiseFilter(processorOptions.module, sampleRate);
      } catch { /* Continuer avec les filtres du navigateur. */ }
    }
    this.port.onmessage = () => {
      this.stopped = true;
      this.filter?.close();
      this.filter = null;
      this.buffer.fill(0);
    };
  }
  process([[input]], [[out]]) {
    if (this.stopped) return false;
    if (!input) return true;
    if (this.filter) {
      try {
        this.filter.process(input, out);
      } catch {
        this.filter = null;
      }
    }
    if (!this.filter) out.set(input);
    for (const value of out) {
      this.buffer[this.length++] = value;
      if (this.length === this.buffer.length) {
        this.port.postMessage({samples: this.buffer, voice: this.filter?.probability()});
        this.length = 0;
      }
    }
    if (!this.transmit) out.fill(0);
    return true;
  }
}
registerProcessor("rihla-voice", VoiceProcessor);
