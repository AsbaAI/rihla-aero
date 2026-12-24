'use strict';

// Tests de calcul purs, sans navigateur, sans caméra, sans réseau.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const { plan, nodes, edges, flights } = require('../parcours.js');
const script = fs.readFileSync(require.resolve('../parcours.js'), 'utf8');
const browser = {};
vm.runInNewContext(script, browser);
const test = (overrides = {}) => plan({ flight: 'RX101', ...overrides });

const seoul = test();
assert.deepEqual(seoul.path, ['B01','B02','checkin','hallA','A03']);
assert.deepEqual(seoul.steps.map(s => s.at), ['15:00','15:05','15:08','15:26','15:30']);
assert.equal(seoul.margin, 55);
assert.equal(seoul.suggestion.kind, 'pause');
assert.equal(seoul.suggestion.via, 'coffee');
assert.equal(seoul.via, null);

const pause = test({ via: 'coffee' });
assert.deepEqual(pause.path, ['B01','coffee','checkin','hallA','A03']);
assert.equal(pause.steps[1].arrivedAt, '15:08');
assert.equal(pause.steps[1].pauseMinutes, 10);
assert.equal(pause.steps[1].at, '15:18');
assert.equal(pause.arrival, '15:48');
assert.equal(pause.margin, 37);
assert.equal(pause.suggestion.via, null);
assert.equal(test({ now:'15:36', via:'coffee' }).margin, 1);
assert.equal(test({ now:'15:37', via:'coffee' }).pauseSkipped, true);

const paris = test({ flight: ' rx102 ' });
assert.equal(paris.gate, 'A01');
assert.equal(paris.arrival, '15:29');
assert.equal(paris.margin, -13);
assert.equal(paris.etaToBoarding, 7);
assert.equal(paris.suggestion.kind, 'direct');
assert.equal(test({ flight:'RX102', via:'coffee' }).pauseSkipped, true);
assert.equal(test({ flight:'RX102', now:'15:07' }).suggestion.kind, 'urgent');

const bypass = test({ busy: true });
assert.deepEqual(bypass.path, ['B01','east','checkin','hallA','A03']);
assert.equal(bypass.suggestion.kind, 'detour');
assert.equal(bypass.arrival, '15:36');
assert.equal(bypass.margin, 49);
assert.deepEqual(bypass.comparison, {
  normalMinutes: 30, centralMinutes: 42, bypassMinutes: 36,
  coffeeMinutes: 48, coffeeMargin: 37, savedMinutes: 6
});
assert.equal(test({ busy:true, via:'coffee' }).pauseSkipped, true);
assert.equal(test({ gate:'B04' }).terminal, 'T2');
assert.equal(test({ gate:'B04' }).minutes, 31);

for (const [input, code] of [
  [null, 'INVALID_INPUT'], [{}, 'UNKNOWN_FLIGHT'],
  [{flight:'RX104'}, 'UNKNOWN_FLIGHT'], [{flight:'__proto__'}, 'UNKNOWN_FLIGHT'],
  [{flight:'RX101',gate:'B02'}, 'UNKNOWN_GATE'], [{flight:'RX101',gate:'coffee'}, 'UNKNOWN_GATE'],
  [{flight:'RX101',gate:'toString'}, 'UNKNOWN_GATE'],
  [{flight:'RX101',via:'B04'}, 'INVALID_INPUT'], [{flight:'RX101',busy:'false'}, 'INVALID_INPUT'],
  [{flight:'RX101',now:'24:00'}, 'INVALID_TIME'], [{flight:'RX101',now:'15:60'}, 'INVALID_TIME'],
  [{flight:'RX101',now:'16:45'}, 'BOARDING_STARTED'], [{flight:'RX102',now:'16:10'}, 'BOARDING_STARTED']
]) {
  const rejected = plan(input);
  assert.equal(rejected.ok, false);
  assert.equal(rejected.code, code);
  assert.deepEqual(rejected.path, []);
  assert.deepEqual(rejected.steps, []);
  assert.equal(rejected.suggestion, null);
}

// Oracle indépendant du solveur. Les trois branches sont énumérées sur le petit graphe.
const tm = s => 60 * Number(s.slice(0, 2)) + Number(s.slice(3));
const hhmm = t => ('0'+Math.floor(t / 60)).slice(-2) + ':' + ('0'+(t % 60)).slice(-2);
function paths(gate, busy, id = 'B01', cost = 0, seen = []) {
  assert(!seen.includes(id), 'cycle dans le plan de démonstration');
  if (id === gate) return [{ cost, path: seen.concat(id) }];
  return edges.filter(([from]) => from === id)
    .flatMap(([, to, minutes]) => paths(gate, busy, to, cost + minutes + (busy && to === 'B02' ? 12 : 0), seen.concat(id)));
}
for (const p of Object.values(nodes)) {
  assert(p.x >= 0 && p.x <= 100 && p.y >= 0 && p.y <= 100 && p.label);
}
for (const [a,b,t] of edges) {
  assert(nodes[a] && nodes[b] && Number.isInteger(t) && t > 0);
}
let count = 0;
for (const f of flights) {
  for (const gate of ['A01', 'A03', 'B04']) {
    for (const busy of [false, true]) {
      const routes = paths(gate, busy).sort((a,b) => a.cost - b.cost);
      assert.equal(routes.length, 3);
      const coffee = routes.find(x => x.path.includes('coffee'));
      for (const via of [null,'coffee']) {
        for (const lead of [120, 90, 69, 68, 67, 50, 36, 30, 29, 1]) {
          const now = hhmm(tm(f.boarding) - lead);
          const options = { flight: f.flight, now, gate, via, busy };
          const result = plan(options);
          assert.equal(result.ok, true);
          assert.equal(JSON.stringify(browser.RihlaRoute.plan(options)), JSON.stringify(result));
          const includeCoffee = via === 'coffee' && !busy && lead > coffee.cost + 10 + 20;
          const reference = includeCoffee ? coffee : routes[0];
          assert.deepEqual(result.path, reference.path);
          assert.equal(result.minutes, reference.cost + (includeCoffee ? 10 : 0));
          assert.equal(result.margin, lead - result.minutes - 20);
          assert.equal(result.arrival, hhmm(tm(now) + result.minutes));
          assert.equal(result.terminal, gate.startsWith('A') ? 'T1' : 'T2');
          assert.equal(result.steps.reduce((total, e) => total + e.minutes, 0), result.minutes);
          assert.equal(result.steps.at(-1).at, result.arrival);
          assert.equal(result.steps.at(-1).id, gate);
          count++;
        }
      }
    }
  }
}
assert.equal(count,360);
assert.deepEqual(test(),seoul);
console.log('Parcours • 3 scénarios, 360 combinaisons valides et 13 replis vérifiés.');
