const { test } = require("node:test");
const assert = require("node:assert/strict");
const f = require("./fleet.js");
test("NourIA ne peut recevoir aucune commande, même par appel direct", () => {
  const s = f.initial();
  const protectedId = f.rows(s).find((a) => a.locked).id;
  for (const status of Object.keys(f.types)) {
    s.agents[protectedId].status = status;
    assert.deepEqual(f.allowed(f.rows(s)[protectedId]), []);
    for (const key of Object.keys(f.actions)) {
      assert.throws(() => f.change(s, protectedId, key, 1, {}), /interdite/);
    }
  }
  assert.equal(s.events.length, 0);
});
test("une opération affecte uniquement sa cible et les anciennes révisions sont rejetées", () => {
  const s = f.initial(),
    p = f.change(s, 1, "pause", 1);
  assert.equal(s.agents[1].status, "active");
  assert.equal(p.agents[1].status, "paused");
  assert.deepEqual(p.agents.slice(2), s.agents.slice(2));
  assert.throws(() => f.change(p, 1, "stop", 1), /dépassée/);
  assert.throws(() => f.change(p, 1, "pause", 2), /interdite/);
  const t = f.change(p, 1, "stop", 2);
  assert.equal(t.agents[1].status, "stopped");
  assert.equal(f.change(t, 1, "start", 3).agents[1].status, "active");
  assert.deepEqual(
    t.events.map((e) => e.version),
    [3, 2],
  );
});
test("profil borné et restauration", () => {
  const s = f.initial(),
    c = s.agents[2].config;
  for (const bad of [
    { budget: 0 },
    { tokens: 4097 },
    { limit: 999 },
    { model: "absent" },
    { effort: "total" },
  ]) {
    assert.throws(() => f.change(s, 2, "save", 1, { ...c, ...bad }));
  }
  const changed = f.change(s, 2, "save", 1, { ...c, budget: 300, secret: "not-stored" });
  assert.equal(changed.agents[2].config.budget, 300);
  assert.equal(JSON.stringify(changed).includes("not-stored"), false);
  const restored = f.change(changed, 2, "undo", 2);
  assert.deepEqual(restored.agents[2].config, c);
  assert.throws(() => f.change(restored, 2, "undo", 3), /interdite/);
});
test("graphique, volumes et filtres concordent, sans inventer de mesures pour NourIA", () => {
  const all = f.rows(f.initial());
  for (const d of [1, 7, 30]) {
    const r = f.report(all, d);
    assert.equal(r.series.length, d === 1 ? 24 : d);
    assert.equal(
      r.total,
      r.series.reduce((a, b) => a + b),
    );
    assert.equal(
      r.total,
      all.map((a) => f.report([a], d).total).reduce((a, b) => a + b),
    );
    assert.equal(f.report([all[0]], d).delay, null);
    assert.deepEqual(f.report(all.slice(1), d), r);
  }
});
test("les périodes et leurs comparaisons partagent les mêmes volumes journaliers", () => {
  const all = f.rows(f.initial());
  const sum = (values) => values.reduce((n, value) => n + value, 0);
  for (const group of [all, all.filter((a) => a.org === "Atlas Motors"), ...all.map((a) => [a])]) {
    const day = f.report(group, 1);
    const week = f.report(group, 7);
    const month = f.report(group, 30);
    assert.equal(day.total, week.series.at(-1));
    assert.equal(sum(day.before), week.series.at(-2));
    assert.deepEqual(week.series, month.series.slice(-7));
    assert.deepEqual(week.before, month.series.slice(-14, -7));
    assert.equal(week.total, sum(month.series.slice(-7)));
  }
});
