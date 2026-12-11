"""Where an affinity:// link goes: the end of the Canva sign-in.

Signing in opens the browser, and when it is done there the browser hands an
affinity:// link to whatever is registered for it. That used to be the
Default prefix's own launcher, so signing in in any other prefix could not
finish: the link went to the Default, which either was not running or was
the wrong Affinity (iosephus, 2026-12-10). Trying a new prefix meant making it
the Default first.

This is the registered handler instead. It sends the link to the Affinity
that asked for it, which is the only one that can use it: Affinity keeps the
sign-in's exchange id in memory from the click on Log in, and
CanvaSignInController.ConsumeCallbackUrl drops, without a word, a link whose
exchange id is not that one (read from Serif.Affinity.dll, measured on 3.3.3,
2026-12-11). So:

- Affinity running in one managed prefix: there.
- Running in several: the one the loader's fixes recorded as waiting for
  this exchange id (sign-in-pending, beside the loader's log); with a loader
  that does not record it, the one started most recently, which is a guess.
- Running nowhere: nothing is started. A new Affinity would drop the link,
  so the user is told to start Affinity and sign in again.

Only prefixes whose Wine can take the callback get it (defaultentry.
sign_in_supported): elsewhere it crashes the running Affinity. Nor do prefixes
without .NET's WinRT facades (the manager's "winrt-facades" row): .NET cannot
compile the code that reads the link, and the exception leaves the sign-in
window open and the main window black. Affinity running in a prefix the
manager does not know is not guessed at.

The manager copies this file, with liveness.py beside it, into its own
directory (defaultentry.install_router) and writes routes.json there: each
managed prefix's launch command. Run as `python3 -I affinity_sign_in.py
<link>`; standard library only, so it runs without the manager or Qt.

The link is a short-lived credential: never logged, only its length.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

try:
    from . import liveness
except ImportError:                 # run as the installed copy, liveness beside it
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import liveness  # type: ignore[no-redef]  # ty: ignore[import-not-found]

SCHEME = "affinity://"
ROUTES = "routes.json"
LOG = "sign-in.log"
LOG_KEEP = 200                      # lines
# System.Runtime.WindowsRuntime in the GAC: checks.WINRT_FACADES, the first one.
FACADE = ("drive_c/windows/Microsoft.NET/assembly/GAC_MSIL/System.Runtime.WindowsRuntime/"
          "v4.0_4.0.0.0__b77a5c561934e089/System.Runtime.WindowsRuntime.dll")
# Written by the loader's fixes (SignInMarkerPatch) when Affinity opens the
# browser to sign in: the exchange id it now waits for.
PENDING = "drive_c/users/*/AppData/Local/AffinityOnLinux/sign-in-pending"


def load_routes(folder: Path) -> dict:
    try:
        data = json.loads((folder / ROUTES).read_text())
    except (OSError, ValueError):
        return {"default": None, "prefixes": []}
    if not isinstance(data, dict) or not isinstance(data.get("prefixes"), list):
        return {"default": None, "prefixes": []}
    return data


def running_affinity(proc_root="/proc") -> dict[str, float]:
    """Each prefix with Affinity.exe running in it (real path), and when the
    newest of them started. Matched on the process's own WINEPREFIX, as
    liveness does."""
    proc = Path(proc_root)
    boot = liveness._boot_time(proc)
    try:
        ticks = os.sysconf("SC_CLK_TCK")
    except (ValueError, OSError):
        ticks = 100
    found: dict[str, float] = {}
    try:
        entries = [e for e in proc.iterdir() if e.name.isdigit()]
    except OSError:
        return found
    for entry in entries:
        try:
            if (entry / "comm").read_text().strip() != "Affinity.exe":
                continue
            environ = (entry / "environ").read_bytes()
        except OSError:
            continue
        prefix = next((item[len(b"WINEPREFIX="):].decode("utf-8", "replace")
                       for item in environ.split(b"\0") if item.startswith(b"WINEPREFIX=")), None)
        if not prefix:
            continue
        where = liveness._realpath(prefix)
        started = liveness._start_time(entry, boot, ticks)
        found[where] = max(started, found.get(where, 0.0))
    return found


def has_facades(prefix: str) -> bool:
    return (Path(prefix) / FACADE).is_file()


def exchange_id(url: str) -> str | None:
    """The sign-in's exchange id in an affinity:// link, lower case."""
    try:
        values = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get("exchangeId")
    except ValueError:
        return None
    return values[0].strip().lower() if values and values[0].strip() else None


def waiting_for(prefix: str) -> set[str]:
    """The exchange ids Affinity in this prefix recorded as waiting for:
    empty when its loader does not record them."""
    found: set[str] = set()
    for marker in Path(prefix).glob(PENDING):
        try:
            found.update(line.strip().lower() for line in marker.read_text().splitlines()
                         if line.strip())
        except OSError:
            continue
    return found


def choose(routes: dict, running: dict[str, float], url: str = "") -> tuple[dict | None, str]:
    """The prefix the link goes to, and why, in words for the log or the user."""
    by_path = {liveness._realpath(r.get("path", "")): r for r in routes["prefixes"]
               if isinstance(r, dict) and r.get("path") and r.get("argv")}
    mine = {p: t for p, t in running.items() if p in by_path}
    takers = {p: t for p, t in mine.items() if by_path[p].get("sign_in")}
    ready = {p: t for p, t in takers.items() if has_facades(p)}
    if ready:
        wanted = exchange_id(url)
        recorded = {p: waiting_for(p) for p in ready}
        asked = [p for p in ready if wanted and wanted in recorded[p]]
        if asked:
            return by_path[asked[0]], "Affinity there asked for this sign-in"
        # A prefix that recorded what it waits for, and it is not this, would
        # drop the link: only the others can have asked.
        possible = {p: t for p, t in ready.items() if not wanted or not recorded[p]}
        if not possible:
            return None, ("This sign-in is from an earlier attempt, or from an Affinity that has "
                          "closed since, so Affinity would ignore it. In Affinity, choose Log in "
                          "again and finish in the browser tab that opens.")
        if len(possible) == 1:
            return by_path[next(iter(possible))], "Affinity is running there"
        newest = max(possible, key=lambda p: possible[p])
        return by_path[newest], ("Affinity is running in more than one prefix, and their loaders "
                                 "do not say which one asked; this one started last")
    if takers:
        names = ", ".join(sorted(by_path[p].get("name", p) for p in takers))
        return None, (f"Affinity in {names} cannot take the Canva sign-in: .NET's WinRT facades "
                      "are missing there. Close Affinity, check that prefix in the manager and "
                      "install the .NET WinRT facades row, then sign in again.")
    if mine:
        names = ", ".join(sorted(by_path[p].get("name", p) for p in mine))
        return None, (f"Affinity is running in {names}, whose Wine cannot take the Canva "
                      "sign-in. Change Wine there, or sign in from another prefix.")
    others = sorted(p for p in running if p not in by_path)
    if others:
        return None, (f"Affinity is running in {', '.join(others)}, which the manager does "
                      "not list. Add it with Find prefixes, or use Sign-in help there.")
    return None, ("Affinity is not running, so this sign-in cannot finish: Affinity takes it "
                  "only in the window where Log in was chosen. Start Affinity, then sign in again.")


def _log(folder: Path, line: str) -> None:
    path = folder / LOG
    try:
        lines = path.read_text().splitlines()[-(LOG_KEEP - 1):] if path.is_file() else []
        lines.append(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {line}")
        path.write_text("\n".join(lines) + "\n")
    except OSError:
        pass


def _notify(text: str) -> None:
    tool = shutil.which("notify-send")
    if tool:
        try:
            subprocess.run([tool, "--app-name=Affinity on Linux Manager",
                            "Affinity sign-in", text], timeout=10, check=False,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            pass


def hand(route: dict, url: str, popen=subprocess.Popen) -> None:
    """Start the prefix's launch command with the link; its launcher hands the
    link to the running Affinity."""
    env = dict(os.environ)
    env.update({str(k): str(v) for k, v in (route.get("env") or {}).items()})
    popen([str(a) for a in route["argv"]] + [url], env=env, cwd=route.get("path") or None,
          stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
          start_new_session=True)


def main(argv=None, folder: Path | None = None, proc_root="/proc", popen=subprocess.Popen,
         notify=_notify) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    folder = folder or Path(__file__).resolve().parent
    url = args[0] if args else ""
    if not url.startswith(SCHEME) or not 20 < len(url) < 8192:
        _log(folder, f"ignored: not a sign-in link ({len(url)} characters)")
        return 2
    route, why = choose(load_routes(folder), running_affinity(proc_root), url)
    if route is None:
        _log(folder, f"not handed ({len(url)} characters): {why}")
        notify(why)
        return 1
    try:
        hand(route, url, popen)
    except OSError as exc:
        _log(folder, f"could not start {route.get('name')}: {exc}")
        notify(f"Could not hand the sign-in to {route.get('name')}: {exc}")
        return 1
    _log(folder, f"handed a {len(url)}-character link to {route.get('name')}: {why}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
