// A scholar's papers, or a whole institution's: the family tree first, then one paper after another.
// The runner owns the work. This dialog only looks, pauses and resumes.
import { api } from "./bridge.js";
import { getLang, t } from "./i18n.js";
import { Chronicle } from "./ui.js";

const el = (name) => document.getElementById("stemma-" + name);
const working = (s) => ["running", "starting"].includes(s.status);

export function wireStemma(app, huntAll) {
  const dialog = document.getElementById("stemma");
  const log = new Chronicle(el("log"), document.createElement("span"));
  let id = "", since = 0, timer, request = 0;

  function fail(key) { el("error").textContent = t(key || "stemma_error"); }

  function show(s) {
    el("view").hidden = false;
    el("past").hidden = true;
    el("title").textContent = s.label;
    const saved = s.ok + s.doubtful;
    const state = s.paused ? t("paused") : working(s) ? t("stemma_" + s.phase) : s.status === "done" && s.phase === "download" ? t("stemma_drawn")
      : s.status === "done" ? t("stemma_done") : s.status === "aborted" ? t("paused") : s.failure ? t("fail_" + s.failure) : t(s.status);
    el("progress").textContent = [state, `${s.people} ${t("stemma_people")}`, `${saved}/${s.papers} ${t("stemma_saved")}`,
      s.blocked ? `${s.blocked} ${t("stemma_blocked")}` : ""].filter(Boolean).join(" · ");
    el("bar").max = Math.max(1, s.papers);
    el("bar").value = saved + s.blocked;
    if (el("tree").drawn !== s.tree) { el("tree").drawn = s.tree; el("tree").innerHTML = s.tree; }  // the engine draws and escapes it
    for (const ev of s.events) { since = ev.seq + 1; log.add(ev); }
    el("pause").hidden = !working(s);
    el("resume").hidden = working(s) || s.status === "attached" || (s.status === "done" && s.phase !== "download" && !s.blocked && !s.network);
    el("resume").textContent = t(s.status === "done" && s.phase !== "download" ? "stemma_again" : "stemma_resume");
    el("page").hidden = !s.papers && !s.people;
    el("folder").hidden = el("hunt").hidden = !saved;
    el("hunt").textContent = `${t("stemma_hunt")} · ${saved}`;
  }

  async function look() {
    clearTimeout(timer);
    const token = request;
    try {
      const s = await api.stemma(id, since);
      if (token !== request || !dialog.open) return;
      el("error").textContent = "";
      show(s);
      if (working(s) || s.status === "attached") timer = setTimeout(look, 2000);
    } catch {
      if (token !== request || !dialog.open) return;
      fail();
      timer = setTimeout(look, 6000);
    }
  }

  function open(stemma) {
    ++request;
    id = stemma; since = 0;
    log.reset();
    el("tree").drawn = null;
    el("error").textContent = "";
    if (!dialog.open) dialog.showModal();
    look();
  }

  async function past() {
    ++request;
    clearTimeout(timer);
    el("view").hidden = true;
    el("past").hidden = false;
    el("title").textContent = t("stemma");
    el("error").textContent = "";
    if (!dialog.open) dialog.showModal();
    const token = request;
    const all = await api.list_stemmata().catch(() => null);
    if (token !== request) return;
    if (!all) return fail();
    el("none").hidden = all.length > 0;
    el("list").replaceChildren(...all.map((s) => {
      const li = document.createElement("li"), b = document.createElement("button");
      const name = document.createElement("span"), note = document.createElement("small");
      name.textContent = s.label;
      note.textContent = `${s.ok + s.doubtful}/${s.papers} · ${working(s) ? t("stemma_" + s.phase) : t(s.status === "done" ? "stemma_done" : s.status)}`;
      b.type = "button";
      b.append(name, note);
      b.onclick = () => open(s.id);
      li.append(b);
      return li;
    }));
  }

  async function act(action, ...args) {
    ++request;
    clearTimeout(timer);
    try {
      const r = await api[action](id, ...args);
      if (r?.error) fail(r.error);
    } catch { fail(); }
    look();
  }

  el("open").onclick = past;
  el("back").onclick = past;
  el("close").onclick = () => dialog.close();
  dialog.onclose = () => { ++request; clearTimeout(timer); };
  el("pause").onclick = () => act("pause_stemma");
  el("resume").onclick = () => act("resume_stemma");
  el("page").onclick = () => api.open_stemma(id, "page").catch(() => fail());
  el("folder").onclick = () => api.open_stemma(id, "papers").catch(() => fail());
  el("hunt").onclick = async () => {
    const files = await api.stemma_papers(id).catch(() => []);
    if (!files.length) return fail();
    dialog.close();
    huntAll(files);
  };

  // Returns an error key, or "" once the work has begun.
  return async function begin({ name, institution, since: from, limit }) {
    const r = await api.begin_stemma({ name, institution, since: from, limit, backend: app.offer.backend, lang: getLang() });
    if (r.error) return r.error;
    open(r.id);
    return "";
  };
}
