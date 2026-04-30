# ============================================================
# MAIN.PY — BASE LIMPIA PARA ROLLFORGE
# ============================================================
from kivy.config import Config

Config.set("graphics", "resizable", True)
Config.set("graphics", "minimum_width", "900")
Config.set("graphics", "minimum_height", "600")
# --- IMPORTS BÁSICOS ---
from kivy.app import App
from kivy.core.window import Window
from kivy.uix.screenmanager import ScreenManager, NoTransition
from kivy.core.text import LabelBase
from kivy.uix.textinput import TextInput
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.metrics import dp
import os
import sys
import ctypes
from kivy.resources import resource_add_path
from kivy.resources import resource_find
from kivy.clock import Clock
from screens.main_screen import MainScreen
from screens.menu_screen import MenuScreen
from screens.card_forge_screen import CardForgeScreen
from screens.map_maker import MapMakerScreen
from screens.map_session import MapSessionScreen
try:
    from screens.system_maker import SystemMakerScreen
except Exception:
    SystemMakerScreen = None
from screens.combat_screen import CombatScreen
from screens.custom_sheet_screen import CustomSheetScreen
from characterworkbench.app_core import CharacterWorkbenchModule
from kivy.core.audio import SoundLoader
from widgets.visual_widgets import StyledPopup as Popup

# ============================================================
# CONFIGURACIÓN BÁSICA DE VENTANA
# ============================================================

# 🔹 Solo establecemos tamaño mínimo (NO forzamos tamaño inicial)
Window.minimum_width = 900
Window.minimum_height = 600
# Color de fondo global (gris muy oscuro)
Window.clearcolor = (0.08, 0.09, 0.10, 1)

def _configure_asset_paths():
    candidates = []
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(sys.executable)
        meipass = getattr(sys, "_MEIPASS", None)
        candidates.extend(
            [
                os.path.join(exe_dir, "assets"),
                os.path.join(exe_dir, "_internal", "assets"),
            ]
        )
        if meipass:
            candidates.append(os.path.join(meipass, "assets"))
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        candidates.append(os.path.join(base_dir, "assets"))

    for path in candidates:
        if not os.path.isdir(path):
            continue
        resource_add_path(path)
        resource_add_path(os.path.join(path, "fonts"))
        resource_add_path(os.path.join(path, "images"))
        resource_add_path(os.path.join(path, "gifs"))
        resource_add_path(os.path.join(path, "sounds"))


def _resolve_asset(relative_path):
    found = resource_find(relative_path)
    if found:
        return found
    name = os.path.basename(relative_path)
    found_name = resource_find(name)
    if found_name:
        return found_name
    return relative_path


def _register_font_safe(alias, filename):
    font_path = resource_find(filename)
    if not font_path:
        font_path = resource_find("Roboto-Regular.ttf")
    if font_path:
        LabelBase.register(name=alias, fn_regular=font_path)


def _configure_window_icon():
    candidates = []
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(sys.executable)
        meipass = getattr(sys, "_MEIPASS", None)
        candidates.extend(
            [
                os.path.join(exe_dir, "icon.ico"),
                os.path.join(exe_dir, "_internal", "icon.ico"),
            ]
        )
        if meipass:
            candidates.append(os.path.join(meipass, "icon.ico"))
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        candidates.append(os.path.join(base_dir, "icon.ico"))

    for icon_path in candidates:
        if not os.path.isfile(icon_path):
            continue
        try:
            Window.set_icon(icon_path)
            return icon_path
        except Exception:
            continue
    return None


def _configure_windows_app_id():
    if os.name != "nt":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("coffeesanddragons.RollForge")
    except Exception:
        pass


_configure_asset_paths()
_register_font_safe("MonExtraBold", "Montserrat-ExtraBold.ttf")
_register_font_safe("MonSemiBold", "Montserrat-SemiBold.ttf")
_register_font_safe("MonBold", "Montserrat-Bold.ttf")
_configure_windows_app_id()
APP_ICON_PATH = _configure_window_icon()


def _patch_textinput_tab_behavior():
    original_init = TextInput.__init__

    def patched_init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        # Tab moves focus to the next field instead of inserting a tab.
        self.write_tab = False

    TextInput.__init__ = patched_init


_patch_textinput_tab_behavior()
# ============================================================
# APLICACIÓN PRINCIPAL
# ============================================================


class RollForgeApp(App):
    """
    Clase principal de la aplicación.

    Esta clase:
    - Crea el ScreenManager
    - Registra las pantallas
    - Devuelve la raíz de la aplicación
    """

    def build(self):
        """
        Método obligatorio de Kivy.
        Se ejecuta al iniciar la app.
        Debe devolver el widget raíz.
        """
        if APP_ICON_PATH:
            self.icon = APP_ICON_PATH

        # 🔹 Creamos el administrador de pantallas
        # Usamos NoTransition para evitar posibles bugs visuales
        self.sm = ScreenManager(transition=NoTransition())

        # 🔹 Importamos pantallas aquí para evitar dependencias circulares

        # Crear pantallas
        self.menu_screen = MenuScreen(name="menu")
        self.main_screen = MainScreen(name="main")
        self.card_forge_screen = CardForgeScreen(name="card_forge")
        self.map_maker_screen = MapMakerScreen(name="map_maker")
        self.map_session_screen = MapSessionScreen(name="map_session")
        self.system_maker_screen = SystemMakerScreen(name="system_maker") if SystemMakerScreen is not None else None
        self.combat_screen = CombatScreen(name="combat")
        self.custom_sheet_screen = CustomSheetScreen(name="custom_sheet")

        self.cw_screen = CharacterWorkbenchModule(name="character_workbench")
        self.sm.add_widget(self.cw_screen)

        # Añadirlas
        self.sm.add_widget(self.menu_screen)
        self.sm.add_widget(self.main_screen)
        self.sm.add_widget(self.card_forge_screen)
        self.sm.add_widget(self.map_maker_screen)
        self.sm.add_widget(self.map_session_screen)
        if self.system_maker_screen is not None:
            self.sm.add_widget(self.system_maker_screen)
        self.sm.add_widget(self.combat_screen)
        self.sm.add_widget(self.custom_sheet_screen)

        # 🔥 Hacer que inicie en menú
        self.sm.current = "menu"
        # 🔹 Forzar refresh del Window después de iniciar
        Clock.schedule_once(self.fix_window, 0)

        self.btn_sound = SoundLoader.load(_resolve_asset("sounds/btn_sound.mp3"))
        self.dice_sound = SoundLoader.load(_resolve_asset("sounds/Dice.mp3"))
        self.forge_sound = SoundLoader.load(_resolve_asset("sounds/Forge.mp3"))
        self.loot_sound = SoundLoader.load(_resolve_asset("sounds/Loot.mp3"))

        if self.btn_sound:
            self.btn_sound.volume = 0.5

        if self.dice_sound:
            self.dice_sound.volume = 0.7

        if self.forge_sound:
            self.forge_sound.volume = 0.7

        if self.loot_sound:
            self.loot_sound.volume = 0.7

        self._exit_popup = None
        Window.bind(on_request_close=self._on_request_close)

        # 🔹 Devolvemos el ScreenManager como raíz
        return self.sm

    def _on_request_close(self, *_args, **_kwargs):
        self.show_global_exit_popup()
        return True

    def show_global_exit_popup(self):
        if self._exit_popup is not None:
            return

        layout = BoxLayout(orientation="vertical", spacing=dp(15), padding=dp(15))
        label = Label(
            text="?Seguro que quieres salir?\nLos cambios no guardados se perder?n.",
            font_name="MonSemiBold",
        )
        button_row = BoxLayout(spacing=dp(10), size_hint_y=None, height=dp(45))
        btn_yes = Button(text="Salir", font_name="MonBold")
        btn_no = Button(text="Cancelar", font_name="MonBold")

        button_row.add_widget(btn_yes)
        button_row.add_widget(btn_no)
        layout.add_widget(label)
        layout.add_widget(button_row)

        popup = Popup(
            title="Confirmar salida",
            content=layout,
            size_hint=(None, None),
            size=(dp(400), dp(200)),
            auto_dismiss=False,
        )
        self._exit_popup = popup

        def _dismiss(*_args):
            popup.dismiss()

        def _exit_app(*_args):
            popup.dismiss()
            self.stop()

        btn_yes.bind(on_release=_exit_app)
        btn_no.bind(on_release=_dismiss)
        popup.bind(on_dismiss=lambda *_: setattr(self, "_exit_popup", None))
        popup.open()

    def fix_window(self, *args):
        # Fuerza recalculo del tamaño real
        Window.size = (Window.width + 1, Window.height + 1)
        Window.size = (Window.width - 1, Window.height - 1)


# ============================================================
# EJECUCIÓN
# ============================================================

if __name__ == "__main__":
    RollForgeApp().run()
