"""
Settings Menu Input Testing

Real tcod events through SettingsMenu.handle_input:
- Navigation with keyboard, D-pad and left stick
- Confirm/cancel with Enter, Escape and the A/B buttons
- Button release and stick centering
- Every option type changes the right setting, and the change survives a reload
"""

import pytest
import tcod
import tcod.event

from rsp.core.config import GameSettings
from rsp.ui.menu_settings import SettingsMenu
from tests.integration.input_test_utils import InputTestHelper


def _key(sym):
    return InputTestHelper.create_keyboard_event(sym)


def _select(menu, key=None, name=None):
    for i, opt in enumerate(menu.options):
        if (key is not None and opt.get("key") == key) or (
            name is not None and opt.get("name") == name
        ):
            menu.selected_option = i
            return opt
    raise AssertionError(f"option {key or name} not in menu")


@pytest.fixture
def settings():
    s = GameSettings()
    s.master_volume = 0.0
    s.sfx_volume = 0.0
    s.music_volume = 0.0
    return s


@pytest.fixture
def settings_menu(settings):
    return SettingsMenu(settings=settings, menu_background=None, sound_manager=None)


class TestSettingsMenuNavigation:
    def test_starts_on_master_volume_not_the_audio_header(self, settings_menu):
        assert settings_menu.options[settings_menu.selected_option]["key"] == "master"

    def test_keyboard_up_down_navigation(self, settings_menu):
        start = settings_menu.selected_option
        settings_menu.handle_input(_key(tcod.event.KeySym.DOWN))
        assert settings_menu.selected_option == start + 1
        settings_menu.handle_input(_key(tcod.event.KeySym.UP))
        assert settings_menu.selected_option == start

    def test_navigation_skips_group_headers(self, settings_menu):
        _select(settings_menu, key="music_boost")
        settings_menu.handle_input(_key(tcod.event.KeySym.DOWN))
        assert settings_menu.options[settings_menu.selected_option]["key"] == "graphics_mode"

    def test_dpad_up_down_navigation(self, settings_menu):
        start = settings_menu.selected_option
        settings_menu.handle_input(InputTestHelper.create_dpad_event("down", pressed=True))
        assert settings_menu.selected_option == start + 1

    def test_left_stick_vertical_navigation(self, settings_menu):
        start = settings_menu.selected_option
        settings_menu.handle_input(InputTestHelper.create_stick_event("left", "y", 32767))
        assert settings_menu.selected_option == start + 1

    def test_dpad_release_stops_navigation(self, settings_menu):
        settings_menu.handle_input(InputTestHelper.create_dpad_event("down", pressed=True))
        settings_menu.handle_input(InputTestHelper.create_dpad_event("down", pressed=False))
        assert settings_menu.gamepad_handler.button_held is None

    def test_left_stick_centering_stops_navigation(self, settings_menu):
        analog = settings_menu.gamepad_handler.analog_handler
        analog.update_left_stick(y=32767)
        analog.get_left_stick_movement_menu()
        analog.update_left_stick(y=0)
        assert analog.get_left_stick_movement_menu() is None


class TestSettingsMenuConfirmCancel:
    def test_escape_returns_back(self, settings_menu):
        assert settings_menu.handle_input(_key(tcod.event.KeySym.ESCAPE)) == "back"

    def test_face_button_b_returns_back(self, settings_menu):
        event = InputTestHelper.create_face_button_event("b", pressed=True)
        assert settings_menu.handle_input(event) == "back"

    def test_enter_on_back_returns_back(self, settings_menu):
        _select(settings_menu, name="Back")
        assert settings_menu.handle_input(_key(tcod.event.KeySym.RETURN)) == "back"

    def test_face_button_a_toggles_dialogue_warning(self, settings_menu, settings):
        _select(settings_menu, key="show_overclock_warning")
        before = settings.dialogue_preferences.get("show_overclock_warning", True)
        event = InputTestHelper.create_face_button_event("a", pressed=True)
        assert settings_menu.handle_input(event) == ""
        assert settings.dialogue_preferences["show_overclock_warning"] is (not before)


class TestSettingsOptionTypes:
    """RIGHT on each option type changes exactly that setting (menu_settings._adjust_setting)."""

    @pytest.mark.parametrize(
        "key, read, start, expected",
        [
            ("master", lambda s: s.get_volume_percent("master"), 50, 55),
            ("music_boost", lambda s: s.music_boost, None, True),
            ("ui_color", lambda s: s.ui_color, "cyan", "purple"),
            ("ui_scale", lambda s: s.ui_scale, "auto", "compact"),
            ("reduced_motion", lambda s: s.reduced_motion, False, True),
            (
                "show_system_crash_warning",
                lambda s: s.dialogue_preferences.get("show_system_crash_warning", True),
                True,
                False,
            ),
        ],
    )
    def test_right_changes_value(self, key, read, start, expected):
        settings = GameSettings()
        settings.graphics_mode = "graphics"  # bool toggles and UI scale only exist in graphics mode
        if key == "master":
            settings.set_volume_percent("master", start)
        elif key == "show_system_crash_warning":
            settings.dialogue_preferences["show_system_crash_warning"] = start
        else:
            setattr(settings, key, start)
        menu = SettingsMenu(settings=settings, menu_background=None, sound_manager=None)
        _select(menu, key=key)

        menu.handle_input(_key(tcod.event.KeySym.RIGHT))

        assert read(settings) == expected

    def test_changes_made_in_menu_persist_after_reload(self):
        settings = GameSettings()
        settings.graphics_mode = "graphics"
        settings.set_volume_percent("master", 50)
        settings.ui_color = "cyan"
        settings.reduced_motion = False
        settings.dialogue_preferences["show_overclock_warning"] = True
        menu = SettingsMenu(settings=settings, menu_background=None, sound_manager=None)

        for key in ("master", "ui_color", "reduced_motion", "show_overclock_warning"):
            _select(menu, key=key)
            menu.handle_input(_key(tcod.event.KeySym.RIGHT))

        reloaded = GameSettings()
        assert reloaded.get_volume_percent("master") == 55
        assert reloaded.ui_color == "purple"
        assert reloaded.reduced_motion is True
        assert reloaded.dialogue_preferences["show_overclock_warning"] is False
