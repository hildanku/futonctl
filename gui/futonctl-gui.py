#!/usr/bin/env python3
"""futonctl - GTK4 GUI for ThinkPad fan control."""

import os
import re
import subprocess
import sys
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gio, GLib, Gtk

APP_ID = "io.github.hildanku.futonctl"
FAN_PATH = "/proc/acpi/ibm/fan"
HELPER_NAME = "futonctl-helper"
MODES = ("auto", "manual", "full")


def find_helper():
    override = os.environ.get("FUTONCTL_HELPER")
    if override:
        return override
    candidates = (
        "/usr/local/libexec/" + HELPER_NAME,
        os.path.join(os.path.dirname(os.path.abspath(__file__)), HELPER_NAME + ".sh"),
    )
    for path in candidates:
        if os.access(path, os.X_OK):
            return path
    return None


def read_status():
    try:
        with open(FAN_PATH, "r", encoding="utf-8", errors="replace") as handle:
            text = handle.read()
    except OSError as err:
        return {"error": str(err)}

    info = {"raw": text}
    for line in text.splitlines():
        key, _, value = line.partition(":")
        key = key.strip().lower()
        value = value.strip()
        if key in ("status", "speed", "level", "temperature"):
            info[key] = value
    return info


def run_helper(argument, callback):
    helper = find_helper()
    if helper is None:
        callback(False, "helper not found, run gui/install.sh")
        return

    command = [helper, argument]
    if os.geteuid() != 0:
        command = ["pkexec", helper, argument]

    def worker():
        try:
            result = subprocess.run(
                command, capture_output=True, text=True, timeout=180
            )
            ok = result.returncode == 0
            message = (result.stderr or result.stdout).strip()
        except Exception as err:  # noqa: BLE001
            ok, message = False, str(err)
        GLib.idle_add(callback, ok, message)

    threading.Thread(target=worker, daemon=True).start()


class FutonWindow(Gtk.ApplicationWindow):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.set_title("futonctl")
        self.set_default_size(420, 540)

        self._busy = False
        self._helper_missing = find_helper() is None

        header = Adw.HeaderBar()
        header.set_title_widget(
            Adw.WindowTitle(title="futonctl", subtitle="ThinkPad fan control")
        )
        refresh_button = Gtk.Button(icon_name="view-refresh-symbolic")
        refresh_button.set_tooltip_text("Refresh status")
        refresh_button.connect("clicked", lambda *_: self.refresh(sync_controls=True))
        header.pack_end(refresh_button)
        self.set_titlebar(header)

        self.toast_overlay = Adw.ToastOverlay()
        self.set_child(self.toast_overlay)

        if not os.path.exists(FAN_PATH):
            self.toast_overlay.set_child(self._build_unavailable_page())
        else:
            self.toast_overlay.set_child(self._build_main_page())
            self.refresh(sync_controls=True)

        GLib.timeout_add_seconds(2, self._poll)

    def _build_unavailable_page(self):
        page = Adw.StatusPage(
            title="Fan interface not found",
            description=FAN_PATH + " is missing. Load the thinkpad_acpi driver "
            "with fan_control=1 first.",
            icon_name="dialog-warning-symbolic",
        )
        return page

    def _build_main_page(self):
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        content.set_margin_top(18)
        content.set_margin_bottom(18)
        content.set_margin_start(18)
        content.set_margin_end(18)

        content.append(self._build_readout())
        content.append(self._build_status_group())
        content.append(self._build_control_group())

        self.apply_button = Gtk.Button(label="Apply")
        self.apply_button.add_css_class("suggested-action")
        self.apply_button.set_halign(Gtk.Align.FILL)
        self.apply_button.connect("clicked", lambda *_: self._apply())
        content.append(self.apply_button)

        if self._helper_missing:
            self.apply_button.set_sensitive(False)
            hint = Gtk.Label(
                label="Helper not installed: run gui/install.sh",
                css_classes=["dim-label", "caption"],
                wrap=True,
            )
            content.append(hint)

        clamp = Adw.Clamp(maximum_size=520, tightening_threshold=400)
        clamp.set_child(content)
        return clamp

    def _build_readout(self):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        card.add_css_class("card")
        card.set_margin_top(6)
        card.set_margin_bottom(6)

        self.speed_value = Gtk.Label(label="--", css_classes=["title-1"])
        self.speed_unit = Gtk.Label(label="RPM", css_classes=["dim-label", "caption"])

        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        inner.set_margin_top(20)
        inner.set_margin_bottom(20)
        inner.set_halign(Gtk.Align.CENTER)
        inner.append(self.speed_value)
        inner.append(self.speed_unit)
        card.append(inner)
        return card

    def _build_status_group(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        title = Gtk.Label(label="Status", xalign=0)
        title.add_css_class("heading")
        box.append(title)

        self.status_list = Gtk.ListBox()
        self.status_list.add_css_class("boxed-list")
        self.status_list.set_selection_mode(Gtk.SelectionMode.NONE)

        self.mode_value = self._add_status_row(self.status_list, "Mode")
        self.driver_value = self._add_status_row(self.status_list, "Driver")
        self.temperature_value = self._add_status_row(self.status_list, "Temperature")

        box.append(self.status_list)
        return box

    def _add_status_row(self, listbox, label_text):
        row = Adw.ActionRow(title=label_text)
        value = Gtk.Label(label="--", css_classes=["dim-label"])
        row.add_suffix(value)
        listbox.append(row)
        return value

    def _build_control_group(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        title = Gtk.Label(label="Control", xalign=0)
        title.add_css_class("heading")
        box.append(title)

        self.control_list = Gtk.ListBox()
        self.control_list.add_css_class("boxed-list")
        self.control_list.set_selection_mode(Gtk.SelectionMode.NONE)

        mode_row = Adw.ActionRow(title="Mode")
        self.mode_dropdown = Gtk.DropDown(
            model=Gtk.StringList.new(["Auto", "Manual", "Full speed"]),
            valign=Gtk.Align.CENTER,
        )
        self.mode_dropdown.connect("notify::selected", self._on_mode_changed)
        mode_row.add_suffix(self.mode_dropdown)
        self.control_list.append(mode_row)

        level_row = Gtk.ListBoxRow()
        level_row.set_activatable(False)
        level_row.set_selectable(False)
        level_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        level_box.set_margin_top(12)
        level_box.set_margin_bottom(12)
        level_box.set_margin_start(12)
        level_box.set_margin_end(12)

        level_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        level_label = Gtk.Label(label="Level", xalign=0, hexpand=True)
        self.level_value = Gtk.Label(label="3", css_classes=["numeric"])
        level_header.append(level_label)
        level_header.append(self.level_value)

        self.level_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 7, 1)
        self.level_scale.set_draw_value(False)
        self.level_scale.set_hexpand(True)
        for mark, text in ((0, "0"), (3, "3"), (7, "7")):
            self.level_scale.add_mark(mark, Gtk.PositionType.BOTTOM, text)
        self.level_scale.connect("value-changed", self._on_level_changed)
        self.level_scale.set_value(3)

        level_box.append(level_header)
        level_box.append(self.level_scale)
        level_row.set_child(level_box)
        self.control_list.append(level_row)

        box.append(self.control_list)
        return box

    def _on_mode_changed(self, *_args):
        manual = self.mode_dropdown.get_selected() == 1
        self.level_scale.set_sensitive(manual and not self._busy)

    def _on_level_changed(self, scale):
        self.level_value.set_text(str(int(round(scale.get_value()))))

    def _apply(self):
        if self._busy:
            return

        selected = self.mode_dropdown.get_selected()
        if selected == 0:
            argument = "auto"
        elif selected == 2:
            argument = "full"
        else:
            argument = str(int(round(self.level_scale.get_value())))

        self._set_busy(True)
        run_helper(argument, self._on_applied)

    def _on_applied(self, ok, message):
        self._set_busy(False)
        if ok:
            text = "Fan updated"
        elif "dismissed" in message.lower() or "not authorized" in message.lower():
            text = "Authentication cancelled"
        else:
            text = "Failed: " + (message or "unknown error")
        toast = Adw.Toast(title=text)
        toast.set_timeout(4)
        self.toast_overlay.add_toast(toast)
        self.refresh(sync_controls=True)

    def _set_busy(self, busy):
        self._busy = busy
        self.apply_button.set_sensitive(not busy and not self._helper_missing)
        self.apply_button.set_label("Applying..." if busy else "Apply")
        self.mode_dropdown.set_sensitive(not busy)
        manual = self.mode_dropdown.get_selected() == 1
        self.level_scale.set_sensitive(manual and not busy)

    def refresh(self, sync_controls=False):
        info = read_status()
        if "error" in info:
            self.speed_value.set_text("--")
            self.driver_value.set_text("unavailable")
            self.mode_value.set_text("unavailable")
            self.temperature_value.set_text("--")
            return

        self.speed_value.set_text(info.get("speed") or "--")
        self.driver_value.set_text(info.get("status") or "unknown")

        temperature = info.get("temperature")
        self.temperature_value.set_text((temperature + " C") if temperature else "--")

        level = info.get("level", "")
        if level == "auto":
            self.mode_value.set_text("Auto")
        elif level.isdigit():
            self.mode_value.set_text("Manual (level " + level + ")")
        else:
            self.mode_value.set_text(level or "--")

        if sync_controls:
            if level == "auto":
                self.mode_dropdown.set_selected(0)
            elif level.isdigit():
                self.mode_dropdown.set_selected(1)
                self.level_scale.set_value(float(level))
            self._on_mode_changed()

    def _poll(self):
        if not self._busy:
            self.refresh()
        return GLib.SOURCE_CONTINUE


class FutonApplication(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)

    def do_activate(self):
        window = self.get_active_window()
        if window is None:
            window = FutonWindow(application=self)
        window.present()


if __name__ == "__main__":
    FutonApplication().run(sys.argv)
