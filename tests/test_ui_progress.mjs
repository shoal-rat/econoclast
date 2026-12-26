// Run with node --test tests/test_ui_progress.mjs. No browser, agent or document input.
import assert from "node:assert/strict";
import test from "node:test";
import { setWorld } from "../src/econoclast/app/web/js/i18n.js";

globalThis.location = { search: "" }; // bridge.js checks the preview flag on import
const { Clepsydra, Frieze, ReviewDirector, scoreView, sealFor } = await import("../src/econoclast/app/web/js/ui.js");
const { fragility } = await import("../src/econoclast/app/web/js/director.js");
const { renderTabula } = await import("../src/econoclast/app/web/js/tabula.js");
const keys = ["classis", "scriptorium", "forum", "horreum", "fabrica", "palatium", "aula", "curia"];
setWorld({ severity_weight: { high: 5 }, integrity_blades: ["falsum"], stations: keys.map(key => ({ key, latin: key })), bands: [{ ceiling: 101, pose: "idle", en: "Survives" }] });
const noop = () => {};

function theatre() {
  const nodes = keys.map(k => {
    const flags = {};
    return { dataset: { k }, flags, classList: { toggle: (name, state) => { flags[name] = state; } } };
  });
  const frieze = new Frieze({ querySelectorAll: () => nodes });
  const poses = [];
  const stage = { clearFx: noop, clearActors: noop, clearOverlay: noop, setScene: noop, tag: noop,
    actor: () => ({}), get: () => ({}), pose: (id, pose) => poses.push(pose), setDim: noop };
  const ui = { frieze, chronicle: { add: noop }, resumed: noop, hud: noop, seal: noop, medallion: noop };
  const d = new ReviewDirector(stage, ui);
  const done = () => nodes.filter(n => n.flags.done).map(n => n.dataset.k);
  return { d, frieze, done, poses };
}

test("opening backdrop, station jumps, repeats and resume count only actual visits", async () => {
  const { d, done, frieze } = theatre();
  await d.fastForward([{ kind: "case.opened", audit_protocol: "adaptive_v1" },
    { kind: "station", station: "scriptorium" }, { kind: "station", station: "aula", focus: "check" }]);
  assert.deepEqual(done(), ["scriptorium"]);
  assert.equal(d.done.size, 0);
  await d.fastForward([{ kind: "case.resumed" }, { kind: "station", station: "scriptorium" },
    { kind: "station", station: "scriptorium" }]);
  assert.deepEqual(done(), ["aula"]);
  const fields = {};
  const el = { offsetParent: true, dataset: {}, querySelector: key => fields[key] ??= { style: {} } };
  Clepsydra.prototype.render.call({ d, el, lastSignal: d.lastSignal });
  assert.equal(fields[".cl-pct"].textContent, "2/8");
  assert.equal(fields[".water"].style.height, "25%");
  frieze.reset();
  assert.equal(frieze.seen.size, 0);
});

test("a verdict always gets its score and its pose", async () => {
  const { d, poses, done } = theatre();
  await d.fastForward([{ kind: "station", station: "classis" }, { kind: "verdict", verdict: { fragility: { score: 0 } } }]);
  assert.deepEqual(done(), ["classis"]);
  assert.equal(d.score, 0);
  assert.equal(poses.at(-1), "old_up");
});

test("a deep act of fraud brings the score down as score.py does", () => {
  const w = { blade: "canistrum", severity: "high", confidence: .9, effective_confidence: .9 };
  assert.ok(fragility([w]) < 45);
  assert.equal(fragility([{ ...w, conduct: "omission" }]), 45);
  assert.equal(fragility([{ ...w, conduct: "alteration" }]), 80);
  assert.equal(sealFor([{ ...w, conduct: "omission" }]), "fractum");
});

test("only a finished verdict has a band", () => {
  assert.equal(scoreView({ score: 0 }).label, "Survives");
  assert.equal(scoreView({ score: 15 }, { withdrawn: true }).score, null);
  assert.equal(scoreView({}).score, null);
});

test("the report answers whether the paper is faked, kind by kind", () => {
  const fields = {};
  const root = { querySelector: key => fields[key] ??= {} };
  renderTabula(root, { fragility: { score: 80 }, verdict: {}, ruling: { call: "fabricated", en: "Fabricated", zh: "造假",
    confidence: .85, case: "Rows 40 to 71 were moved.", odds: [{ kind: "alteration", en: "Tampered", zh: "篡改", p: .85 },
      { kind: "error", en: "Honest mistake", zh: "无意错误", p: .05 }] } }, { demo: true });
  assert.match(root.innerHTML, /Fabricated · 85%/);
  assert.match(root.innerHTML, /Rows 40 to 71 were moved/);
  assert.match(root.innerHTML, /Honest mistake[\s\S]*5%/);
});

test("provisional reports show neither an invented score nor seal or survival text", () => {
  const fields = {};
  const root = { querySelector: key => fields[key] ??= {} };
  renderTabula(root, { audit: { provisional: true }, fragility: {}, verdict: { survived: ["unverified"] } }, { demo: true });
  assert.match(root.innerHTML, /Provisional report/);
  assert.doesNotMatch(root.innerHTML, /class="n">0|integrity |Survives|unverified|No wounds/);
  assert.equal(fields["#tab-medal"].hidden, true);
});
