from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.graphics import Color, RoundedRectangle, Rectangle, Line
from kivy.metrics import dp, sp
from widgets.visual_widgets import RoundedTitle
from kivy.core.text import LabelBase
from kivy.uix.textinput import TextInput
from kivy.uix.dropdown import DropDown
from kivy.uix.button import Button as KivyButton
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.spinner import Spinner
from widgets.visual_widgets import (
    RoundedTextInput,
    RoundedButton,
    CustomDropdown,
    DropDown,
    ScrollRoundedBlock,
    GoldButton,
    RoundedBlock,
    Calculator,
    StyledPopup,
)
from systems.dungeoncraft_ui import DungeonCraftUI
from systems.dungeons_and_dragons_ui import DnDUI
from widgets.visual_widgets import CombatBoard
from systems.sheets.dungeoncraft_sheet import DungeonCraftSheet
from systems.sheets.dnd_sheet import DnDSheet
from kivy.utils import get_color_from_hex
from kivy.animation import Animation
from kivy.properties import NumericProperty
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from functools import partial
import random
from kivy.core.window import Window
from widgets.visual_widgets import StyledPopup as Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.anchorlayout import AnchorLayout
from kivy.app import App
from widgets.visual_widgets import SoundButton as Button
from kivy.animation import Animation
from kivy.graphics import PushMatrix, PopMatrix, Scale
from widgets.logic_widgets import ForgeSystem, LootSystem
from kivy.uix.image import Image
from kivy.clock import Clock
from kivy.resources import resource_find
import os
import json
import re
import subprocess
from datetime import datetime
from characterworkbench.ui.utils import saves_path
from openpyxl import load_workbook
from systems.campaign_notes_window import CampaignNotesWindow
try:
    from tkinter import Tk
    from tkinter.filedialog import askopenfilename
except Exception:
    Tk = None
    askopenfilename = None

# luego agregarás más sistemas aquí

SYSTEM_SHEETS = {
    "DungeonCraft": DungeonCraftSheet,
    "Dungeons&Dragons": DnDSheet,
}


class SheetCard(ButtonBehavior, RoundedBlock):
    def __init__(self, title, image_source, subtitle="", **kwargs):
        super().__init__(bg_color=(34 / 255, 35 / 255, 45 / 255, 0.72), **kwargs)
        self.orientation = "vertical"
        self.padding = dp(6)
        self.spacing = dp(4)
        self.size_hint_y = None
        self.height = dp(188)
        self._card_base_rgba = (0.18, 0.14, 0.20, 0.84)
        self._card_pressed_rgba = (0.12, 0.09, 0.14, 0.94)
        self._card_border_rgba = (0.96, 0.80, 0.66, 0.24)
        self._card_glow_rgba = (0.96, 0.64, 0.34, 0.12)

        with self.canvas.before:
            self._card_shadow_color = Color(0, 0, 0, 0.28)
            self._card_shadow_rect = RoundedRectangle(radius=[dp(18)])
            self._card_fill_color = Color(*self._card_base_rgba)
            self._card_fill_rect = RoundedRectangle(radius=[dp(18)])
            self._card_glow_color = Color(*self._card_glow_rgba)
            self._card_glow_rect = RoundedRectangle(radius=[dp(14)])
        with self.canvas.after:
            self._card_border_color = Color(*self._card_border_rgba)
            self._card_border_line = Line(width=1.1, rounded_rectangle=(0, 0, 0, 0, dp(18)))

        self.preview = Image(
            source=image_source,
            size_hint=(1, 1),
            allow_stretch=True,
            keep_ratio=True,
        )
        self.title_label = Label(
            text=title,
            font_name="MonBold",
            size_hint_y=None,
            height=dp(26),
            color=(0.98, 0.95, 0.92, 1),
            halign="center",
            valign="middle",
            shorten=True,
            shorten_from="right",
        )
        self.title_label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        self.subtitle_label = Label(
            text=subtitle or "",
            font_name="MonSemiBold",
            size_hint_y=None,
            height=dp(20),
            font_size=sp(11),
            color=(0.88, 0.83, 0.78, 0.92),
            halign="center",
            valign="middle",
            shorten=True,
            shorten_from="right",
        )
        self.subtitle_label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        self.add_widget(self.preview)
        self.add_widget(self.title_label)
        self.add_widget(self.subtitle_label)
        self.bind(pos=self._update_card_skin, size=self._update_card_skin, state=self._update_card_skin)
        Clock.schedule_once(lambda *_: self._update_card_skin(), 0)

    def _update_card_skin(self, *_args):
        x, y = self.pos
        w, h = self.size
        pressed = getattr(self, "state", "normal") == "down"
        offset = dp(2) if pressed else 0
        self._card_shadow_rect.pos = (x, y - dp(4))
        self._card_shadow_rect.size = (w, h + dp(4))
        self._card_fill_rect.pos = (x, y - offset)
        self._card_fill_rect.size = (w, h)
        self._card_fill_color.rgba = self._card_pressed_rgba if pressed else self._card_base_rgba
        self._card_glow_rect.pos = (x + dp(4), y + h * 0.48 - offset)
        self._card_glow_rect.size = (max(0, w - dp(8)), max(0, h * 0.48 - dp(6)))
        self._card_glow_color.rgba = (
            self._card_glow_rgba[0],
            self._card_glow_rgba[1],
            self._card_glow_rgba[2],
            0.06 if pressed else self._card_glow_rgba[3],
        )
        self._card_border_line.rounded_rectangle = (x, y - offset, w, h, dp(18))

    def on_press(self):
        app = App.get_running_app()
        if hasattr(app, "btn_sound") and app.btn_sound:
            app.btn_sound.stop()
            app.btn_sound.play()
        self._update_card_skin()
        return super().on_press()

    def on_release(self):
        self._update_card_skin()
        return super().on_release()


# ============================================================
# MAIN SCREEN
# ============================================================


class MainScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.forge_system = ForgeSystem()
        self.loot_system = LootSystem()
        self.last_forge_result = None
        self.last_loot_result = None
        self.sheet_selection_mode = False
        self.current_expression = ""
        self._sheet_window_state = {}
        self._sheet_panel_state = {}
        self._sheet_cards = {}
        self._sheet_drag = None
        self._sheet_resize = None
        self._objects_cache = None
        self._class_rows_cache = None
        self._spell_rows_cache = None
        self._campaign_notes_window = None
        self._campaign_notes_clock = None
        self._side_tab_open = False
        self._side_tab_rail_w = dp(42)
        self._side_tab_panel_w = dp(220)
        self._dm_hover_buttons = []
        self._dm_excel_buttons = []
        self._last_dice_result_text = "-"
        self.saves_dir = saves_path("rollforge_main")
        os.makedirs(self.saves_dir, exist_ok=True)
        # ====================================================
        # FONDO GENERAL DE LA PANTALLA
        # ====================================================

        """root = raiz, esto se refiere al fondo"""
        root = BoxLayout(
            orientation="horizontal",
            spacing=dp(6),  # separación entre bloques
            padding=(dp(52), dp(10), dp(10), dp(10)),  # espacio entre el borde del layout y sus hijos
        )

        with root.canvas.before:
            Color(1, 1, 1, 1)
            self.bg = Rectangle(source=self._resolve_asset("assets/images/background_dm.png"))
            Color(12 / 255, 9 / 255, 16 / 255, 0.52)
            self.bg_overlay = Rectangle()

        root.bind(size=self.update_root_bg, pos=self.update_root_bg)

        # ====================================================
        # BLOQUE IZQUIERDO (redondeado)
        # ====================================================

        self.left_block = RoundedBlock(
            bg_color=(27 / 255, 28 / 255, 36 / 255, 1),  # #2b2620
            orientation="vertical",
            size_hint_x=1,
            spacing=dp(6),  # espacio entre widgets
            padding=dp(4),  # sangria interna entre widgets y el borde del bloque
        )
        self._apply_dm_panel_skin(self.left_block, base_rgba=(0.11, 0.09, 0.14, 0.95), inner_rgba=(0.30, 0.22, 0.34, 0.18), border_rgba=(0.68, 0.60, 0.82, 0.24), radius=dp(20), inset=dp(5))

        # self.left_block.add_widget(Label(text="BLOQUE IZQUIERDO"))
        # ↑ Esto se traduce a "Agrega el objeto "text="Bloque Izquierdo" dentro del layout "left_block""
        # self = representa la instancia actual de una clase
        # left_block = bloque al que se va a agregar
        # add_widget = agregar el objeto
        # () Indica el objeto/variable

        tittle = RoundedTitle(
            text="Objetos y Botín",
            bg_color=(75 / 255, 85 / 255, 99 / 255, 1),
        )
        tittle.label.text = "Objetos y Botín"
        self._apply_dm_title_skin(tittle)
        self._apply_dm_title_icon(tittle, "search.png")
        # index=0 controla la posicion, de arriba a abajo, es un parametro que se establece
        # al definir en que bloque se añade el widget
        self.left_block.add_widget(
            tittle,
            index=0,
        )

        # LISTA DE OBJETOS#

        self.search_object_input = RoundedTextInput(hint_text="Buscar objeto...")
        self._apply_dm_input_skin(self.search_object_input)
        self.left_block.add_widget(self.search_object_input)

        self.opciones_objetos = self.forge_system.lista_objetos

        self.dropdown_objects = CustomDropdown()

        self.dropdown_objects.bind(on_select=self.on_select_object)
        self.search_object_input.text_input.bind(text=self.on_object_change)

        # LISTA DE RAREZAS #

        rarity_row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(30),
            spacing=dp(6),
        )
        self.search_rarity_input = RoundedTextInput(hint_text="Buscar rareza...")
        self._apply_dm_input_skin(self.search_rarity_input)
        self.search_rarity_input.size_hint_x = 0.7
        rarity_row.add_widget(self.search_rarity_input)
        self.btn_equipar = GoldButton(text="Equipar", size_hint_x=0.3, font_size=sp(16))
        self._apply_dm_button_skin(self.btn_equipar, base_rgba=(0.29, 0.19, 0.34, 0.96), pressed_rgba=(0.18, 0.11, 0.22, 0.98), glow_rgba=(0.90, 0.76, 0.96, 0.18), border_rgba=(0.92, 0.82, 0.98, 0.24))
        self.btn_equipar.bind(on_release=self.start_equip)
        rarity_row.add_widget(self.btn_equipar)
        self.left_block.add_widget(rarity_row)

        self.opciones_rarezas = [
            "Común",
            "Raro",
            "Épico",
            "Legendario",
        ]

        self.dropdown_rarity = CustomDropdown()

        self.dropdown_rarity.bind(on_select=self.on_select_rarity)
        self.search_rarity_input.text_input.bind(text=self.on_rarity_change)

        # TITULO DE OBJETOS FORJADOS #

        tittle = RoundedTitle(
            text="Objeto forjado",
            bg_color=(75 / 255, 85 / 255, 99 / 255, 1),
        )
        self._apply_dm_title_skin(tittle, fill_rgba=(0.17, 0.34, 0.31, 0.92), glow_rgba=(0.44, 0.92, 0.82, 0.16), border_rgba=(0.72, 0.94, 0.88, 0.26))
        self._apply_dm_title_icon(tittle, "hammer.png")
        # index=0 controla la posicion, de arriba a abajo, es un parametro que se establece
        # al definir en que bloque se añade el widget
        self.left_block.add_widget(
            tittle,
            index=0,
        )

        # CUADRO DE OBJETOS FORJADOS #

        self.generated_object_block = ScrollRoundedBlock(
            bg_color=(79 / 255, 109 / 255, 122 / 255, 1),  # #8b1e3f
            size_hint_y=1,
        )
        self._apply_dm_panel_skin(self.generated_object_block, base_rgba=(0.16, 0.21, 0.24, 0.88), inner_rgba=(0.44, 0.72, 0.68, 0.10), border_rgba=(0.70, 0.89, 0.84, 0.20), radius=dp(16), inset=dp(4))

        # Lo agregamos al bloque izquierdo
        self.left_block.add_widget(self.generated_object_block)

        # ====================================================
        # FILA FORJAR / SAQUEAR / PORCENTAJE
        # ====================================================

        row_actions = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(40),
            spacing=dp(6),
        )

        # Botón Forjar
        self.btn_forjar = GoldButton(text="Forjar", size_hint_x=1)
        self._apply_dm_button_skin(self.btn_forjar, base_rgba=(0.26, 0.52, 0.41, 0.96), pressed_rgba=(0.15, 0.34, 0.27, 0.98), glow_rgba=(0.76, 0.98, 0.90, 0.18), border_rgba=(0.85, 0.98, 0.94, 0.26))
        self.btn_forjar.disable_btn_sound = True
        self.btn_forjar.bind(on_release=self.start_forge)

        # Botón Saquear
        self.btn_saquear = GoldButton(text="Saquear", size_hint_x=1)
        self._apply_dm_button_skin(self.btn_saquear, base_rgba=(0.29, 0.22, 0.35, 0.96), pressed_rgba=(0.17, 0.12, 0.21, 0.98), glow_rgba=(0.86, 0.78, 0.95, 0.14), border_rgba=(0.90, 0.84, 0.97, 0.22))
        self.btn_saquear.disable_btn_sound = True
        self.btn_saquear.bind(on_release=self.start_loot)

        # Campo porcentaje
        self.input_percent = RoundedTextInput(hint_text="1-100%")
        self._apply_dm_input_skin(self.input_percent)
        self.input_percent.size_hint_x = 0.5  # un poco más pequeño

        # Agregamos en orden
        row_actions.add_widget(self.btn_forjar)
        row_actions.add_widget(self.btn_saquear)
        row_actions.add_widget(self.input_percent)

        # Lo agregamos al bloque izquierdo
        self.left_block.add_widget(row_actions)

        # LISTA DE CRIATURAS #

        self.search_criature_input = RoundedTextInput(hint_text="Buscar criatura...")
        self._apply_dm_input_skin(self.search_criature_input)
        self.left_block.add_widget(self.search_criature_input)

        self.opciones_criaturas = self.loot_system.lista_criaturas

        self.dropdown_criatures = CustomDropdown()

        self.dropdown_criatures.bind(on_select=self.on_select_criature)
        self.search_criature_input.text_input.bind(text=self.on_criature_change)

        # TITULO DE BOTIN OBTENIDO #

        tittle = RoundedTitle(
            text="Botín obtenido",
            bg_color=(75 / 255, 85 / 255, 99 / 255, 1),
        )
        self._apply_dm_title_skin(tittle, fill_rgba=(0.30, 0.20, 0.23, 0.92), glow_rgba=(0.98, 0.78, 0.56, 0.14), border_rgba=(0.96, 0.84, 0.70, 0.22))
        self._apply_dm_title_icon(tittle, "woodchest.png")
        # index=0 controla la posicion, de arriba a abajo, es un parametro que se establece
        # al definir en que bloque se añade el widget
        self.left_block.add_widget(
            tittle,
            index=0,
        )

        # CUADRO DE BOTIN OBTENIDO #

        self.generated_loot_block = ScrollRoundedBlock(
            bg_color=(79 / 255, 109 / 255, 122 / 255, 1),  # #8b1e3f
            size_hint_y=1,
        )
        self._apply_dm_panel_skin(self.generated_loot_block, base_rgba=(0.17, 0.14, 0.18, 0.90), inner_rgba=(0.80, 0.58, 0.38, 0.08), border_rgba=(0.90, 0.78, 0.62, 0.18), radius=dp(16), inset=dp(4))

        # Lo agregamos al bloque izquierdo
        self.left_block.add_widget(self.generated_loot_block)
        # ====================================================
        # BLOQUE CENTRO (DIVIDIDO EN 2)
        # ====================================================

        self.center_block = RoundedBlock(
            bg_color=(27 / 255, 28 / 255, 36 / 255, 0.82),
            orientation="vertical",
            size_hint_x=1,
            spacing=dp(6),
            padding=dp(6),
        )
        self._apply_dm_panel_skin(
            self.center_block,
            base_rgba=(0.14, 0.11, 0.16, 0.82),
            inner_rgba=(0.92, 0.84, 0.72, 0.06),
            border_rgba=(0.86, 0.74, 0.62, 0.18),
            radius=dp(20),
            inset=dp(5),
        )

        # ----------------------------
        # PANEL SUPERIOR
        # ----------------------------

        self.center_top_panel = RoundedBlock(
            bg_color=(27 / 255, 28 / 255, 36 / 255, 0.72),  # #2b2620
            orientation="vertical",
            size_hint_x=1,
            size_hint_y=None,
            height=dp(52),
            spacing=dp(6),  # espacio entre widgets
            padding=dp(4),  # sangria interna entre widgets y el borde del bloque
        )
        self._apply_dm_panel_skin(
            self.center_top_panel,
            base_rgba=(0.17, 0.14, 0.18, 0.76),
            inner_rgba=(0.78, 0.72, 0.62, 0.05),
            border_rgba=(0.90, 0.82, 0.72, 0.16),
            radius=dp(18),
            inset=dp(4),
        )

        # Botón selector
        self.btn_system = GoldButton(
            text="DungeonCraft ▼",
            size_hint_y=None,
            height=dp(40),
        )

        # CREAR DROPDOWN PARA BTN_SYSTEM #

        # Crear dropdown
        self.system_dropdown = DropDown()

        # Lista de sistemas disponibles
        self.available_systems = list(SYSTEM_SHEETS.keys())

        for system_name in self.available_systems:

            btn = GoldButton(
                text=system_name,
                size_hint_y=None,
                height=dp(35),
            )

            btn.bind(on_release=lambda btn: self.system_dropdown.select(btn.text))

            self.system_dropdown.add_widget(btn)

        # Cuando se seleccione uno
        self.system_dropdown.bind(on_select=self.on_system_selected)

        # Abrir dropdown al presionar botón principal
        self.btn_system.bind(on_release=self.system_dropdown.open)
        # A?ADIR WIDGETS #
        self._apply_dm_button_skin(
            self.btn_system,
            base_rgba=(0.23, 0.20, 0.30, 0.92),
            pressed_rgba=(0.14, 0.12, 0.19, 0.98),
            glow_rgba=(0.88, 0.78, 0.98, 0.12),
            border_rgba=(0.92, 0.86, 0.98, 0.20),
        )
        self.center_top_panel.add_widget(self.btn_system)

        # Botón añadir hoja #
        self.btn_add_sheet = GoldButton(
            text="Crear ficha",
            size_hint_y=None,
            height=dp(40),
        )
        self._apply_dm_button_skin(
            self.btn_add_sheet,
            base_rgba=(0.20, 0.58, 0.72, 0.90),
            pressed_rgba=(0.10, 0.34, 0.44, 0.96),
            glow_rgba=(0.70, 0.92, 1.0, 0.18),
            border_rgba=(0.82, 0.94, 0.98, 0.26),
        )

        self.btn_add_sheet.bind(on_release=self.add_sheet)

        self.center_block.add_widget(self.center_top_panel)

        # ----------------------------
        # PANEL INFERIOR
        # ----------------------------

        self.center_bottom_panel = ScrollRoundedBlock(
            bg_color=(27 / 255, 28 / 255, 36 / 255, 0.68),
            size_hint=(1, 1),
        )
        self._apply_dm_panel_skin(
            self.center_bottom_panel,
            base_rgba=(0.16, 0.13, 0.18, 0.74),
            inner_rgba=(0.98, 0.88, 0.80, 0.05),
            border_rgba=(0.94, 0.82, 0.72, 0.16),
            radius=dp(18),
            inset=dp(4),
        )
        self.sheet_cards_grid = GridLayout(
            cols=3,
            spacing=dp(8),
            padding=dp(4),
            size_hint_y=None,
        )
        self.sheet_cards_grid.bind(minimum_height=self.sheet_cards_grid.setter("height"))
        self.center_bottom_panel.content.clear_widgets()
        self.center_bottom_panel.content.add_widget(self.sheet_cards_grid)
        self.center_block.add_widget(self.center_bottom_panel)
        self.center_block.add_widget(self.btn_add_sheet)

        # ====================================================
        # BLOQUE DERECHO (sin fondo aún)
        # ====================================================

        self.right_block = RoundedBlock(
            bg_color=(27 / 255, 28 / 255, 36 / 255, 0.82),  # #2b2620
            orientation="vertical",
            size_hint_x=0.6,
            spacing=dp(6),  # espacio entre widgets
            padding=dp(4),  # sangria interna entre widgets y el borde del bloque
        )
        self._apply_dm_panel_skin(
            self.right_block,
            base_rgba=(0.14, 0.10, 0.17, 0.82),
            inner_rgba=(0.86, 0.72, 0.96, 0.06),
            border_rgba=(0.82, 0.72, 0.94, 0.18),
            radius=dp(20),
            inset=dp(5),
        )
        self.dice_column = BoxLayout(
            orientation="vertical",
            size_hint_y=1,
            spacing=dp(6),
        )

        # TITULO DE BLOQUE DE DADOS #

        tittle = RoundedTitle(
            text="Dados",
            bg_color=(75 / 255, 85 / 255, 99 / 255, 1),
        )
        self._apply_dm_title_skin(
            tittle,
            fill_rgba=(0.29, 0.18, 0.31, 0.90),
            glow_rgba=(0.94, 0.76, 0.98, 0.14),
            border_rgba=(0.92, 0.82, 0.98, 0.22),
        )
        self._apply_dm_title_icon(tittle, "d20.png")
        # index=0 controla la posicion, de arriba a abajo, es un parametro que se establece
        # al definir en que bloque se añade el widget
        self.dice_column.add_widget(
            tittle,
            index=0,
        )

        # ───────── BLOQUE RESULTADO DADO ─────────

        self.dice_display = RoundedBlock(
            bg_color=get_color_from_hex("#22232d"),
            orientation="vertical",
            size_hint_y=0.28,
            padding=dp(0),
        )
        self._apply_dm_panel_skin(
            self.dice_display,
            base_rgba=(0.16, 0.13, 0.21, 0.82),
            inner_rgba=(0.78, 0.64, 0.94, 0.08),
            border_rgba=(0.84, 0.76, 0.98, 0.18),
            radius=dp(16),
            inset=dp(4),
        )

        self.dice_results_grid = GridLayout(
            cols=1,
            spacing=dp(6),
            padding=dp(8),
            size_hint=(1, 1),
        )
        self.dice_display.add_widget(self.dice_results_grid)
        self.dice_column.add_widget(self.dice_display)
        self._render_dice_results([("-", 0, 20)], animate=False)

        dice_qty_row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(36),
            spacing=dp(6),
        )
        dice_qty_row.add_widget(
            Label(text="Cantidad", font_name="MonBold", size_hint_x=0.55)
        )
        dice_qty_input = RoundedTextInput(hint_text="")
        dice_qty_input.size_hint_x = 0.45
        self._apply_dm_input_skin(dice_qty_input)
        self.dice_count_input = dice_qty_input.text_input
        self.dice_count_input.text = "1"
        self.dice_count_input.input_filter = "int"
        self.dice_count_input.halign = "center"
        self.dice_count_input.bind(
            text=lambda inst, val: self._normalize_dice_count_input(inst, val)
        )
        dice_qty_row.add_widget(dice_qty_input)
        self.dice_column.add_widget(dice_qty_row)

        # ───────── BOTONES DE DADOS ─────────

        self.dice_buttons_grid = GridLayout(
            cols=3, rows=2, spacing=dp(8), padding=[dp(5), dp(10)], size_hint_y=0.18
        )

        self.dice_column.add_widget(self.dice_buttons_grid)

        # ───────── CALCULADORA ─────────

        self.calculator = Calculator(display_height=dp(40), button_height=dp(36))
        self.calculator.size_hint_y = 0.26
        self.dice_column.add_widget(self.calculator)

        # ==============================
        # BOTONES DE CONTROL (CORREGIDO)
        # ==============================

        control_block = BoxLayout(
            orientation="vertical",
            spacing=dp(4),  # ↓ menos separación entre filas
            size_hint_y=None,
        )

        row_notes = GridLayout(cols=1, spacing=dp(8), size_hint_y=None, height=dp(40))
        self.btn_notes = GoldButton(text="Notas", font_size=sp(15))
        self._apply_dm_button_skin(
            self.btn_notes,
            base_rgba=(0.25, 0.19, 0.33, 0.94),
            pressed_rgba=(0.16, 0.11, 0.21, 0.98),
            glow_rgba=(0.86, 0.76, 0.98, 0.12),
            border_rgba=(0.90, 0.82, 0.98, 0.20),
        )
        row_notes.add_widget(self.btn_notes)

        # Fila 1
        row_top = GridLayout(cols=2, spacing=dp(8), size_hint_y=None, height=dp(40))

        self.btn_save = GoldButton(text="Guardar", font_size=sp(15))
        self.btn_load = GoldButton(text="Cargar", font_size=sp(15))
        self._apply_dm_button_skin(
            self.btn_save,
            base_rgba=(0.52, 0.18, 0.26, 0.94),
            pressed_rgba=(0.32, 0.10, 0.15, 0.98),
            glow_rgba=(0.98, 0.68, 0.72, 0.12),
            border_rgba=(0.98, 0.82, 0.84, 0.20),
        )
        self._apply_dm_button_skin(
            self.btn_load,
            base_rgba=(0.28, 0.20, 0.35, 0.94),
            pressed_rgba=(0.18, 0.12, 0.22, 0.98),
            glow_rgba=(0.90, 0.80, 0.98, 0.12),
            border_rgba=(0.94, 0.88, 0.98, 0.18),
        )

        row_top.add_widget(self.btn_save)
        row_top.add_widget(self.btn_load)

        # Fila 2
        row_bottom = GridLayout(cols=2, spacing=dp(4), size_hint_y=None, height=dp(40))
        self.btn_menu = GoldButton(text="Menú", font_size=sp(16))
        self.btn_exit = GoldButton(text="Salir", font_size=sp(15))
        self._apply_dm_button_skin(
            self.btn_menu,
            base_rgba=(0.24, 0.21, 0.31, 0.94),
            pressed_rgba=(0.14, 0.12, 0.20, 0.98),
            glow_rgba=(0.82, 0.82, 0.98, 0.10),
            border_rgba=(0.88, 0.88, 0.98, 0.18),
        )
        self._apply_dm_button_skin(
            self.btn_exit,
            base_rgba=(0.46, 0.16, 0.20, 0.94),
            pressed_rgba=(0.28, 0.08, 0.10, 0.98),
            glow_rgba=(0.96, 0.62, 0.64, 0.10),
            border_rgba=(0.98, 0.78, 0.80, 0.18),
        )
        row_bottom.add_widget(self.btn_menu)
        row_bottom.add_widget(self.btn_exit)

        control_block.add_widget(row_notes)
        control_block.add_widget(row_top)
        control_block.add_widget(row_bottom)

        # ðŸ”¥ ALTURA AUTOMÃTICA SEGÃšN CONTENIDO
        control_block.bind(minimum_height=control_block.setter("height"))

        self.dice_column.add_widget(control_block)

        self.bind_control_buttons()

        # TIPOS DE DADOS #

        dice_types = [4, 6, 8, 10, 12, 20]

        for sides in dice_types:

            btn = GoldButton(  # usa tu botón personalizado
                text=f"d{sides}",
                size_hint_y=None,
                height=dp(45),
                background_color=get_color_from_hex("#8b1e2d"),  # mismo rojo hojas
            )
            btn.disable_btn_sound = True
            self._apply_dm_button_skin(
                btn,
                base_rgba=(0.38, 0.18, 0.42, 0.96),
                pressed_rgba=(0.21, 0.10, 0.24, 0.98),
                glow_rgba=(0.90, 0.78, 1.0, 0.14),
                border_rgba=(0.92, 0.84, 1.0, 0.22),
            )

            btn.bind(on_release=partial(self.roll_dice, sides))

            self.dice_buttons_grid.add_widget(btn)
        self.right_block.add_widget(self.dice_column)

        # ====================================================
        # ENSAMBLAJE
        # ====================================================

        root.add_widget(self.left_block)
        root.add_widget(self.center_block)
        root.add_widget(self.right_block)
        self._main_root = root

        self._main_stack = FloatLayout()
        self._main_stack.add_widget(root)
        self.sheet_windows_layer = FloatLayout(size_hint=(1, 1))
        self._main_stack.add_widget(self.sheet_windows_layer)
        self._build_dm_tooltip()
        self._build_dm_excel_buttons()
        self._build_side_tab()
        self.add_widget(self._main_stack)
        self.load_system("DungeonCraft")

    def _clear_sheet_workspace(self):
        self.sheet_windows_layer.clear_widgets()
        self._sheet_window_state.clear()
        self._sheet_panel_state.clear()
        self._sheet_cards.clear()
        if hasattr(self, "sheet_cards_grid"):
            self.sheet_cards_grid.clear_widgets()

    def _render_sheet_board_hint(self, text=None):
        if not hasattr(self, "sheet_cards_grid"):
            return
        self.sheet_cards_grid.clear_widgets()
        hint = Label(
            text=text or "No hay fichas creadas. Usa 'Crear ficha' para crear una.",
            font_name="MonSemiBold",
            color=(1, 1, 1, 0.8),
            halign="center",
            valign="middle",
            size_hint_y=None,
            height=dp(60),
        )
        hint.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        self.sheet_cards_grid.add_widget(hint)

    def _default_sheet_card_image(self):
        return self._resolve_asset(os.path.join("assets", "images", "bruto.png"))

    def _is_image_path(self, path):
        if not path:
            return False
        ext = os.path.splitext(str(path))[1].lower()
        return ext in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}

    def _refresh_sheet_cards_placeholder(self):
        if not self._sheet_cards:
            self._render_sheet_board_hint()

    def _sheet_card_entry_for_sheet(self, sheet):
        for entry in self._sheet_cards.values():
            if entry.get("sheet") is sheet:
                return entry
        return None

    def _sheet_visible_class(self, sheet):
        if sheet is None or not hasattr(sheet, "get_class_value"):
            return ""
        try:
            return str(sheet.get_class_value() or "").strip()
        except Exception:
            return ""

    def _open_sheet_card(self, card_id):
        entry = self._sheet_cards.get(card_id)
        if not entry:
            return
        sheet = entry.get("sheet")
        if not sheet:
            return
        key = id(sheet)
        if key in self._sheet_panel_state:
            self._bring_sheet_panel_to_front(key)
            return
        self._create_sheet_panel(sheet, entry.get("panel"))

    def _open_sheet_card_menu(self, card_id):
        entry = self._sheet_cards.get(card_id)
        if not entry:
            return
        layout = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        name_lbl = Label(
            text=entry.get("name", "Ficha"),
            font_name="MonBold",
            halign="center",
            valign="middle",
            size_hint_y=None,
            height=dp(36),
        )
        name_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        layout.add_widget(name_lbl)
        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        btn_open = GoldButton(text="Abrir")
        btn_edit = GoldButton(text="Modificar")
        btn_cancel = GoldButton(text="Cancelar")
        row.add_widget(btn_open)
        row.add_widget(btn_edit)
        row.add_widget(btn_cancel)
        layout.add_widget(row)
        popup = StyledPopup(
            title="Ficha",
            content=layout,
            size_hint=(None, None),
            size=(dp(420), dp(180)),
            auto_dismiss=False,
        )
        btn_open.bind(on_release=lambda _x: (popup.dismiss(), self._open_sheet_card(card_id)))
        btn_edit.bind(on_release=lambda _x: (popup.dismiss(), self._open_sheet_creation_popup(entry)))
        btn_cancel.bind(on_release=popup.dismiss)
        popup.open()

    def _add_sheet_card(self, sheet, title, image_path=None, panel_data=None):
        if not hasattr(self, "sheet_cards_grid"):
            return
        if not self._sheet_cards:
            self.sheet_cards_grid.clear_widgets()
        image_source = image_path or self._default_sheet_card_image()
        image_source = self._resolve_asset(image_source)
        card = SheetCard(
            title=title,
            image_source=image_source,
            subtitle=self._sheet_visible_class(sheet),
        )
        card_id = id(sheet)
        card.bind(on_release=lambda _x, cid=card_id: self._open_sheet_card_menu(cid))
        self.sheet_cards_grid.add_widget(card)
        self._sheet_cards[card_id] = {
            "id": card_id,
            "sheet": sheet,
            "card": card,
            "name": title,
            "image_path": image_source,
            "panel": panel_data or {},
            "system": getattr(self, "current_system", "DungeonCraft"),
            "order": len(self._sheet_cards),
        }

    def _open_image_picker_popup(self, on_pick):
        if askopenfilename and Tk:
            root = None
            try:
                root = Tk()
                root.withdraw()
                path = askopenfilename(
                    title="Seleccionar imagen",
                    initialdir=os.path.join(os.getcwd(), "assets", "images"),
                    filetypes=[
                        ("Imágenes", "*.png *.jpg *.jpeg *.webp *.bmp"),
                        ("Todos los archivos", "*.*"),
                    ],
                )
                if path:
                    on_pick(path)
                return
            except Exception as exc:
                content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
                content.add_widget(Label(text=f"No se pudo abrir el selector de imagen.\n{exc}", font_name="MonSemiBold"))
                btn_close = GoldButton(text="Cerrar", size_hint_y=None, height=dp(40))
                content.add_widget(btn_close)
                popup = StyledPopup(
                    title="Selector no disponible",
                    content=content,
                    size_hint=(None, None),
                    size=(dp(420), dp(190)),
                    auto_dismiss=False,
                )
                btn_close.bind(on_release=popup.dismiss)
                popup.open()
                return
            finally:
                try:
                    if root is not None:
                        root.destroy()
                except Exception:
                    pass

        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        content.add_widget(Label(text="El selector de imágenes no está disponible en esta compilación.", font_name="MonSemiBold"))
        btn_close = GoldButton(text="Cerrar", size_hint_y=None, height=dp(40))
        content.add_widget(btn_close)
        popup = StyledPopup(
            title="Selector no disponible",
            content=content,
            size_hint=(None, None),
            size=(dp(420), dp(170)),
            auto_dismiss=False,
        )
        btn_close.bind(on_release=popup.dismiss)
        popup.open()

    def _open_sheet_creation_popup(self, entry=None):
        layout = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        name_input = RoundedTextInput(hint_text="Nombre de la ficha")
        name_input.size_hint_y = None
        name_input.height = dp(42)
        layout.add_widget(name_input)
        class_input = RoundedTextInput(hint_text="Clase (opcional)")
        class_input.size_hint_y = None
        class_input.height = dp(42)
        layout.add_widget(class_input)

        preview = Image(
            source=self._default_sheet_card_image(),
            size_hint_y=None,
            height=dp(180),
            allow_stretch=True,
            keep_ratio=True,
        )
        layout.add_widget(preview)
        selected = {"path": self._default_sheet_card_image()}

        btn_pick = GoldButton(text="Elegir imagen", size_hint_y=None, height=dp(40))
        layout.add_widget(btn_pick)

        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        btn_create = GoldButton(text="Crear")
        btn_cancel = GoldButton(text="Cancelar")
        row.add_widget(btn_create)
        row.add_widget(btn_cancel)
        layout.add_widget(row)

        popup = StyledPopup(
            title="Modificar ficha" if entry else "Nueva ficha",
            content=layout,
            size_hint=(None, None),
            size=(dp(480), dp(470)),
            auto_dismiss=False,
        )

        if entry:
            name_input.text_input.text = entry.get("name", "")
            selected["path"] = entry.get("image_path", self._default_sheet_card_image())
            preview.source = self._resolve_asset(selected["path"])
            preview.reload()
            sheet = entry.get("sheet")
            if sheet is not None and hasattr(sheet, "get_class_value"):
                try:
                    class_input.text_input.text = str(sheet.get_class_value() or "")
                except Exception:
                    pass

        def set_image(path):
            if path and self._is_image_path(path):
                selected["path"] = path
            else:
                selected["path"] = self._default_sheet_card_image()
            preview.source = self._resolve_asset(selected["path"])
            preview.reload()

        def on_drop_file(_window, file_path, *_args):
            try:
                decoded = file_path.decode("utf-8") if isinstance(file_path, (bytes, bytearray)) else str(file_path)
            except Exception:
                decoded = str(file_path)
            decoded = decoded.strip().strip('"')
            if self._is_image_path(decoded):
                set_image(decoded)
                return True
            return False

        try:
            Window.bind(on_drop_file=on_drop_file)
        except Exception:
            on_drop_file = None

        def do_create(_instance):
            title = name_input.text_input.text.strip() or f"Ficha {len(self._sheet_cards) + 1}"
            class_value = class_input.text_input.text.strip()
            if entry:
                sheet = entry.get("sheet")
                if sheet is not None and hasattr(sheet, "set_class_value"):
                    try:
                        sheet.set_class_value(class_value)
                    except Exception:
                        pass
                entry["name"] = title
                entry["image_path"] = selected.get("path")
                card = entry.get("card")
                if card is not None:
                    card.title_label.text = title
                    card.subtitle_label.text = class_value
                    card.preview.source = self._resolve_asset(selected.get("path"))
                    card.preview.reload()
                open_panel = self._sheet_panel_state.get(id(sheet))
                if isinstance(open_panel, dict):
                    title_lbl = open_panel.get("title")
                    if title_lbl is not None:
                        title_lbl.text = self._sheet_panel_title(sheet)
            else:
                sheet_class = SYSTEM_SHEETS.get(getattr(self, "current_system", "DungeonCraft"))
                if not sheet_class:
                    return
                sheet = sheet_class(character=None)
                if hasattr(sheet, "set_class_value"):
                    try:
                        sheet.set_class_value(class_value)
                    except Exception:
                        pass
                self._add_sheet_card(sheet, title, selected.get("path"))
            popup.dismiss()

        def cleanup(*_args):
            if on_drop_file:
                try:
                    Window.unbind(on_drop_file=on_drop_file)
                except Exception:
                    pass

        btn_pick.bind(on_release=lambda _x: self._open_image_picker_popup(set_image))
        btn_create.bind(on_release=do_create)
        btn_cancel.bind(on_release=popup.dismiss)
        popup.bind(on_dismiss=cleanup)
        popup.open()

    def _resolve_asset(self, relative_path):
        found = resource_find(relative_path)
        if found:
            return found
        name = os.path.basename(relative_path)
        found_name = resource_find(name)
        return found_name or relative_path

    def _apply_dm_panel_skin(self, widget, base_rgba=(0.12, 0.09, 0.15, 0.94), inner_rgba=(0.34, 0.25, 0.37, 0.18), border_rgba=(0.62, 0.54, 0.74, 0.34), radius=dp(18), inset=dp(4), shadow=dp(4)):
        with widget.canvas.before:
            widget._dm_shadow_color = Color(0, 0, 0, 0.28)
            widget._dm_shadow_rect = RoundedRectangle(radius=[radius + dp(2)])
            widget._dm_skin_color = Color(*base_rgba)
            widget._dm_skin_rect = RoundedRectangle(radius=[radius])
            widget._dm_inner_color = Color(*inner_rgba)
            widget._dm_inner_rect = RoundedRectangle(radius=[max(dp(8), radius - dp(6))])
        with widget.canvas.after:
            widget._dm_border_color = Color(*border_rgba)
            widget._dm_border_line = Line(width=1.25, rounded_rectangle=(0, 0, 0, 0, radius))

        def _update_skin(*_args):
            x, y = widget.pos
            w, h = widget.size
            widget._dm_shadow_rect.pos = (x + shadow * 0.25, y - shadow)
            widget._dm_shadow_rect.size = (w, h + shadow)
            widget._dm_skin_rect.pos = (x, y)
            widget._dm_skin_rect.size = (w, h)
            widget._dm_inner_rect.pos = (x + inset, y + inset)
            widget._dm_inner_rect.size = (max(0, w - inset * 2), max(0, h - inset * 2))
            widget._dm_border_line.rounded_rectangle = (x, y, w, h, radius)

        widget.bind(pos=_update_skin, size=_update_skin)
        _update_skin()

    def _apply_dm_title_skin(self, widget, fill_rgba=(0.26, 0.20, 0.30, 0.88), glow_rgba=(0.72, 0.62, 0.86, 0.18), border_rgba=(0.80, 0.73, 0.92, 0.28)):
        if hasattr(widget, "bg_color_instruction"):
            widget.bg_color_instruction.rgba = fill_rgba
        if hasattr(widget, "label"):
            widget.label.color = (0.95, 0.92, 0.97, 1)
        with widget.canvas.before:
            widget._dm_title_glow = Color(*glow_rgba)
            widget._dm_title_glow_rect = RoundedRectangle(radius=[dp(16)])
        with widget.canvas.after:
            widget._dm_title_border = Color(*border_rgba)
            widget._dm_title_border_line = Line(width=1.1, rounded_rectangle=(0, 0, 0, 0, dp(14)))

        def _update_title(*_args):
            x, y = widget.pos
            w, h = widget.size
            widget._dm_title_glow_rect.pos = (x + dp(2), y + dp(2))
            widget._dm_title_glow_rect.size = (max(0, w - dp(4)), max(0, h - dp(4)))
            widget._dm_title_border_line.rounded_rectangle = (x + dp(1), y + dp(1), max(0, w - dp(2)), max(0, h - dp(2)), dp(14))

        widget.bind(pos=_update_title, size=_update_title)
        _update_title()

    def _apply_dm_title_icon(self, widget, relative_icon_path):
        icon_source = self._resolve_asset(os.path.join("assets", "images", relative_icon_path))
        if not icon_source or not os.path.exists(icon_source):
            return
        if getattr(widget, "_dm_title_icon_applied", False):
            return
        widget._dm_title_icon_applied = True
        widget.orientation = "horizontal"
        widget.spacing = dp(8)
        widget.padding = (dp(12), dp(3), dp(12), dp(3))
        label = widget.label
        widget.clear_widgets()
        icon = Image(
            source=icon_source,
            size_hint=(None, 1),
            width=dp(24),
            allow_stretch=True,
            keep_ratio=True,
            opacity=0.96,
        )
        label.halign = "left"
        label.valign = "middle"
        label.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
        widget.add_widget(icon)
        widget.add_widget(label)
        widget._dm_title_icon = icon

    def _build_dm_tooltip(self):
        self._dm_tooltip = Label(
            text="",
            size_hint=(None, None),
            opacity=0,
            markup=True,
            font_name="MonSemiBold",
            font_size=sp(12),
            color=(0.98, 0.95, 0.90, 1),
            halign="left",
            valign="middle",
            padding=(dp(8), dp(6)),
        )
        with self._dm_tooltip.canvas.before:
            Color(0.10, 0.07, 0.08, 0.94)
            self._dm_tooltip_rect = RoundedRectangle(
                pos=self._dm_tooltip.pos,
                size=self._dm_tooltip.size,
                radius=[dp(8)],
            )
        self._dm_tooltip.bind(pos=lambda inst, _: setattr(self._dm_tooltip_rect, "pos", inst.pos))
        self._dm_tooltip.bind(size=lambda inst, _: setattr(self._dm_tooltip_rect, "size", inst.size))
        self._main_stack.add_widget(self._dm_tooltip)

    def _make_dm_excel_button(self, icon_name, callback, tooltip_text):
        icon_source = self._resolve_asset(os.path.join("assets", "images", icon_name))
        button = KivyButton(
            size_hint=(None, None),
            size=(dp(34), dp(34)),
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0),
            border=(0, 0, 0, 0),
        )
        with button.canvas.before:
            button._shadow_color = Color(0, 0, 0, 0.28)
            button._shadow_rect = RoundedRectangle(radius=[dp(10)])
            button._fill_color = Color(0.22, 0.16, 0.14, 0.88)
            button._fill_rect = RoundedRectangle(radius=[dp(10)])
            button._glow_color = Color(1.0, 0.84, 0.58, 0.12)
            button._glow_rect = RoundedRectangle(radius=[dp(9)])
        with button.canvas.after:
            button._border_color = Color(0.96, 0.82, 0.62, 0.28)
            button._border_line = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(10)))
            button._icon_color = Color(1, 1, 1, 0.98)
            button._icon_rect = Rectangle(source=icon_source, pos=(0, 0), size=(0, 0))

        def _update_btn(*_args):
            x, y = button.pos
            w, h = button.size
            pressed = button.state == "down"
            offset = dp(1) if pressed else 0
            button._shadow_rect.pos = (x, y - dp(3))
            button._shadow_rect.size = (w, h + dp(3))
            button._fill_rect.pos = (x, y - offset)
            button._fill_rect.size = (w, h)
            button._fill_color.rgba = (0.18, 0.12, 0.10, 0.94) if pressed else (0.22, 0.16, 0.14, 0.88)
            button._glow_rect.pos = (x + dp(2), y + dp(2) - offset)
            button._glow_rect.size = (max(0, w - dp(4)), max(0, h - dp(4)))
            button._glow_color.rgba = (1.0, 0.84, 0.58, 0.18 if pressed else 0.12)
            button._border_line.rounded_rectangle = (x, y - offset, w, h, dp(10))
            icon_size = min(dp(22), max(dp(14), min(w, h) - dp(10)))
            button._icon_rect.size = (icon_size, icon_size)
            button._icon_rect.pos = (
                x + (w - icon_size) / 2,
                y - offset + (h - icon_size) / 2,
            )

        button.bind(pos=_update_btn, size=_update_btn, state=_update_btn)
        _update_btn()
        button.bind(on_release=callback)
        self._set_dm_tooltip_for_button(button, tooltip_text)
        return button

    def _build_dm_excel_buttons(self):
        self.btn_edit_forge_excel = self._make_dm_excel_button(
            "hammer.png",
            lambda *_: self._open_excel_sheet("Objetos.xlsx", "Propiedades"),
            "Modificar Excel de objetos",
        )
        self.btn_edit_loot_excel = self._make_dm_excel_button(
            "woodchest.png",
            lambda *_: self._open_excel_sheet("loot_enemigos.xlsx", "Loot"),
            "Modificar Excel de botín",
        )
        self._dm_excel_buttons = [self.btn_edit_forge_excel, self.btn_edit_loot_excel]
        for btn in self._dm_excel_buttons:
            self._main_stack.add_widget(btn)
        self.bind(size=self._update_dm_excel_buttons, pos=self._update_dm_excel_buttons)
        self.left_block.bind(pos=self._update_dm_excel_buttons, size=self._update_dm_excel_buttons)
        Clock.schedule_once(self._update_dm_excel_buttons, 0)

    def _update_dm_excel_buttons(self, *_args):
        buttons = getattr(self, "_dm_excel_buttons", None) or []
        if len(buttons) < 2 or not hasattr(self, "left_block"):
            return
        gutter_right = self.left_block.x - dp(6)
        button_w = buttons[0].width
        button_h = buttons[0].height
        x = max(dp(8), gutter_right - button_w)
        base_y = max(dp(14), self.y + dp(14))
        spacing = dp(8)
        buttons[1].pos = (x, base_y)
        buttons[0].pos = (x, base_y + button_h + spacing)

    def _set_dm_tooltip_for_button(self, button, description):
        button._dm_tooltip_description = description
        if button not in self._dm_hover_buttons:
            self._dm_hover_buttons.append(button)

    def _show_dm_tooltip_for_button(self, button, pos):
        tooltip = getattr(self, "_dm_tooltip", None)
        if not tooltip:
            return
        description = getattr(button, "_dm_tooltip_description", "") or ""
        if not description:
            tooltip.opacity = 0
            return
        tooltip.text = description
        tooltip.text_size = (dp(210), None)
        tooltip.texture_update()
        tooltip.size = (
            min(max(tooltip.texture_size[0] + dp(18), dp(160)), dp(240)),
            tooltip.texture_size[1] + dp(14),
        )
        px, py = pos
        tooltip.pos = (
            min(px + dp(14), Window.width - tooltip.width - dp(8)),
            min(py + dp(14), Window.height - tooltip.height - dp(8)),
        )
        tooltip.opacity = 1

    def _hide_dm_tooltip(self):
        tooltip = getattr(self, "_dm_tooltip", None)
        if tooltip:
            tooltip.opacity = 0

    def _on_dm_mouse_pos(self, _window, pos):
        hovered_button = None
        for button in list(getattr(self, "_dm_hover_buttons", [])):
            if button and button.get_root_window() and button.collide_point(*button.to_widget(*pos)):
                hovered_button = button
                break
        if hovered_button is not None:
            self._show_dm_tooltip_for_button(hovered_button, pos)
        else:
            self._hide_dm_tooltip()

    def _open_excel_sheet(self, workbook_name, sheet_name=None):
        workbook_path = self._resolve_asset(os.path.join("data", workbook_name))
        workbook_path = os.path.abspath(workbook_path)
        if not os.path.exists(workbook_path):
            return
        if os.name == "nt" and sheet_name:
            escaped_path = workbook_path.replace("'", "''")
            escaped_sheet = str(sheet_name).replace("'", "''")
            ps_script = (
                "$excel = New-Object -ComObject Excel.Application; "
                "$excel.Visible = $true; "
                f"$wb = $excel.Workbooks.Open('{escaped_path}'); "
                f"try {{ $wb.Worksheets.Item('{escaped_sheet}').Activate() }} catch {{ }}"
            )
            try:
                subprocess.Popen(
                    ["powershell", "-NoProfile", "-Command", ps_script],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return
            except Exception:
                pass
        try:
            os.startfile(workbook_path)
        except Exception:
            pass

    def _apply_dm_input_skin(self, widget):
        widget.bg_color.rgba = (0.14, 0.11, 0.17, 0.96)
        widget.text_input.foreground_color = (0.92, 0.90, 0.95, 1)
        widget.text_input.hint_text_color = (0.72, 0.68, 0.76, 0.88)
        with widget.canvas.after:
            widget._dm_input_border_color = Color(0.64, 0.56, 0.78, 0.22)
            widget._dm_input_border = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(12)))

        def _update_input(*_args):
            x, y = widget.pos
            w, h = widget.size
            widget._dm_input_border.rounded_rectangle = (x, y, w, h, dp(12))

        widget.bind(pos=_update_input, size=_update_input)
        _update_input()

    def _apply_dm_button_skin(self, button, base_rgba=(0.18, 0.46, 0.41, 0.96), pressed_rgba=(0.10, 0.29, 0.26, 0.98), glow_rgba=(0.68, 0.96, 0.90, 0.16), border_rgba=(0.82, 0.97, 0.93, 0.25), text_rgba=(0.96, 0.97, 0.98, 1)):
        button.background_normal = ""
        button.background_down = ""
        button.background_color = (0, 0, 0, 0)
        button.color = text_rgba
        with button.canvas.before:
            button._dm_btn_shadow_color = Color(0, 0, 0, 0.24)
            button._dm_btn_shadow = RoundedRectangle(radius=[dp(14)])
            button._dm_btn_fill_color = Color(*base_rgba)
            button._dm_btn_fill = RoundedRectangle(radius=[dp(14)])
            button._dm_btn_glow_color = Color(*glow_rgba)
            button._dm_btn_glow = RoundedRectangle(radius=[dp(12)])
        with button.canvas.after:
            button._dm_btn_border_color = Color(*border_rgba)
            button._dm_btn_border = Line(width=1.1, rounded_rectangle=(0, 0, 0, 0, dp(14)))

        def _update_btn(*_args):
            x, y = button.pos
            w, h = button.size
            pressed = getattr(button, "state", "normal") == "down"
            offset = dp(1.5) if pressed else 0
            button._dm_btn_shadow.pos = (x, y - dp(3))
            button._dm_btn_shadow.size = (w, h + dp(3))
            button._dm_btn_fill.pos = (x, y - offset)
            button._dm_btn_fill.size = (w, h)
            button._dm_btn_fill_color.rgba = pressed_rgba if pressed else base_rgba
            button._dm_btn_glow.pos = (x + dp(3), y + dp(3) - offset)
            button._dm_btn_glow.size = (max(0, w - dp(6)), max(0, h * 0.45))
            button._dm_btn_glow_color.rgba = (glow_rgba[0], glow_rgba[1], glow_rgba[2], 0.10 if pressed else glow_rgba[3])
            button._dm_btn_border.rounded_rectangle = (x, y - offset, w, h, dp(14))

        button.bind(pos=_update_btn, size=_update_btn, state=_update_btn)
        _update_btn()

    def update_root_bg(self, *args):
        """
        Mantiene el fondo ajustado al tamaño del layout raíz.
        """
        if hasattr(self, "_main_root"):
            self.bg.pos = self._main_root.pos
            self.bg.size = self._main_root.size
            if hasattr(self, "bg_overlay"):
                self.bg_overlay.pos = self._main_root.pos
                self.bg_overlay.size = self._main_root.size

    def on_object_change(self, instance, value):
        """
        Establece las opciones para vincular el cuadro de texto del buscador
        con la lista desplegable
        """
        if value == "":
            self.dropdown_objects.dismiss()
            return

        filtradas = [op for op in self.opciones_objetos if value.lower() in op.lower()]

        if not filtradas:
            self.dropdown_objects.dismiss()
            return

        # 🔥 Actualizamos siempre el contenido
        self.dropdown_objects.update_options(filtradas)

        # 🔥 SOLO abrimos si NO está abierto
        if not self.dropdown_objects.attach_to:
            self.dropdown_objects.open(self.search_object_input.text_input)

    def on_select_object(self, instance, value):
        self.search_object_input.text_input.text = value
        self.dropdown_objects.dismiss()

    def on_criature_change(self, instance, value):
        """
        Establece las opciones para vincular el cuadro de texto del buscador
        con la lista desplegable
        """
        if value == "":
            self.dropdown_criatures.dismiss()
            return

        filtradas = self.loot_system.filtrar_criaturas(value)

        if not filtradas:
            self.dropdown_criatures.dismiss()
            return

        # 🔥 Actualizamos siempre el contenido
        self.dropdown_criatures.update_options(filtradas)

        # 🔥 SOLO abrimos si NO está abierto
        if not self.dropdown_criatures.attach_to:
            self.dropdown_criatures.open(self.search_criature_input.text_input)

    def on_select_criature(self, instance, value):
        self.search_criature_input.text_input.text = value
        self.dropdown_criatures.dismiss()

    def on_rarity_change(self, instance, value):
        """
        Establece las opciones para vincular el cuadro de texto del buscador
        con la lista desplegable
        """
        if value == "":
            self.dropdown_rarity.dismiss()
            return

        filtradas = [op for op in self.opciones_rarezas if value.lower() in op.lower()]

        if not filtradas:
            self.dropdown_rarity.dismiss()
            return

        # 🔥 Actualizamos siempre el contenido
        self.dropdown_rarity.update_options(filtradas)

        # 🔥 SOLO abrimos si NO está abierto
        if not self.dropdown_rarity.attach_to:
            self.dropdown_rarity.open(self.search_rarity_input.text_input)

    def on_select_rarity(self, instance, value):
        self.search_rarity_input.text_input.text = value
        self.dropdown_rarity.dismiss()

    def _register_sheet_for_equip(self, sheet):
        if getattr(sheet, "_equip_touch_bound", False):
            return
        sheet.bind(on_touch_down=self.on_sheet_touch_down)
        if isinstance(sheet, DungeonCraftSheet):
            sheet.btn_arma.bind(
                on_release=lambda _x, s=sheet: self._open_dungeon_sheet_window(s, "arma")
            )
            sheet.btn_hechizos.bind(
                on_release=lambda _x, s=sheet: self._open_dungeon_sheet_window(s, "hechizos")
            )
            sheet.btn_habilidades.bind(
                on_release=lambda _x, s=sheet: self._open_dungeon_sheet_window(s, "habilidades")
            )
        sheet._equip_touch_bound = True

    def load_system(self, system_name):

        self.current_system = system_name

        # Cambiar título
        self.btn_system.text = f"{system_name} ▼"

        self._clear_sheet_workspace()
        self._render_sheet_board_hint()

        # Obtener clase del sistema
        sheet_class = SYSTEM_SHEETS.get(system_name)

        if sheet_class:
            return
        else:
            print(f"Sistema no registrado: {system_name}")

    def add_sheet(self, instance):

        if not hasattr(self, "current_system"):
            print("No hay sistema cargado.")
            return

        sheet_class = SYSTEM_SHEETS.get(self.current_system)

        if not sheet_class:
            print("Sistema no registrado.")
            return

        # Aquí luego pasaremos personaje real
        self._open_sheet_creation_popup()

    def on_system_selected(self, instance, system_name):
        self.load_system(system_name)

    def _normalize_dice_count_input(self, instance, value):
        text = "".join(ch for ch in str(value or "") if ch.isdigit())[:2]
        if text != value:
            instance.text = text
            return
        if not text:
            return
        n = max(1, min(10, int(text)))
        if str(n) != text:
            instance.text = str(n)

    def _get_dice_count(self):
        try:
            n = int(str(self.dice_count_input.text or "1"))
        except Exception:
            n = 1
        return max(1, min(10, n))

    def _dice_color(self, color_value, dice_max):
        if isinstance(color_value, int) and color_value == dice_max:
            return (1, 0.8, 0.2, 1)
        if isinstance(color_value, int) and color_value == 1:
            return (1, 0.2, 0.2, 1)
        if isinstance(color_value, int) and color_value > dice_max * 0.75:
            return (0.3, 1, 0.6, 1)
        return (1, 1, 1, 1)

    def _render_dice_results(self, results, animate=True):
        self.dice_results_grid.clear_widgets()
        count = len(results)
        if count <= 1:
            cols = 1
        elif count <= 4:
            cols = 2
        elif count <= 9:
            cols = 3
        else:
            cols = 4
        self.dice_results_grid.cols = cols

        joined = []
        for display_value, color_value, dice_max in results:
            joined.append(str(display_value))
            base_size = sp(26 if count <= 2 else 22 if count <= 4 else 18)
            lbl = Label(
                text=str(display_value),
                font_name="MonExtraBold",
                font_size=base_size,
                color=self._dice_color(color_value, dice_max),
                halign="center",
                valign="middle",
                opacity=0 if animate else 1,
            )
            lbl.bind(size=lambda i, v: setattr(i, "text_size", v))
            self.dice_results_grid.add_widget(lbl)
            if animate:
                (Animation(opacity=1, duration=0.15) & (Animation(font_size=base_size + 6, duration=0.08) + Animation(font_size=base_size, duration=0.1))).start(lbl)

        self._last_dice_result_text = ", ".join(joined) if joined else "-"

    def roll_dice(self, sides, *args):
        app = App.get_running_app()

        if app and getattr(app, "dice_sound", None):
            app.dice_sound.stop()
            app.dice_sound.play()

        count = self._get_dice_count()
        results = []
        for _ in range(count):
            if sides == 10:
                units = random.randint(0, 9)
                tens = random.randint(0, 9) * 10
                tens_txt = "00" if tens == 0 else str(tens)
                pct_value = 100 if (units == 0 and tens == 0) else units + tens
                results.append((f"{units} | {tens_txt}", pct_value, 100))
            else:
                value = random.randint(1, sides)
                results.append((value, value, sides))
        self._render_dice_results(results, animate=True)

    def update_calc_bg(self, instance, *args):
        self.calc_bg.pos = instance.pos
        self.calc_bg.size = instance.size

    def calc_input(self, value):

        if value == "C":
            self.current_expression = ""
            self.operation_display.text = ""
            self.result_display.text = "0"
            return

        self.current_expression += value
        self.operation_display.text = self.current_expression

        try:
            result = eval(self.current_expression)
            self.result_display.text = str(result)
        except:
            self.result_display.text = "?"

    def bind_control_buttons(self):

        self.btn_menu.bind(on_release=self.go_to_menu)
        self.btn_notes.bind(on_release=lambda x: self.open_notes_window())
        self.btn_save.bind(on_release=lambda x: self.save_game())
        self.btn_load.bind(on_release=lambda x: self.load_game())
        self.btn_exit.bind(on_release=self.confirm_exit)

    def _build_side_tab(self):
        self._side_tab_overlay = FloatLayout(size_hint=(1, 1))
        self._main_stack.add_widget(self._side_tab_overlay)

        self._side_tab_scrim = KivyButton(
            text="",
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0),
            size_hint=(None, None),
            size=(0, 0),
            pos=(-10000, -10000),
            opacity=0,
            disabled=True,
        )
        self._side_tab_scrim.bind(on_release=lambda _x: self.close_side_tab())
        self._side_tab_overlay.add_widget(self._side_tab_scrim)

        self._side_tab_panel = BoxLayout(
            orientation="vertical",
            spacing=dp(6),
            padding=dp(8),
            size_hint=(None, None),
            width=self._side_tab_panel_w,
            height=dp(346),
            pos=(-self._side_tab_panel_w, 0),
        )
        self._apply_dm_panel_skin(
            self._side_tab_panel,
            base_rgba=(0.12, 0.10, 0.16, 0.86),
            inner_rgba=(0.86, 0.76, 0.98, 0.05),
            border_rgba=(0.88, 0.82, 0.98, 0.20),
            radius=dp(16),
            inset=dp(4),
        )

        self.btn_session = GoldButton(text="Partida", font_size=sp(15))
        self._apply_dm_button_skin(
            self.btn_session,
            base_rgba=(0.24, 0.18, 0.30, 0.94),
            pressed_rgba=(0.14, 0.11, 0.20, 0.98),
            glow_rgba=(0.82, 0.78, 0.98, 0.10),
            border_rgba=(0.88, 0.84, 0.98, 0.18),
        )
        self.btn_session.bind(on_release=lambda x: self.go_to_session())

        for btn in (self.btn_system, self.btn_notes, self.btn_save, self.btn_load, self.btn_session, self.btn_menu, self.btn_exit):
            if btn.parent:
                btn.parent.remove_widget(btn)
            btn.size_hint_y = None
            btn.height = dp(40)
            self._side_tab_panel.add_widget(btn)

        for child in list(self.right_block.children):
            if isinstance(child, BoxLayout):
                grids = [w for w in child.children if isinstance(w, GridLayout)]
                if len(grids) >= 3:
                    self.right_block.remove_widget(child)
                    break

        self._side_tab_overlay.add_widget(self._side_tab_panel)

        self._side_tab_handle = GoldButton(
            text="≡",
            size_hint=(None, None),
            size=(dp(46), dp(46)),
            pos=(dp(10), max(dp(16), self.height - dp(120))),
            font_size=sp(16),
        )
        self._apply_dm_button_skin(
            self._side_tab_handle,
            base_rgba=(0.23, 0.20, 0.30, 0.92),
            pressed_rgba=(0.14, 0.12, 0.19, 0.98),
            glow_rgba=(0.88, 0.78, 0.98, 0.12),
            border_rgba=(0.92, 0.86, 0.98, 0.20),
        )
        self._side_tab_handle.bind(on_release=lambda _x: self.toggle_side_tab())
        self._side_tab_overlay.add_widget(self._side_tab_handle)

        self.bind(size=lambda *_: self._update_side_tab_geometry(), pos=lambda *_: self._update_side_tab_geometry())
        self._update_side_tab_geometry()

    def _update_side_tab_geometry(self):
        if not hasattr(self, "_side_tab_panel"):
            return
        panel_y = self.height - self._side_tab_panel.height - dp(10)
        panel_x = dp(10) if self._side_tab_open else -self._side_tab_panel.width
        self._side_tab_panel.pos = (panel_x, panel_y)
        self._side_tab_handle.y = max(dp(16), self.height - self._side_tab_handle.height - dp(10))
        self._side_tab_handle.x = panel_x + self._side_tab_panel.width + dp(6) if self._side_tab_open else dp(10)
        if hasattr(self, "_side_tab_scrim"):
            if self._side_tab_open:
                self._side_tab_scrim.disabled = False
                self._side_tab_scrim.opacity = 1
                self._side_tab_scrim.size = self.size
                self._side_tab_scrim.pos = self.pos
            else:
                self._side_tab_scrim.disabled = True
                self._side_tab_scrim.opacity = 0
                self._side_tab_scrim.size = (0, 0)
                self._side_tab_scrim.pos = (-10000, -10000)

    def toggle_side_tab(self):
        if self._side_tab_open:
            self.close_side_tab()
        else:
            self.open_side_tab()

    def open_side_tab(self):
        self._side_tab_open = True
        Animation.cancel_all(self._side_tab_panel, "x")
        Animation.cancel_all(self._side_tab_handle, "x")
        try:
            self._side_tab_scrim.disabled = False
            self._side_tab_scrim.opacity = 1
            self._side_tab_scrim.size = self.size
            self._side_tab_scrim.pos = self.pos
        except Exception:
            pass
        Animation(x=dp(10), duration=0.18).start(self._side_tab_panel)
        Animation(x=dp(10) + self._side_tab_panel.width + dp(6), duration=0.18).start(self._side_tab_handle)

    def close_side_tab(self):
        self._side_tab_open = False
        Animation.cancel_all(self._side_tab_panel, "x")
        Animation.cancel_all(self._side_tab_handle, "x")
        try:
            self._side_tab_scrim.disabled = True
            self._side_tab_scrim.opacity = 0
            self._side_tab_scrim.size = (0, 0)
            self._side_tab_scrim.pos = (-10000, -10000)
        except Exception:
            pass
        Animation(x=-self._side_tab_panel.width, duration=0.18).start(self._side_tab_panel)
        Animation(x=dp(10), duration=0.18).start(self._side_tab_handle)

    def _play_btn_sound(self):
        app = App.get_running_app()
        if hasattr(app, "btn_sound") and app.btn_sound:
            app.btn_sound.stop()
            app.btn_sound.play()

    def _pump_notes_window(self, _dt):
        return False

    def open_notes_window(self):
        if self._campaign_notes_window is None:
            self._campaign_notes_window = CampaignNotesWindow(play_sound_cb=self._play_btn_sound)

        opened = self._campaign_notes_window.open()
        if not opened:
            popup = StyledPopup(
                title="Notas",
                content=Label(text="No fue posible abrir la ventana de notas.", font_name="MonSemiBold"),
                size_hint=(None, None),
                size=(dp(460), dp(180)),
                auto_dismiss=True,
            )
            popup.open()
            return

    def _get_save_path(self, save_name):
        safe = "".join(c for c in save_name.strip() if c not in '<>:"/\\|?*')
        if not safe:
            safe = "partida"
        return os.path.join(self.saves_dir, f"{safe}.json")

    def _collect_text_inputs(self, widget):
        inputs = []

        def walk(w):
            if isinstance(w, TextInput):
                inputs.append(w)
            for child in reversed(getattr(w, "children", [])):
                walk(child)

        walk(widget)
        return inputs

    def _set_text_inputs(self, widget, values):
        for ti, value in zip(self._collect_text_inputs(widget), values):
            ti.text = str(value)

    def _make_scroll_label(self, text):
        label = Label(
            text=text,
            font_name="MonSemiBold",
            font_size="14sp",
            halign="left",
            valign="top",
            size_hint_y=None,
            markup=True,
        )
        label.bind(
            texture_size=lambda instance, value: setattr(instance, "height", value[1]),
            size=lambda instance, value: setattr(instance, "text_size", (value[0], None)),
        )
        return label

    def _norm(self, text):
        return "".join(c for c in str(text or "").lower().strip())

    def _spell_subelement_color(self, subelemento):
        key = str(subelemento or "").strip().lower()
        colors = {
            "celestial": "F2E8CF",
            "desierto": "FFD8A8",
            "end": "CDB4DB",
            "montaña": "B0B7C3",
            "montana": "B0B7C3",
            "naturaleza": "A7D88D",
            "nether": "F28B82",
            "oceano": "7CC7FF",
            "océano": "7CC7FF",
            "subterraneo": "C89F7A",
            "subterráneo": "C89F7A",
        }
        return colors.get(key, "E2E8F0")

    def _strip_markup(self, text):
        clean = re.sub(r"\[[^\]]+\]", "", str(text or ""))
        return clean.replace("&bl;", "[").replace("&br;", "]").strip()

    def _parse_forge_result_item(self, raw_text):
        raw = str(raw_text or "")
        lines = [self._strip_markup(line) for line in raw.splitlines()]
        lines = [ln for ln in lines if ln.strip()]
        header = lines[0] if lines else "Objeto"
        name = header
        rarity = "N/A"
        damage = ""
        for rare in ("Comun", "Raro", "Épico", "Legendario"):
            if rare.lower() in header.lower():
                rarity = rare
                break
        if " - " in header:
            left, right = header.split(" - ", 1)
            name = left.strip()
            if rarity == "N/A":
                rarity = right.split("Daño:")[0].strip() or "N/A"
        if "Daño:" in header or "Daño arma:" in header:
            damage = header.split("Daño:")[-1].strip()

        properties = []
        for i, ln in enumerate(lines):
            if ln.lstrip().startswith("*"):
                prop = ln.replace("*", "", 1).strip()
                desc = ""
                if i + 1 < len(lines) and not lines[i + 1].lstrip().startswith("*"):
                    desc = lines[i + 1].strip()
                properties.append({"name": prop, "desc": desc})

        item_type = "grimorio" if "grimorio" in name.lower() else "arma"
        return {
            "raw": raw,
            "name": name,
            "rarity": rarity,
            "damage": damage,
            "type": item_type,
            "properties": properties,
        }

    def _load_objects_cache(self):
        if self._objects_cache is not None:
            return self._objects_cache
        cache = {"property_desc": {}, "grimorio_info": {}}
        try:
            wb = load_workbook(os.path.join("data", "Objetos.xlsx"), data_only=True)
            if "Propiedades" in wb.sheetnames:
                ws = wb["Propiedades"]
                for row in ws.iter_rows(min_row=2, values_only=True):
                    pname = str(row[0] or "").strip()
                    pdesc = str(row[3] or "").strip()
                    if pname:
                        cache["property_desc"][pname.lower()] = pdesc
            if "InfoGrimorios" in wb.sheetnames:
                ws = wb["InfoGrimorios"]
                for row in ws.iter_rows(min_row=2, values_only=True):
                    name = str(row[0] or "").strip()
                    if not name:
                        continue
                    cache["grimorio_info"][name.lower()] = {
                        "comun": str(row[2] or "").strip(),
                        "raro": str(row[3] or "").strip(),
                        "epico": str(row[4] or "").strip(),
                        "legendario": str(row[5] or "").strip(),
                    }
        except Exception:
            pass
        self._objects_cache = cache
        return cache

    def _load_class_rows(self):
        if self._class_rows_cache is not None:
            return self._class_rows_cache
        rows = []
        try:
            wb = load_workbook(os.path.join("data", "characters.xlsx"), data_only=True)
            if "Clases" in wb.sheetnames:
                ws = wb["Clases"]
                for row in ws.iter_rows(min_row=2, values_only=True):
                    rows.append(
                        {
                            "clase": str(row[0] or "").strip(),
                            "subclase": str(row[1] or "").strip(),
                            "nivel": int(row[2] or 1),
                            "nombre": str(row[4] or "").strip(),
                            "desc": str(row[5] or "").strip(),
                        }
                    )
        except Exception:
            rows = []
        self._class_rows_cache = rows
        return rows

    def _load_spell_rows(self):
        if self._spell_rows_cache is not None:
            return self._spell_rows_cache
        rows = []
        try:
            wb = load_workbook(os.path.join("data", "Objetos.xlsx"), data_only=True)
            if "Hechizos" in wb.sheetnames:
                ws = wb["Hechizos"]
                for row in ws.iter_rows(min_row=2, values_only=True):
                    rows.append(
                        {
                            "name": str(row[0] or "").strip(),
                            "subelemento": str(row[1] or "").strip(),
                            "nivel": int(row[2] or 1),
                            "desc": str(row[3] or "").strip(),
                        }
                    )
        except Exception:
            rows = []
        self._spell_rows_cache = rows
        return rows

    def _open_dungeon_sheet_window(self, sheet, mode):
        key = (id(sheet), mode)
        popup = self._sheet_window_state.get(key)
        if popup:
            popup.dismiss()
            self._sheet_window_state.pop(key, None)

        title_map = {"arma": "Arma", "hechizos": "Hechizos", "habilidades": "Habilidades"}
        root = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(8))
        scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        content = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        content.bind(minimum_height=content.setter("height"))
        scroll.add_widget(content)
        root.add_widget(scroll)

        popup = StyledPopup(
            title=title_map.get(mode, "Info"),
            content=root,
            size_hint=(0.28, 0.72),
            auto_dismiss=False,
        )
        self._sheet_window_state[key] = popup
        self._render_dungeon_sheet_popup(sheet, mode, content, popup)
        popup.bind(on_dismiss=lambda _x, k=key: self._sheet_window_state.pop(k, None))
        popup.open()

    def _render_dungeon_sheet_popup(self, sheet, mode, content, popup):
        content.clear_widgets()
        if mode == "arma":
            self._render_sheet_weapon_mode(sheet, content, popup)
            return
        if mode == "hechizos":
            self._render_sheet_spells_mode(sheet, content, popup)
            return
        self._render_sheet_skills_mode(sheet, content)

    def _render_sheet_weapon_mode(self, sheet, content, popup):
        state = sheet.get_state()
        items = list(state.get("equipped_items", []))
        if not items:
            content.add_widget(self._make_scroll_label("No hay armas/grimorios equipados."))
            return

        cache = self._load_objects_cache()
        for idx, item in enumerate(items):
            name = item.get("name", "Objeto")
            rare = item.get("rarity", "N/A")
            chip = GoldButton(text=f"{name} ({rare})", size_hint_y=None, height=dp(36))
            chip.bind(
                on_release=lambda _x, i=idx: self._confirm_unequip_sheet_item(
                    sheet, i, popup
                )
            )
            content.add_widget(chip)
            if item.get("type") == "grimorio":
                info = cache["grimorio_info"].get(name.lower(), {})
                desc = info.get(str(rare).lower(), "") or "Sin descripcion para esta rareza."
                content.add_widget(self._make_scroll_label(f"[b]Descripcion:[/b] {desc}"))
            else:
                dmg = item.get("damage", "")
                if dmg:
                    content.add_widget(self._make_scroll_label(f"[b]Daño:[/b] {dmg}"))
                props = item.get("properties", [])
                if not props:
                    content.add_widget(self._make_scroll_label("Propiedades: Ninguna"))
                else:
                    content.add_widget(self._make_scroll_label("[b]Propiedades:[/b]"))
                    for prop in props:
                        pname = str(prop.get("name", "")).strip()
                        pdesc = str(prop.get("desc", "")).strip() or cache["property_desc"].get(
                            pname.lower(), ""
                        )
                        content.add_widget(self._make_scroll_label(f"- {pname}"))
                        if pdesc:
                            content.add_widget(self._make_scroll_label(f"  {pdesc}"))

    def _confirm_unequip_sheet_item(self, sheet, index, popup):
        layout = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        layout.add_widget(
            Label(
                text="¿Desequipar este objeto?",
                font_name="MonBold",
                size_hint_y=None,
                height=dp(30),
            )
        )
        row = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(8))
        yes = GoldButton(text="Si")
        no = GoldButton(text="No")
        row.add_widget(yes)
        row.add_widget(no)
        layout.add_widget(row)
        confirm = StyledPopup(
            title="Confirmar",
            content=layout,
            size_hint=(None, None),
            size=(dp(360), dp(180)),
            auto_dismiss=False,
        )

        def do_yes(_x):
            state = sheet.get_state()
            items = list(state.get("equipped_items", []))
            if 0 <= index < len(items):
                items.pop(index)
                state["equipped_items"] = items
                sheet.set_state(state)
            confirm.dismiss()
            popup.dismiss()
            self._open_dungeon_sheet_window(sheet, "arma")

        yes.bind(on_release=do_yes)
        no.bind(on_release=confirm.dismiss)
        confirm.open()

    def _render_sheet_spells_mode(self, sheet, content, popup):
        state = sheet.get_state()
        selected = list(state.get("selected_subelements", []))
        lvl = sheet.get_level_value()
        spell_rows = self._load_spell_rows()

        if not selected:
            content.add_widget(
                self._make_scroll_label(
                    "[b]Selecciona subelementos[/b] (sin limite). Una vez confirmados, no se vuelven a pedir."
                )
            )
            all_sub = sorted({r["subelemento"] for r in spell_rows if r["subelemento"]})
            for sub in all_sub:
                btn = GoldButton(text=sub, size_hint_y=None, height=dp(34))
                btn.bind(on_release=lambda _x, s=sub: self._toggle_sheet_subelement(sheet, s, popup))
                content.add_widget(btn)
            done = GoldButton(text="Confirmar subelementos", size_hint_y=None, height=dp(36))
            done.bind(on_release=lambda _x: (popup.dismiss(), self._open_dungeon_sheet_window(sheet, "hechizos")))
            content.add_widget(done)
            return

        content.add_widget(self._make_scroll_label(f"[b]Subelementos:[/b] {', '.join(selected)}"))
        filtered = [
            r for r in spell_rows if r["subelemento"] in selected and int(r["nivel"] or 1) <= lvl
        ]
        if not filtered:
            content.add_widget(self._make_scroll_label("No hay hechizos disponibles para el nivel actual."))
            return
        for r in filtered:
            content.add_widget(
                self._make_scroll_label(
                    f"[b]{r['name']}[/b]  [Nivel {r['nivel']}]\\n{r['subelemento']}: {r['desc']}"
                )
            )

    def _toggle_sheet_subelement(self, sheet, sub, popup):
        state = sheet.get_state()
        selected = list(state.get("selected_subelements", []))
        if sub in selected:
            selected.remove(sub)
        else:
            selected.append(sub)
        state["selected_subelements"] = selected
        sheet.set_state(state)
        popup.dismiss()
        self._open_dungeon_sheet_window(sheet, "hechizos")

    def _render_sheet_skills_mode(self, sheet, content):
        class_name = sheet.get_class_value()
        lvl = sheet.get_level_value()
        if not class_name:
            content.add_widget(self._make_scroll_label("Escribe una clase en el campo 'Clase' de la hoja."))
            return
        rows = [
            r
            for r in self._load_class_rows()
            if r["clase"].strip().lower() == class_name.strip().lower()
        ]
        if not rows:
            content.add_widget(self._make_scroll_label("No se encontraron habilidades para esa clase."))
            return

        subclasses = sorted({r["subclase"] for r in rows if r["subclase"]})
        state = sheet.get_state()
        selected_sub = state.get("selected_subclass", "")
        if subclasses and selected_sub not in subclasses:
            selected_sub = subclasses[0]
            state["selected_subclass"] = selected_sub
            sheet.set_state(state)

        if len(subclasses) > 1:
            content.add_widget(self._make_scroll_label("[b]Subclase[/b]"))
            spn = Spinner(text=selected_sub or subclasses[0], values=subclasses, size_hint_y=None, height=dp(34))
            spn.bind(text=lambda _i, val: self._set_sheet_subclass(sheet, val))
            content.add_widget(spn)

        filtered = []
        for r in rows:
            if int(r["nivel"] or 1) > lvl:
                continue
            if selected_sub and r["subclase"] and r["subclase"] != selected_sub:
                continue
            filtered.append(r)
        if not filtered:
            content.add_widget(self._make_scroll_label("No hay habilidades para el nivel actual."))
            return
        for r in filtered:
            content.add_widget(
                self._make_scroll_label(
                    f"[b][Nivel {r['nivel']}] {r['nombre']}[/b]\\n{r['desc']}"
                )
            )

    def _set_sheet_subclass(self, sheet, value):
        state = sheet.get_state()
        state["selected_subclass"] = value
        sheet.set_state(state)

    # --- DungeonCraft secondary windows (floating, draggable, resizable) ---
    def _sheet_window_title(self, mode):
        titles = {"arma": "Arma", "hechizos": "Hechizos", "habilidades": "Habilidades"}
        return titles.get(mode, "Info")

    def _iter_active_sheets(self):
        if self._sheet_panel_state:
            items = sorted(
                self._sheet_panel_state.items(),
                key=lambda kv: kv[1].get("order", 0),
            )
            return [win["sheet"] for _key, win in items if isinstance(win, dict) and win.get("sheet")]
        return list(reversed(self.center_bottom_panel.container.children))

    def _next_sheet_panel_pos(self):
        idx = len(self._sheet_panel_state)
        return (
            dp(18) + dp(26) * (idx % 6),
            max(dp(18), Window.height - dp(320) - dp(24) * (idx % 6)),
        )

    def _sheet_panel_title(self, sheet):
        system_name = getattr(self, "current_system", "Hoja")
        entry = self._sheet_card_entry_for_sheet(sheet)
        base = (entry or {}).get("name") or "Hoja de combate"
        return f"{base} · {system_name}"

    def _create_sheet_panel(self, sheet, panel_data=None):
        self._register_sheet_for_equip(sheet)
        key = id(sheet)
        if getattr(sheet, "parent", None) is not None:
            try:
                sheet.parent.remove_widget(sheet)
            except Exception:
                pass
        panel = BoxLayout(
            orientation="vertical",
            spacing=dp(6),
            padding=dp(6),
            size_hint=(None, None),
            size=tuple((panel_data or {}).get("size", (dp(200), dp(300)))),
            pos=tuple((panel_data or {}).get("pos", self._next_sheet_panel_pos())),
        )
        with panel.canvas.before:
            Color(20 / 255, 21 / 255, 28 / 255, 1)
            panel._bg = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[8])
        panel.bind(
            pos=lambda inst, _v: setattr(inst._bg, "pos", inst.pos),
            size=lambda inst, _v: setattr(inst._bg, "size", inst.size),
        )

        header = BoxLayout(size_hint_y=None, height=dp(32), spacing=dp(6))
        drag = BoxLayout()
        title = Label(
            text=self._sheet_panel_title(sheet),
            font_name="MonBold",
            halign="left",
            valign="middle",
        )
        title.bind(size=lambda i, v: setattr(i, "text_size", v))
        drag.add_widget(title)
        btn_close = GoldButton(text="X", size_hint_x=None, width=dp(38))
        btn_close.bind(on_release=lambda _x, k=key: self._close_sheet_panel(k))
        header.add_widget(drag)
        header.add_widget(btn_close)
        panel.add_widget(header)

        body = AnchorLayout(anchor_x="center", anchor_y="center", padding=dp(2))
        body.add_widget(sheet)
        panel.add_widget(body)

        resize_row = KivyButton(
            text="Redimensionar",
            size_hint_y=None,
            height=dp(24),
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0),
            font_name="MonBold",
            font_size=sp(11),
            color=(1, 1, 1, 0.8),
        )
        with resize_row.canvas.before:
            Color(79 / 255, 109 / 255, 122 / 255, 0.35)
            resize_row._bg = RoundedRectangle(pos=resize_row.pos, size=resize_row.size, radius=[5])
        resize_row.bind(
            pos=lambda inst, _v: setattr(inst._bg, "pos", inst.pos),
            size=lambda inst, _v: setattr(inst._bg, "size", inst.size),
        )
        grip = resize_row
        panel.add_widget(resize_row)

        self.sheet_windows_layer.add_widget(panel)
        self._sheet_panel_state[key] = {
            "panel": panel,
            "sheet": sheet,
            "title": title,
            "order": len(self._sheet_panel_state),
        }
        self._attach_sheet_panel_drag(key, panel, drag)
        self._attach_sheet_panel_resize(key, panel, grip)
        self._bring_sheet_panel_to_front(key)
        return sheet

    def _close_sheet_panel(self, key):
        win = self._sheet_panel_state.pop(key, None)
        if isinstance(win, dict):
            panel = win.get("panel")
            sheet = win.get("sheet")
            entry = self._sheet_card_entry_for_sheet(win.get("sheet"))
            if entry and panel:
                entry["panel"] = {
                    "pos": [float(panel.x), float(panel.y)],
                    "size": [float(panel.width), float(panel.height)],
                }
            if sheet is not None and getattr(sheet, "parent", None) is not None:
                try:
                    sheet.parent.remove_widget(sheet)
                except Exception:
                    pass
            if panel in self.sheet_windows_layer.children:
                self.sheet_windows_layer.remove_widget(panel)
        for sec_key in [k for k in list(self._sheet_window_state.keys()) if isinstance(k, tuple) and k and k[0] == key]:
            self._close_sheet_window(sec_key)
        if not self._sheet_panel_state:
            self._refresh_sheet_cards_placeholder()

    def _bring_sheet_panel_to_front(self, key):
        win = self._sheet_panel_state.get(key)
        if not isinstance(win, dict):
            return
        panel = win.get("panel")
        if panel in self.sheet_windows_layer.children:
            self.sheet_windows_layer.remove_widget(panel)
            self.sheet_windows_layer.add_widget(panel)

    def _attach_sheet_panel_drag(self, key, panel, handle):
        original_down = handle.on_touch_down
        original_move = handle.on_touch_move
        original_up = handle.on_touch_up

        def on_touch_down(touch, _w=handle):
            if _w.collide_point(*touch.pos):
                touch.grab(_w)
                self._sheet_drag = {"key": key, "dx": touch.x - panel.x, "dy": touch.y - panel.y}
                self._bring_sheet_panel_to_front(key)
                return True
            return original_down(touch)

        def on_touch_move(touch, _w=handle):
            if touch.grab_current is _w and self._sheet_drag and self._sheet_drag["key"] == key:
                panel.pos = (
                    min(max(0, touch.x - self._sheet_drag["dx"]), Window.width - panel.width),
                    min(max(0, touch.y - self._sheet_drag["dy"]), Window.height - panel.height),
                )
                return True
            return original_move(touch)

        def on_touch_up(touch, _w=handle):
            if touch.grab_current is _w:
                touch.ungrab(_w)
                self._sheet_drag = None
                return True
            return original_up(touch)

        handle.on_touch_down = on_touch_down
        handle.on_touch_move = on_touch_move
        handle.on_touch_up = on_touch_up

    def _attach_sheet_panel_resize(self, key, panel, handle):
        original_down = handle.on_touch_down
        original_move = handle.on_touch_move
        original_up = handle.on_touch_up

        def on_touch_down(touch, _w=handle):
            if _w.collide_point(*touch.pos):
                touch.grab(_w)
                self._sheet_resize = {"key": key, "w": panel.width, "h": panel.height, "x": touch.x, "y": touch.y}
                self._bring_sheet_panel_to_front(key)
                return True
            return original_down(touch)

        def on_touch_move(touch, _w=handle):
            if touch.grab_current is _w and self._sheet_resize and self._sheet_resize["key"] == key:
                dw = touch.x - self._sheet_resize["x"]
                dh = touch.y - self._sheet_resize["y"]
                nw = min(max(dp(200), self._sheet_resize["w"] + dw), Window.width - dp(12))
                nh = min(max(dp(300), self._sheet_resize["h"] + dh), Window.height - dp(12))
                panel.size = (nw, nh)
                panel.pos = (min(panel.x, Window.width - nw), min(panel.y, Window.height - nh))
                return True
            return original_move(touch)

        def on_touch_up(touch, _w=handle):
            if touch.grab_current is _w:
                touch.ungrab(_w)
                self._sheet_resize = None
                return True
            return original_up(touch)

        handle.on_touch_down = on_touch_down
        handle.on_touch_move = on_touch_move
        handle.on_touch_up = on_touch_up

    def _open_dungeon_sheet_window(self, sheet, mode):
        key = (id(sheet), mode)
        win = self._sheet_window_state.get(key)
        if isinstance(win, dict) and win.get("panel") in self.sheet_windows_layer.children:
            self._bring_sheet_window_to_front(key)
            self._render_dungeon_sheet_window(key)
            return

        idx = len(self._sheet_window_state)
        panel = BoxLayout(
            orientation="vertical",
            spacing=dp(6),
            padding=dp(6),
            size_hint=(None, None),
            size=(dp(240), dp(420)),
            pos=(dp(14) + dp(18) * idx, max(dp(10), Window.height - dp(440) - dp(14) * idx)),
        )
        with panel.canvas.before:
            Color(20 / 255, 21 / 255, 28 / 255, 1)
            panel._bg = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[6])
        panel.bind(
            pos=lambda inst, _v: setattr(inst._bg, "pos", inst.pos),
            size=lambda inst, _v: setattr(inst._bg, "size", inst.size),
        )

        header = BoxLayout(size_hint_y=None, height=dp(30), spacing=dp(6))
        drag = BoxLayout()
        title = Label(
            text=self._sheet_window_title(mode),
            font_name="MonBold",
            halign="left",
            valign="middle",
        )
        title.bind(size=lambda i, v: setattr(i, "text_size", v))
        drag.add_widget(title)
        btn_close = GoldButton(text="X", size_hint_x=None, width=dp(38))
        btn_close.bind(on_release=lambda _x, k=key: self._close_sheet_window(k))
        header.add_widget(drag)
        header.add_widget(btn_close)
        panel.add_widget(header)

        wrap = BoxLayout(orientation="vertical", padding=dp(4))
        with wrap.canvas.before:
            Color(79 / 255, 109 / 255, 122 / 255, 1)
            wrap._bg = RoundedRectangle(pos=wrap.pos, size=wrap.size, radius=[6])
        wrap.bind(
            pos=lambda inst, _v: setattr(inst._bg, "pos", inst.pos),
            size=lambda inst, _v: setattr(inst._bg, "size", inst.size),
        )
        scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        content = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None, padding=dp(4))
        content.bind(minimum_height=content.setter("height"))
        scroll.add_widget(content)
        wrap.add_widget(scroll)
        panel.add_widget(wrap)

        resize_row = BoxLayout(size_hint_y=None, height=dp(16))
        grip = Label(text="::", font_name="MonBold", size_hint_x=None, width=dp(20))
        resize_row.add_widget(Label(text=""))
        resize_row.add_widget(grip)
        panel.add_widget(resize_row)

        self.sheet_windows_layer.add_widget(panel)
        self._sheet_window_state[key] = {
            "panel": panel,
            "content": content,
            "sheet": sheet,
            "mode": mode,
            "pending_remove": None,
        }
        self._attach_sheet_window_drag(key, panel, drag)
        self._attach_sheet_window_resize(key, panel, grip)
        self._render_dungeon_sheet_window(key)

    def _close_sheet_window(self, key):
        win = self._sheet_window_state.pop(key, None)
        if isinstance(win, dict):
            panel = win.get("panel")
            if panel in self.sheet_windows_layer.children:
                self.sheet_windows_layer.remove_widget(panel)

    def _bring_sheet_window_to_front(self, key):
        win = self._sheet_window_state.get(key)
        if not isinstance(win, dict):
            return
        panel = win.get("panel")
        if panel in self.sheet_windows_layer.children:
            self.sheet_windows_layer.remove_widget(panel)
            self.sheet_windows_layer.add_widget(panel)

    def _attach_sheet_window_drag(self, key, panel, handle):
        original_down = handle.on_touch_down
        original_move = handle.on_touch_move
        original_up = handle.on_touch_up

        def on_touch_down(touch, _w=handle):
            if _w.collide_point(*touch.pos):
                touch.grab(_w)
                self._sheet_drag = {"key": key, "dx": touch.x - panel.x, "dy": touch.y - panel.y}
                self._bring_sheet_window_to_front(key)
                return True
            return original_down(touch)

        def on_touch_move(touch, _w=handle):
            if touch.grab_current is _w and self._sheet_drag and self._sheet_drag["key"] == key:
                panel.pos = (
                    min(max(0, touch.x - self._sheet_drag["dx"]), Window.width - panel.width),
                    min(max(0, touch.y - self._sheet_drag["dy"]), Window.height - panel.height),
                )
                return True
            return original_move(touch)

        def on_touch_up(touch, _w=handle):
            if touch.grab_current is _w:
                touch.ungrab(_w)
                self._sheet_drag = None
                return True
            return original_up(touch)

        handle.on_touch_down = on_touch_down
        handle.on_touch_move = on_touch_move
        handle.on_touch_up = on_touch_up

    def _attach_sheet_window_resize(self, key, panel, handle):
        original_down = handle.on_touch_down
        original_move = handle.on_touch_move
        original_up = handle.on_touch_up

        def on_touch_down(touch, _w=handle):
            if _w.collide_point(*touch.pos):
                touch.grab(_w)
                self._sheet_resize = {"key": key, "w": panel.width, "h": panel.height, "x": touch.x, "y": touch.y}
                self._bring_sheet_window_to_front(key)
                return True
            return original_down(touch)

        def on_touch_move(touch, _w=handle):
            if touch.grab_current is _w and self._sheet_resize and self._sheet_resize["key"] == key:
                dw = touch.x - self._sheet_resize["x"]
                dh = touch.y - self._sheet_resize["y"]
                nw = min(max(dp(200), self._sheet_resize["w"] + dw), Window.width - dp(10))
                nh = min(max(dp(320), self._sheet_resize["h"] + dh), Window.height - dp(10))
                panel.size = (nw, nh)
                panel.pos = (min(panel.x, Window.width - nw), min(panel.y, Window.height - nh))
                return True
            return original_move(touch)

        def on_touch_up(touch, _w=handle):
            if touch.grab_current is _w:
                touch.ungrab(_w)
                self._sheet_resize = None
                return True
            return original_up(touch)

        handle.on_touch_down = on_touch_down
        handle.on_touch_move = on_touch_move
        handle.on_touch_up = on_touch_up

    def _render_dungeon_sheet_window(self, key):
        win = self._sheet_window_state.get(key)
        if not isinstance(win, dict):
            return
        content = win["content"]
        sheet = win["sheet"]
        mode = win["mode"]
        content.clear_widgets()
        if mode == "arma":
            self._render_sheet_weapon_mode(key, sheet, content)
        elif mode == "hechizos":
            self._render_sheet_spells_mode(key, sheet, content)
        else:
            self._render_sheet_skills_mode(key, sheet, content)

    def _request_unequip_sheet_item(self, key, index):
        win = self._sheet_window_state.get(key)
        if not isinstance(win, dict):
            return
        win["pending_remove"] = index
        self._render_dungeon_sheet_window(key)

    def _confirm_unequip_sheet_item(self, key, sheet, index, do_remove):
        win = self._sheet_window_state.get(key)
        if not isinstance(win, dict):
            return
        if do_remove:
            state = sheet.get_state()
            items = list(state.get("equipped_items", []))
            if 0 <= index < len(items):
                items.pop(index)
                state["equipped_items"] = items
                sheet.set_state(state)
        win["pending_remove"] = None
        self._render_dungeon_sheet_window(key)

    def _render_sheet_weapon_mode(self, key, sheet, content):
        state = sheet.get_state()
        items = list(state.get("equipped_items", []))
        pending = self._sheet_window_state.get(key, {}).get("pending_remove")
        if isinstance(pending, int):
            row = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(6))
            row.add_widget(Label(text="¿Desequipar?", font_name="MonBold"))
            yes = GoldButton(text="Si", size_hint_x=None, width=dp(48))
            no = GoldButton(text="No", size_hint_x=None, width=dp(48))
            yes.bind(on_release=lambda _x, k=key, s=sheet, i=pending: self._confirm_unequip_sheet_item(k, s, i, True))
            no.bind(on_release=lambda _x, k=key, s=sheet, i=pending: self._confirm_unequip_sheet_item(k, s, i, False))
            row.add_widget(yes)
            row.add_widget(no)
            content.add_widget(row)

        if not items:
            content.add_widget(self._make_scroll_label("No hay armas/grimorios equipados."))
            return
        cache = self._load_objects_cache()
        for idx, item in enumerate(items):
            name = item.get("name", "Objeto")
            rare = item.get("rarity", "N/A")
            chip = GoldButton(text=f"{name} ({rare})", size_hint_y=None, height=dp(36))
            chip.bind(on_release=lambda _x, k=key, i=idx: self._request_unequip_sheet_item(k, i))
            content.add_widget(chip)
            if item.get("type") == "grimorio":
                info = cache["grimorio_info"].get(name.lower(), {})
                desc = info.get(str(rare).lower(), "") or "Sin descripcion para esta rareza."
                content.add_widget(self._make_scroll_label(f"[b]Descripcion:[/b] {desc}"))
            else:
                dmg = item.get("damage", "")
                if dmg:
                    content.add_widget(self._make_scroll_label(f"[b]Daño:[/b] {dmg}"))
                props = item.get("properties", [])
                if not props:
                    content.add_widget(self._make_scroll_label("Propiedades: Ninguna"))
                else:
                    content.add_widget(self._make_scroll_label("[b]Propiedades:[/b]"))
                    for prop in props:
                        pname = str(prop.get("name", "")).strip()
                        pdesc = str(prop.get("desc", "")).strip() or cache["property_desc"].get(
                            pname.lower(), ""
                        )
                        content.add_widget(self._make_scroll_label(f"- {pname}"))
                        if pdesc:
                            content.add_widget(self._make_scroll_label(f"  {pdesc}"))

    def _render_sheet_spells_mode(self, key, sheet, content):
        state = sheet.get_state()
        selected = list(state.get("selected_subelements", []))
        confirmed = bool(state.get("spells_confirmed", False))
        lvl = sheet.get_level_value()
        spell_rows = self._load_spell_rows()

        content.add_widget(self._make_scroll_label("[b]1) Selecciona uno o mas subelementos[/b]"))
        all_sub = sorted({r["subelemento"] for r in spell_rows if r["subelemento"]})
        for sub in all_sub:
            mark = "✓ " if sub in selected else ""
            btn = GoldButton(text=f"{mark}{sub}", size_hint_y=None, height=dp(34))
            btn.bind(on_release=lambda _x, k=key, s=sheet, subname=sub: self._toggle_sheet_subelement(k, s, subname))
            content.add_widget(btn)

        content.add_widget(self._make_scroll_label("[b]2) Presiona Confirmar[/b]"))
        confirm_btn = GoldButton(text="Confirmar", size_hint_y=None, height=dp(36))
        confirm_btn.bind(on_release=lambda _x, k=key, s=sheet: self._confirm_sheet_subelements(k, s))
        content.add_widget(confirm_btn)

        if not confirmed:
            if selected:
                content.add_widget(self._make_scroll_label(f"Seleccionados: {', '.join(selected)}"))
            else:
                content.add_widget(self._make_scroll_label("No hay subelementos seleccionados."))
            return

        content.add_widget(self._make_scroll_label(f"[b]Subelementos:[/b] {', '.join(selected)}"))
        filtered = [r for r in spell_rows if r["subelemento"] in selected and int(r["nivel"] or 1) <= lvl]
        if not filtered:
            content.add_widget(self._make_scroll_label("No hay hechizos disponibles para el nivel actual."))
            return
        for r in filtered:
            sub_color = self._spell_subelement_color(r["subelemento"])
            content.add_widget(
                self._make_scroll_label(
                    f"[color={sub_color}][b]{r['subelemento']} - {r['nivel']} - {r['name']}:[/b][/color]\n"
                    f"{r['desc']}"
                )
            )

    def _toggle_sheet_subelement(self, key, sheet, sub):
        state = sheet.get_state()
        selected = list(state.get("selected_subelements", []))
        if sub in selected:
            selected.remove(sub)
        else:
            selected.append(sub)
        state["selected_subelements"] = selected
        state["spells_confirmed"] = False
        sheet.set_state(state)
        self._render_dungeon_sheet_window(key)

    def _confirm_sheet_subelements(self, key, sheet):
        state = sheet.get_state()
        selected = list(state.get("selected_subelements", []))
        state["spells_confirmed"] = bool(selected)
        sheet.set_state(state)
        self._render_dungeon_sheet_window(key)

    def _render_sheet_skills_mode(self, key, sheet, content):
        class_name = sheet.get_class_value()
        lvl = sheet.get_level_value()
        if not class_name:
            content.add_widget(self._make_scroll_label("Escribe una clase en el campo 'Clase' de la hoja."))
            return
        rows = [
            r
            for r in self._load_class_rows()
            if r["clase"].strip().lower() == class_name.strip().lower()
        ]
        if not rows:
            content.add_widget(self._make_scroll_label("No se encontraron habilidades para esa clase."))
            return

        subclasses = sorted({r["subclase"] for r in rows if r["subclase"]})
        state = sheet.get_state()
        selected_sub = state.get("selected_subclass", "")
        if subclasses and selected_sub not in subclasses:
            selected_sub = subclasses[0]
            state["selected_subclass"] = selected_sub
            sheet.set_state(state)

        if len(subclasses) > 1:
            dd_btn = GoldButton(
                text=f"{selected_sub or subclasses[0]}",
                size_hint_y=None,
                height=dp(34),
            )
            dd = DropDown(auto_width=False, width=dp(220))
            for sub in subclasses:
                opt = GoldButton(text=sub, size_hint_y=None, height=dp(34))
                opt.bind(on_release=lambda _x, v=sub: dd.select(v))
                dd.add_widget(opt)
            dd.bind(on_select=lambda _d, val, k=key, s=sheet: self._set_sheet_subclass(k, s, val))
            dd_btn.bind(on_release=lambda _x: dd.open(dd_btn))
            content.add_widget(dd_btn)

        filtered = []
        for r in rows:
            if int(r["nivel"] or 1) > lvl:
                continue
            if selected_sub and r["subclase"] and r["subclase"] != selected_sub:
                continue
            filtered.append(r)
        if not filtered:
            content.add_widget(self._make_scroll_label("No hay habilidades para el nivel actual."))
            return
        for r in filtered:
            content.add_widget(
                self._make_scroll_label(
                    f"[color=F6C177][b]{r['nivel']} - {r['nombre']}:[/b][/color]\n"
                    f"{r['desc']}"
                )
            )

    def _set_sheet_subclass(self, key, sheet, value):
        state = sheet.get_state()
        state["selected_subclass"] = value
        sheet.set_state(state)
        self._render_dungeon_sheet_window(key)

    def _serialize_sheet(self, sheet):
        data = {
            "text_inputs": [ti.text for ti in self._collect_text_inputs(sheet)],
            "spells": [],
            "skills": [],
            "sheet_state": {},
        }
        if hasattr(sheet, "get_state"):
            data["sheet_state"] = sheet.get_state()
        if hasattr(sheet, "spells_container"):
            for child in reversed(sheet.spells_container.children):
                if isinstance(child, Label):
                    data["spells"].append(child.text)
        if hasattr(sheet, "skills_container"):
            for child in reversed(sheet.skills_container.children):
                if isinstance(child, Label):
                    data["skills"].append(child.text)
        return data

    def _deserialize_sheet(self, sheet, data):
        self._set_text_inputs(sheet, data.get("text_inputs", []))
        if hasattr(sheet, "set_state"):
            sheet.set_state(data.get("sheet_state", {}))

        if hasattr(sheet, "spells_container"):
            sheet.spells_container.clear_widgets()
            for text in data.get("spells", []):
                sheet.spells_container.add_widget(self._make_scroll_label(text))

        if hasattr(sheet, "skills_container"):
            sheet.skills_container.clear_widgets()
            for text in data.get("skills", []):
                sheet.skills_container.add_widget(self._make_scroll_label(text))

    def _render_text_in_block(self, block, text):
        block.content.clear_widgets()
        if not text:
            return

        label = Label(
            text=text,
            font_name="MonSemiBold",
            font_size="16sp",
            size_hint_x=1,
            size_hint_y=None,
            halign="left",
            valign="top",
            markup=True,
        )

        def ajustar_label(instance, width):
            instance.text_size = (width - dp(8), None)

        block.content.bind(width=lambda container, value: ajustar_label(label, value))
        ajustar_label(label, block.content.width)
        label.bind(texture_size=lambda instance, value: setattr(instance, "height", value[1]))
        block.content.add_widget(label)

    def _get_saved_games(self):
        if not os.path.isdir(self.saves_dir):
            return []
        saves = []
        for fname in os.listdir(self.saves_dir):
            if fname.lower().endswith(".json"):
                name = os.path.splitext(fname)[0]
                path = os.path.join(self.saves_dir, fname)
                saved_at = ""
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        payload = json.load(f)
                    saved_at = payload.get("saved_at", "")
                except Exception:
                    saved_at = ""
                saves.append({"name": name, "saved_at": saved_at})
        saves.sort(key=lambda s: s["name"].lower())
        return saves

    def _format_saved_at(self, iso_text):
        if not iso_text:
            return "Sin fecha"
        try:
            dt = datetime.fromisoformat(iso_text)
            return dt.strftime("%Y-%m-%d %H:%M")
        except Exception:
            return "Sin fecha"

    def save_game(self):
        layout = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))
        name_input = RoundedTextInput(hint_text="Nombre de la partida")
        name_input.size_hint_y = None
        name_input.height = dp(42)
        layout.add_widget(name_input)

        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(10))
        btn_save = GoldButton(text="Guardar")
        btn_cancel = GoldButton(text="Cancelar")
        row.add_widget(btn_save)
        row.add_widget(btn_cancel)
        layout.add_widget(row)

        popup = StyledPopup(
            title="Guardar partida",
            content=layout,
            size_hint=(None, None),
            size=(dp(460), dp(200)),
            auto_dismiss=False,
        )

        def do_save(_instance):
            save_name = name_input.text_input.text.strip()
            if not save_name:
                return
            self._save_game_with_name(save_name)
            popup.dismiss()

        btn_save.bind(on_release=do_save)
        btn_cancel.bind(on_release=popup.dismiss)
        popup.open()

    def _save_game_with_name(self, save_name):
        sheet_cards = []
        for _key, entry in sorted(self._sheet_cards.items(), key=lambda kv: kv[1].get("order", 0)):
            sheet = entry.get("sheet")
            if not sheet:
                continue
            serialized = self._serialize_sheet(sheet)
            panel_state = dict(entry.get("panel") or {})
            panel_live = self._sheet_panel_state.get(id(sheet))
            if isinstance(panel_live, dict):
                panel = panel_live.get("panel")
                if panel:
                    panel_state = {
                        "pos": [float(panel.x), float(panel.y)],
                        "size": [float(panel.width), float(panel.height)],
                    }
            serialized.update(
                {
                    "card_name": entry.get("name", "Ficha"),
                    "card_image": entry.get("image_path", self._default_sheet_card_image()),
                    "system": entry.get("system", getattr(self, "current_system", "DungeonCraft")),
                    "panel": panel_state,
                }
            )
            sheet_cards.append(serialized)

        payload = {
            "current_system": getattr(self, "current_system", "DungeonCraft"),
            "generated_object": self.last_forge_result or "",
            "generated_loot": self.last_loot_result or "",
            "dice_result": self._last_dice_result_text,
            "sheet_cards": sheet_cards,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
        }

        path = self._get_save_path(save_name)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    def load_game(self):
        self._open_load_list_popup()

    def _open_load_list_popup(self):
        saves = self._get_saved_games()

        layout = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))
        scroll = ScrollView(size_hint=(1, None), height=dp(5 * 40))
        container = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
        container.bind(minimum_height=container.setter("height"))

        if not saves:
            container.add_widget(
                Label(text="No hay partidas guardadas", font_name="MonSemiBold", size_hint_y=None, height=dp(32))
            )
        else:
            for save in saves:
                display = f"{save['name']}  [{self._format_saved_at(save['saved_at'])}]"
                btn = GoldButton(text=display, size_hint_y=None, height=dp(36), font_size=sp(13))
                btn.bind(on_release=lambda instance, s=save: self._open_load_confirm_popup(s["name"], popup))
                container.add_widget(btn)

        scroll.add_widget(container)
        layout.add_widget(scroll)

        btn_close = GoldButton(text="Cerrar", size_hint_y=None, height=dp(40))
        layout.add_widget(btn_close)

        popup = StyledPopup(
            title="Cargar partida",
            content=layout,
            size_hint=(None, None),
            size=(dp(500), dp(330)),
            auto_dismiss=False,
        )

        btn_close.bind(on_release=popup.dismiss)
        popup.open()

    def _open_load_confirm_popup(self, save_name, list_popup):
        layout = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))
        msg = Label(
            text=f"Partida seleccionada:\n{save_name}",
            font_name="MonBold",
            halign="center",
            valign="middle",
        )
        msg.bind(size=lambda instance, value: setattr(instance, "text_size", value))
        layout.add_widget(msg)

        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        btn_load = GoldButton(text="Cargar")
        btn_back = GoldButton(text="Volver")
        btn_delete = GoldButton(text="Eliminar")
        row.add_widget(btn_load)
        row.add_widget(btn_back)
        row.add_widget(btn_delete)
        layout.add_widget(row)

        popup = StyledPopup(
            title="Confirmar",
            content=layout,
            size_hint=(None, None),
            size=(dp(520), dp(240)),
            auto_dismiss=False,
        )

        def do_load(_instance):
            self._load_game_file(save_name)
            popup.dismiss()
            list_popup.dismiss()

        def do_delete(_instance):
            path = self._get_save_path(save_name)
            if os.path.exists(path):
                os.remove(path)
            popup.dismiss()
            list_popup.dismiss()
            self._open_load_list_popup()

        btn_load.bind(on_release=do_load)
        btn_back.bind(on_release=popup.dismiss)
        btn_delete.bind(on_release=do_delete)
        popup.open()

    def _load_game_file(self, save_name):
        path = self._get_save_path(save_name)
        if not os.path.exists(path):
            return

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        system_name = data.get("current_system", "DungeonCraft")
        sheet_class = SYSTEM_SHEETS.get(system_name)
        if not sheet_class:
            sheet_class = SYSTEM_SHEETS["DungeonCraft"]
            system_name = "DungeonCraft"

        self.current_system = system_name
        self.btn_system.text = f"{system_name} ▼"

        self._clear_sheet_workspace()
        self._render_sheet_board_hint()
        sheets_data = data.get("sheet_cards", [])
        if not sheets_data:
            sheets_data = data.get("sheets", [])
        if not sheets_data:
            sheets_data = [{}]

        for idx, sheet_data in enumerate(sheets_data, start=1):
            sheet = sheet_class()
            self._register_sheet_for_equip(sheet)
            self._deserialize_sheet(sheet, sheet_data)
            self._add_sheet_card(
                sheet,
                sheet_data.get("card_name", f"Ficha {idx}"),
                sheet_data.get("card_image", self._default_sheet_card_image()),
                sheet_data.get("panel"),
            )

        self.last_forge_result = data.get("generated_object", "")
        self.last_loot_result = data.get("generated_loot", "")
        loaded_dice = str(data.get("dice_result", "-"))
        self._last_dice_result_text = loaded_dice
        if loaded_dice and loaded_dice != "-":
            chunks = [c.strip() for c in loaded_dice.split(",") if c.strip()]
            self._render_dice_results([(c, 0, 20) for c in chunks], animate=False)
        else:
            self._render_dice_results([("-", 0, 20)], animate=False)

        self._render_text_in_block(self.generated_object_block, self.last_forge_result)
        self._render_text_in_block(self.generated_loot_block, self.last_loot_result)

    def go_to_menu(self, instance):
        if self.manager:
            self.manager.current = "menu"

    def go_to_session(self, *_args):
        try:
            self.close_side_tab()
        except Exception:
            pass
        if self.manager and "map_session" in self.manager.screen_names:
            self.manager.current = "map_session"

    def confirm_exit(self, instance):

        layout = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))
        layout.add_widget(
            Label(
                text="¿Seguro que deseas salir?",
                font_name="MonBold",
                font_size=dp(20),
                halign="center",
            )
        )

        buttons = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(10))

        btn_yes = Button(text="Sí")
        btn_no = Button(text="No")

        buttons.add_widget(btn_yes)
        buttons.add_widget(btn_no)

        layout.add_widget(buttons)

        popup = StyledPopup(
            title="Confirmar salida",
            content=layout,
            size_hint=(None, None),
            size=(dp(320), dp(200)),
            auto_dismiss=False,
        )

        btn_yes.bind(on_release=lambda x: App.get_running_app().stop())
        btn_no.bind(on_release=popup.dismiss)

        popup.open()

    def on_enter(self):
        Window.bind(on_key_down=self._global_key_handler)
        Window.bind(mouse_pos=self._on_dm_mouse_pos)

        # Animacion de inicio de la pantalla "Pop"

        self.scale_value = 0.1

        with self.canvas.before:
            PushMatrix()
            self.scale = Scale(self.scale_value, self.scale_value, 1)
            self.scale.origin = self.center

        with self.canvas.after:
            PopMatrix()

        anim = Animation(scale_value=1, duration=0.25, t="out_back")
        anim.bind(on_progress=self.update_scale)
        anim.start(self)

    def on_leave(self):
        Window.unbind(on_key_down=self._global_key_handler)
        Window.unbind(mouse_pos=self._on_dm_mouse_pos)
        self._hide_dm_tooltip()

    def _global_key_handler(self, window, key, scancode, codepoint, modifiers):

        if key == 27:  # ESC en Windows
            self.confirm_exit(None)
            return True

        return False

    def update_scale(self, animation, widget, progression):
        if hasattr(self, "scale"):
            self.scale.x = self.scale_value
            self.scale.y = self.scale_value
            self.scale.origin = self.center

    def start_forge(self, instance):
        app = App.get_running_app()
        self.last_forge_result = None

        # Duración total que quieres para la forja
        forge_duration = 1.8

        # Sonido
        if app.forge_sound:
            app.forge_sound.stop()
            app.forge_sound.play()

            # Si el sonido es más largo, lo cortas al terminar la animación
            Clock.schedule_once(lambda dt: app.forge_sound.stop(), forge_duration)

        # UI
        self.generated_object_block.content.clear_widgets()

        self.anvil = Image(
            source=self._resolve_asset("gifs/Anvil.gif"),
            anim_delay=0.08,  # velocidad por frame
            size_hint=(None, None),
            size=(dp(150), dp(150)),
            pos_hint={"center_x": 0.5, "center_y": 0.5},
        )
        self.generated_object_block.content.add_widget(self.anvil)

        # Termina justo cuando quieres
        Clock.schedule_once(self.finish_forge, forge_duration)

    def finish_forge(self, dt):

        # Obtener filtros
        nombre_objeto = self.search_object_input.text_input.text.strip()
        rareza = self.search_rarity_input.text_input.text.strip()

        nombre_objeto = nombre_objeto if nombre_objeto else None
        rareza = rareza if rareza else None

        resultado = self.forge_system.generar_arma(nombre_objeto, rareza)
        self.last_forge_result = resultado

        # Limpiar animación
        self.generated_object_block.content.clear_widgets()

        # Mostrar resultado
        label = Label(
            text=resultado,
            font_name="MonSemiBold",
            font_size="16sp",
            size_hint_x=1,
            size_hint_y=None,
            halign="left",
            valign="top",
            markup=True,
        )

        def ajustar_label(instance, width):
            instance.text_size = (width - dp(8), None)

        self.generated_object_block.content.bind(
            width=lambda container, value: ajustar_label(label, value)
        )
        ajustar_label(label, self.generated_object_block.content.width)

        label.bind(
            texture_size=lambda instance, value: setattr(instance, "height", value[1])
        )

        self.generated_object_block.content.add_widget(label)

    def _show_ok_popup(self, title, message, on_ok=None):
        layout = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))
        msg = Label(
            text=message,
            font_name="MonBold",
            font_size=dp(18),
            halign="center",
            valign="middle",
        )
        msg.bind(size=lambda instance, value: setattr(instance, "text_size", value))
        layout.add_widget(msg)

        btn_ok = GoldButton(text="Ok", size_hint_y=None, height=dp(40))
        layout.add_widget(btn_ok)

        popup = StyledPopup(
            title=title,
            content=layout,
            size_hint=(None, None),
            size=(dp(460), dp(220)),
            auto_dismiss=False,
        )

        def cerrar_popup(_instance):
            popup.dismiss()
            if on_ok:
                on_ok()

        btn_ok.bind(on_release=cerrar_popup)
        popup.open()

    def start_equip(self, instance):
        if not self.last_forge_result:
            self._show_ok_popup("Equipar", "No hay objeto generado")
            return

        self._show_ok_popup(
            "Equipar",
            "selecciona el personaje",
            on_ok=lambda: setattr(self, "sheet_selection_mode", True),
        )

    def on_sheet_touch_down(self, sheet, touch):
        if not self.sheet_selection_mode:
            return False
        if not sheet.collide_point(*touch.pos):
            return False
        self._confirmar_equipar_en_sheet(sheet)
        return True

    def _confirmar_equipar_en_sheet(self, sheet):
        layout = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))
        msg = Label(
            text="¿Equipar este objeto a la hoja seleccionada?",
            font_name="MonBold",
            font_size=dp(18),
            halign="center",
            valign="middle",
        )
        msg.bind(size=lambda instance, value: setattr(instance, "text_size", value))
        layout.add_widget(msg)

        botones = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(10))
        btn_si = GoldButton(text="Si")
        btn_no = GoldButton(text="No")
        botones.add_widget(btn_si)
        botones.add_widget(btn_no)
        layout.add_widget(botones)

        popup = StyledPopup(
            title="Confirmar equipamiento",
            content=layout,
            size_hint=(None, None),
            size=(dp(520), dp(220)),
            auto_dismiss=False,
        )

        def equipar(_instance):
            popup.dismiss()
            self._equipar_objeto_en_sheet(sheet)
            self.sheet_selection_mode = False

        btn_si.bind(on_release=equipar)
        btn_no.bind(on_release=popup.dismiss)
        popup.open()

    def _equipar_objeto_en_sheet(self, sheet):
        if isinstance(sheet, DungeonCraftSheet):
            item = self._parse_forge_result_item(self.last_forge_result)
            state = sheet.get_state()
            equipped = list(state.get("equipped_items", []))
            equipped.append(item)
            state["equipped_items"] = equipped
            sheet.set_state(state)
            self._show_ok_popup("Equipar", f"Objeto equipado en hoja: {item.get('name', 'Objeto')}")
            return

        if not hasattr(sheet, "spells_container"):
            return
        container = sheet.spells_container

        if len(container.children) == 1 and isinstance(container.children[0], Label):
            placeholder = container.children[0].text.strip().lower()
            if placeholder == "hechizos o armas":
                container.clear_widgets()

        label = Label(
            text=self.last_forge_result,
            font_name="MonSemiBold",
            font_size="14sp",
            halign="left",
            valign="top",
            size_hint_y=None,
            markup=True,
        )
        label.bind(
            texture_size=lambda instance, value: setattr(instance, "height", value[1]),
            size=lambda instance, value: setattr(instance, "text_size", (value[0], None)),
        )
        container.add_widget(label)

    def start_loot(self, instance):
        enemigo = self.search_criature_input.text_input.text.strip()
        porcentual_texto = self.input_percent.text_input.text.strip()

        if not enemigo or not porcentual_texto:
            self.finish_loot(None, mensaje_error=True)
            return

        try:
            porcentual = int(porcentual_texto)
        except ValueError:
            self.finish_loot(None, mensaje_error=True)
            return

        if porcentual < 1 or porcentual > 100:
            self.finish_loot(None, mensaje_error=True)
            return

        enemigo_norm = self.loot_system._normalizar_texto(enemigo)
        enemigos_validos = {
            self.loot_system._normalizar_texto(c): c
            for c in self.loot_system.lista_criaturas
        }
        if enemigo_norm not in enemigos_validos:
            self.finish_loot(None, mensaje_error=True)
            return

        self._loot_enemigo = enemigos_validos[enemigo_norm]
        self._loot_porcentual = porcentual

        app = App.get_running_app()
        loot_duration = 1.8
        if hasattr(app, "loot_sound") and app.loot_sound:
            app.loot_sound.stop()
            app.loot_sound.play()
            Clock.schedule_once(lambda dt: app.loot_sound.stop(), loot_duration)

        self.generated_loot_block.content.clear_widgets()
        self.loot = Image(
            source=self._resolve_asset("gifs/Loot.gif"),
            anim_delay=0.08,
            size_hint=(None, None),
            size=(dp(105), dp(105)),
            pos_hint={"center_x": 0.5, "center_y": 0.5},
        )
        self.generated_loot_block.content.add_widget(self.loot)
        Clock.schedule_once(self.finish_loot, loot_duration)

    def finish_loot(self, dt, mensaje_error=False):
        self.generated_loot_block.content.clear_widgets()

        if mensaje_error:
            resultado = (
                "[font=MonSemiBold]"
                "Selecciona enemigo y establece el valor de tu porcentual"
                "[/font]"
            )
        else:
            resultado = self.loot_system.generar_loot(
                self._loot_enemigo, self._loot_porcentual
            )
        self.last_loot_result = resultado

        label = Label(
            text=resultado,
            font_name="MonSemiBold",
            font_size="16sp",
            size_hint_x=1,
            size_hint_y=None,
            halign="left",
            valign="top",
            markup=True,
        )

        def ajustar_label(instance, width):
            instance.text_size = (width - dp(8), None)

        self.generated_loot_block.content.bind(
            width=lambda container, value: ajustar_label(label, value)
        )
        ajustar_label(label, self.generated_loot_block.content.width)

        label.bind(
            texture_size=lambda instance, value: setattr(instance, "height", value[1])
        )
        self.generated_loot_block.content.add_widget(label)

