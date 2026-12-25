// Ce simulateur ne possède ni adresse de borne ni adaptateur réseau.
const Fleet = (() => {
  const profiles = {
    Économique: { effort: "Faible", tokens: 128, limit: 12 },
    Équilibré: { effort: "Moyen", tokens: 384, limit: 30 },
    "Haute affluence": { effort: "Faible", tokens: 192, limit: 60 },
    Approfondi: { effort: "Élevé", tokens: 1024, limit: 15 },
  };
  const models = ["GPT-5.4 mini", "GPT-5.4", "Modèle local"];
  const types = {
    active: "En ligne",
    slow: "Latence élevée",
    paused: "En pause",
    stopped: "Arrêté",
    protected: "Protégé",
  };
  const actions = {
    pause: "Mettre en pause",
    stop: "Arrêter",
    start: "Démarrer",
    resume: "Reprendre",
    reboot: "Redémarrer",
    save: "Appliquer les réglages",
    undo: "Restaurer la configuration",
  };
  const inventory = [
    ["NourIA", "Aéroport", "NourIA", "Casablanca · B01", "protected", 0, 0, 0, 0],
    ["Nora", "Automobile", "Atlas Motors", "Casablanca · Showroom", "active", 1924, 850, 94, 0],
    ["Yasmine", "Hôtellerie", "Riad Collection", "Marrakech · Réception", "slow", 1531, 3150, 89, 1],
    ["Sami", "Commerce", "Médina Retail", "Rabat · Centre", "active", 1402, 940, 97, 0],
    ["Lina", "Santé", "Clinique Al Amal", "Tanger · Accueil", "active", 987, 720, 95, 2],
    ["Adam", "Automobile", "Atlas Motors", "Rabat · Atelier", "paused", 431, 1150, 90, 0],
    ["Inès", "Hôtellerie", "Riad Collection", "Agadir · Conciergerie", "active", 945, 740, 95, 1],
    ["Mehdi", "Commerce", "Médina Retail", "Rabat · Centre", "stopped", 510, 980, 92, 2],
    ["Hana", "Éducation", "Campus Atlas", "Fès · Admissions", "active", 631, 690, 98, 0],
  ].map(([name, sector, org, site, status, volume, ms, success, model], id) =>
    Object.freeze({
      id,
      name,
      sector,
      org,
      site,
      status,
      volume,
      ms,
      success,
      model: models[model],
      locked: status === "protected",
    }),
  );
  const available = {
    active: ["pause", "reboot", "stop"],
    slow: ["pause", "reboot", "stop"],
    paused: ["resume", "stop"],
    stopped: ["start"],
    protected: [],
  };
  function initial() {
    return {
      agents: inventory.map((a) => ({
        status: a.status,
        version: 1,
        config: a.locked
          ? null
          : { model: a.model, profile: "Équilibré", budget: 50, ...profiles["Équilibré"] },
        prior: null,
      })),
      events: [],
    };
  }
  const rows = (state) => inventory.map((a) => ({ ...a, ...state.agents[a.id], locked: a.locked }));
  function allowed(a) {
    if (!a || inventory[a.id]?.locked !== false) return [];
    return [...available[a.status], "save", ...(a.prior ? ["undo"] : [])];
  }
  function validate(c) {
    if (
      !c ||
      !models.includes(c.model) ||
      !Object.hasOwn(profiles, c.profile) ||
      !["Faible", "Moyen", "Élevé"].includes(c.effort)
    )
      throw Error("Modèle ou profil invalide.");
    for (const [key, min, max] of [
      ["budget", 1, 10000],
      ["limit", 1, 120],
      ["tokens", 16, 4096],
    ]) {
      if (!Number.isInteger(c[key]) || c[key] < min || c[key] > max) throw Error("Valeur hors limites.");
    }
    const { model, profile, budget, limit, tokens, effort } = c;
    return { model, profile, budget, limit, tokens, effort };
  }
  function change(state, id, action, version, settings) {
    const a = rows(state)[id];
    if (!Number.isInteger(id) || inventory[id]?.locked !== false || !allowed(a).includes(action))
      throw Error("Commande interdite.");
    if (a.version !== version) throw Error("Version dépassée. Rouvrez la fiche.");
    const agents = state.agents.slice();
    const next = { ...agents[id], version: version + 1 };
    if (action === "save" || action === "undo") {
      next.config = validate(action === "save" ? settings : a.prior);
      if (JSON.stringify(validate(a.config)) === JSON.stringify(next.config))
        throw Error("Aucun changement à appliquer.");
      next.prior = action === "save" ? a.config : null;
    } else {
      next.status = { pause: "paused", stop: "stopped" }[action] || inventory[id].status;
      if (["paused", "stopped"].includes(next.status) && ["start", "resume", "reboot"].includes(action))
        next.status = "active";
    }
    agents[id] = next;
    const event = {
      id,
      action,
      version: next.version,
      at: Date.now(),
      before: a.status,
      after: next.status,
      config: next.config,
    };
    return { agents, events: [event, ...state.events] };
  }
  // Instantané déterministe. Les commandes du bac à sable ne réécrivent pas l'historique.
  const hours = [6, 4, 3, 2, 2, 4, 9, 23, 52, 65, 58, 72, 66, 45, 51, 78, 86, 74, 48, 62, 54, 33, 25, 14];
  const week = [1, 0.83, 1.15, 0.96, 1.06, 0.81, 1.23];
  function conversations(a, days, index, offset) {
    // Le 30 juin est le jour 0. Une journée additionne les 24 mesures déjà
    // arrondies, quel que soit le filtre de période ou de comparaison.
    const age = offset + (days === 1 ? 0 : days - 1 - index);
    const base = week[age % 7] * a.volume;
    const hourly = (hour) =>
      Math.round((hours[hour] / 1000) * base * (1 + 0.15 * Math.sin(hour * 3 + a.id + age)));
    return days === 1 ? hourly(index) : hours.reduce((sum, _, hour) => sum + hourly(hour), 0);
  }
  function report(scope, days) {
    const selected = scope.filter((a) => !a.locked);
    const n = days === 1 ? 24 : days,
      series = Array(n).fill(0),
      before = series.slice();
    let total = 0,
      delay = 0,
      resolved = 0,
      cost = 0;
    const volumes = {};
    for (const a of selected) {
      let count = 0;
      for (let i = 0; i < n; i++) {
        const now = conversations(a, days, i, 0);
        series[i] += now;
        count += now;
        before[i] += conversations(a, days, i, days);
      }
      volumes[a.id] = count;
      total += count;
      delay += a.ms * count;
      resolved += a.success * count;
      cost += count * [0.008, 0.026, 0.003][models.indexOf(a.model)];
    }
    return {
      series,
      before,
      total,
      volumes,
      delay: total ? delay / total : null,
      resolved: total ? resolved / total : null,
      cost: total ? cost : null,
    };
  }
  return { profiles, models, types, actions, rows, allowed, initial, change, report };
})();
if (typeof module !== "undefined") module.exports = Fleet;
