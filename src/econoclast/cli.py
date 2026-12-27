"""Econoclast's command line. With no arguments it opens the app."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

# Make non-ASCII output render on legacy Windows code pages.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    except Exception:  # noqa: BLE001
        pass

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from econoclast.version import __version__

app = typer.Typer(add_completion=False, invoke_without_command=True,
                  help="Econoclast: an assassin from the Ravenna mosaics that tests empirical papers.")
console = Console()

_FAMILY_GLYPH = {"read": "📜", "write": "✒", "shell": "⚒", "web": "⛵", "search": "🔭", "browser": "🌐",
                 "spawn": "🗡", "plan": "📋", "mcp": "◆", "other": "·"}


@app.callback()
def _root(ctx: typer.Context,
          version: bool = typer.Option(False, "--version", help="Print the version and exit.")) -> None:
    if version:
        console.print(f"econoclast {__version__}")
        raise typer.Exit()
    if ctx.invoked_subcommand is None:
        from econoclast.app import run

        run()


@app.command("app")
def app_cmd(browser: bool = typer.Option(False, "--browser", help="Developer preview in a browser."),
            port: int = typer.Option(7777, "--port"),
            no_open: bool = typer.Option(False, "--no-open", help="With --browser: do not open a browser."),
            debug: bool = typer.Option(False, "--debug", help="Open the web inspector.")) -> None:
    """Open the Econoclast app."""
    if browser:
        from econoclast.app.devserver import serve

        serve(port, open_browser=not no_open)
        return
    from econoclast.app import run

    run(debug=debug)


@app.command()
def hunt(
    paper: str = typer.Argument("", help="URL, DOI, arXiv id, title, or a local file."),
    data: str = typer.Option("", "--data", "-d", help="A dataset or replication package you already have."),
    claim: str = typer.Option("", "--claim", "-c", help="The claim to test (default: the headline result)."),
    lang: str = typer.Option("en", "--lang", "-l", help="Narration language: en | zh."),
    backend: str = typer.Option("auto", "--backend", "-b", help="auto | claude | codex."),
    depth: str = typer.Option("thorough", "--depth", help="thorough | swift."),
    research: bool = typer.Option(True, "--research/--no-research", help="Web research and isolated submission runs."),
    case_dir: str = typer.Option("", "--case", help="Run an existing case folder (used by the app)."),
    resume: bool = typer.Option(False, "--resume", help="Take up a stopped hunt in --case where it ended."),
) -> None:
    """Unleash the Sicarius on a paper, here in the terminal."""
    import signal

    from econoclast.case.store import Case
    from econoclast.config import Settings
    from econoclast.sicarius import Hunt, NoAgent, runner

    if case_dir:
        # Stop can arrive while the runner is still starting up: remember it and honour it once the hunt exists
        held: dict = {}

        def on_term(*_):  # noqa: ANN002, ANN202
            held["stop"] = True
            if "hunt" in held:
                held["hunt"].abort()

        signal.signal(signal.SIGTERM, on_term)
        case = Case(case_dir)
        try:
            h = runner(case_dir)
        except NoAgent as exc:
            case.emit("case.closed", status="failed", error=str(exc), failure="no_agent", resumable=True)
            case.update_meta(status="failed", error=str(exc), failure="no_agent", resumable=True)
            raise typer.Exit(1) from exc
        held["hunt"] = h
        if held.get("stop"):
            h.abort()
        h.run(resume="manual" if resume else "")
        return

    if not paper:
        console.print("[red]Name a paper:[/] econoclast hunt https://arxiv.org/abs/... (or a file path)")
        raise typer.Exit(2)
    if research:
        backend = Settings.load().choose_backend(backend)
    elif backend == "claude":
        console.print("[red]--no-research needs Codex:[/] its sandbox is what keeps the agent offline")
        raise typer.Exit(2)
    local = Path(paper).expanduser()
    case = Case.create(paper=str(local.name if local.exists() else paper), claim=claim, lang=lang,
                       backend=backend, depth=depth)
    if backend != "claude":
        case.update_meta(astra_max=True, research=research)
    if local.exists():
        import shutil

        name = "input.txt" if local.name.lower() in {"paper.txt", "source.txt"} else local.name
        shutil.copy2(local, case.path("paper", name))
        case.update_meta(paper_input=f"paper/{name} (a local file the traveller provided)")
    if data:
        src = Path(data).expanduser()
        if src.exists():
            import shutil

            from econoclast.batch import stage_directory

            (stage_directory if src.is_dir() else shutil.copy2)(src, case.path("offerings", src.name))
            case.update_meta(data_input=f"offerings/{src.name}")
        else:
            case.update_meta(data_input=data)
    try:
        h = Hunt(case)
    except NoAgent as exc:
        console.print(f"[red]{exc}[/]")
        raise typer.Exit(1) from exc
    console.print(f"[bold #c9a23a]ECONOCLAST[/] · case [dim]{case.root}[/] · agent [bold]{h.label}[/]")
    _follow(case, h)


@app.command()
def batch(
    source: Path | None = typer.Argument(None, help="A folder, UTF-8 list or CSV (paper,data,claim)."),
    lang: str = typer.Option("en", "--lang", "-l"),
    backend: str = typer.Option("auto", "--backend", "-b"),
    depth: str = typer.Option("thorough", "--depth"),
    resume_id: str = typer.Option("", "--resume", help="Continue a previous batch by ID."),
    jobs: int = typer.Option(1, "--jobs", min=1, max=3, help="Concurrent Astra Max cases."),
    astra_max: bool | None = typer.Option(None, "--astra-max/--no-astra-max", help="Use Codex Astra Max for audits."),
    research: bool | None = typer.Option(None, "--research/--no-research", help="Search, download and run in isolation."),
    screen: bool = typer.Option(False, "--screen", help="Local files only. Run deterministic checks with no model or network."),
    preview: bool = typer.Option(False, "--preview", help="Stage local inputs without starting any agent."),
) -> None:
    """Audit each paper in its own case. Review and authorize all inputs before running a batch."""
    from econoclast import batch as queue
    from econoclast.config import Settings

    try:
        if bool(source) == bool(resume_id):
            raise ValueError("Supply either SOURCE or --resume ID.")
        if source:
            if astra_max is None and research is None and not screen:
                backend = Settings.load().choose_backend(backend)
            if astra_max is None:
                astra_max = not screen and backend != "claude"
            if research is None:
                research = astra_max
            if jobs > 1 and not astra_max:
                raise ValueError("--jobs > 1 requires --astra-max")
            plan = queue.create(queue.read_list(source), source.expanduser().absolute().parent,
                                lang=lang, backend=backend, depth=depth, screen=screen, astra_max=astra_max,
                                research=research)
        else:
            plan = queue.status(resume_id)
            if research is not None and research != bool(plan.get("research")):
                raise ValueError("An existing batch keeps its original research setting.")
            if astra_max is not None and astra_max != bool(plan.get("astra_max")):
                raise ValueError("Cannot change an existing queue's model profile.")
            if screen and not plan.get("screen"):
                raise ValueError("This batch uses an agent. Start a new local screen with a file list.")
        bid = plan["id"]
        console.print(f"Batch {bid} · {len(plan['rows'])} rows · {queue.folder(bid) / 'index.html'}", markup=False)
        if not preview:
            plan = queue.start(bid, jobs=jobs)
        for i, row in enumerate(plan["rows"], 1):
            console.print(f"{i}. {row['status']}  {row['paper']}  {row['case_id']}  {row.get('error', '')}",
                          markup=False)
        console.print(f"{plan['status']} · econoclast batch --resume {bid}", markup=False)
        if not preview and plan["status"] != "done":
            raise typer.Exit(1)
    except (OSError, ValueError) as exc:
        console.print(str(exc), markup=False, style="red")
        raise typer.Exit(2) from exc


@app.command()
def stemma(
    name: str = typer.Argument("", help="A scholar's name. Leave it out to take everyone at --at."),
    at: str = typer.Option("", "--at", "-a", help="Where they work: a university, school, department or institute."),
    since: int = typer.Option(0, "--since", help="Only papers from this year on."),
    limit: int = typer.Option(0, "--limit", min=0, help="Download at most this many, newest first."),
    tree_only: bool = typer.Option(False, "--tree-only", help="Draw the family tree and list the papers; download when resumed."),
    chase: bool = typer.Option(True, "--chase/--no-chase", help="Send the agent after papers without a known open copy."),
    lang: str = typer.Option("en", "--lang", "-l"),
    backend: str = typer.Option("auto", "--backend", "-b"),
    resume_id: str = typer.Option("", "--resume", help="Go on with a stopped stemma by its ID."),
) -> None:
    """Collect every paper of a scholar, or of everyone at an institution: family tree first, then the papers one by one."""
    import os

    from econoclast.config import Settings
    from econoclast.sicarius import NoAgent, reap_orphans, runner
    from econoclast.stemma import Stemma
    from econoclast.stemma.agent import begin

    reap_orphans()
    try:
        if resume_id:
            st = Stemma.load(resume_id)
            if st.meta().get("status") == "attached":  # begun in somebody's own session, gone on with here
                st.update_meta(status="aborted")
                begin(st, Settings.load())
            st.reopen()
            if not chase:
                st.update_meta(chase=False)
        else:
            st = Stemma.start(name=name, institution=at, lang=lang, backend=backend, since=since, limit=limit)
            st.update_meta(tree_only=tree_only, chase=chase)
            if begin(st, Settings.load()):
                raise NoAgent("Neither Claude Code nor Codex is installed for this. Econoclast's MCP server offers open_stemma "
                              "in a session of your own.")
        h = runner(st.root)
    except (ValueError, FileNotFoundError, NoAgent) as exc:
        console.print(str(exc) or "No such stemma.", markup=False, style="red")
        raise typer.Exit(2) from exc
    if resume_id and not st.claim(runner_pid=os.getpid()):
        console.print("[yellow]That stemma is still being worked on.[/]")
        raise typer.Exit(1)
    console.print(f"[bold #c9a23a]STEMMA[/] · {escape(st.label)} · [dim]{st.root}[/] · agent [bold]{h.label}[/]")
    _follow(st, h, resume="manual" if resume_id else "", seen=len(st.events()))


@app.command()
def instruments(forget: str = typer.Option("", "--forget", help="Take one of the agent's instruments off the shelf.")) -> None:
    """The tests and estimators the agent wrote and kept for later hunts."""
    from econoclast.fabrica import kernel

    if forget:
        console.print("Gone." if kernel.forget(forget) else "[yellow]No such instrument.[/]")
        return
    t = Table("instrument", "trial", "kept", "what it does")
    for x in kernel.kept():
        t.add_row(x["name"], x.get("trial", ""), x.get("kept", ""), escape(x.get("purpose", "")))
    console.print(t if t.row_count else "Nothing on the shelf yet: the agent forges what a paper needs.")
    console.print(f"[dim]{kernel.forged()}[/]")


@app.command("batch-run", hidden=True)
def batch_run(batch_id: str) -> None:
    from econoclast.batch import run

    run(batch_id)


@app.command()
def resume(case_id: str = typer.Argument(..., help="The case id (see `econoclast cases`) or its folder.")) -> None:
    """Take up a stopped hunt where it ended: the same agent session, the case's data restored."""
    import os

    from econoclast.case.store import Case
    from econoclast.sicarius import Hunt, NoAgent, reap_orphans

    reap_orphans()  # a hunt whose process died still says "running"
    case = Case(case_id) if Path(case_id).expanduser().is_dir() else Case.load(case_id)
    if case.verdict() is not None:
        console.print("[yellow]That hunt already has its verdict.[/]")
        raise typer.Exit(1)
    try:
        h = Hunt(case)
    except NoAgent as exc:
        console.print(f"[red]{exc}[/]")
        raise typer.Exit(1) from exc
    if not case.claim(runner_pid=os.getpid()):
        console.print("[yellow]That hunt is still running.[/]")
        raise typer.Exit(1)
    console.print(f"[bold #c9a23a]ECONOCLAST[/] · resuming [dim]{case.root}[/] · agent [bold]{h.label}[/]")
    _follow(case, h, resume="manual", seen=len(case.events()))


def _follow(case, h, *, resume: str = "", seen: int = 0) -> None:  # noqa: ANN001
    """Run the hunt in a thread and print its events in the terminal."""
    import contextlib
    import os
    import signal
    import threading
    import time

    def called_off(*_):  # noqa: ANN002, ANN202
        raise KeyboardInterrupt

    if threading.current_thread() is threading.main_thread():
        for name in ("SIGTERM", "SIGHUP"):  # the app's stop button, a closed terminal
            if hasattr(signal, name):
                signal.signal(getattr(signal, name), called_off)
    case.update_meta(runner_pid=os.getpid())
    t = threading.Thread(target=lambda: h.run(resume=resume), daemon=True)
    t.start()
    try:
        while t.is_alive() or seen < len(case.events()):
            for ev in case.events(seen):
                seen = ev["seq"] + 1
                _print_event(case, ev)
            time.sleep(0.4)
    except KeyboardInterrupt:
        with contextlib.suppress(OSError):  # the terminal may be gone
            console.print("[yellow]Calling off the hunt…[/]")
        h.abort()
        t.join(timeout=15)
    except BaseException:
        h.abort()  # never leave the agent running with nobody listening
        t.join(timeout=15)
        raise
    v = case.verdict()
    if case.meta().get("kind") == "stemma":
        c = case.counts()
        console.print(f"\n[bold #c9a23a]STEMMA[/] · {c['people']} people · {c['ok'] + c['doubtful']} of {c['papers']} papers downloaded, "
                      f"{c['blocked']} without an open copy", highlight=False)
        console.print(f"Tree and list: {case.path('index.html')}\nPapers: {case.path('papers')}\n"
                      f"Hunt them all: econoclast batch {case.path('papers.csv')}", markup=False)
    elif v:
        f = v["fragility"]
        console.print(f"\n[bold #c9a23a]{f['band_latin']}[/] · {f['band_en']} · fragility "
                      f"[bold]{f['score']}[/]/100\nReport: {case.path('tabula.pdf')}\n        {case.path('tabula.html')}")


def _print_event(case, ev: dict) -> None:  # noqa: ANN001
    from econoclast.world import station

    k = ev.get("kind")
    if k == "station":
        s = station(ev.get("station", ""))
        name = f"{s.latin} · {s.en}" if s else ev.get("station")
        console.rule(f"[bold #c9a23a]{name}[/]" + (f" [dim]{escape(ev.get('note', ''))}[/]" if ev.get("note") else ""))
    elif k == "narrate":
        who = "" if ev.get("who") == "sicarius" else f"[dim]{ev.get('who')}[/] "
        console.print(f"  {who}[italic]{escape(ev.get('text', ''))[:600]}[/]")
    elif k == "tool":
        fam = ev.get("family", "other").split(":")[0]
        if fam == "arsenal":
            return
        console.print(f"  [dim]{_FAMILY_GLYPH.get(fam, '·')} {escape(ev.get('summary', ''))}[/]")
    elif k == "wound":
        w = ev["wound"]
        console.print(f"  [bold red]✖ {ev.get('blade_latin')}[/] [{w['severity']}] {escape(w['title'])}")
    elif k == "parry":
        p = ev["parry"]
        console.print(f"  [green]⛨ {p['blade']}[/] {escape(p['note'][:200])}")
    elif k == "plea":
        from rich.prompt import Prompt

        console.print(f"\n[bold yellow]The Sicarius asks for your help:[/] {escape(ev.get('what', ''))}\n"
                      f"  {escape(ev.get('why', ''))}" + (f"\n  where: {ev.get('where')}" if ev.get("where") else ""))
        try:
            ans = Prompt.ask("  Path or URL (blank = I can't)", default="") if sys.stdin.isatty() else ""
        except EOFError:
            ans = ""
        if ans.strip():
            p = Path(ans.strip()).expanduser()
            if p.exists():
                import shutil

                from econoclast.batch import stage_directory

                dst = case.path("offerings", p.name)
                (stage_directory if p.is_dir() else shutil.copy2)(p, dst)
                case.answer_plea(ev["plea_id"], files=[str(dst)])
            else:
                case.answer_plea(ev["plea_id"], url=ans.strip())
        else:
            case.answer_plea(ev["plea_id"], declined=True)
            if not sys.stdin.isatty():
                console.print("  [dim]Nobody is at this terminal; the hunt goes on without it.[/]")
    elif k == "case.resumed":
        console.rule(f"[bold #c9a23a]Resumed[/] [dim]attempt {ev.get('attempt')} · {ev.get('reason')}[/]")
    elif k == "retry.wait":
        console.print(f"  [yellow]Connection lost; trying again in {ev.get('seconds')} s[/]")
    elif k == "region.paused":
        console.print(f"  [yellow]Paused by the region guard: the connection is in {ev.get('name')}. Nothing is "
                      "sent to the agent's service until it leaves the blocked regions.[/]")
    elif k == "region.cleared":
        console.print(f"  [green]Connection in {ev.get('name')}; the hunt continues.[/]")
    elif k == "stemma.phase":
        console.rule("[bold #c9a23a]" + {"tree": "The family tree", "download": "The papers, one by one",
                                         "chase": "After the stragglers"}.get(ev.get("phase", ""), "") + "[/]")
    elif k == "stemma.people":
        console.print(f"  [green]+{ev.get('new')} people[/] [dim]{ev.get('total')} on the tree, {ev.get('links')} links[/]")
    elif k == "stemma.works":
        console.print(f"  [green]+{ev.get('added')} papers[/] {escape(ev.get('person', ''))} [dim]{ev.get('total')} on the tree[/]")
    elif k == "stemma.dropped":
        console.print(f"  [yellow]-{ev.get('n')} papers[/] [dim]{escape(ev.get('why', ''))}[/]")
    elif k == "stemma.paper":
        got = ev.get("state") in ("ok", "doubtful")
        console.print(f"  [{'green' if got else 'red'}]{'✓' if got else '✕'}[/] {ev.get('year') or ''} {escape(ev.get('title', ''))[:90]} "
                      f"[dim]{escape((ev.get('why') or '')[:80])} · {ev.get('left')} left[/]", highlight=False)
    elif k == "stemma.closed":
        console.print(f"  [italic]{escape(ev.get('summary', ''))}[/]")
    elif k == "case.closed":
        style = "green" if ev.get("status") == "done" else "red"
        stemma = case.meta().get("kind") == "stemma"
        console.print(f"[{style}]{'Stemma' if stemma else 'Hunt'} {ev.get('status')}[/]"
                      + (f": {escape(str(ev.get('error')))}" if ev.get("error") else ""))
        if ev.get("resumable"):
            console.print(f"[dim]Resume it with: econoclast {'stemma --resume' if stemma else 'resume'} {case.id}[/]")


@app.command()
def arsenal(case_dir: str = typer.Option("", "--case", help="The case folder to serve (default: a new one).")) -> None:
    """Run the arsenal MCP server (stdio). Hunts start it for their agent; you can also attach it to your
    own Claude Code or Codex session: `claude mcp add econoclast -- econoclast arsenal`."""
    from econoclast.arsenal.server import main

    if not case_dir:
        from econoclast.case.store import Case

        case = Case.create(paper="(attached to an interactive agent session)", note="mcp")
        case.update_meta(status="attached")
        case_dir = str(case.root)
        try:
            main(case_dir)
        finally:
            if case.root.exists() and not case.events():
                shutil.rmtree(case.root, ignore_errors=True)  # this session never opened a paper
        return
    main(case_dir)


@app.command()
def fabrica(extra: list[str] = typer.Argument(None, help="Extra packages to install.")) -> None:
    """Build (or extend) the local quant workshop."""
    from econoclast import fabrica as fab

    with console.status("Forging the workshop…"):
        res = fab.build(extra or [])
    console.print(f"Workshop python: [bold]{res['python']}[/] ({res['seconds']}s)")
    if res["missing"]:
        console.print(f"[yellow]Could not install:[/] {', '.join(res['missing'])}")


@app.command()
def doctor() -> None:
    """Check what the Sicarius can use on this machine."""
    import shutil

    from econoclast import fabrica as fab
    from econoclast.config import Settings

    s = Settings.load()
    t = Table(show_header=False, box=None)
    picked = s.pick_backend()
    t.add_row("agent", f"[bold]{picked[0]}[/] {picked[1]}" if picked else "[red]none: install Claude Code or Codex[/]")
    t.add_row("claude", s.claude_path() or "[dim]not found[/]")
    t.add_row("codex", s.codex_path() or "[dim]not found[/]")
    t.add_row("permissions", s.permissions)
    t.add_row("browser (npx)", shutil.which("npx") or "[dim]not found: no Playwright MCP[/]")
    st = fab.status()
    t.add_row("workshop", st["python"] or "[dim]not built yet (econoclast fabrica)[/]")
    t.add_row("uv", st["uv"] or "[dim]not found (pip will be used)[/]")
    t.add_row("Rscript", st["rscript"] or "[dim]not found[/]")
    console.print(t)


@app.command()
def cases() -> None:
    """List past hunts."""
    from econoclast.case.store import list_cases

    t = Table("case", "status", "score", "title")
    for c in list_cases(40):
        t.add_row(c["id"], str(c.get("status")), "" if c.get("score") is None else str(c["score"]),
                  escape(str(c.get("title") or ""))[:70])
    console.print(t)


@app.command()
def pack(case_id: str = typer.Argument("", help="Case id; omit with --all."),
         all_: bool = typer.Option(False, "--all", help="Pack every finished case.")) -> None:
    """Pack a finished hunt's data and big outputs into its vault (done automatically after each hunt)."""
    from econoclast.case.store import Case, cases_root
    from econoclast.case.vault import pack as do_pack

    roots = [p for p in cases_root().iterdir() if (p / "case.json").exists()] if all_ else [Case.load(case_id).root]
    for r in roots:
        c = Case(r)
        if c.meta().get("status") in ("running", "starting"):
            continue
        res = do_pack(c)
        if res["packed"] or res.get("removed"):
            gone = ", ".join(r["path"] for r in res.get("removed", []))
            console.print(f"{c.id}: {res['packed']} files packed, {res['before_bytes'] / 1e6:.1f} MB → "
                          f"{res['after_bytes'] / 1e6:.1f} MB" + (f"; removed {gone}" if gone else ""))


@app.command()
def unpack(case_id: str = typer.Argument(..., help="Case id.")) -> None:
    """Restore a case's packed files from its vault."""
    from econoclast.case.store import Case
    from econoclast.case.vault import unpack as do_unpack

    console.print(f"Restored {do_unpack(Case.load(case_id))} files.")


@app.command()
def clean(fabrica_too: bool = typer.Option(False, "--fabrica", help="Also delete the shared quant workshop "
                                           "(rebuilt automatically on the next hunt)."),
          trash: bool = typer.Option(True, "--trash/--keep-trash", help="Empty ~/.econoclast/.trash.")) -> None:
    """Reclaim disk space: pack finished hunts, prune the uv cache, empty the trash."""
    import shutil
    import subprocess

    from econoclast import fabrica as fab
    from econoclast.case.store import Case, cases_root, home
    from econoclast.case.vault import pack as do_pack

    freed = 0
    for r in cases_root().iterdir():
        c = Case(r)
        if (r / "case.json").exists() and c.meta().get("status") not in ("running", "starting"):
            res = do_pack(c)
            freed += res["before_bytes"] - res["after_bytes"]
    if trash and (home() / ".trash").exists():
        freed += sum(f.stat().st_size for f in (home() / ".trash").rglob("*") if f.is_file())
        shutil.rmtree(home() / ".trash")
    if fabrica_too and fab.venv_dir().exists():
        freed += sum(f.stat().st_size for f in fab.venv_dir().rglob("*") if f.is_file())
        shutil.rmtree(fab.venv_dir())
    if shutil.which("uv"):
        subprocess.run(["uv", "cache", "prune"], capture_output=True)
    console.print(f"Freed about {freed / 1e6:.0f} MB (plus whatever `uv cache prune` released).")


@app.command("install-app")
def install_app(system: bool = typer.Option(False, "--system", help="Install into /Applications.")) -> None:
    """Install Econoclast.app (macOS) so it lives in the Dock and Launchpad."""
    from econoclast.app.macos import install

    path = install(system=system)
    console.print(f"Installed [bold]{path}[/]. Open it from Launchpad or Spotlight.")


@app.command()
def replicate(spec: str = typer.Argument(..., help="A spec YAML (data, outcome, treatment, ...)."),
              out: str = typer.Option("viae_out", "--out", "-o")) -> None:
    """Run the thousand roads (specification curve + design checks) from a spec file."""
    import json

    from econoclast.viae import SpecConfig, run_replication, viae_wounds
    from econoclast.viae.models import SpecCurve
    from econoclast.viae.plot import plot_spec_curve

    res = run_replication(SpecConfig.from_yaml(spec))
    o = Path(out)
    o.mkdir(parents=True, exist_ok=True)
    (o / "viae.json").write_text(json.dumps(res, indent=1, default=str))
    plot_spec_curve(SpecCurve.from_dict(res["spec_curve"]), str(o / "spec_curve.png"))
    s = res["spec_curve"]["summary"]
    console.print(f"{s['n_specs_run']} roads · significant in the expected direction on "
                  f"[bold]{s['share_significant_expected_sign']:.0%}[/]")
    from econoclast.case.audit import sensitivity_lines

    for line in sensitivity_lines(s):
        console.print(line, markup=False)
    for w in viae_wounds(res):
        symbol = "[blue]ⓘ[/]" if w.severity == "info" else "[red]✖[/]"
        console.print(f"  {symbol} {escape('[' + w.severity + ']')} {escape(w.title)}")


@app.command()
def tabula(case_id: str = typer.Argument(..., help="Case id (see `econoclast cases`).")) -> None:
    """Rewrite a case's report files."""
    from econoclast.case.store import Case
    from econoclast.case.tabula import write_tabula

    case = Case.load(case_id)
    files = write_tabula(case)
    console.print(f"Wrote {', '.join(str(case.path(f)) for f in files.values())}")


@app.command("demo-export", hidden=True)
def demo_export(case_id: str, out: str = typer.Option("", "--out")) -> None:
    """Export a case's event log as the app's built-in demonstration (developer tool)."""
    import json

    from econoclast.app.api import WEB
    from econoclast.case.store import Case
    from econoclast.case.tabula import tabula_data

    case = Case.load(case_id)
    evs = case.events()
    t0 = evs[0]["ts"] if evs else 0
    for e in evs:
        e["ts"] = round(e["ts"] - t0, 2)
    payload = {"meta": {k: case.meta().get(k) for k in ("title", "paper_input", "lang", "backend_used")},
               "events": evs, "tabula": tabula_data(case)}
    dest = Path(out) if out else WEB / "demo" / f"card-krueger.{case.meta().get('lang', 'en')}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False)
    # The demo ships to everyone: the recording machine's home folder becomes "~".
    home_dir = json.dumps(str(Path.home()))[1:-1] + "/"
    dest.write_text(text.replace(home_dir, "~/"), encoding="utf-8")
    console.print(f"Demo written to {dest} ({len(evs)} events)")


if __name__ == "__main__":
    app()
