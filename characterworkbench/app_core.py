from kivy.uix.screenmanager import Screen, ScreenManager, NoTransition
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.clock import Clock
import os


from characterworkbench.ui.data_manager import CharacterModel
from characterworkbench.screens.main_screen import MainScreen
from characterworkbench.screens.combat_screen import CombatScreen
from characterworkbench.ui.utils import saves_path
from widgets.visual_widgets import StyledPopup as Popup


# ==========================================================
# APP INDEPENDIENTE (solo si quieres ejecutarlo solo)
# ==========================================================

from kivy.app import App


class CharacterWorkbenchApp(App):
    def build(self):

        data_manager = CharacterModel()
        character = data_manager.get_or_create_active_character()

        sm = ScreenManager(transition=NoTransition())

        main_screen = MainScreen(
            character=character, data_manager=data_manager, name="main"
        )

        sm.add_widget(main_screen)

        return sm


# ==========================================================
# MÓDULO EMBEBIDO PARA ROLLFORGE
# ==========================================================


class CharacterWorkbenchModule(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self._first_enter = True
        self.previous_size = None
        # 🧠 Modelo único
        self.data_manager = CharacterModel()
        # Limpiar autosave de sesiones previas al iniciar la app (persistencia solo en sesión)
        try:
            autosave = saves_path('autosave.json')
            if os.path.exists(autosave):
                os.remove(autosave)
        except Exception:
            pass

        character = self.data_manager.get_or_create_active_character()

        # 🖥 ScreenManager interno del módulo
        self.sm = ScreenManager(transition=NoTransition())

        main_screen = MainScreen(
            character=character, data_manager=self.data_manager, name="main"
        )

        self.main_screen = main_screen
        self.sm.add_widget(self.main_screen)

        # 🔥 AQUÍ está la corrección real:
        # Agregamos el ScreenManager, no un layout vacío
        self.add_widget(self.sm)

        # Registrar ESC
        Window.bind(on_keyboard=self.on_keyboard)

    # --------------------------------------------------
    # Manejo tecla ESC
    # --------------------------------------------------

    def on_keyboard(self, window, key, scancode, codepoint, modifier):
        if not self.manager or self.manager.current != self.name:
            return False
        if key == 27:
            self.show_exit_popup()
            return True
        return False

    # --------------------------------------------------
    # Popup salida
    # --------------------------------------------------

    def show_exit_popup(self):

        layout = BoxLayout(orientation="vertical", spacing=dp(15), padding=dp(15))

        label = Label(
            text="¿Seguro que quieres salir?\nLos cambios no guardados se perderán.",
            font_size="16sp",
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

        btn_yes.bind(on_release=lambda x: self.close_and_go_menu(popup))
        btn_no.bind(on_release=popup.dismiss)

        popup.open()

    def close_and_go_menu(self, popup):
        popup.dismiss()
        self.manager.current = "menu"

    def on_enter(self):
        # Redimensiona de forma segura tras el cambio de pantalla (sin flashes)
        self._first_enter = False
        def _resize(_dt):
            # No tocar tamaño si está maximizada o fullscreen
            state = str(getattr(Window, "window_state", "") or "").lower()
            fullscreen = getattr(Window, "fullscreen", False)
            if state in ("maximized", "fullscreen") or bool(fullscreen):
                return
            min_width, min_height = 1200, 800
            w, h = Window.size
            new_w, new_h = max(w, min_width), max(h, min_height)
            if (new_w, new_h) != (w, h):
                Window.size = (new_w, new_h)
        Clock.schedule_once(_resize, 0)
        # Mostrar prompt tras el cambio de pantalla sólo si esta pantalla es la actual
        Clock.schedule_once(
            lambda _dt: (self.main_screen.show_entry_prompt_if_needed() if (self.manager and self.manager.current == self.name and getattr(self, "main_screen", None)) else None),
            0
        )

