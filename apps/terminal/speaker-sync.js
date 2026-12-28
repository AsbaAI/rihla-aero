// Voice Focus Standard. Une seule horloge locale (ms) pour les deux signaux.
// Un rapprochement temporel entre une articulation et une variation d'énergie
// n'identifie ni une personne, ni un mot. Aucun échantillon audio n'est gardé.
const LAG = 150;
const MIN_RMS = .001;
export const AUDIO_DELAY = .16;
const HOLD_MS = 200 + AUDIO_DELAY * 1000;
const CONTINUITY_MS = 300;

export function createSynchrony() {
  let last, lip, change, previous, floor, sustained, matched, lastSound, until;
  function reset() {
    last = lip = change = matched = lastSound = until = -Infinity;
    previous = null;
    sustained = 0;
    floor = .0005;
  }
  reset();

  // Un pas par trame de son (~20 ms). Les lèvres peuvent précéder le son
  // ou le suivre, selon le phonème et le délai des capteurs du téléphone.
  // Retourner l'échéance absolue commune à WebRTC et au moniteur local.
  function sample(now, rms, movement) {
    if (!Number.isFinite(rms) || rms < 0 || !Number.isFinite(now)) {
      reset();
      return until;
    }
    if (now <= last) return until;
    if (now - last > LAG) reset();
    last = now;
    if (movement) lip = now;

    // Ne pas apprendre une voyelle prolongée comme bruit de fond.
    const audible = rms >= Math.max(MIN_RMS, 1.35 * floor);
    const delta = Math.min(rms, 4 * floor) - floor;
    floor = Math.max(.0004, floor + (delta < 0 ? .22 : .012) * delta);
    sustained = audible ? sustained + 1 : 0;
    if (now - lastSound > 100) {
      // Finir le son encore en transit, puis exiger un nouvel accord pour
      // qu'une autre voix ne profite pas du délai de maintien.
      matched = -Infinity;
      until = Math.min(until, lastSound + AUDIO_DELAY * 1000 + 40);
    }
    if (audible) lastSound = now;
    // À la reprise, la première valeur est notre référence. Une ventilation
    // déjà présente ne doit pas créer artificiellement un début de parole.
    if (!audible || previous === null) change = -Infinity;
    else if (rms > previous * 1.28 || rms < previous * .74) change = now;
    previous = rms;

    if (sustained < 2 || now - change > LAG) return until;
    if (now - lip <= LAG) {
      // Un mouvement ne valide qu'une seule variation sonore.
      lip = change = -Infinity;
      matched = now;
      until = now + HOLD_MS;
    } else if (now === change && now - matched <= CONTINUITY_MS) {
      // Sur une voyelle, l'ouverture des lèvres peut rester stable. Seule
      // une modulation continue peut prolonger brièvement un accord existant.
      // Elle ne décale jamais la date du dernier accord audiovisuel.
      until = now + HOLD_MS;
    }
    return until;
  }
  return { sample, reset };
}
