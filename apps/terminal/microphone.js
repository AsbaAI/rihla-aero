/** Une seule question. Le micro est coupé avant l'envoi des échantillons au serveur. */
import { api } from "./network.js";

function pcm16(samples, rate) {
  const step = rate / 16000;
  const length = Math.min(14 * 16000, Math.floor(samples.length / step));
  const data = new DataView(new ArrayBuffer(length * 2));
  let from = 0;
  for (let i = 0; i < length; i++) {
    const to = Math.floor((i + 1) * step);
    let sum = 0;
    for (let k = from; k < to; k++) sum += samples[k];
    const sample = Math.min(1, Math.max(-1, sum / (to - from)));
    data.setInt16(2 * i, Math.round(sample * 32767), true);
    from = to;
  }
  return new Blob([data], { type: "application/octet-stream" });
}

export function microphone(session, lang, progress, result, fail) {
  let context, stream, node, source, watchdog;
  let closed = false;
  const abort = new AbortController();
  function release() {
    clearTimeout(watchdog);
    stream?.getTracks().forEach((track) => {
      track.onended = null;
      track.stop();
    });
    stream = null;
    node?.disconnect();
    if (node?.port) node.port.onmessage = null;
    else if (node) node.onaudioprocess = null;
    source?.disconnect();
    context?.close().catch(() => {});
    source = node = context = null;
  }
  function cancel() {
    closed = true;
    release();
    abort.abort();
  }
  async function start() {
    try {
      progress("micPermission");
      const Audio = window.AudioContext || window.webkitAudioContext;
      context = new Audio();
      const resumed = context.resume().then(() => true, () => false);
      const media = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
        video: false,
      });
      if (closed) return media.getTracks().forEach((track) => track.stop());
      stream = media;
      watchdog = setTimeout(() => fail("voiceUnavailable"), 14000);
      const track = media.getAudioTracks()[0];
      track.onended = fail;
      if (!(await resumed)) throw Error("AUDIO_CONTEXT");
      if (closed) return;
      source = context.createMediaStreamSource(media);
      const rate = context.sampleRate;
      const samples = new Float32Array(14 * rate);
      let offset = 0, heard = 0, last = 0;
      async function submit() {
        if (!stream || closed) return;
        release();
        if (heard < rate * 0.13) return fail("noSpeech");
        progress("transcribing");
        try {
          const id = await session();
          if (closed) return;
          const data = pcm16(samples.subarray(0, offset), rate);
          const out = await api("transcribe?lang=" + lang, data, id, abort.signal);
          if (closed) return;
          if (out.text?.trim()) result(out.text.trim());
          else fail("noSpeech");
        } catch (error) {
          if (!closed) fail(error.status === 429 ? "voiceBusy" : "voiceUnavailable");
        }
      }
      function receive(input) {
        if (!stream || closed) return;
        const part = input.subarray(0, samples.length - offset);
        samples.set(part, offset);
        offset += part.length;
        let energy = 0;
        for (const value of part) energy += value * value;
        if (Math.sqrt(energy / part.length) > 0.012) {
          heard += part.length;
          last = offset;
        }
        if (offset >= samples.length || (heard >= rate * 0.13 && offset - last > rate)
            || (!heard && offset > 6 * rate)) submit();
      }
      if (context.audioWorklet) {
        await context.audioWorklet.addModule("/voice-processor.js");
        if (closed) return;
        node = new AudioWorkletNode(context, "rihla-voice");
        node.port.onmessage = (event) => receive(event.data);
      } else {
        node = context.createScriptProcessor(2048, 1, 1);
        node.onaudioprocess = (event) => receive(event.inputBuffer.getChannelData(0));
      }
      source.connect(node).connect(context.destination);
      progress("listening");
      clearTimeout(watchdog);
      watchdog = setTimeout(submit, 14000);
    } catch {
      if (!closed) fail("voiceUnavailable");
    }
  }
  return { start, abort: cancel };
}
