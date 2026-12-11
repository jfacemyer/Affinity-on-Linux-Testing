"""The sign-in router: where an affinity:// link goes.

Run against a made-up /proc, so the machine's own processes (an Affinity the
user is working in) never decide a result, and with notifications captured.
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from affinity_manager import defaultentry, signinroute

LINK = "affinity://signin?code=" + "x" * 40
TICKS = 100


def fake_proc(root: Path, procs: list[tuple[int, str, str, int]]) -> Path:
    """procs: (pid, comm, WINEPREFIX, seconds after boot it started)."""
    proc = root / "proc"
    proc.mkdir()
    (proc / "stat").write_text("cpu 0 0 0 0\nbtime 1000\n")
    for pid, comm, prefix, started in procs:
        d = proc / str(pid)
        d.mkdir()
        (d / "comm").write_text(comm + "\n")
        (d / "environ").write_bytes(b"HOME=/h\0WINEPREFIX=" + prefix.encode() + b"\0")
        fields = ["S"] + ["0"] * 18 + [str(started * TICKS)] + ["0"] * 10
        (d / "stat").write_text(f"{pid} ({comm}) " + " ".join(fields) + "\n")
    return proc


def route(root: Path, name: str, sign_in=True) -> dict:
    path = root / name
    path.mkdir(exist_ok=True)
    return {"name": name, "path": str(path), "argv": ["wine", f"{name}.exe"],
            "env": {"WINEPREFIX": str(path)}, "sign_in": sign_in}


def test_the_link_goes_to_the_prefix_where_affinity_is_running_not_the_default(tmp_path):
    work, trial = route(tmp_path, "Work"), route(tmp_path, "Trial")
    proc = fake_proc(tmp_path, [(10, "Affinity.exe", trial["path"], 50),
                                (11, "wineserver", work["path"], 40)])
    chosen, why = signinroute.choose({"default": work["path"], "prefixes": [work, trial]},
                                     signinroute.running_affinity(proc))
    assert chosen is trial and "running there" in why


def test_with_affinity_in_two_prefixes_the_one_started_last_gets_it(tmp_path):
    work, trial = route(tmp_path, "Work"), route(tmp_path, "Trial")
    proc = fake_proc(tmp_path, [(10, "Affinity.exe", work["path"], 50),
                                (20, "Affinity.exe", trial["path"], 90)])
    chosen, why = signinroute.choose({"default": None, "prefixes": [work, trial]},
                                     signinroute.running_affinity(proc))
    assert chosen is trial and "started last" in why


def test_a_prefix_whose_wine_cannot_take_it_is_never_handed_the_link(tmp_path):
    old = route(tmp_path, "Old", sign_in=False)
    work = route(tmp_path, "Work")
    proc = fake_proc(tmp_path, [(10, "Affinity.exe", old["path"], 50)])
    chosen, why = signinroute.choose({"default": work["path"], "prefixes": [old, work]},
                                     signinroute.running_affinity(proc))
    assert chosen is None and "Old" in why and "cannot take" in why


def test_affinity_in_a_prefix_the_manager_does_not_know_is_not_guessed_at(tmp_path):
    work = route(tmp_path, "Work")
    stranger = tmp_path / "elsewhere"
    stranger.mkdir()
    proc = fake_proc(tmp_path, [(10, "Affinity.exe", str(stranger), 50)])
    chosen, why = signinroute.choose({"default": work["path"], "prefixes": [work]},
                                     signinroute.running_affinity(proc))
    assert chosen is None and "Find prefixes" in why


def test_with_affinity_running_nowhere_the_default_starts_with_the_link(tmp_path):
    work, trial = route(tmp_path, "Work"), route(tmp_path, "Trial")
    proc = fake_proc(tmp_path, [])
    chosen, _ = signinroute.choose({"default": work["path"], "prefixes": [work, trial]},
                                   signinroute.running_affinity(proc))
    assert chosen is work


def test_with_affinity_running_nowhere_and_no_default_nothing_is_started(tmp_path):
    proc = fake_proc(tmp_path, [])
    chosen, why = signinroute.choose({"default": None, "prefixes": [route(tmp_path, "Work")]},
                                     signinroute.running_affinity(proc))
    assert chosen is None and "not running" in why


def test_main_hands_the_link_and_logs_only_its_length(tmp_path):
    folder = tmp_path / "sign-in"
    folder.mkdir()
    trial = route(tmp_path, "Trial")
    (folder / signinroute.ROUTES).write_text(json.dumps({"default": None, "prefixes": [trial]}))
    proc = fake_proc(tmp_path, [(10, "Affinity.exe", trial["path"], 50)])
    started, told = [], []
    code = signinroute.main([LINK], folder=folder, proc_root=proc,
                            popen=lambda argv, **kw: started.append((argv, kw)), notify=told.append)
    assert code == 0 and not told
    argv, kw = started[0]
    assert argv == ["wine", "Trial.exe", LINK] and kw["env"]["WINEPREFIX"] == trial["path"]
    log = (folder / signinroute.LOG).read_text()
    assert f"{len(LINK)}-character" in log and "code=" not in log


def test_main_says_why_when_it_cannot_hand_the_link(tmp_path):
    folder = tmp_path / "sign-in"
    folder.mkdir()
    told = []
    code = signinroute.main([LINK], folder=folder, proc_root=fake_proc(tmp_path, []),
                            popen=lambda *a, **k: None, notify=told.append)
    assert code == 1 and told and "not running" in told[0]


def test_something_that_is_not_a_sign_in_link_is_ignored(tmp_path):
    folder = tmp_path / "sign-in"
    folder.mkdir()
    started = []
    assert signinroute.main(["https://example.com"], folder=folder,
                            popen=lambda *a, **k: started.append(a), notify=lambda t: None) == 2
    assert not started


def test_the_installed_copy_runs_on_its_own(tmp_path, monkeypatch):
    # The handler runs the copy in the manager's directory with python3 -I:
    # no manager package on the path, liveness found beside it.
    monkeypatch.setattr(defaultentry, "router_dir", lambda: tmp_path / "sign-in")
    router = defaultentry.install_router()
    result = subprocess.run([sys.executable, "-I", str(router), "not-a-link"],
                            capture_output=True, text=True, timeout=60, check=False)
    assert result.returncode == 2, result.stderr
    assert "not a sign-in link" in (tmp_path / "sign-in" / signinroute.LOG).read_text()
