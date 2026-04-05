from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.app import App


# 🎨 PALETA OFICIAL (puedes cambiarla luego si quieres)
COLOR_BG = (0.12, 0.12, 0.14, 1)
COLOR_CARD = (0.18, 0.18, 0.22, 1)
COLOR_PRIMARY = (0.85, 0.35, 0.15, 1)
COLOR_SECONDARY = (0.25, 0.25, 0.30, 1)
COLOR_TEXT = (1, 1, 1, 1)


# ─────────────────────────────────────────
# 🔲 CONTENEDOR REDONDEADO
# ─────────────────────────────────────────
class RoundedContainer(BoxLayout):
    def __init__(self, bg_color=COLOR_CARD, radius=15, **kwargs):
        super().__init__(**kwargs)

        self.padding = dp(10)
        self.spacing = dp(10)

        self.bg_color = bg_color
        self.radius = radius

        with self.canvas:
            Color(*self.bg_color)
            self.bg = RoundedRectangle(radius=[self.radius])

        self.bind(pos=self.update_bg, size=self.update_bg)

    def update_bg(self, *args):
        self.bg.pos = self.pos
        self.bg.size = self.size


# ─────────────────────────────────────────
# 🟠 BOTÓN REDONDEADO
# ─────────────────────────────────────────
class RoundedButton(Button):
    def __init__(self, bg_color=COLOR_PRIMARY, radius=12, **kwargs):
        super().__init__(**kwargs)

        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.color = COLOR_TEXT

        self.bg_color = bg_color
        self.radius = radius

        with self.canvas.before:
            Color(*self.bg_color)
            self.bg = RoundedRectangle(radius=[self.radius])

        self.bind(pos=self.update_bg, size=self.update_bg)

    def update_bg(self, *args):
        self.bg.pos = self.pos
        self.bg.size = self.size

    def on_press(self):
        if getattr(self, "disable_btn_sound", False):
            return super().on_press()
        app = App.get_running_app()
        if hasattr(app, "btn_sound") and app.btn_sound:
            app.btn_sound.stop()
            app.btn_sound.play()
        return super().on_press()


# ─────────────────────────────────────────
# 📝 INPUT REDONDEADO
# ─────────────────────────────────────────
class RoundedInput(TextInput):
    def __init__(self, bg_color=COLOR_SECONDARY, radius=12, **kwargs):
        super().__init__(**kwargs)

        self.background_normal = ""
        self.background_active = ""
        self.background_color = (0, 0, 0, 0)
        self.foreground_color = COLOR_TEXT
        self.padding = [dp(10), dp(10)]

        self.bg_color = bg_color
        self.radius = radius

        with self.canvas:
            Color(*self.bg_color)
            self.bg = RoundedRectangle(radius=[self.radius])

        self.bind(pos=self.update_bg, size=self.update_bg)

    def update_bg(self, *args):
        self.bg.pos = self.pos
        self.bg.size = self.size


# ─────────────────────────────────────────
# 🏷️ TÍTULO EN TARJETA
# ─────────────────────────────────────────
class TitleCard(RoundedContainer):
    def __init__(self, text="", **kwargs):
        super().__init__(bg_color=COLOR_PRIMARY, radius=18, **kwargs)

        self.size_hint_y = None
        self.height = dp(50)

        label = Label(text=text, bold=True, color=COLOR_TEXT, font_size="18sp")

        self.add_widget(label)
