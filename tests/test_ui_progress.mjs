// Run with node --test tests/test_ui_progress.mjs. No browser, agent or document input.
import assert from "node:assert/strict";
import test from "node:test";
import { setWorld } from "../src/econoclast/app/web/js/i18n.js";

globalThis.location = { search: "" }; // bridge.js checks the preview flag on import
const { Clepsydra, Frieze, ReviewDirector, scoreView } = await import("../src/econoclast/app/web/js/ui.js");
const { renderTabula } = await import("../src/econoclast/app/web/js/tabula.js");
const keys = ["classis", "scriptorium", "forum", "horreum", "fabrica", "palatium", "aula", "curia"];
setWorld({ stations: keys.map(key => ({ key, latin: key })), bands: [{ ceiling: 101, pose: "idle", en: "Survives" }] });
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

test("legacy verdict animation remains available, limited evidence gets a neutral pose", async () => {
  for (const limited of [false, true]) {
    const { d, poses, done } = theatre();
    await d.fastForward([{ kind: "station", station: "classis" },
      { kind: "verdict", verdict: { fragility: { score: 0, limited } } }]);
    assert.deepEqual(done(), ["classis"]);
    assert.equal(d.score, limited ? null : 0);
    assert.equal(poses.at(-1), limited ? "old_libra" : "old_up");
  }
});

test("incomplete coverage never assigns a survival band", () => {
  assert.equal(scoreView({ score: 0 }).label, "Survives");
  assert.equal(scoreView({ score: 0, limited: true }).score, null);
  assert.equal(scoreView({ score: 15, limited: true }).score, 15);
  assert.equal(scoreView({ score: 15, limited: true }).band, null);
  assert.equal(scoreView({ score: 15 }, { withdrawn: true }).score, null);
  assert.equal(scoreView({}).score, null);
});

test("provisional reports show neither an invented score nor seal or survival text", () => {
  const fields = {};
  const root = { querySelector: key => fields[key] ??= {} };
  renderTabula(root, { audit: { provisional: true }, fragility: {}, verdict: { survived: ["unverified"] } }, { demo: true });
  assert.match(root.innerHTML, /Provisional report/);
  assert.doesNotMatch(root.innerHTML, /class="n">0|integrity |Survives|unverified|No wounds/);
  assert.equal(fields["#tab-medal"].hidden, true);
});
