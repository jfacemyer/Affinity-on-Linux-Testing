"""After an install: the question when somebody else's handler would keep the
Canva sign-in from coming back to the new prefix."""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _claim(window, monkeypatch, *, answer, elsewhere="the Affinity in /old", supported=True):
    import AffinityLinuxManager as app
    from affinity_manager import defaultentry
    w, _, prefixlog = window
    asked, taken = [], []
    monkeypatch.setattr(defaultentry, "claim_sign_in", lambda name, path: [])
    monkeypatch.setattr(defaultentry, "sign_in_elsewhere", lambda: elsewhere)
    monkeypatch.setattr(defaultentry, "sign_in_supported", lambda path: supported)
    monkeypatch.setattr(defaultentry, "take_sign_in",
                        lambda name, path: taken.append(name) or ["taken by the router"])
    monkeypatch.setattr(app.QMessageBox, "question", staticmethod(
        lambda parent, title, text, *a: asked.append(text) or answer))
    types.MethodType(app.ManagerWindow._claim_sign_in, w)("Managed", "/p", ask=True)
    return asked, taken, prefixlog.tail("Managed")


def test_the_new_prefix_asks_and_takes_the_sign_in_on_yes(window, monkeypatch):
    import AffinityLinuxManager as app
    asked, taken, log = _claim(window, monkeypatch, answer=app.QMessageBox.StandardButton.Yes)
    assert len(asked) == 1 and "/old" in asked[0] and "Managed" in asked[0]
    assert "even with the manager closed" in asked[0]
    assert taken == ["Managed"] and "taken by the router" in log


def test_on_no_the_handler_is_left_and_the_log_says_what_to_do(window, monkeypatch):
    import AffinityLinuxManager as app
    asked, taken, log = _claim(window, monkeypatch, answer=app.QMessageBox.StandardButton.No)
    assert asked and not taken and "Make Default or Sign-in help" in log


def test_nothing_is_asked_when_nobody_else_has_it(window, monkeypatch):
    import AffinityLinuxManager as app
    asked, taken, _ = _claim(window, monkeypatch, answer=app.QMessageBox.StandardButton.Yes,
                             elsewhere=None)
    assert not asked and not taken


def test_nothing_is_asked_for_a_wine_that_cannot_take_the_sign_in(window, monkeypatch):
    import AffinityLinuxManager as app
    asked, _, _ = _claim(window, monkeypatch, answer=app.QMessageBox.StandardButton.Yes,
                         supported=False)
    assert not asked


class _Box:
    """A message box that answers with the button named `click`."""
    def __init__(self, click):
        self.click, self.buttons, self.text, self.clicked = click, {}, "", None

    def addButton(self, what, role=None):
        name = what if isinstance(what, str) else "Close"
        self.buttons[name] = object()
        return self.buttons[name]

    def exec(self):
        self.clicked = self.buttons.get(self.click)

    def clickedButton(self):
        return self.clicked


def _sign_in_here(monkeypatch, click, running):
    import AffinityLinuxManager as app
    from affinity_manager import probe
    done, box = [], _Box(click)
    monkeypatch.setattr(app, "message_box", lambda parent, icon, title, text:
                        setattr(box, "text", text) or box)
    monkeypatch.setattr(probe, "running_pids", lambda path: [1] if running else [])
    monkeypatch.setattr(app, "SignInDialog", lambda parent, entry: types.SimpleNamespace(
        exec=lambda: done.append("help")))
    w = types.SimpleNamespace(
        _claim_sign_in=lambda name, path, ask=False: done.append(("claim", name, ask)),
        _select_name=lambda name: done.append(("select", name)),
        launch_selected=lambda: done.append("launch"))
    types.MethodType(app.ManagerWindow.sign_in_here, w)({"name": "New", "path": "/p/New"})
    return done, box


def test_sign_in_sets_up_the_handoff_and_starts_affinity_when_asked(monkeypatch):
    done, box = _sign_in_here(monkeypatch, "Start Affinity", running=False)
    assert done == [("claim", "New", True), ("select", "New"), "launch"]
    assert box.text.startswith("Start Affinity first.") and "Sign in with Canva" in box.text


def test_with_affinity_open_there_is_no_start_button_and_help_is_one_click(monkeypatch):
    done, box = _sign_in_here(monkeypatch, "Sign-in help…", running=True)
    assert "Start Affinity" not in box.buttons
    assert done == [("claim", "New", True), "help"]
