/* Rihla · Aéroport fictif. Horaires locaux du même jour, trajets intérieurs uniquement. */
(function (scope) {
  'use strict';

  const BUFFER = 20;
  const PAUSE = 10;
  const CENTRAL_DELAY = 12;
  const nodes = {
    B01:     { x: 50, y: 90, label: 'Accueil' },
    B02:     { x: 50, y: 65, label: 'Passage central' },
    coffee:  { x: 20, y: 65, label: 'Café' },
    east:    { x: 80, y: 65, label: 'Couloir est' },
    checkin: { x: 50, y: 42, label: 'Formalités' },
    hallA:   { x: 26, y: 25, label: 'Galerie A' },
    hallB:   { x: 78, y: 25, label: 'Galerie B' },
    A01:     { x: 10, y:  7, label: 'Porte A01' },
    A03:     { x: 39, y:  7, label: 'Porte A03' },
    B04:     { x: 78, y:  7, label: 'Porte B04' }
  };
  const edges = [
    ['B01', 'B02', 5],    ['B02', 'checkin', 3],
    ['B01', 'east', 7],   ['east', 'checkin', 7],
    ['B01', 'coffee', 8], ['coffee', 'checkin', 8],
    ['checkin', 'hallA', 18], ['checkin', 'hallB', 18],
    ['hallA', 'A01', 3],  ['hallA', 'A03', 4], ['hallB', 'B04', 5]
  ];
  const gates = new Map([['A01', 'T1'], ['A03', 'T1'], ['B04', 'T2']]);
  const flights = [
    { flight: 'RX101', city: 'Séoul', gate: 'A03', terminal: 'T1', boarding: '16:45' },
    { flight: 'RX102', city: 'Paris', gate: 'A01', terminal: 'T1', boarding: '15:36' },
    { flight: 'RX103', city: 'Dakar', gate: 'B04', terminal: 'T2', boarding: '16:00' }
  ];
  for (const group of [flights, edges, Object.values(nodes)]) {
    group.forEach(Object.freeze);
    Object.freeze(group);
  }
  Object.freeze(nodes);

  function time(value) {
    if (typeof value !== 'string' || !/^(?:[01][0-9]|2[0-3]):[0-5][0-9]$/.test(value)) return NaN;
    const [h, m] = value.split(':').map(Number);
    return 60 * h + m;
  }
  function clock(minutes) {
    const pad = n => String(n).padStart(2, '0');
    return pad(Math.floor(minutes / 60)) + ':' + pad(minutes % 60);
  }
  function fail(code, error) {
    return { ok: false, code, error, path: [], steps: [], suggestion: null, arrival: null, margin: null };
  }

  // Dijkstra sur les seules liaisons orientées. Une limite au premier embranchement
  // permet de calculer les solutions de comparaison avec les mêmes règles.
  function shortest(gate, busy, first = null) {
    const waiting = new Set(Object.keys(nodes));
    const times = new Map([['B01', 0]]);
    const previous = new Map();
    while (waiting.size) {
      let from = null;
      let cost = Infinity;
      for (const id of waiting) {
        const t = times.get(id);
        if (t < cost) { from = id; cost = t; }
      }
      if (from === null) return null;
      waiting.delete(from);
      if (from === gate) break;
      for (const [a, to, minutes] of edges) {
        if (a !== from || !waiting.has(to) || (first && a === 'B01' && to !== first)) continue;
        const wait = to === 'B02' && busy ? CENTRAL_DELAY : 0;
        const stop = to === 'coffee' && first === 'coffee' ? PAUSE : 0;
        const candidate = cost + minutes + wait + stop;
        if (!times.has(to) || candidate < times.get(to)) {
          times.set(to, candidate);
          previous.set(to, { from, minutes, wait, stop });
        }
      }
    }
    if (!times.has(gate)) return null;
    const path = [gate];
    while (path[0] !== 'B01') path.unshift(previous.get(path[0]).from);
    return { path, minutes: times.get(gate), previous };
  }

  function advise(route) {
    const { etaToBoarding: spare, margin, gate, busy, via, comparison: cmp } = route;
    if (spare <= 0) return {
      kind: 'urgent', via: null,
      text: 'L’arrivée prévue atteint ou dépasse le début de l’embarquement. Rejoignez la porte ' + gate + ' et vérifiez le statut auprès du personnel.'
    };
    if (busy) return {
      kind: 'detour', via: null,
      text: 'Prenez le couloir est. Vous gagnez ' + cmp.savedMinutes + ' min par rapport au passage central encombré.' +
        (margin <= 0 ? ' Allez directement à la porte.' : '')
    };
    if (via === 'coffee') return {
      kind: 'pause', via: null,
      text: 'Pause de ' + PAUSE + ' min au café incluse. Il vous reste ' + margin + ' min de marge après la réserve.'
    };
    if (cmp.coffeeMargin > 0) return {
      kind: 'pause', via: 'coffee',
      text: 'Une pause de ' + PAUSE + ' min au café vous laisserait encore ' + cmp.coffeeMargin + ' min de marge après la réserve.'
    };
    return {
      kind: 'direct', via: null,
      text: 'Rejoignez directement la porte ' + gate + '. Arrivée prévue ' + spare + ' min avant l’embarquement, sans pause.'
    };
  }

  function plan(options) {
    if (!options || typeof options !== 'object' || Array.isArray(options)) {
      return fail('INVALID_INPUT', 'Demande de trajet invalide.');
    }
    const { flight, busy = false, now = '15:00', via = null, gate: override = null } = options;
    const ref = typeof flight === 'string' ? flight.trim().toUpperCase() : '';
    const row = flights.find(f => f.flight === ref);
    if (!row) return fail('UNKNOWN_FLIGHT', 'Vol inconnu. Vérifiez le numéro sur le billet.');
    const gate = override === null ? row.gate : override;
    if (!gates.has(gate)) return fail('UNKNOWN_GATE', 'Porte absente du plan. Consultez le personnel.');
    if (typeof busy !== 'boolean' || (via !== null && via !== 'coffee')) {
      return fail('INVALID_INPUT', 'Option de trajet invalide.');
    }
    const start = time(now), boarding = time(row.boarding);
    if (!Number.isFinite(start)) return fail('INVALID_TIME', 'Heure invalide. Utilisez le format HH:MM.');
    if (start >= boarding) return fail('BOARDING_STARTED', 'L’heure prévue d’embarquement est atteinte. Vérifiez le statut du vol auprès du personnel.');

    const fastest = shortest(gate, busy);
    const central = shortest(gate, busy, 'B02');
    const bypass = shortest(gate, busy, 'east');
    const coffee = shortest(gate, busy, 'coffee');
    if (!fastest || !central || !bypass || !coffee) return fail('NO_PATH', 'Parcours indisponible. Consultez le personnel.');
    const coffeeMargin = boarding - start - coffee.minutes - BUFFER;
    const pause = via === 'coffee' && !busy && coffeeMargin > 0;
    const chosen = pause ? coffee : fastest;
    const spare = boarding - start - chosen.minutes;
    const comparison = {
      normalMinutes: shortest(gate, false).minutes,
      centralMinutes: central.minutes,
      bypassMinutes: bypass.minutes,
      coffeeMinutes: coffee.minutes,
      coffeeMargin,
      savedMinutes: central.minutes - fastest.minutes
    };
    let cursor = start;
    const steps = chosen.path.map(id => {
      const leg = chosen.previous.get(id) || { minutes: 0, wait: 0, stop: 0 };
      cursor += leg.minutes + leg.wait;
      const arrivedAt = clock(cursor);
      cursor += leg.stop;
      return { id, label: nodes[id].label, minutes: leg.minutes + leg.wait + leg.stop,
        at: clock(cursor), arrivedAt, pauseMinutes: leg.stop, waitingMinutes: leg.wait };
    });
    const route = {
      ok: true, ...row, terminal: gates.get(gate), gate, now, busy,
      via: pause ? 'coffee' : null, pauseSkipped: via === 'coffee' && !pause,
      minutes: chosen.minutes, arrival: clock(cursor), etaToBoarding: spare,
      buffer: BUFFER, margin: spare - BUFFER, path: chosen.path, steps, comparison
    };
    route.suggestion = advise(route);
    return route;
  }

  const api = Object.freeze({ plan, nodes, edges, flights });
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else scope.RihlaRoute = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
