import { noiseFilter } from "./noise-processor.js";

// Une seule acquisition alimente la VAD, le repli Whisper et la piste WebRTC,
// cette dernière avec un filtrage plus léger. La sortie locale des haut-parleurs reste silencieuse.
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
    let sent;
    if (this.filter) {
      try {
        if (this.transmit) sent = this.sent ??= new Float32Array(out.length);
        this.filter.process(input, out, sent);
      } catch {
        this.filter = sent = null;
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
    else if (sent) out.set(sent);
    return true;
  }
}
registerProcessor("rihla-voice", VoiceProcessor);
