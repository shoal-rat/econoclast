// The runner owns the queue. Opening or refreshing the dialog is read-only.
import { api, isNative } from "./bridge.js";
import { getLang, t } from "./i18n.js";
import { rulingText, scoreView } from "./ui.js";

const el = (name) => document.getElementById("batch-" + name);
const papers = () => el("papers").value.split(/\r\n?|\n/).map((s) => s.trim()).filter(Boolean);
const active = (batch) => ["queued", "running"].includes(batch.status);

export function addBatchPaths(paths) {
  if (el("form").hidden || el("papers").disabled || !paths?.length) return;
  if (paths.some((p) => /[\r\n]/.test(p))) {
    el("error").textContent = t("batch_paths");
    return;
  }
  // Preserve existing rows, including repeated papers with different packages.
  const current = papers(), seen = new Set(current);
  el("papers").value = [...current, ...new Set(paths.filter((path) => !seen.has(path)))].join("\n");
  el("papers").dispatchEvent(new Event("input"));
}

function rowFor(row, index, open) {
  const li = document.createElement("li"), button = document.createElement("button");
  const paper = document.createElement("span"), status = document.createElement("small");
  paper.textContent = (index + 1) + ". " + row.paper;
  const { score } = scoreView(row);
  status.textContent = t(row.status) + (score !== null ? " · " + t("fragility") + " " + score : "");
  if (row.ruling?.call) status.textContent += " · " + rulingText(row.ruling);
  if (row.priority) status.textContent += " · " + t("batch_priority") + " " + row.priority;
  if (Number.isFinite(row.flags)) status.textContent += " · " + row.flags + " " + t("flags");
  button.type = "button";
  button.disabled = !row.case_id || ["pending", "queued", "new"].includes(row.status);
  button.append(paper, status);
  if (row.error) {
    const note = document.createElement("small");
    note.className = "batch-failure";
    note.textContent = t(row.error);
    button.append(note);
  }
  button.onclick = () => open(row.case_id);
  li.append(button);
  return li;
}

export function wireBatch(app, openCase, renderRecent) {
  const dialog = document.getElementById("batch");
  let batch = null, timer, request = 0, busy = false;
  const folders = new Map();
  const canAttach = () => isNative() && (el("astra").checked || el("research").checked);

  function detach(index) {
    const choice = folders.get(index);
    if (!choice) return;
    folders.delete(index);
    api.forget_batch_folder(choice.token).catch(() => {});
  }

  function renderFolders() {
    const rows = papers(), list = el("folders");
    const visible = canAttach() && rows.length > 0;
    el("packages").hidden = !visible;
    // A repeated title cannot identify a row after one occurrence is moved or removed.
    const positions = new Map();
    rows.forEach((p, i) => positions.set(p, (positions.get(p) || "") + "," + i));
    for (const [i, choice] of folders) {
      if (!visible || rows[i] !== choice.paper || positions.get(choice.paper) !== choice.positions) detach(i);
    }
    if (!visible) return list.replaceChildren();
    const scroll = list.scrollTop;
    list.replaceChildren(...rows.map((paper, i) => {
      const li = document.createElement("li"), title = document.createElement("span");
      const choice = folders.get(i);
      title.textContent = (i + 1) + ". " + paper;
      li.append(title);
      function button(key, action) {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "ghost";
        b.textContent = t(key);
        b.setAttribute("aria-label", (i + 1) + ". " + t(key) + " · " + paper);
        b.onclick = action;
        li.append(b);
      }
      button(choice ? "batch_folder_change" : "batch_folder_pick", async () => {
        if (busy) return;
        const token = request;
        busy = true;
        controls();
        el("error").textContent = "";
        try {
          const picked = await api.pick_batch_folder(i, paper);
          if (!picked) return;
          if (!dialog.open || token !== request || papers()[i] !== paper || !canAttach()) {
            if (picked.token) await api.forget_batch_folder(picked.token);
            return;
          }
          if (!picked.token) {
            el("error").textContent = t("batch_folder_error");
            return;
          }
          detach(i);
          folders.set(i, { ...picked, paper, positions: positions.get(paper) });
          renderFolders();
        } catch {
          if (dialog.open && token === request) el("error").textContent = t("batch_folder_error");
        } finally {
          if (token === request) { busy = false; controls(); }
        }
      });
      if (choice) {
        const name = document.createElement("b");
        name.textContent = choice.name;
        title.append(name);
        button("batch_folder_remove", () => { detach(i); renderFolders(); });
      }
      return li;
    }));
    list.scrollTop = scroll;
  }

  function controls() {
    const n = papers().length;
    el("start").textContent = t("batch_start") + (n ? " · " + n : "");
    el("start").disabled = !n || busy;
    el("packages").disabled = busy;
    for (const id of ["papers", "default", "astra", "research", "screen", "pick", "pause", "resume", "new", "refresh"]) el(id).disabled = busy;
  }

  function showForm() {
    el("list").hidden = true;
    el("form").hidden = false;
    el("pick").hidden = !isNative();
    renderFolders();
    const backend = app.offer.backend === "auto" ? app.hello.doctor.backend || "auto" : app.offer.backend;
    el("options").textContent = [t("batch_options"), t(backend), t(app.offer.depth), getLang()].join(" · ");
    el("papers").focus();
  }

  function showBatch() {
    el("list").hidden = false;
    el("form").hidden = true;
    const complete = batch.rows.filter((row) => ["done", "screened"].includes(row.status)).length;
    const valid = batch.rows.filter((row) => row.case_id);
    const state = batch.pause_requested && active(batch) ? t("batch_wait") : t(batch.status);
    el("progress").textContent = [state, t("batch_finished") + " " + complete + "/" + valid.length].join(" · ");
    el("pause").hidden = !active(batch) || !!batch.pause_requested;
    el("resume").hidden = !["partial", "interrupted", "paused"].includes(batch.status) || complete === valid.length;
    el("new").hidden = active(batch);
    // Keep an unchanged queue stable while the reader scrolls or uses the keyboard.
    const rows = el("rows"), key = JSON.stringify([getLang(), batch.rows]);
    if (key !== rows.rendered) {
      rows.rendered = key;
      rows.replaceChildren(...batch.rows.map((row, i) => rowFor(row, i, (id) => {
        dialog.close();
        openCase(id);
      })));
    }
  }

  async function update(action, value) {
    if (busy || !dialog.open) return;
    clearTimeout(timer);
    const token = ++request;
    const reading = action === "batch_status";
    busy = !reading;
    if (busy) controls();
    el("error").textContent = "";
    el("refresh").hidden = true;
    try {
      const result = await api[action](value);
      if (token !== request || !dialog.open) return;
      if (result?.error || (!reading && !result)) {
        el("error").textContent = result?.error ? t(result.error) : t("batch_error");
        el("refresh").hidden = false;
        return;
      }
      batch = result;
      if (!batch) return showForm();
      if (action === "begin_batch") {
        el("papers").value = "";
        folders.clear();
        renderFolders();
      }
      showBatch();
      if (active(batch)) timer = setTimeout(() => update("batch_status", batch.id), 1800);
    } catch {
      if (token !== request || !dialog.open) return;
      el("error").textContent = t("batch_error");
      el("refresh").hidden = false;
      // A transport failure may have happened after the job was accepted.
      if (!reading) el("form").hidden = el("list").hidden = true;
    } finally {
      if (token === request) {
        busy = false;
        controls();
      }
    }
  }

  el("open").onclick = () => {
    el("list").hidden = el("form").hidden = true;
    batch = null;
    dialog.showModal();
    update("batch_status", "");
  };
  el("close").onclick = () => dialog.close();
  dialog.onclose = () => {
    ++request;
    clearTimeout(timer);
    for (const i of folders.keys()) detach(i);
    busy = false;
    renderRecent();
  };
  el("papers").oninput = () => { renderFolders(); controls(); };
  for (const id of ["default", "astra", "research", "screen"]) el(id).onchange = renderFolders;
  el("pick").onclick = async () => {
    const token = request;
    try {
      const paths = await api.pick_papers();
      if (dialog.open && token === request) addBatchPaths(paths);
    } catch {
      el("error").textContent = t("batch_pick_error");
    }
  };
  el("form").onsubmit = (event) => {
    event.preventDefault();
    if (el("form").hidden || !papers().length || busy) return;
    const rows = papers();
    const folder_tokens = canAttach() && folders.size ? rows.map((_, i) => folders.get(i)?.token ?? null) : undefined;
    update("begin_batch", { papers: rows, folder_tokens, screen: el("screen").checked,
      astra_max: el("astra").checked || el("research").checked, research: el("research").checked,
      backend: app.offer.backend, depth: app.offer.depth, lang: getLang() });
  };
  el("pause").onclick = () => update("pause_batch", batch.id);
  el("resume").onclick = () => update("resume_batch", batch.id);
  el("refresh").onclick = () => update("batch_status", "");
  el("new").onclick = showForm;

  // A family tree hands over its papers: the form opens with them filled in, unless a batch is still running.
  return async function offer(paths) {
    el("list").hidden = el("form").hidden = true;
    batch = null;
    dialog.showModal();
    await update("batch_status", "");
    if (batch && active(batch)) { el("error").textContent = t("batch_busy"); return; }
    showForm();
    addBatchPaths(paths);
  };
}
