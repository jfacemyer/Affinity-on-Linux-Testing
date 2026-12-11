"""A state panel row's own choices: the interface size first (decision 14)."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PyQt6.QtWidgets import QApplication, QPushButton

from affinity_manager import statepanel
from affinity_manager.setup import checks
from affinity_manager.setup.engine import State, Status

QAPP = QApplication.instance() or QApplication(sys.argv)
DPI = next(c for c in checks.components() if c.key == "dpi")


def panel_with(status, tmp_path):
    panel = statepanel.StatePanel()
    asked = []
    panel.choice_requested.connect(lambda *a: asked.append(a))
    panel._prefix = tmp_path
    panel._checked(str(tmp_path), [(DPI, status)], None)
    rows = [panel.tree.topLevelItem(i) for i in range(panel.tree.topLevelItemCount())]
    row = next(r for r in rows if r is not None and r.text(1) == "Interface size")
    holder = panel.tree.itemWidget(row, 3)
    buttons = holder.findChildren(QPushButton)
    return panel, row, buttons, asked


def test_a_differing_size_is_advice_with_one_click_to_match(tmp_path):
    st = Status(State.OK, "interface at 100%; the desktop is at 150%", advice="Differs",
                values={"dpi": 96, "desktop": 144, "chosen": False})
    panel, row, buttons, asked = panel_with(st, tmp_path)
    assert row.text(0) == "▲ Differs"
    assert [b.text() for b in buttons] == ["Match desktop (150%)", "More"]
    assert "to update or repair" not in panel.summary.text()   # advice is not a problem
    assert panel.summary.text() == "1 of 1 OK · a suggestion for Interface size"
    buttons[0].click()
    sizes = [a.text() for a in buttons[1].menu().actions() if a.text()]
    assert sizes[0] == "Match desktop (150%)" and "125%" in sizes and "300%" in sizes
    next(a for a in buttons[1].menu().actions() if a.text() == "125%").trigger()
    assert asked == [("dpi", "match", 144), ("dpi", "size", 120)]


def test_a_matching_size_offers_only_change_size(tmp_path):
    st = Status(State.OK, "interface at 150%, as the desktop",
                values={"dpi": 144, "desktop": 144, "chosen": False})
    _panel, row, buttons, _asked = panel_with(st, tmp_path)
    assert row.text(0) == "● OK"
    assert [b.text() for b in buttons] == ["Change size"]
    checked = [a.text() for a in buttons[0].menu().actions() if a.isChecked()]
    assert checked == ["150%"]


def test_choices_wait_while_the_manager_is_busy(tmp_path):
    st = Status(State.OK, "x", values={"dpi": 144, "desktop": 144, "chosen": False})
    panel, _row, _buttons, _asked = panel_with(st, tmp_path)
    panel.set_busy(True)
    rows = [panel.tree.topLevelItem(i) for i in range(panel.tree.topLevelItemCount())]
    row = next(r for r in rows if r is not None and r.text(1) == "Interface size")
    holder = panel.tree.itemWidget(row, 3)
    assert holder is not None and not holder.isEnabled()


def test_update_all_says_what_it_will_do(tmp_path):
    by_key = {c.key: c for c in checks.components()}
    panel = statepanel.StatePanel()
    panel._prefix = tmp_path
    panel._checked(str(tmp_path), [
        (by_key["winmetadata"], Status(State.BROKEN, "shadowed")),
        (by_key["dpi"], Status(State.OK, "x", advice="Differs", values={"dpi": 96, "desktop": 144})),
        (by_key["document-title"], Status(State.OFF, "optional")),
        (by_key["renderer"], Status(State.BROKEN, "gdi", action=False)),
        (by_key["loader"], Status(State.OUTDATED, "1.0.2", available="1.1.0")),
    ], None)
    assert panel.planned() == ["Repair WinRT metadata", "Update Affinity on Linux loader (to 1.1.0)"]


SIGNIN = next(c for c in checks.components() if c.key == "signin")
NOT_SIGNED_IN = Status(State.OK, "not signed in yet: Affinity asks for a free Canva account",
                       advice="Not signed in", values={"sources": [("Old", "/p/Old")]})


def _signin_row(panel):
    rows = [panel.tree.topLevelItem(i) for i in range(panel.tree.topLevelItemCount())]
    return next(r for r in rows if r is not None and r.text(1) == "Canva sign-in")


def test_not_signed_in_is_a_warning_with_sign_in_one_click_away(tmp_path):
    panel = statepanel.StatePanel()
    asked = []
    panel.choice_requested.connect(lambda *a: asked.append(a))
    panel._prefix = tmp_path
    panel._checked(str(tmp_path), [(SIGNIN, NOT_SIGNED_IN)], None)
    row = _signin_row(panel)
    assert row.text(0) == "▲ Not signed in"
    assert "to update or repair" not in panel.summary.text()
    holder = panel.tree.itemWidget(row, 3)
    assert holder is not None
    buttons = holder.findChildren(QPushButton)
    assert [b.text() for b in buttons] == ["Sign in…", "More"]
    more = buttons[1].menu()
    assert more is not None
    menu = [a.text() for a in more.actions() if a.text()]
    assert menu == ["Sign in…", "Copy the sign-in from Old", "Sign-in help…"]
    buttons[0].click()
    assert asked == [("signin", "signin", None)]


def test_during_an_install_the_sign_in_comes_after_and_is_not_counted(tmp_path):
    panel = statepanel.StatePanel()
    panel._prefix = tmp_path
    panel.begin_install(tmp_path)
    panel._checked(str(tmp_path), [(SIGNIN, Status(State.OFF, "once Affinity is installed",
                                                   action=False)),
                                   (DPI, Status(State.OK, "interface at 150%"))], None)
    assert _signin_row(panel).text(0) == "– After install"
    assert panel._overall() == (1, 1)
    panel.end_install()


def test_an_appimage_install_keeps_its_sign_in_buttons(tmp_path, monkeypatch):
    monkeypatch.setattr(statepanel.StatePanel, "appimage_owned", lambda self: True)
    panel = statepanel.StatePanel()
    panel._prefix = tmp_path
    panel._checked(str(tmp_path), [(SIGNIN, NOT_SIGNED_IN), (DPI, Status(State.OK, "x"))], None)
    row = _signin_row(panel)
    assert row.text(0) == "▲ Not signed in"
    assert panel.tree.itemWidget(row, 3) is not None


def test_coming_back_to_the_window_after_signing_in_clears_the_warning(tmp_path, monkeypatch):
    from affinity_manager import signincopy
    panel = statepanel.StatePanel()
    panel._prefix = tmp_path
    panel._checked(str(tmp_path), [(SIGNIN, NOT_SIGNED_IN)], None)
    monkeypatch.setattr(signincopy, "signed_in", lambda prefix: 0)
    panel.recheck_sign_in()
    assert _signin_row(panel).text(0) == "▲ Not signed in"
    monkeypatch.setattr(signincopy, "signed_in", lambda prefix: 2)
    (tmp_path / "drive_c/Program Files/Affinity/Affinity").mkdir(parents=True)
    (tmp_path / "drive_c/Program Files/Affinity/Affinity/Affinity.exe").write_text("")
    panel.recheck_sign_in()
    assert _signin_row(panel).text(0).endswith("OK") and _signin_row(panel).text(2) == "signed in"
