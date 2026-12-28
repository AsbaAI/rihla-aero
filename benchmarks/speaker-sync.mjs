// Mesurer les coupures introduites par la porte audio, hors navigateur.
// La bouche SIMULÉE suit l'énergie de la piste. Ce test de temporisation
// ne mesure ni l'identification d'un locuteur ni la transcription en salle.
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { AUDIO_DELAY, createSynchrony } from "../apps/terminal/speaker-sync.js";
import { mouthMotion } from "../apps/terminal/voice-focus.js";

function levels(name) {
  const path = fileURLToPath(new URL("../apps/terminal/voice/" + name + ".mp3", import.meta.url));
  const bytes = execFileSync("ffmpeg", ["-v", "error", "-i", path, "-ac", "1", "-ar", "16000",
    "-f", "s16le", "-"]);
  const rms = [];
  for (let pos = 0; pos + 640 <= bytes.length; pos += 640) {
    let power = 0;
    for (let i = pos; i < pos + 640; i += 2) power += (bytes.readInt16LE(i) / 32768) ** 2;
    rms.push(Math.sqrt(power / 320));
  }
  return rms;
}

function face(level) {
  const gray = new Uint8Array(1600).fill(135);
  const height = Math.min(8, Math.round(60 * level));
  for (let y = 29 - Math.floor(height / 2); y <= 29 + Math.ceil(height / 2); y++)
    gray.fill(20, 40 * y + 11, 40 * y + 29);
  return gray;
}

function exercise(levels, lag) {
  const sync = createSynchrony();
  let previous, until = -Infinity, lost = 0, maxLost = 0, energy = 0, passed = 0;
  for (let t = -600; t < levels.length * 20 + 600; t += 20) {
    let movement = false;
    if (t % 60 === 0) {
      const current = face(levels[(t - lag) / 20] || 0);
      movement = previous && mouthMotion(previous, current, [.25, .625, .5, .25]);
      previous = current;
    }
    until = sync.sample(t, levels[t / 20] || 0, movement);
    const rms = levels[(t - AUDIO_DELAY * 1000) / 20] || 0;
    if (t < until) passed += rms ** 2;
    energy += rms ** 2;
    lost = t >= until && rms > .006 ? lost + 20 : 0;
    maxLost = Math.max(lost, maxLost);
  }
  return { energy, passed, maxLost };
}

const files = ["coffee-fr", "greet-fr", "greet-ar", "greet-en", "greet-es", "greet-ma",
  "left-fr", "scan-fr", "scan-ma", "late-fr"];
const audio = files.map(levels);
for (const lag of [-80, 0, 80, Infinity]) {
  const runs = audio.map(input => exercise(input, lag));
  const total = key => runs.reduce((sum, run) => sum + run[key], 0);
  console.log(lag === Infinity ? "Immobile" : lag + " ms", "· énergie transmise",
    (100 * total("passed") / total("energy")).toFixed(2) + "%", "· coupure max. au-dessus de 0,006 RMS",
    Math.max(...runs.map(run => run.maxLost)), "ms");
}
