from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from widgets.visual_widgets import StyledPopup as Popup
from kivy.metrics import dp
from kivy.core.window import Window
from kivy.uix.textinput import TextInput
from widgets.styled_widgets import (
    RoundedContainer,
    RoundedButton,
    RoundedInput,
    TitleCard,
    COLOR_BG,
    COLOR_CARD,
    COLOR_PRIMARY,
    COLOR_TEXT,
)


class FormScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        Window.minimum_width = 1000
        Window.minimum_height = 700

        self.build_ui()

    # ─────────────────────────────────────────
    # UI PRINCIPAL
    # ─────────────────────────────────────────
    def build_ui(self):

        root = BoxLayout(orientation="vertical", padding=dp(20), spacing=dp(20))

        # Fondo limpio
        from kivy.graphics import Rectangle

        with root.canvas.before:
            from kivy.graphics import Color

            Color(*COLOR_BG)
            self.bg_rect = Rectangle()

        root.bind(size=self.update_bg, pos=self.update_bg)

        # ================= HEADER =================
        header = TitleCard(text="RollForge - Crear")
        header.size_hint_y = None
        header.height = dp(60)
        root.add_widget(header)

        # ================= CONTENIDO PRINCIPAL =================
        content_layout = BoxLayout(orientation="horizontal", spacing=dp(20))

        # -------- PANEL IZQUIERDO --------
        left_panel = RoundedContainer(
            orientation="vertical", spacing=dp(15), radius=6, size_hint=(0.5, 1)
        )

        left_panel.add_widget(TitleCard(text="Datos"))

        self.name_input = RoundedInput(
            multiline=False, hint_text="Nombre", size_hint_y=None, height=dp(45)
        )
        left_panel.add_widget(self.name_input)

        self.system_button = RoundedButton(
            text="Seleccionar Sistema", size_hint_y=None, height=dp(45)
        )
        self.system_button.bind(on_release=self.open_system_popup)
        left_panel.add_widget(self.system_button)

        self.rarity_button = RoundedButton(
            text="Rareza Aleatoria", size_hint_y=None, height=dp(45)
        )
        self.rarity_button.bind(on_release=self.open_rarity_popup)
        left_panel.add_widget(self.rarity_button)

        self.dice_input = RoundedInput(
            multiline=False,
            hint_text="Resultado de dados (Ej: 76)",
            size_hint_y=None,
            height=dp(45),
        )
        left_panel.add_widget(self.dice_input)

        # -------- PANEL DERECHO --------
        right_panel = RoundedContainer(
            orientation="vertical", spacing=dp(15), radius=6, size_hint=(0.5, 1)
        )

        right_panel.add_widget(TitleCard(text="Generación"))

        buttons_layout = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(20))

        self.generate_button = RoundedButton(text="GENERAR")
        self.loot_button = RoundedButton(text="BOTÍN")

        buttons_layout.add_widget(self.generate_button)
        buttons_layout.add_widget(self.loot_button)

        right_panel.add_widget(buttons_layout)

        right_panel.add_widget(TitleCard(text="Resultado"))

        result_container = RoundedContainer(orientation="vertical", radius=6)

        scroll = ScrollView()

        self.result_label = Label(
            text="Aquí aparecerán los resultados...",
            size_hint_y=None,
            halign="left",
            valign="top",
            color=COLOR_TEXT,
        )

        self.result_label.bind(texture_size=self.update_label_height)

        scroll.add_widget(self.result_label)
        result_container.add_widget(scroll)

        right_panel.add_widget(result_container)

        # Agregar paneles al layout principal
        content_layout.add_widget(left_panel)
        content_layout.add_widget(right_panel)

        root.add_widget(content_layout)

        self.add_widget(root)

    # ─────────────────────────────────────────
    # FONDO ADAPTABLE
    # ─────────────────────────────────────────
    def update_bg(self, *args):
        self.bg_rect.size = self.size
        self.bg_rect.pos = self.pos

    def update_label_height(self, instance, value):
        instance.height = value[1]
        instance.text_size = (instance.width, None)

    # ─────────────────────────────────────────
    # POPUP SISTEMA
    # ─────────────────────────────────────────
    def open_system_popup(self, instance):

        content = RoundedContainer(orientation="vertical", spacing=dp(15), radius=6)

        systems = ["Dungeoncraft", "DnD"]

        for sys in systems:
            btn = RoundedButton(text=sys, size_hint_y=None, height=dp(45))
            btn.bind(on_release=lambda x, s=sys: self.select_system(s))
            content.add_widget(btn)

        popup = Popup(
            title="Seleccionar Sistema",
            content=content,
            size_hint=(0.5, 0.6),
            
        )

        popup.open()
        self.system_popup = popup

    def select_system(self, system):
        self.system_button.text = system
        self.system_popup.dismiss()

    # ─────────────────────────────────────────
    # POPUP RAREZA
    # ─────────────────────────────────────────
    def open_rarity_popup(self, instance):

        content = RoundedContainer(orientation="vertical", spacing=dp(15), radius=6)

        rarities = ["Aleatoria", "Común", "Rara", "Épica", "Legendaria"]

        for rarity in rarities:
            btn = RoundedButton(text=rarity, size_hint_y=None, height=dp(45))
            btn.bind(on_release=lambda x, r=rarity: self.select_rarity(r))
            content.add_widget(btn)

        popup = Popup(
            title="Seleccionar Rareza",
            content=content,
            size_hint=(0.5, 0.6),
            
        )

        popup.open()
        self.rarity_popup = popup

    def select_rarity(self, rarity):
        self.rarity_button.text = rarity
        self.rarity_popup.dismiss()

