"""Case-local Python packages and isolated Mac runs of submissions and conversion scripts."""

from __future__ import annotations

import os
import re
import selectors
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

from econoclast.case.store import Case

_SANDBOX = "/usr/bin/sandbox-exec"
_TIMEOUT = 3600  # a real replication package takes its time
_TAIL = 6000

# WORK is passed as a sandbox parameter, never interpolated into the profile.
# system.sb includes syslog, preferences services and a core dump exception.
_PROFILE = """
(version 1)
(deny default)
(import "system.sb")
(deny network*)
(deny mach-lookup)
(deny ipc-posix-shm*)
(deny file-write* (subpath "/cores"))
(deny file-read* file-test-existence (subpath "/System/Volumes/Data"))
(allow file-read* file-test-existence file-write* (subpath (param "WORK")))
(allow file-read* file-test-existence file-map-executable (subpath (param "LIBS")))
(deny file-write-create (vnode-type SYMLINK))
(allow file-read* file-test-existence file-map-executable process-exec
    (subpath "/bin")
    (subpath "/usr/bin")
    (subpath "/opt/homebrew/bin")
    (subpath "/opt/homebrew/Cellar")
    (subpath "/Library/Frameworks/R.framework")
    (subpath "/Library/Frameworks/Python.framework")
    (subpath "/Library/Developer/CommandLineTools/usr"))
(allow file-read* file-test-existence file-map-executable
    (subpath "/opt/homebrew/lib")
    (subpath "/opt/homebrew/opt")
    (subpath "/opt/homebrew/share"))
(allow process-fork)
(deny syscall-unix (syscall-number SYS_setsid SYS_setpgid))
"""


def _runtime(suffix: str) -> list[str]:
    if suffix == ".sh":
        return ["/bin/bash", "--noprofile", "--norc"]
    if suffix == ".py":
        paths = ["/opt/homebrew/bin/python3.12", "/opt/homebrew/bin/python3.13",
                 "/opt/homebrew/bin/python3.14", "/opt/homebrew/bin/python3", "/Library/Frameworks/Python.framework/Versions/Current/bin/python3",
                 "/Library/Developer/CommandLineTools/usr/bin/python3"]
        flags = ["-I", "-B", "-u"]
    elif suffix == ".r":
        paths = ["/opt/homebrew/bin/Rscript", "/Library/Frameworks/R.framework/Resources/bin/Rscript"]
        flags = ["--vanilla"]
    else:
        raise ValueError("Select a .py, .sh or .R script.")
    roots = ("/opt/homebrew/Cellar", "/Library/Frameworks/Python.framework",
             "/Library/Frameworks/R.framework", "/Library/Developer/CommandLineTools/usr")
    for path in paths:
        binary = Path(path).resolve()
        if any(binary.is_relative_to(p) for p in roots) and binary.is_file() and os.access(binary, os.X_OK):
            return [str(binary), *flags]
    raise ValueError("No supported installed runtime for this script.")


def _libraries(case: Case) -> Path:
    return case.root.resolve() / "runtime" / "python"


def prepare_environment(case: Case, packages: list[str]) -> dict:
    """Resolve binary distributions for the exact interpreter used by the offline runner."""
    if case.meta().get("case_materials_only") or sys.platform != "darwin":
        return {"ok": False, "error": "This runner needs macOS and web access. Use fabrica_build instead."}
    if not all(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*(?:==[a-zA-Z0-9_.+!-]+)?", p) for p in packages):
        return {"ok": False, "error": "Specify PyPI names or name==version."}
    py = _runtime(".py")[0]
    dest = _libraries(case)
    if dest.is_symlink() or dest.parent.is_symlink():
        return {"ok": False, "error": "Invalid case runtime directory"}
    dest.mkdir(parents=True, exist_ok=True)
    uv = shutil.which("uv")
    command = ([uv, "--no-config", "pip", "install", "--python", py] if uv else
               [py, "-I", "-m", "pip", "--isolated", "install", "--no-input"])
    started = time.monotonic()
    case.emit("forge", step="build", status="start", extra=packages)
    ok, detail = False, ""
    try:
        if packages:
            result = subprocess.run([*command, "--only-binary=:all:", "--target", str(dest),
                                     "--upgrade", *packages], cwd=dest.parent, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1200)
            ok = result.returncode == 0
            detail = result.stdout.decode("utf-8", "replace")[-2000:]
        else:
            ok = True
    except (OSError, subprocess.TimeoutExpired) as exc:
        detail = str(exc)
    from econoclast.fabrica import kernel

    kernel.copy_into(dest)  # econoclast's own estimators and tests, importable offline too
    versions = sorted(item.name.removesuffix(".dist-info") for item in dest.glob("*.dist-info"))
    seconds = round(time.monotonic() - started, 2)
    case.emit("forge", step="build", status="done", ok=ok, seconds=seconds, python=py,
              packages=versions, missing=[] if ok else packages)
    return {"ok": ok, "python": py, "packages": versions, "seconds": seconds, "output_tail": detail}


def _input_path(name: str) -> Path:
    path = Path(name)
    if len(path.parts) < 2 or path.parts[0] not in {"offerings", "data", "code", "out"} or ".." in path.parts:
        raise ValueError("Choose a case input from offerings/, data/, code/ or a previous out/ run.")
    return path


def _selection(case: Case, source: Path) -> Path:
    if source.parts[0] == "code":
        return Path("code")
    if source.parts[0] == "offerings":
        choice = _input_path(case.meta().get("data_input", ""))
        if source.is_relative_to(choice):
            return choice
    if source.parts[0] == "data":
        for event in reversed(case.events()):
            if event.get("kind") == "acquired" and event.get("ok") and event.get("bundle"):
                bundle = _input_path(event["bundle"])
                if source.is_relative_to(bundle):
                    return bundle
    raise ValueError("Choose a case script, selected attachment or downloaded package.")


def _copy_item(parent: int, name: str, dest: Path) -> None:
    """Open every component relative to its pinned directory. Copy bytes, not metadata."""
    mode = os.stat(name, dir_fd=parent, follow_symlinks=False).st_mode
    if not (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):
        raise ValueError("Linked or special file in the selected package.")
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    try:
        info = os.fstat(fd)
        if stat.S_ISDIR(info.st_mode):
            dest.mkdir(mode=0o700)
            for entry in os.listdir(fd):
                _copy_item(fd, entry, dest / entry)
        elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
            with os.fdopen(fd, "rb", closefd=False) as source, dest.open("xb") as target:
                shutil.copyfileobj(source, target)
        else:
            raise ValueError("Only regular, unlinked files and directories may be staged.")
    finally:
        os.close(fd)


def _stage(root: Path, selected: Path, script: Path, inputs: list[Path]) -> tuple[Path, Path]:
    out = root / "out"
    if out.is_symlink() or not out.is_dir():
        raise ValueError("A local case output directory is required.")
    work = Path(tempfile.mkdtemp(prefix="submission-", dir=out))
    try:
        paths = sorted(set([selected, *inputs]), key=lambda item: len(item.parts))
        for path in paths:
            target = work / path
            if target.exists():
                continue
            if (root / path).is_relative_to(work):
                raise ValueError("Input belongs to the current run")
            with ExitStack() as stack:
                parent = None
                for component in (str(root), *path.parts[:-1]):
                    parent = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
                    stack.callback(os.close, parent)
                target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                _copy_item(parent, path.name, target)
        (work / "out").mkdir(exist_ok=True)
        target = work / selected
        if not (work / script).is_file():
            raise ValueError("Script missing from the selected input.")
        (work / "home").mkdir(mode=0o700)
        (work / "tmp").mkdir(mode=0o700)
        if selected == Path("code"):
            return work, work
        return work, target if target.is_dir() else target.parent
    except Exception:
        shutil.rmtree(work, ignore_errors=True)
        raise


def _execute(work: Path, cwd: Path, command: list[str], libs: Path) -> dict:
    env = {"HOME": str(work / "home"), "TMPDIR": str(work / "tmp"), "LANG": "en_US.UTF-8",
           "PATH": "/opt/homebrew/bin:/usr/bin:/bin", "MPLBACKEND": "Agg", "PIP_NO_INDEX": "1",
           "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}
    cmd = [_SANDBOX, "-D", f"WORK={work}", "-D", f"LIBS={libs}", "-p", _PROFILE, *command]
    tail = bytearray()
    deadline = time.monotonic() + _TIMEOUT
    timed_out = False
    with subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, close_fds=True, start_new_session=True) as proc:
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(proc.stdout, selectors.EVENT_READ)
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not selector.select(remaining):
                        timed_out = True
                        break
                    chunk = os.read(proc.stdout.fileno(), 65536)
                    if not chunk:
                        proc.wait(timeout=max(0, deadline - time.monotonic()))
                        break
                    tail.extend(chunk)
                    del tail[:-_TAIL]
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            # Reap background jobs even when the script exits before its descendants.
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
    ok = not timed_out and proc.returncode == 0
    return {"ok": ok, "status": "timeout" if timed_out else "done" if ok else "failed",
            "returncode": proc.returncode, "output_tail": tail.decode("utf-8", "replace")}


def run_submission(case: Case, script: str, args: list[str] | None = None,
                   inputs: list[str] | None = None) -> dict:
    """Run a selected script in a fresh copy. Arguments are literal, relative to the package root."""
    meta = case.meta()
    if meta.get("case_materials_only") or sys.platform != "darwin" or not os.access(_SANDBOX, os.X_OK):
        return {"ok": False, "status": "blocked", "error": "The offline runner needs macOS. Use fabrica_run instead."}
    try:
        if args is not None and (not isinstance(args, list) or not all(isinstance(a, str) for a in args)):
            raise ValueError("Pass script arguments as a list of strings.")
        source = _input_path(script)
        selected = _selection(case, source)
        extra = [_input_path(item) for item in (inputs or [])]
        libs = _libraries(case)
        if libs.is_symlink() or libs.parent.is_symlink():
            raise ValueError("Invalid runtime location")
        libs.mkdir(parents=True, exist_ok=True)
        runtime = _runtime(source.suffix.lower())
        if case.root.is_symlink():
            raise ValueError("Linked case directory.")
        root = case.root.resolve()
        work, cwd = _stage(root, selected, source, extra)
        if source.suffix.lower() == ".py":
            runtime.extend(["-c", "import os,runpy,sys; lib=sys.argv[1]; sys.argv=sys.argv[2:]; "
                           "sys.path[:0]=[os.path.dirname(os.path.abspath(sys.argv[0])),lib]; "
                           "runpy.run_path(sys.argv[0],run_name='__main__')", str(libs)])
    except (ValueError, TypeError, OSError) as exc:
        return {"ok": False, "status": "blocked", "error": str(exc)}
    alias = (work / source).relative_to(root).as_posix()
    command = [*runtime, "./" + (work / source).relative_to(cwd).as_posix(), *(args or [])]
    record = {"script": source.as_posix(), "alias": alias, "directory": work.relative_to(root).as_posix(),
              "cwd": cwd.relative_to(root).as_posix(), "command": command, "input": selected.as_posix(),
              "inputs": inputs or [], "sandbox": "macOS offline", "timeout_sec": _TIMEOUT}
    case.emit("forge", step="run", status="start", **record)
    started = time.monotonic()
    try:
        result = _execute(work, cwd, command, libs)
        result["outputs"] = [f.relative_to(root).as_posix() for f in (work / "out").rglob("*") if f.is_file()]
    except (OSError, ValueError) as exc:
        result = {"ok": False, "status": "failed", "error": str(exc), "returncode": None, "output_tail": ""}
    seconds = round(time.monotonic() - started, 2)
    case.emit("forge", step="run", status="done", outcome=result["status"], ok=result["ok"],
              returncode=result["returncode"], seconds=seconds, **record)
    return {**record, **result, "seconds": seconds}
