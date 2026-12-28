// RNNoise traite 480 échantillons à 48 kHz. Une instance par prise de
// parole. Les deux voies (WebRTC et repli PCM) partagent la même sortie.
export function noiseFilter(module, rate) {
  if (rate !== 48000 && rate !== 44100) throw Error("sample rate");
  const { exports: lib } = new WebAssembly.Instance(module, { env: {
    emscripten_memcpy_big(dst, src, len) {
      new Uint8Array(lib.memory.buffer).copyWithin(dst, src, src + len);
      return dst;
    },
    emscripten_resize_heap: () => 0,
    __assert_fail() { throw Error("RNNoise"); },
  } });
  lib.__wasm_call_ctors();
  const size = lib.rnnoise_get_frame_size();
  const state = lib.rnnoise_create(0);
  const ptr = lib.malloc(size * 4);
  if (!ptr || !state || size !== 480) throw Error("RNNoise");
  const pcm = new Float32Array(lib.memory.buffer, ptr, size);
  const count = rate / 100;
  const frame = new Float32Array(count);
  const previous = new Float32Array(count);
  const output = new Float32Array(count);
  let cursor = 0, probability = 0;
  function at(data, position) {
    const i = Math.floor(position);
    return data[i] + (position - i) * (data[Math.min(data.length - 1, i + 1)] - data[i]);
  }
  function render() {
    for (let i = 0; i < size; i++) pcm[i] = at(frame, i * count / size) * 32768;
    probability = lib.rnnoise_process_frame(state, ptr, ptr);
    // Garder une part de la source pour les consonnes et les mots brefs.
    // Le signal non traité doit avoir le même retard que la sortie du réseau.
    for (let i = 0; i < count; i++) {
      output[i] = .22 * previous[i] + .78 * at(pcm, i * size / count) / 32768;
    }
    previous.set(frame);
  }
  return {
    probability: () => probability,
    process(input, out) {
      for (let i = 0; i < out.length; i++) {
        frame[cursor] = input[i];
        out[i] = output[cursor++];
        if (cursor === count) {
          cursor = 0;
          render();
        }
      }
    },
    close() {
      lib.rnnoise_destroy(state);
      lib.free(ptr);
      frame.fill(0);
      previous.fill(0);
      output.fill(0);
    },
  };
}
