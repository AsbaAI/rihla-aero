/** Suivi volontaire d'une borne à la suivante. L'image quitte le téléphone
 *  seulement après un accord (borne 1) ou si quelqu'un est attendu (borne 2). */
const LONG_SIDE = 960;
const WAIT = 2600;

export function createVisitor({ api, kiosk, session, lang, camera, enabled }) {
  // `kept` : image prise au « oui » du trajet, en mémoire de l'onglet seulement.
  let kept, consent = false, asked = false, saved, version = 0, search, refreshing;

  async function snapshot() {
    const video = camera();
    if (!video || video.readyState < 2 || !video.videoWidth || document.hidden) return null;
    const scale = Math.min(1, LONG_SIDE / Math.max(video.videoWidth, video.videoHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(video.videoWidth * scale);
    canvas.height = Math.round(video.videoHeight * scale);
    canvas.getContext("2d", { alpha: false }).drawImage(video, 0, 0, canvas.width, canvas.height);
    const image = await new Promise(resolve => canvas.toBlob(resolve, "image/jpeg", .86));
    canvas.width = 0;
    return image?.size && image.size <= 262144 ? image : null;
  }
  const pause = ms => new Promise(resolve => setTimeout(resolve, ms));

  return {
    // Une seule question par visiteur, et seulement si une borne suit celle-ci.
    shouldAsk: () => enabled() && kiosk !== "B03" && !asked && !consent && !!camera(),
    keep() {
      const current = version;
      asked = true;
      kept = snapshot().catch(() => null);
      // Sans réponse, l'image ne survit pas à la question.
      setTimeout(() => { if (current === version && !consent) kept = null; }, 20000);
    },
    answer(accepted) {
      consent = accepted;
      if (!accepted) kept = null;
    },
    consented: () => consent && enabled(),
    saved: () => saved,
    // Après le calcul du trajet. Reprendre une photo si la première est mal cadrée.
    async save() {
      if (!consent || !enabled() || refreshing) return saved;
      const current = version;
      refreshing = true;
      try {
        for (let attempt = 0; attempt < 5 && current === version; attempt++) {
          const image = await (kept || snapshot());
          kept = null;
          if (current !== version) return;
          if (image) {
            const result = await api("visitor/save?consent=yes&lang=" + lang(), image, await session());
            if (current !== version) {
              if (result.visitor) api("visitor/forget", { visitor: result.visitor }).catch(() => {});
              return;
            }
            if (result.visitor) return saved = { id: result.visitor, until: Date.now() + 1000 * result.expires_in };
          }
          await pause(700);
        }
      } catch { /* Le trajet ne dépend jamais de cette option. */ }
      finally { refreshing = false; }
    },
    async forget() {
      const id = saved?.id;
      saved = null;
      consent = false;
      if (id) await api("visitor/forget", { visitor: id });
    },
    // Nouveau visiteur devant la borne. Le profil accepté vit sur le serveur.
    clear() {
      version++;
      kept = saved = search = null;
      consent = asked = false;
    },
    // Lancer la recherche pendant que NourIA se lève.
    look() {
      if (!enabled() || kiosk === "B01" || search) return;
      const current = version, until = performance.now() + WAIT;
      search = (async () => {
        try {
          if (!(await api("visitor/expected?kiosk=" + kiosk)).expected) return null;
          while (performance.now() < until && current === version) {
            const image = await snapshot();
            if (image) {
              const found = await api("visitor/recognise?kiosk=" + kiosk, image).catch(error => {
                if (error.status !== 429) throw error;
              });
              if (found?.visitor) return found;
            }
            await pause(180);
          }
        } catch { /* Accueil habituel. */ }
        return null;
      })();
    },
    // Résultat attendu au plus `limit` ms. Une recherche ne sert qu'une fois.
    async found(limit = 1400) {
      const current = search;
      search = null;
      return current ? Promise.race([current, pause(limit).then(() => null)]) : null;
    },
    searching: () => !!search,
    async reply(id, accepted) {
      const data = await api("visitor/answer", { visitor: id, kiosk, accepted });
      asked = true;
      // L'accord donné à la première borne vaut jusqu'à la fin du trajet.
      if (accepted) {
        consent = true;
        saved = { id, until: Date.now() + 1000 * data.visitor_expires_in };
      }
      return data;
    },
  };
}
