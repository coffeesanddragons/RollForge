from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.scrollview import ScrollView
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.spinner import Spinner, SpinnerOption
from kivy.uix.textinput import TextInput
from kivy.uix.image import Image
from kivy.uix.widget import Widget
from kivy.uix.behaviors import ButtonBehavior
from kivy.metrics import dp
from kivy.properties import ObjectProperty
from kivy.lang import Builder
from kivy.factory import Factory
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle, Line, Rectangle

from widgets.visual_widgets import StyledPopup as Popup, GoldButton
from widgets.class_mecanics import ShadowMechanics
from widgets.inventory_sprites import map_icon

from characterworkbench.ui.components import (
    SectionTitle,
    InventoryTitle,
    InventoryInputRow,
    InventorySlots,
    ResourceField,
    AmmunitionField,
    EquippedItemsGrid,
)
from characterworkbench.ui.ui_widgets import ColoredBox
from characterworkbench.ui.utils import data_path, saves_path, resource_path
from kivy.core.audio import SoundLoader
from kivy.app import App
from systems.campaign_notes_window import CampaignNotesWindow
import math

from openpyxl import load_workbook
import unicodedata
import os
import json
import copy

TITLE_BG = (75 / 255, 85 / 255, 99 / 255, 1)
SCROLL_BG = (79 / 255, 109 / 255, 122 / 255, 1)
PETROLEUM_BG = (15 / 255, 61 / 255, 62 / 255, 1)
ATTR_ROW_H = dp(40)
from kivy.lang import Builder
from kivy.factory import Factory

Builder.load_string(
    """
<CWSpinnerOption@SpinnerOption>:
    background_normal: ''
    background_down: ''
    background_color: 0.21, 0.15, 0.14, 0.98
    color: 0.98, 0.93, 0.86, 1
    font_name: 'MonSemiBold'
    height: dp(36)
    canvas.before:
        Color:
            rgba: 0.29, 0.20, 0.18, 0.96
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [10]
    canvas.after:
        Color:
            rgba: 0.90, 0.76, 0.62, 0.16
        Line:
            rounded_rectangle: (self.x, self.y, self.width, self.height, 10)
            width: 1.0
"""
)


class ThemedSpinnerOption(SpinnerOption):
    background_normal = ""
    background_down = ""
    background_color = SCROLL_BG
    color = (1, 1, 1, 1)
    font_name = "MonSemiBold"
    height = dp(36)


class BundleSlot(ButtonBehavior, FloatLayout):
    pass


DATA_DIR = data_path("data")


class MainScreen(Screen):
    def _load_catalogs(self):
        # Carga listas de armas, grimorios, propiedades y sets desde Objetos.xlsx
        self.armas_list = []
        self.grimorios_list = []
        self.propiedades_list = []
        self.set_list = []
        self.set_ac_bonus_map = {}
        try:
            wb = load_workbook(os.path.join(DATA_DIR, "Objetos.xlsx"), data_only=True)
            sheets = {name.lower(): name for name in wb.sheetnames}

            def _col_index(ws, candidates):
                headers = [
                    str(c.value or "").strip().lower()
                    for c in next(ws.iter_rows(min_row=1, max_row=1))
                ]

                # normalizar
                def _nx(x):
                    return x.replace(" ", "_")

                for cand in candidates:
                    for i, h in enumerate(headers):
                        if _nx(h) == _nx(cand):
                            return i
                return 0

            # Armas
            for sheet_name in ("infoarmas", "armas"):
                if sheet_name in sheets:
                    ws = wb[sheets[sheet_name]]
                    i = _col_index(ws, ("nombre", "arma"))
                    for row in ws.iter_rows(min_row=2, values_only=True):
                        val = row[i] if i < len(row) else None
                        if val:
                            name = str(val).strip()
                            if name and name not in self.armas_list:
                                self.armas_list.append(name)
                    break
            # Grimorios
            for sheet_name in ("infogrimorios", "grimorios"):
                if sheet_name in sheets:
                    ws = wb[sheets[sheet_name]]
                    i = _col_index(ws, ("nombre", "grimorio"))
                    for row in ws.iter_rows(min_row=2, values_only=True):
                        val = row[i] if i < len(row) else None
                        if val:
                            name = str(val).strip()
                            if name and name not in self.grimorios_list:
                                self.grimorios_list.append(name)
                    break
            # InfoGrimorios (nombre, subelemento y descripciones por rareza)
            self.grimorios_info = {}
            try:
                if "infogrimorios" in sheets:
                    ws = wb[sheets["infogrimorios"]]
                    headers = [
                        str(c.value or "").strip().lower()
                        for c in next(ws.iter_rows(min_row=1, max_row=1))
                    ]

                    def _gidx(name):
                        name = name.strip().lower()
                        for i, h in enumerate(headers):
                            if h.replace(" ", "_") == name.replace(" ", "_"):
                                return i
                        return -1

                    iname = _gidx("nombre")
                    isube = _gidx("subelemento")
                    ic = _gidx("comun")
                    ir = _gidx("raro")
                    ie = _gidx("epico")
                    il = _gidx("legendario")
                    for row in ws.iter_rows(min_row=2, values_only=True):
                        nm = str(
                            (row[iname] if iname != -1 and iname < len(row) else "")
                            or ""
                        ).strip()
                        if not nm:
                            continue
                        sub = str(
                            (row[isube] if isube != -1 and isube < len(row) else "")
                            or ""
                        ).strip()
                        descs = {
                            "comun": str(
                                (row[ic] if ic != -1 and ic < len(row) else "") or ""
                            ).strip(),
                            "raro": str(
                                (row[ir] if ir != -1 and ir < len(row) else "") or ""
                            ).strip(),
                            "epico": str(
                                (row[ie] if ie != -1 and ie < len(row) else "") or ""
                            ).strip(),
                            "legendario": str(
                                (row[il] if il != -1 and il < len(row) else "") or ""
                            ).strip(),
                        }
                        self.grimorios_info[nm.lower()] = {
                            "subelemento": sub,
                            "descs": descs,
                        }
            except Exception:
                pass
            # Hechizos (hechizo, subelemento, nivel, descripcion)
            self.hechizos_data = []
            try:
                if "hechizos" in sheets:
                    ws = wb[sheets["hechizos"]]
                    headers = [
                        str(c.value or "").strip().lower()
                        for c in next(ws.iter_rows(min_row=1, max_row=1))
                    ]

                    def _hidx(name):
                        name = name.strip().lower()
                        for i, h in enumerate(headers):
                            if h.replace(" ", "_") == name.replace(" ", "_"):
                                return i
                        return -1

                    ih = _hidx("hechizo")
                    isub = _hidx("subelemento")
                    inv = _hidx("nivel")
                    idesc = _hidx("descripcion")
                    if idesc == -1:
                        idesc = _hidx("descripciÃ³n")
                    for row in ws.iter_rows(min_row=2, values_only=True):
                        nom = str(
                            (row[ih] if ih != -1 and ih < len(row) else "") or ""
                        ).strip()
                        if not nom:
                            continue
                        sub = str(
                            (row[isub] if isub != -1 and isub < len(row) else "") or ""
                        ).strip()
                        try:
                            lvl = (
                                int(str(row[inv]).strip())
                                if (
                                    inv != -1
                                    and inv < len(row)
                                    and row[inv] is not None
                                )
                                else 0
                            )
                        except Exception:
                            lvl = 0
                        desc = str(
                            (row[idesc] if idesc != -1 and idesc < len(row) else "")
                            or ""
                        ).strip()
                        self.hechizos_data.append(
                            {
                                "nombre": nom,
                                "subelemento": sub,
                                "nivel": lvl,
                                "descripcion": desc,
                            }
                        )
            except Exception:
                pass
            # Propiedades (con detalles)
            self.propiedades_data = []
            if "propiedades" in sheets:
                ws = wb[sheets["propiedades"]]
                headers = [
                    str(c.value or "").strip().lower()
                    for c in next(ws.iter_rows(min_row=1, max_row=1))
                ]

                def _idx(name):
                    name = name.strip().lower()
                    for i, h in enumerate(headers):
                        if h.replace(" ", "_") == name.replace(" ", "_"):
                            return i
                    return -1

                ip = _idx("propiedad") if _idx("propiedad") != -1 else _idx("nombre")
                ir = _idx("rareza")
                ia = _idx("arma")
                idesc = _idx("descripcion")
                for row in ws.iter_rows(min_row=2, values_only=True):
                    nom = str(
                        (row[ip] if ip != -1 and ip < len(row) else "") or ""
                    ).strip()
                    if not nom:
                        continue
                    raw_r = str(
                        (row[ir] if ir != -1 and ir < len(row) else "") or ""
                    ).strip()
                    raw_a = str(
                        (row[ia] if ia != -1 and ia < len(row) else "") or ""
                    ).strip()
                    desc = str(
                        (row[idesc] if idesc != -1 and idesc < len(row) else "") or ""
                    ).strip()

                    def _split_set(s):
                        if not s:
                            return set()
                        parts = [
                            p.strip().lower()
                            for p in s.replace(";", ",").split(",")
                            if p and p.strip()
                        ]
                        return set(parts)

                    rec = {
                        "nombre": nom,
                        "rarezas": _split_set(raw_r),
                        "armas": _split_set(raw_a),
                        "descripcion": desc,
                    }
                    self.propiedades_data.append(rec)
                self.propiedades_list = [r["nombre"] for r in self.propiedades_data]
            # Sets y bonus de AC desde Bonus_AC
            if "bonus_ac" in sheets:
                ws = wb[sheets["bonus_ac"]]
                headers = [
                    str(c.value or "").strip().lower()
                    for c in next(ws.iter_rows(min_row=1, max_row=1))
                ]

                def _bidx(name):
                    name = name.strip().lower()
                    for i, h in enumerate(headers):
                        if h.replace(" ", "_") == name.replace(" ", "_"):
                            return i
                    return -1

                iset = _bidx("set")
                ibonus = _bidx("bonus")
                for row in ws.iter_rows(min_row=2, values_only=True):
                    set_name = str(
                        (row[iset] if iset != -1 and iset < len(row) else "") or ""
                    ).strip()
                    if not set_name:
                        continue
                    if set_name not in self.set_list:
                        self.set_list.append(set_name)
                    try:
                        bonus_value = float(
                            (row[ibonus] if ibonus != -1 and ibonus < len(row) else 0)
                            or 0
                        )
                    except Exception:
                        bonus_value = 0.0
                    self.set_ac_bonus_map[self._normalize_text(set_name)] = bonus_value
        except Exception:
            # En caso de error, dejar listas vacÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­as por ahora
            pass

    character = ObjectProperty(allownone=True)
    data_manager = ObjectProperty(allownone=True)

    def __init__(self, character=None, data_manager=None, **kwargs):
        super().__init__(**kwargs)
        self.character = character
        self.data_manager = data_manager
        self._entry_prompt_shown = False
        self._loaded_character_path = None
        self._campaign_notes_window = None

        self.armas_list = []
        self.grimorios_list = []
        self.propiedades_list = []
        # Cargar catÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¡logos iniciales (armas, grimorios, propiedades)
        self._load_catalogs()

        self._overlay = None
        self._bundle_panel = None
        self._current_tier = 0
        self._bundle_items = []
        self._system_mode = getattr(self, "_system_mode", "DungeonCraft")
        self.equip_shadow_mode = False
        # Estado general
        self._level = 1
        self._xp_accum = 0
        # Wizard creaciÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n
        self._wizard_ctx = {
            "nombre": "",
            "raza": "",
            "oficio": "",
            "clase": "",
            "subclase": "",
            "raza_depende_oficio": False,
        }
        self._raza_depends = {}
        # Estado para reglas de raza/oficio y entidades
        self._race_bonus_applied = {}
        self._default_hp = 0
        self._default_alma = 0
        self._race_ac_base = 0
        self._race_hp_base = 0
        self._villager_bonus_map = {}
        self._ent_second_prompt_active = False
        # Sombras (por personaje)
        self._shadows = []
        self._shadow_subclass_set = False

        # MecÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¡nicas de clase (Sombras, etc.)
        self.mechanics = ShadowMechanics(DATA_DIR)

        root = BoxLayout(orientation="horizontal", spacing=6, padding=6)
        self.add_widget(root)
        self._sheet_root = root
        self._static_sheet_widgets = []
        self._custom_system_active = False
        self._custom_system_name = None
        self._custom_system_path = None
        self._custom_system_payload = None
        self._custom_runtime_controller = None
        self._custom_runtime_preview = None
        self._custom_runtime_host = None
        self._asset = lambda name: resource_path(os.path.join("assets", "images", name))
        self._dm_bg_path = self._asset("background_dm.png")
        from kivy.graphics import Color as _BGColor, Rectangle as _BGRectangle
        with self.canvas.before:
            self._bg_tint = _BGColor(1, 1, 1, 0.28)
            self._bg_rect = _BGRectangle(source=self._dm_bg_path)
            self._bg_overlay_color = _BGColor(0.10, 0.07, 0.07, 0.30)
            self._bg_overlay = _BGRectangle()
        self.bind(pos=self._update_bg_art, size=self._update_bg_art)
        self._update_bg_art()

        def _style_inventory_box(box, fill_rgba=(0.30, 0.22, 0.18, 0.84), border_rgba=(0.88, 0.74, 0.60, 0.18), glow_rgba=(0.98, 0.88, 0.78, 0.06), radius=dp(8)):
            from kivy.graphics import Color as _Color, RoundedRectangle as _RoundedRectangle, Line as _Line
            with box.canvas.before:
                box._rf_fill_color = _Color(*fill_rgba)
                box._rf_fill = _RoundedRectangle(radius=[radius])
                box._rf_glow_color = _Color(*glow_rgba)
                box._rf_glow = _RoundedRectangle(radius=[max(dp(4), radius - dp(2))])
            with box.canvas.after:
                box._rf_border_color = _Color(*border_rgba)
                box._rf_border = _Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, radius))

            def _update_box(*_args):
                x, y = box.pos
                w, h = box.size
                box._rf_fill.pos = (x, y)
                box._rf_fill.size = (w, h)
                box._rf_glow.pos = (x + dp(3), y + h * 0.52)
                box._rf_glow.size = (max(0, w - dp(6)), max(0, h * 0.24))
                box._rf_border.rounded_rectangle = (x, y, w, h, radius)

            box.bind(pos=_update_box, size=_update_box)
            _update_box()

        def _style_inventory_input_widget(widget, fg=(0.98, 0.93, 0.86, 1), hint=(0.78, 0.72, 0.66, 0.92), center=False):
            widget.background_normal = ""
            widget.background_active = ""
            widget.background_color = (0, 0, 0, 0)
            widget.foreground_color = fg
            widget.cursor_color = fg
            if hasattr(widget, "hint_text_color"):
                widget.hint_text_color = hint
            if center:
                widget.halign = "center"

        def _style_inventory_spinner_widget(widget, fg=(0.98, 0.93, 0.86, 1)):
            widget.background_normal = ""
            widget.background_color = (0, 0, 0, 0)
            widget.color = fg

        def _style_character_title_box(box, fill_rgba=(0.34, 0.24, 0.20, 0.86), border_rgba=(0.88, 0.74, 0.60, 0.18), glow_rgba=(0.98, 0.88, 0.78, 0.06), radius=dp(8)):
            from kivy.graphics import Color as _Color, RoundedRectangle as _RoundedRectangle, Line as _Line
            with box.canvas.before:
                box._cf_fill_color = _Color(*fill_rgba)
                box._cf_fill = _RoundedRectangle(radius=[radius])
                box._cf_glow_color = _Color(*glow_rgba)
                box._cf_glow = _RoundedRectangle(radius=[max(dp(4), radius - dp(2))])
            with box.canvas.after:
                box._cf_border_color = _Color(*border_rgba)
                box._cf_border = _Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, radius))

            def _update_box(*_args):
                x, y = box.pos
                w, h = box.size
                box._cf_fill.pos = (x, y)
                box._cf_fill.size = (w, h)
                box._cf_glow.pos = (x + dp(3), y + h * 0.52)
                box._cf_glow.size = (max(0, w - dp(6)), max(0, h * 0.24))
                box._cf_border.rounded_rectangle = (x, y, w, h, radius)

            box.bind(pos=_update_box, size=_update_box)
            _update_box()

        def _style_character_input_widget(widget, fg=(0.20, 0.14, 0.12, 1), hint=(0.42, 0.32, 0.26, 0.9)):
            widget.background_normal = ""
            widget.background_active = ""
            widget.background_color = (0, 0, 0, 0)
            widget.foreground_color = fg
            widget.cursor_color = fg
            try:
                widget.selection_color = (0.55, 0.36, 0.20, 0.22)
            except Exception:
                pass
            try:
                widget.disabled_foreground_color = fg
            except Exception:
                pass
            if hasattr(widget, "hint_text_color"):
                widget.hint_text_color = hint
            widget.font_size = "16sp"
            widget.padding = [dp(12), dp(10), dp(8), dp(8)]

        # RIGHT (inventario)
        right = BoxLayout(orientation="vertical", spacing=6, size_hint_x=0.48)
        right.add_widget(InventoryTitle("Inventario"))
        self.inventory_slots = InventorySlots(
            tier=self._current_tier, num_cols=2, parent_screen=self
        )
        self.inventory_input = InventoryInputRow(
            self.inventory_slots,
            self.armas_list,
            self.grimorios_list,
            self.propiedades_list,
        )
        self.inventory_input.on_add_callback = self.on_add_inventory_item
        self.inventory_input.on_add_bundle_callback = self.on_add_bundle_clicked
        # Actualizar habilitado de Tipo segÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Âºn el texto que se escriba (arma/grimorio -> ignorar Tipo)
        try:
            self.inventory_input.text_input.fbind(
                "text", lambda *_: self._update_type_spinner_from_input()
            )
        except Exception:
            pass
        tier_row = BoxLayout(
            orientation="horizontal", size_hint_y=None, height=dp(40), spacing=6
        )
        tier_title_box = ColoredBox(
            color=TITLE_BG, radius=6, size_hint_x=None, width=dp(60), size_hint_y=None, height=dp(40)
        )
        _style_inventory_box(
            tier_title_box,
            fill_rgba=(0.34, 0.24, 0.20, 0.86),
            border_rgba=(0.86, 0.74, 0.60, 0.18),
        )
        tier_title_box.add_widget(
            Label(
                text="Tier",
                color=(0.98, 0.93, 0.86, 1),
                font_name="MonBold",
            )
        )
        tier_row.add_widget(tier_title_box)
        tier_spinner_box = ColoredBox(
            color=TITLE_BG, radius=6, size_hint_x=None, width=dp(36), size_hint_y=None, height=dp(40)
        )
        _style_inventory_box(
            tier_spinner_box,
            fill_rgba=(0.22, 0.16, 0.15, 0.88),
            border_rgba=(0.82, 0.70, 0.58, 0.18),
        )
        self.tier_spinner = Spinner(
            text=str(self._current_tier),
            values=[str(i) for i in range(0, 6)],
            size_hint=(1, 1),
            font_name="MonSemiBold",
            background_normal="",
            background_color=(0, 0, 0, 0),
            color=(1, 1, 1, 1),
            option_cls=Factory.CWSpinnerOption,
        )
        _style_inventory_spinner_widget(self.tier_spinner)
        self.tier_spinner.bind(text=self.on_tier_changed)
        tier_spinner_box.add_widget(self.tier_spinner)
        tier_row.add_widget(tier_spinner_box)
        tier_icon_box = ColoredBox(
            color=TITLE_BG,
            radius=6,
            size_hint_x=None,
            width=dp(48),
            size_hint_y=None,
            height=dp(40),
        )
        _style_inventory_box(
            tier_icon_box,
            fill_rgba=(0.22, 0.16, 0.15, 0.88),
            border_rgba=(0.82, 0.70, 0.58, 0.18),
        )
        tier_icon_box.padding = 1
        self.tier_icon = Image(
            source=self._asset(f"tier{self._current_tier}.png"),
            allow_stretch=True,
            keep_ratio=True,
        )
        tier_icon_box.add_widget(self.tier_icon)
        tier_row.add_widget(tier_icon_box)
        def _make_currency_box(icon_source):
            box = ColoredBox(
                color=TITLE_BG,
                radius=6,
                size_hint_x=None,
                width=dp(88),
                size_hint_y=None,
                height=dp(40),
            )
            _style_inventory_box(
                box,
                fill_rgba=(0.22, 0.16, 0.15, 0.88),
                border_rgba=(0.86, 0.74, 0.60, 0.18),
            )
            icon = Image(
                source=icon_source,
                size_hint=(None, 1),
                width=dp(26),
                allow_stretch=True,
                keep_ratio=True,
            )
            inp = TextInput(
                text="0",
                multiline=False,
                input_filter="int",
                font_name="MonBold",
                background_normal="",
                background_active="",
                background_color=(0, 0, 0, 0),
                foreground_color=(1, 1, 1, 1),
                halign="center",
            )
            _style_inventory_input_widget(inp, center=True)
            box.add_widget(icon)
            box.add_widget(inp)
            return box, inp

        gold_box, self.gold_input = _make_currency_box(self._asset("gold_ingot.png"))
        emerald_box, self.emerald_input = _make_currency_box(self._asset("emerald.png"))
        tier_row.add_widget(gold_box)
        tier_row.add_widget(emerald_box)
        try:
            self.gold_input.fbind("text", lambda *_: self._write_autosave())
            self.emerald_input.fbind("text", lambda *_: self._write_autosave())
        except Exception:
            pass
        right.add_widget(self.inventory_input)
        # Opciones de inserciÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n: Rareza, Tipo, Cantidad, Set (dos filas)
        inv_opts_row1 = BoxLayout(
            orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
        )
        # Rareza con imagen de tÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­tulo
        rarity_box = ColoredBox(
            color=TITLE_BG, radius=6, size_hint_x=1, size_hint_y=None, height=dp(40)
        )
        _style_inventory_box(
            rarity_box,
            fill_rgba=(0.33, 0.24, 0.20, 0.86),
            border_rgba=(0.88, 0.74, 0.60, 0.18),
        )
        rarity_img = Image(
            source=self._asset("quality.png"),
            size_hint_x=None,
            width=dp(50),
            size_hint_y=1,
        )
        self.rarity_spinner = Spinner(
            text="comun",
            values=["comun", "raro", "epico", "legendario"],
            background_normal="",
            background_color=(0, 0, 0, 0),
            color=(1, 1, 1, 1),
            font_name="MonSemiBold",
            option_cls=Factory.CWSpinnerOption,
        )
        _style_inventory_spinner_widget(self.rarity_spinner)
        rarity_box.add_widget(rarity_img)
        rarity_box.add_widget(self.rarity_spinner)
        inv_opts_row1.add_widget(rarity_box)
        # Tipo con imagen de tÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­tulo
        type_box = ColoredBox(
            color=TITLE_BG, radius=6, size_hint_x=1, size_hint_y=None, height=dp(40)
        )
        _style_inventory_box(
            type_box,
            fill_rgba=(0.33, 0.24, 0.20, 0.86),
            border_rgba=(0.88, 0.74, 0.60, 0.18),
        )
        type_img = Image(
            source=self._asset("equipment.png"),
            size_hint_x=None,
            width=dp(50),
            size_hint_y=1,
        )
        self.type_spinner = Spinner(
            text="Objeto",
            values=[
                "Objeto",
                "Casco",
                "Pechera",
                "Leggins",
                "Botas",
                "Brazalete",
                "Collar",
                "Pulsera",
                "Pendientes",
            ],
            background_normal="",
            background_color=(0, 0, 0, 0),
            color=(1, 1, 1, 1),
            font_name="MonSemiBold",
            option_cls=Factory.CWSpinnerOption,
        )
        _style_inventory_spinner_widget(self.type_spinner)
        type_box.add_widget(type_img)
        type_box.add_widget(self.type_spinner)
        inv_opts_row1.add_widget(type_box)
        right.add_widget(inv_opts_row1)
        # Segunda fila: Cantidad y Set
        inv_opts_row2 = BoxLayout(
            orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
        )
        # Cantidad
        qty_box = ColoredBox(
            color=TITLE_BG, radius=6, size_hint_x=1, size_hint_y=None, height=dp(40)
        )
        _style_inventory_box(
            qty_box,
            fill_rgba=(0.33, 0.24, 0.20, 0.86),
            border_rgba=(0.88, 0.74, 0.60, 0.18),
        )
        qty_lbl = Label(
            text="Cantidad",
            color=(0.98, 0.93, 0.86, 1),
            font_name="MonBold",
            size_hint_x=None,
            width=dp(80),
        )
        self.qty_input = TextInput(
            font_name="MonSemiBold",
            text="1",
            multiline=False,
            input_filter="int",
            background_normal="",
            background_color=(0, 0, 0, 0),
            foreground_color=(1, 1, 1, 1),
            halign="center",
        )
        _style_inventory_input_widget(self.qty_input, center=True)
        qty_box.add_widget(qty_lbl)
        qty_box.add_widget(self.qty_input)
        inv_opts_row2.add_widget(qty_box)
        # Set con imagen de tÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­tulo
        set_box = ColoredBox(
            color=TITLE_BG, radius=6, size_hint_x=1, size_hint_y=None, height=dp(40)
        )
        _style_inventory_box(
            set_box,
            fill_rgba=(0.33, 0.24, 0.20, 0.86),
            border_rgba=(0.88, 0.74, 0.60, 0.18),
        )
        set_img = Image(
            source=self._asset("set.png"),
            size_hint_x=None,
            width=dp(50),
            size_hint_y=1,
        )
        self.set_spinner = Spinner(
            text="Ninguno",
            values=["Ninguno"],
            background_normal="",
            background_color=(0, 0, 0, 0),
            color=(1, 1, 1, 1),
            font_name="MonSemiBold",
            option_cls=Factory.CWSpinnerOption,
        )
        _style_inventory_spinner_widget(self.set_spinner)
        set_box.add_widget(set_img)
        set_box.add_widget(self.set_spinner)
        inv_opts_row2.add_widget(set_box)
        right.add_widget(inv_opts_row2)
        right.add_widget(tier_row)
        right.add_widget(self.inventory_slots)

        # LEFT
        left = BoxLayout(orientation="vertical", spacing=6)
        left.add_widget(SectionTitle("Personaje"))

        # Bloque de informaciÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n de personaje (dos columnas)
        # EstÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â©tica: input a la izquierda y tÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­tulo a la derecha
        # - TÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­tulos como los del equipo (fondo TITLE_BG, 40dp, redondeado)
        # - TextInput igual al de inventario pero mÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¡s ancho (expande)
        char_info = BoxLayout(orientation="horizontal", spacing=4, size_hint_y=None)

        def _make_title(text: str):
            # Caja de tÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­tulo con ancho dinÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¡mico (ajustado al texto)
            box = BoxLayout(size_hint=(None, None), height=dp(40))
            from kivy.graphics import Color, RoundedRectangle

            with box.canvas.before:
                Color(*TITLE_BG)
                box._rect = RoundedRectangle(pos=box.pos, size=box.size, radius=[6])
            box.bind(pos=lambda inst, _v: setattr(inst._rect, "pos", inst.pos))
            box.bind(size=lambda inst, _v: setattr(inst._rect, "size", inst.size))
            _style_character_title_box(box)
            lbl = Label(
                text=text,
                color=(0.98, 0.93, 0.86, 1),
                font_name="MonExtraBold",
                font_size="16sp",
                halign="center",
                valign="middle",
            )

            def _recalc_width(*_):
                try:
                    lbl.texture_update()
                except Exception:
                    pass
                pad = dp(24)
                minw = dp(120)
                box.width = max((lbl.texture_size[0] or 0) + pad, minw)

            lbl.bind(text=_recalc_width)
            box.add_widget(lbl)
            _recalc_width()
            return box

        def _make_input():
            # Igual que el TextInput de InventoryInputRow ("Nombre del objeto")
            from kivy.graphics import Color as _Color, RoundedRectangle as _RoundedRectangle, Line as _Line
            wrap = BoxLayout(size_hint=(1, None), height=dp(40))
            inp = TextInput(
                multiline=False,
                font_name="MonBold",
                size_hint=(1, 1),
                background_normal="",
                background_active="",
                foreground_color=(0.20, 0.14, 0.12, 1),
                cursor_color=(0.35, 0.22, 0.18, 1),
                hint_text_color=(0.42, 0.32, 0.26, 0.9),
            )
            _style_character_input_widget(inp)
            wrap.text_input = inp

            with wrap.canvas.before:
                wrap._cf_shadow_color = _Color(0, 0, 0, 0.18)
                wrap._cf_shadow = _RoundedRectangle(radius=[dp(10)])
                wrap._cf_fill_color = _Color(0.88, 0.80, 0.68, 0.92)
                wrap._cf_fill = _RoundedRectangle(radius=[dp(10)])
                wrap._cf_glow_color = _Color(1.0, 0.96, 0.88, 0.08)
                wrap._cf_glow = _RoundedRectangle(radius=[dp(8)])
            with wrap.canvas.after:
                wrap._cf_border_color = _Color(0.62, 0.46, 0.32, 0.22)
                wrap._cf_border = _Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(10)))

            def _update_input_bg(*_args):
                x, y = wrap.pos
                w, h = wrap.size
                wrap._cf_shadow.pos = (x, y - dp(1))
                wrap._cf_shadow.size = (w, h)
                wrap._cf_fill.pos = (x, y)
                wrap._cf_fill.size = (w, h)
                wrap._cf_glow.pos = (x + dp(3), y + dp(3))
                wrap._cf_glow.size = (max(0, w - dp(6)), max(0, h - dp(6)))
                wrap._cf_border.rounded_rectangle = (x, y, w, h, dp(10))

            wrap.bind(pos=_update_input_bg, size=_update_input_bg)
            wrap.add_widget(inp)
            _update_input_bg()
            return wrap

        # Exponer helpers para otros mÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â©todos de la clase que los usan
        self._make_title = _make_title
        self._make_input = _make_input

        # Columnas
        from kivy.uix.gridlayout import GridLayout as _Grid

        col1 = _Grid(cols=1, spacing=6, size_hint_y=None)
        col1.bind(minimum_height=col1.setter("height"))
        col2 = _Grid(cols=1, spacing=6, size_hint_y=None)
        col2.bind(minimum_height=col2.setter("height"))

        self.char_fields = {}

        def _add_field(column, label_text, key):
            # Fila: [TÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­tulo | TextInput]
            row = BoxLayout(
                orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
            )
            title_box = _make_title(label_text)
            inp_wrap = _make_input()
            inp = inp_wrap.text_input
            # Filtro para A.C
            if key == "ac":
                inp.input_filter = "int"
                inp.hint_text = ""
            row.add_widget(title_box)
            row.add_widget(inp_wrap)
            column.add_widget(row)
            self.char_fields[key] = inp

        # Columna 1
        _add_field(col1, "Nombre", "nombre")
        _add_field(col1, "Raza", "raza")
        _add_field(col1, "Oficio", "oficio")
        try:
            self.job_title_box = col1.children[0].children[1]
        except Exception:
            self.job_title_box = None

        # Fila combinada: HP y Alma (numÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â©ricos) en dos columnas
        row_hp_alma = BoxLayout(
            orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
        )
        # HP
        hp_block = BoxLayout(
            orientation="horizontal", spacing=6, size_hint=(0.5, None), height=dp(40)
        )
        hp_title = _make_title("HP")
        hp_input_wrap = _make_input()
        hp_input = hp_input_wrap.text_input
        hp_input.input_filter = "int"
        hp_block.add_widget(hp_title)
        hp_block.add_widget(hp_input_wrap)
        # Alma
        alma_block = BoxLayout(
            orientation="horizontal", spacing=6, size_hint=(0.5, None), height=dp(40)
        )
        alma_title = _make_title("Alma")
        alma_input_wrap = _make_input()
        alma_input = alma_input_wrap.text_input
        alma_input.input_filter = "int"
        alma_block.add_widget(alma_title)
        alma_block.add_widget(alma_input_wrap)
        self.alma_title_box = alma_title

        row_hp_alma.add_widget(hp_block)
        row_hp_alma.add_widget(alma_block)
        col1.add_widget(row_hp_alma)

        self.char_fields["hp"] = hp_input
        self.char_fields["alma"] = alma_input
        try:
            self.char_fields["alma"].fbind("text", lambda *_: self._update_potencia())
        except Exception:
            pass

        # Fila global: Puntos disponibles (readonly) + Curar + Potencia
        # Enlazar raza/oficio para aplicar bonus y recalcular HP/AC/Alma
        try:
            self.char_fields["raza"].fbind(
                "text", lambda *_: self._on_race_or_job_changed()
            )
        except Exception:
            pass
        try:
            self.char_fields["oficio"].fbind(
                "text", lambda *_: self._on_race_or_job_changed()
            )
        except Exception:
            pass
        try:
            self.char_fields["raza_especial"].fbind(
                "text", lambda *_: self._on_race_or_job_changed()
            )
        except Exception:
            pass
        stats_row = BoxLayout(
            orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
        )
        # Puntos disponibles
        pd_title = _make_title("Puntos disponibles")
        pd_input_wrap = _make_input()
        pd_input = pd_input_wrap.text_input
        pd_input.input_filter = "int"
        pd_input.readonly = True
        pd_input.text = "0"
        pd_input_wrap.size_hint = (None, None)
        pd_input_wrap.width = dp(80)
        # Botones
        btn_curar = GoldButton(
            text="Curar", size_hint=(None, None), width=dp(120), font_size="16sp"
        )
        # GoldButton pisa height en __init__; ajustamos despuÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â©s
        btn_curar.size_hint_y = None
        btn_curar.height = dp(40)
        self.btn_est = None
        self.btn_curar = btn_curar
        _style_inventory_box(
            btn_curar,
            fill_rgba=(0.24, 0.42, 0.29, 0.96),
            border_rgba=(0.84, 0.96, 0.88, 0.20),
            glow_rgba=(0.82, 0.98, 0.88, 0.12),
            radius=dp(10),
        )
        # Potencia
        pot_title = _make_title("Potencia")
        pot_input_wrap = _make_input()
        pot_input = pot_input_wrap.text_input
        pot_input.input_filter = "int"
        pot_input_wrap.size_hint = (None, None)
        pot_input_wrap.width = dp(80)
        # Velocidad
        vel_title = _make_title("Vel")
        vel_input_wrap = _make_input()
        vel_input = vel_input_wrap.text_input
        vel_input.input_filter = "int"
        vel_input_wrap.size_hint = (None, None)
        vel_input_wrap.width = dp(72)
        self.pd_title_box = pd_title
        self.pot_title_box = pot_title

        # Ensamblado
        stats_row.add_widget(pd_title)
        stats_row.add_widget(pd_input_wrap)
        stats_row.add_widget(btn_curar)
        stats_row.add_widget(pot_title)
        stats_row.add_widget(pot_input_wrap)
        stats_row.add_widget(vel_title)
        stats_row.add_widget(vel_input_wrap)

        self.char_fields["puntos_disponibles"] = pd_input
        self.char_fields["potencia"] = pot_input
        self.char_fields["velocidad"] = vel_input

        # Columna 2
        _add_field(col2, "Clase", "clase")
        _add_field(col2, "Subclase", "subclase")
        _add_field(col2, "Raza especial", "raza_especial")
        _add_field(col2, "A.C", "ac")
        try:
            self.class_title_box = col2.children[3].children[1]
            self.subclass_title_box = col2.children[2].children[1]
            self.special_race_title_box = col2.children[1].children[1]
        except Exception:
            self.class_title_box = None
            self.subclass_title_box = None
            self.special_race_title_box = None
        try:
            self.char_fields["raza_especial"].fbind(
                "text", lambda *_: self._on_race_or_job_changed()
            )
        except Exception:
            pass

        # Reparto horizontal y altura dinÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¡mica
        col1.size_hint_x = 0.5
        col2.size_hint_x = 0.5
        char_info.add_widget(col1)
        char_info.add_widget(col2)

        def _sync_height(*_):
            try:
                char_info.height = max(col1.height, col2.height)
            except Exception:
                pass

        col1.bind(height=_sync_height)
        col2.bind(height=_sync_height)
        _sync_height()

        left.add_widget(char_info)
        # Ahora sÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­, insertar la fila global de puntos y potencia debajo del bloque de informaciÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n
        left.add_widget(stats_row)

        # ===== Fila de Nivel / XP =====
        lvl_row = BoxLayout(
            orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
        )

        # Helpers XP
        def _xp_required(level: int) -> int:
            if getattr(self, "_system_mode", "DungeonCraft") == "D&D":
                dnd_deltas = {
                    1: 300,
                    2: 600,
                    3: 1800,
                    4: 3800,
                    5: 7500,
                    6: 9000,
                    7: 11000,
                    8: 14000,
                    9: 16000,
                    10: 21000,
                    11: 15000,
                    12: 20000,
                    13: 20000,
                    14: 25000,
                    15: 30000,
                    16: 30000,
                    17: 40000,
                    18: 40000,
                    19: 50000,
                }
                return int(dnd_deltas.get(int(level or 1), 10**9))
            if level <= 5:
                return 300 + 300 * (level - 1)
            elif level <= 10:
                return 1500 + 600 * (level - 5)
            else:
                return 1500 + 600 * (10 - 5)

        # TÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­tulo dinÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¡mico "Nivel N"
        self._lvl_title_box = _make_title(f"Nivel {self._level}")
        lvl_row.add_widget(self._lvl_title_box)

        # Entrada de XP ganada
        self._xp_gain_input_wrap = _make_input()
        self._xp_gain_input = self._xp_gain_input_wrap.text_input
        # Acepta tambiÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â©n negativos; sin filtro para permitir '-'
        self._xp_gain_input.input_filter = None
        self._xp_gain_input_wrap.size_hint = (None, None)
        self._xp_gain_input_wrap.width = dp(110)
        self._xp_gain_input.multiline = False
        lvl_row.add_widget(self._xp_gain_input_wrap)

        # Visual de progreso XP: current/required
        from kivy.graphics import Color, RoundedRectangle

        self._xp_display_box = BoxLayout(size_hint=(1, None), height=dp(40))
        with self._xp_display_box.canvas.before:
            Color(*SCROLL_BG)
            self._xp_display_box._rect = RoundedRectangle(
                pos=self._xp_display_box.pos, size=self._xp_display_box.size, radius=[6]
            )
        self._xp_display_box.bind(
            pos=lambda inst, _v: setattr(inst._rect, "pos", inst.pos)
        )
        self._xp_display_box.bind(
            size=lambda inst, _v: setattr(inst._rect, "size", inst.size)
        )
        self._xp_display_label = Label(
            text=f"{self._xp_accum}/{_xp_required(self._level)}",
            color=(1.0, 0.98, 0.95, 1),
            font_name="MonExtraBold",
            halign="center",
            valign="middle",
        )
        self._xp_display_label.bind(
            size=lambda inst, val: setattr(inst, "text_size", val)
        )
        self._xp_display_box.add_widget(self._xp_display_label)
        _style_character_title_box(
            self._xp_display_box,
            fill_rgba=(0.22, 0.16, 0.15, 0.90),
            border_rgba=(0.86, 0.74, 0.62, 0.18),
            glow_rgba=(0.30, 0.94, 0.84, 0.12),
            radius=dp(8),
        )
        lvl_row.add_widget(self._xp_display_box)

        # BotÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n +Lvl
        self._btn_lvl_up = GoldButton(text="+Lvl", size_hint=(None, None), width=dp(80))
        self._btn_lvl_up.size_hint_y = None
        self._btn_lvl_up.height = dp(40)
        _style_inventory_box(
            self._btn_lvl_up,
            fill_rgba=(0.46, 0.18, 0.20, 0.96),
            border_rgba=(0.98, 0.82, 0.84, 0.20),
            glow_rgba=(0.98, 0.70, 0.74, 0.12),
            radius=dp(10),
        )
        lvl_row.add_widget(self._btn_lvl_up)

        # LÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³gica de botÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n +Lvl
        def _award_points_for_level(new_level: int) -> int:
            if getattr(self, "_system_mode", "DungeonCraft") == "D&D":
                return 2 if int(new_level or 0) in (4, 8, 12, 16, 19) else 0
            if 2 <= new_level <= 4:
                return 2
            if 5 <= new_level <= 7:
                return 3
            if 8 <= new_level <= 9:
                return 4
            if new_level >= 10:
                return 1
            return 0

        def _update_lvl_ui():
            # Actualiza tÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­tulo y display de XP
            try:
                # children[0] es el Label aÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â±adido al tÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­tulo
                self._lvl_title_box.children[0].text = f"Nivel {self._level}"
            except Exception:
                pass
            self._xp_display_label.text = (
                f"{self._xp_accum}/{_xp_required(self._level)}"
            )
            try:
                self._update_class_buttons()
            except Exception:
                pass
            try:
                if (
                    getattr(self, "_shadow_skills_refresh", None)
                    and getattr(self, "_shadow_detail_panel", None)
                    and getattr(
                        getattr(self, "_shadow_detail_panel", None), "parent", None
                    )
                ):
                    self._shadow_skills_refresh()
            except Exception:
                pass

        self._update_lvl_ui = _update_lvl_ui
        self._xp_required_fn = _xp_required

        def _on_lvl_plus(*_):
            txt = (self._xp_gain_input.text or "0").strip()
            try:
                gain = int(txt) if txt else 0
            except Exception:
                gain = 0
            self._xp_gain_input.text = ""
            if gain <= 0:
                _update_lvl_ui()
                return
            # Sumar (o restar) XP y evitar valores negativos acumulados
            self._xp_accum = max(0, int(self._xp_accum) + gain)
            total_points = 0
            # Subir niveles mientras alcance
            while self._xp_accum >= _xp_required(self._level):
                self._xp_accum -= _xp_required(self._level)
                self._level += 1
                total_points += _award_points_for_level(self._level)
            if total_points:
                # Actualizar puntos disponibles
                try:
                    cur_pd = int(self.char_fields["puntos_disponibles"].text or "0")
                except Exception:
                    cur_pd = 0
                self.char_fields["puntos_disponibles"].text = str(cur_pd + total_points)
            try:
                if getattr(self, "_system_mode", "DungeonCraft") == "D&D":
                    prof = 2 + max(0, (int(self._level or 1) - 1) // 4)
                    if self.char_fields.get("potencia"):
                        self.char_fields["potencia"].text = str(min(6, prof))
            except Exception:
                pass
            _update_lvl_ui()

        self._btn_lvl_up.bind(on_release=_on_lvl_plus)
        try:
            self._xp_gain_input.bind(on_text_validate=_on_lvl_plus)
        except Exception:
            pass

        # NOTA: movemos la fila de nivel dentro del bloque izquierdo del par atributos/botones

        # Bloques izquierdo/derecho: atributos 2x3 debajo de Nivel/XP
        # Estado y helpers
        self._attr_state = getattr(self, "_attr_state", "creacion")
        self._attr_baseline = getattr(self, "_attr_baseline", {})
        self.attr_fields = getattr(self, "attr_fields", {})
        self.attr_mod_fields = getattr(self, "attr_mod_fields", {})
        self._attr_row_parts = getattr(self, "_attr_row_parts", {})
        self.attr_values = getattr(self, "attr_values", {})

        def _ti_int(_ti):
            try:
                return int(_ti.text or "0")
            except Exception:
                return 0

        def _set_pd(val):
            self.char_fields["puntos_disponibles"].text = str(max(0, int(val)))

        def _get_pd():
            return _ti_int(self.char_fields["puntos_disponibles"])

        def _set_attr(key, val):
            val = max(0, int(val))
            self.attr_values[key] = val
            self.attr_fields[key].text = str(val)
            try:
                if getattr(self, "_system_mode", "DungeonCraft") == "D&D":
                    self._refresh_dnd_modifiers()
            except Exception:
                pass
            try:
                self._update_potencia()
            except Exception:
                pass

        try:
            btn_curar.bind(on_release=lambda *_: self._on_heal_pressed())
        except Exception:
            pass

        blocks_row = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None)

        attrs_container = BoxLayout(
            orientation="horizontal", spacing=6, size_hint=(1, None)
        )
        col_l = GridLayout(cols=1, spacing=6, size_hint_y=None)
        col_l.bind(minimum_height=col_l.setter("height"))
        col_r = GridLayout(cols=1, spacing=6, size_hint_y=None)
        col_r.bind(minimum_height=col_r.setter("height"))

        def _attr_row(label_text, key):
            row = BoxLayout(
                orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
            )
            title = BoxLayout(size_hint=(None, None), height=dp(40), width=dp(70))
            from kivy.graphics import Color, RoundedRectangle

            with title.canvas.before:
                Color(*TITLE_BG)
                title._rect = RoundedRectangle(
                    pos=title.pos, size=title.size, radius=[6]
                )
            title.bind(pos=lambda inst, _v: setattr(inst._rect, "pos", inst.pos))
            title.bind(size=lambda inst, _v: setattr(inst._rect, "size", inst.size))
            _style_character_title_box(title)
            t_lbl = Label(
                text=label_text,
                color=(0.98, 0.93, 0.86, 1),
                font_name="MonExtraBold",
                font_size="16sp",
                halign="center",
                valign="middle",
                shorten=True,
            )
            t_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            title.add_widget(t_lbl)
            btn_minus = GoldButton(text="-", size_hint=(None, None), width=dp(40))
            btn_plus = GoldButton(text="+", size_hint=(None, None), width=dp(40))
            for b in (btn_minus, btn_plus):
                b.size_hint_y = None
                b.height = dp(40)
                b.font_size = "18sp"
            _style_inventory_box(
                btn_minus,
                fill_rgba=(0.38, 0.22, 0.18, 0.96),
                border_rgba=(0.92, 0.78, 0.66, 0.18),
                glow_rgba=(0.98, 0.84, 0.74, 0.08),
                radius=dp(8),
            )
            _style_inventory_box(
                btn_plus,
                fill_rgba=(0.46, 0.18, 0.20, 0.96),
                border_rgba=(0.98, 0.82, 0.84, 0.20),
                glow_rgba=(0.98, 0.70, 0.74, 0.10),
                radius=dp(8),
            )
            val_input_wrap = self._make_input()
            val_input = val_input_wrap.text_input
            val_input.input_filter = "int"
            val_input.readonly = True
            val_input_wrap.size_hint = (None, None)
            val_input_wrap.width = dp(45)
            val_input.halign = "center"
            val_input.text = str(self.attr_values.get(key, 0))
            self.attr_fields[key] = val_input
            mod_input_wrap = self._make_input()
            mod_input = mod_input_wrap.text_input
            mod_input.input_filter = "int"
            mod_input.readonly = True
            mod_input_wrap.size_hint = (None, None)
            mod_input_wrap.width = dp(45)
            mod_input.halign = "center"
            mod_input.text = "0"
            self.attr_mod_fields[key] = mod_input

            # Usar el primer tÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­tulo como referencia para sincronizar la altura de botones de la derecha
            if not hasattr(self, "_attr_title_ref"):
                self._attr_title_ref = title

                def _sync_right_btn_h(inst, val):
                    try:
                        self.btn_class_mech.height = val
                        self.btn_class_sk.height = val
                        self.btn_right_reserved.height = val
                    except Exception:
                        pass

                try:
                    title.bind(height=_sync_right_btn_h)
                    _sync_right_btn_h(title, title.height)
                except Exception:
                    pass

            def on_plus(*_):
                cur = self.attr_values.get(key, 0)
                if self._attr_state == "creacion":
                    _set_attr(key, cur + 1)
                else:
                    pd = _get_pd()
                    if pd > 0:
                        _set_attr(key, cur + 1)
                        _set_pd(pd - 1)
                try:
                    self._recalc_combat_stats()
                except Exception:
                    pass

            def on_minus(*_):
                cur = self.attr_values.get(key, 0)
                if self._attr_state == "creacion":
                    if cur > 0:
                        _set_attr(key, cur - 1)
                else:
                    base = self._attr_baseline.get(key, 0)
                    if cur > base:
                        _set_attr(key, cur - 1)
                        _set_pd(_get_pd() + 1)
                try:
                    self._recalc_combat_stats()
                except Exception:
                    pass

            btn_plus.bind(on_release=on_plus)
            btn_minus.bind(on_release=on_minus)
            try:
                val_input.bind(
                    text=lambda inst, value, attr_key=key: self._on_attr_text_changed(
                        attr_key, value
                    )
                )
            except Exception:
                pass
            self._attr_row_parts[key] = {
                "minus": btn_minus,
                "value": val_input_wrap,
                "plus": btn_plus,
                "mod": mod_input_wrap,
            }

            row.add_widget(title)
            row.add_widget(btn_minus)
            row.add_widget(val_input_wrap)
            row.add_widget(btn_plus)
            row.add_widget(mod_input_wrap)
            return row

        for k in ("fue", "des", "con", "int", "sab", "car"):
            self.attr_values.setdefault(k, 0)

        for lab, key in (("Fue", "fue"), ("Des", "des"), ("Con", "con")):
            col_l.add_widget(_attr_row(lab, key))
        for lab, key in (("Int", "int"), ("Sab", "sab"), ("Car", "car")):
            col_r.add_widget(_attr_row(lab, key))

        attrs_container.add_widget(col_l)
        attrs_container.add_widget(col_r)

        def _sync_attrs_h(*_):
            attrs_container.height = max(col_l.height, col_r.height)

        col_l.bind(height=_sync_attrs_h)
        col_r.bind(height=_sync_attrs_h)
        _sync_attrs_h()
        try:
            self._refresh_dnd_modifiers()
            self._apply_system_mode_ui(False)
        except Exception:
            pass

        # Izquierda: apilar Nivel/XP encima de los atributos
        left_stack = BoxLayout(orientation="vertical", spacing=6, size_hint=(0.6, None))
        left_stack.add_widget(lvl_row)
        left_stack.add_widget(attrs_container)

        def _sync_left_h(*_):
            try:
                left_stack.height = lvl_row.height + attrs_container.height + dp(6)
            except Exception:
                left_stack.height = attrs_container.height

        attrs_container.bind(height=lambda *_: _sync_left_h())
        _sync_left_h()

        right_container = BoxLayout(
            orientation="vertical", spacing=6, size_hint=(0.4, None)
        )
        right_container.height = left_stack.height
        defaults_row = BoxLayout(
            orientation="horizontal", spacing=6, size_hint=(1, None), height=ATTR_ROW_H
        )
        self.hp_default_display = self._make_title("HP default: 0")
        self.hp_default_display.size_hint = (0.5, None)
        self.hp_default_display.width = dp(10)
        self.alma_default_display = self._make_title("Alma default: 0")
        self.alma_default_display.size_hint = (0.5, None)
        self.alma_default_display.width = dp(10)
        _style_character_title_box(
            self.hp_default_display,
            fill_rgba=(0.30, 0.22, 0.18, 0.88),
            border_rgba=(0.88, 0.74, 0.60, 0.18),
            glow_rgba=(0.98, 0.90, 0.82, 0.06),
            radius=dp(10),
        )
        _style_character_title_box(
            self.alma_default_display,
            fill_rgba=(0.30, 0.22, 0.18, 0.88),
            border_rgba=(0.88, 0.74, 0.60, 0.18),
            glow_rgba=(0.98, 0.90, 0.82, 0.06),
            radius=dp(10),
        )
        defaults_row.add_widget(self.hp_default_display)
        defaults_row.add_widget(self.alma_default_display)

        # Botonera derecha (cada botÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n en su propia fila)
        self.btn_class_mech = GoldButton(
            text="MecÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¡nicas de clase",
            size_hint=(1, None),
            height=ATTR_ROW_H,
        )
        self.btn_class_sk = GoldButton(
            text="Habilidades de clase", size_hint=(1, None), height=ATTR_ROW_H
        )
        self.btn_right_reserved = GoldButton(
            text="Mejorar objeto", size_hint=(1, None), height=ATTR_ROW_H
        )
        _style_inventory_box(
            self.btn_class_mech,
            fill_rgba=(0.42, 0.18, 0.20, 0.96),
            border_rgba=(0.98, 0.82, 0.84, 0.20),
            glow_rgba=(0.98, 0.70, 0.74, 0.12),
            radius=dp(10),
        )
        _style_inventory_box(
            self.btn_class_sk,
            fill_rgba=(0.58, 0.24, 0.26, 0.96),
            border_rgba=(0.98, 0.84, 0.84, 0.20),
            glow_rgba=(0.98, 0.76, 0.74, 0.10),
            radius=dp(10),
        )
        _style_inventory_box(
            self.btn_right_reserved,
            fill_rgba=(0.46, 0.24, 0.12, 0.96),
            border_rgba=(0.98, 0.84, 0.70, 0.20),
            glow_rgba=(0.98, 0.84, 0.68, 0.10),
            radius=dp(10),
        )
        right_container.add_widget(defaults_row)
        right_container.add_widget(self.btn_class_mech)
        right_container.add_widget(self.btn_class_sk)
        right_container.add_widget(self.btn_right_reserved)

        # Alinear altura de los tres botones con la de los rectÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¡ngulos de atributos
        def _sync_right_btn_h(*_):
            try:
                ref = getattr(self, "_attr_title_ref", None)
                if ref is not None:
                    h = ref.height
                else:
                    h = dp(40)
                for b in (
                    self.btn_class_mech,
                    self.btn_class_sk,
                    self.btn_right_reserved,
                ):
                    b.height = h
                defaults_row.height = h
                self.hp_default_display.height = h
                self.alma_default_display.height = h
            except Exception:
                pass

        # Intento inmediato y bind si ya existe referencia
        try:
            if getattr(self, "_attr_title_ref", None) is not None:
                self._attr_title_ref.bind(height=lambda *_: _sync_right_btn_h())
        except Exception:
            pass
        from kivy.clock import Clock as _Clock

        _Clock.schedule_once(lambda _dt: _sync_right_btn_h(), 0)

        # Bind de botones
        self.btn_class_sk.bind(on_release=lambda *_: self._open_class_skills_window())
        self.btn_class_mech.bind(on_release=lambda *_: self._open_class_mech_window())
        self.btn_right_reserved.bind(on_release=self._invoke_upgrade)

        # ActualizaciÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n dinÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¡mica del tÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­tulo y estado de MecÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¡nicas
        def _bind_update_btns():
            try:
                self.char_fields["clase"].unbind_uid(
                    "text", getattr(self, "_cl_bind_uid", None)
                )
            except Exception:
                pass
            try:
                self.char_fields["subclase"].unbind_uid(
                    "text", getattr(self, "_subcl_bind_uid", None)
                )
            except Exception:
                pass
            try:
                uid = self.char_fields["clase"].fbind(
                    "text", lambda *_: self._update_class_buttons()
                )
                self._cl_bind_uid = uid
            except Exception:
                pass
            try:
                sub_uid = self.char_fields["subclase"].fbind(
                    "text", lambda *_: self._update_class_buttons()
                )
                self._subcl_bind_uid = sub_uid
            except Exception:
                pass
            self._update_class_buttons()

        _bind_update_btns()

        blocks_row.add_widget(left_stack)
        blocks_row.add_widget(right_container)

        def _sync_blocks_h(*_):
            blocks_row.height = max(left_stack.height, right_container.height)

        left_stack.bind(height=_sync_blocks_h)
        right_container.bind(height=_sync_blocks_h)
        _sync_blocks_h()

        left.add_widget(blocks_row)
        # Equipo en bloque izquierdo (dos columnas)
        left.add_widget(SectionTitle("Equipo"))
        self.equipped_grid = EquippedItemsGrid()
        try:
            self.equipped_grid.parent_screen = self
        except Exception:
            pass
        left.add_widget(self.equipped_grid)

        # Ensamblar columnas en la raÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­z
        try:
            root.add_widget(left)
            root.add_widget(right)
            self._static_sheet_widgets = [left, right]
        except Exception:
            pass
        # Actualizar spinner de Set
        try:
            sets = ["Ninguno"] + list(self.set_list or [])
            self.set_spinner.values = sets
        except Exception:
            pass
        try:
            self._build_side_menu()
        except Exception:
            pass

    # ===== Prompt de entrada (cargar/crear) =====
    def on_kv_post(self, base_widget):
        # No abrimos el popup aquÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­ para evitar mostrarlo al iniciar la app.
        # Lo dispara CharacterWorkbenchModule.on_enter cuando se entra desde el menÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Âº.
        return

    def _update_bg_art(self, *_args):
        try:
            self._bg_rect.pos = self.pos
            self._bg_rect.size = self.size
            self._bg_overlay.pos = self.pos
            self._bg_overlay.size = self.size
        except Exception:
            pass

    def show_entry_prompt_if_needed(self):
        if getattr(self, "_entry_prompt_shown", False):
            return
        self._entry_prompt_shown = True
        self._show_entry_prompt()

    def _show_entry_prompt(self):
        box = BoxLayout(orientation="vertical", spacing=6, padding=8)
        box.add_widget(
            Label(
                text="¿Quieres cargar tu personaje guardado o crear uno nuevo?",
                color=(1, 1, 1, 1),
                font_name="MonSemiBold",
            )
        )
        actions = BoxLayout(
            orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
        )
        btn_new = GoldButton(text="Crear personaje", size_hint=(1, None), height=dp(40))
        btn_load = GoldButton(
            text="Cargar personaje", size_hint=(1, None), height=dp(40)
        )
        actions.add_widget(btn_new)
        actions.add_widget(btn_load)
        box.add_widget(actions)
        p = Popup(
            title="Personaje",
            content=box,
            size_hint=(None, None),
            size=(dp(460), dp(220)),
        )

        def _new(*_):
            try:
                p.dismiss()
            except Exception:
                pass
            Clock.schedule_once(lambda _dt: self._open_character_creator_wizard(), 0)

        def _load(*_):
            try:
                p.dismiss()
            except Exception:
                pass
            Clock.schedule_once(lambda _dt: self._open_character_loader(), 0)

        btn_new.bind(on_release=_new)
        btn_load.bind(on_release=_load)
        p.open()

    def _open_character_creator_wizard(self):
        dm = getattr(self, "data_manager", None)
        is_dnd = getattr(self, "_system_mode", "DungeonCraft") == "D&D"
        races = []
        oficios = []
        classes = []
        subclases_for = {}
        feats = []
        try:
            if is_dnd:
                species_rows = list(self._dnd_sheet_rows("Especies"))
                background_rows = list(self._dnd_sheet_rows("Trasfondos"))
                class_rows = list(self._dnd_sheet_rows("Clases"))
                subclass_rows = list(self._dnd_sheet_rows("Subclases"))
                feat_rows = list(self._dnd_sheet_rows("Dotes"))

                races = sorted(
                    {
                        str(it.get("Nombre") or "").strip()
                        for it in species_rows
                        if str(it.get("Nombre") or "").strip()
                    },
                    key=lambda s: s.lower(),
                )
                oficios = sorted(
                    {
                        str(it.get("Nombre") or "").strip()
                        for it in background_rows
                        if str(it.get("Nombre") or "").strip()
                    },
                    key=lambda s: s.lower(),
                )
                classes = sorted(
                    {
                        str(it.get("Nombre") or "").strip()
                        for it in class_rows
                        if str(it.get("Nombre") or "").strip()
                    },
                    key=lambda s: s.lower(),
                )
                feats = sorted(
                    {
                        str(it.get("Nombre") or "").strip()
                        for it in feat_rows
                        if str(it.get("Nombre") or "").strip()
                    },
                    key=lambda s: s.lower(),
                )

                class_id_by_name = {
                    str(it.get("Nombre") or "").strip(): str(it.get("ID") or "").strip()
                    for it in class_rows
                    if str(it.get("Nombre") or "").strip()
                }
                subclass_names_by_class_id = {}
                for it in subclass_rows:
                    class_id = str(it.get("ClaseID") or "").strip()
                    sub_name = str(it.get("Nombre") or "").strip()
                    if not class_id or not sub_name:
                        continue
                    subclass_names_by_class_id.setdefault(class_id, set()).add(sub_name)
                for class_name, class_id in class_id_by_name.items():
                    subclases_for[class_name] = set(subclass_names_by_class_id.get(class_id, set()))
            elif dm:
                races = sorted(
                    list((getattr(dm, "race_data", {}) or {}).keys()),
                    key=lambda s: s.lower(),
                )
                try:
                    races = [
                        race_name
                        for race_name in races
                        if self._normalize_text(
                            (self._get_character_race_row(race_name) or {}).get("Depende_Oficio")
                        )
                        != "especial"
                    ]
                except Exception:
                    pass
                oficios = sorted(
                    list((getattr(dm, "villager_bonus", {}) or {}).keys()),
                    key=lambda s: s.lower(),
                )
                skills = list(getattr(dm, "skills_list", []) or [])
                classes = sorted(
                    {
                        (str(it.get("Clase") or "").strip())
                        for it in skills
                        if (it.get("Clase") or "")
                    },
                    key=lambda s: s.lower(),
                )

                def _norm(s):
                    try:
                        s = str(s or "")
                        s = unicodedata.normalize("NFKD", s)
                        return (
                            "".join(ch for ch in s if not unicodedata.combining(ch))
                            .strip()
                            .lower()
                        )
                    except Exception:
                        return str(s or "").strip().lower()

                for it in skills:
                    c = str(it.get("Clase") or "").strip()
                    sc = str(it.get("Subclase") or "").strip()
                    if not c:
                        continue
                    subclases_for.setdefault(c, set())
                    if sc and _norm(sc) != _norm(c):
                        subclases_for[c].add(sc)
        except Exception:
            pass

        if is_dnd:
            steps = [
                ("Nombre", "nombre", "text", None),
                ("Especie", "raza", "spinner", races),
                ("Trasfondo", "oficio", "spinner", oficios if oficios else ["Ninguno"]),
                ("Arquetipo", "clase", "spinner", classes),
                ("Especialidad", "subclase", "spinner", []),
                ("Dote", "raza_especial", "spinner", (["Ninguna"] + feats) if feats else ["Ninguna"]),
                ("Resumen", "resumen", "summary", None),
            ]
        else:
            steps = [
                ("Nombre", "nombre", "text", None),
                ("Raza", "raza", "spinner", races),
                ("Oficio", "oficio", "spinner", oficios if oficios else ["Ninguno"]),
                ("Clase", "clase", "spinner", classes),
                ("Subclase", "subclase", "spinner", []),
                ("Resumen", "resumen", "summary", None),
            ]
        state = {k: "" for (_, k, *_rest) in steps}
        idx = 0

        def _race_depends_on_job(race_name):
            try:
                race_data = getattr(dm, "race_data", {}) or {}
                entry = race_data.get(race_name) or {}
                return bool(entry.get("Depende_Oficio"))
            except Exception:
                return False

        container = BoxLayout(orientation="vertical", spacing=6, padding=8)
        row = BoxLayout(
            orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
        )
        title_box = self._make_title(steps[idx][0])
        input_widget = None

        def build_input_for(idx):
            nonlocal input_widget
            # Limpia input previo
            try:
                if input_widget and input_widget.parent:
                    row.remove_widget(input_widget)
            except Exception:
                pass
            label, key, kind, values = steps[idx]
            # Asegura t?tulo
            try:
                title_box.children[0].text = label
            except Exception:
                pass
            # Crea widget
            if kind == "text":
                w = self._make_input()
                w.text_input.text = state.get(key, "")
                input_widget = w
            elif kind == "summary":
                # Construir resumen editable
                from kivy.graphics import Color, RoundedRectangle

                sum_box = BoxLayout(orientation="vertical", spacing=6, size_hint_y=None)
                items = [
                    ("Nombre", "nombre"),
                    (("Especie" if is_dnd else "Raza"), "raza"),
                    (("Trasfondo" if is_dnd else "Oficio"), "oficio"),
                    (("Arquetipo" if is_dnd else "Clase"), "clase"),
                    (("Especialidad" if is_dnd else "Subclase"), "subclase"),
                ]
                if is_dnd:
                    items.append(("Dote", "raza_especial"))
                step_index_by_key = {k: i for i, (_, k, __, ___) in enumerate(steps)}
                rows = []
                for lab, ky in items:
                    r = BoxLayout(
                        orientation="horizontal",
                        spacing=6,
                        size_hint_y=None,
                        height=dp(40),
                    )
                    with r.canvas.before:
                        Color(*SCROLL_BG)
                        r._rect = RoundedRectangle(pos=r.pos, size=r.size, radius=[6])
                    r.bind(pos=lambda inst, _v: setattr(inst._rect, "pos", inst.pos))
                    r.bind(size=lambda inst, _v: setattr(inst._rect, "size", inst.size))
                    val = state.get(ky, "") or ""
                    if ky == "subclase" and val in (
                        "Ninguna",
                        "Esta clase no tiene subclases",
                    ):
                        val = ""
                    if ky == "oficio" and val == "Esta raza no aprende oficio":
                        val = ""
                    lbl = Label(
                        text=(f"{lab}: [b]{val}[/b]" if val else f"{lab}: -"),
                        markup=True,
                        color=(1, 1, 1, 1),
                        font_name="MonSemiBold",
                    )
                    btn_edit = GoldButton(
                        text="Editar", size_hint=(None, None), width=dp(90)
                    )

                    def _make_cb(target_key):
                        def _go(*_):
                            nonlocal idx
                            idx = step_index_by_key.get(target_key, 0)
                            build_input_for(idx)
                            refresh_buttons()

                        return _go

                    btn_edit.bind(on_release=_make_cb(ky))
                    r.add_widget(lbl)
                    r.add_widget(btn_edit)
                    rows.append(r)
                    sum_box.add_widget(r)
                try:
                    sum_box.height = sum([r.height for r in rows]) + dp(6) * max(
                        0, len(rows) - 1
                    )
                except Exception:
                    pass
                input_widget = sum_box
            else:
                vals = list(values or [])
                if key == "oficio" and not is_dnd:
                    current_race = state.get("raza", "")
                    if not _race_depends_on_job(current_race):
                        vals = ["Esta raza no aprende oficio"]
                if key == "subclase":
                    current_class = state.get("clase", "")
                    vals = sorted(
                        list(subclases_for.get(current_class, []) or []),
                        key=lambda s: s.lower(),
                    )
                    if not vals:
                        vals = ["Esta clase no tiene subclases" if not is_dnd else "Este arquetipo no tiene especialidades"]
                sp = Spinner(
                    text=(
                        state.get(key)
                        if state.get(key) in vals
                        else (vals[0] if vals else "")
                    )
                    or "",
                    values=vals,
                    background_normal="",
                    background_color=(0, 0, 0, 0),
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                    option_cls=Factory.CWSpinnerOption,
                )
                try:
                    if key == "subclase" and sp.text in ("Esta clase no tiene subclases", "Este arquetipo no tiene especialidades"):
                        sp.disabled = True
                    if key == "oficio" and sp.text == "Esta raza no aprende oficio":
                        sp.disabled = True
                except Exception:
                    pass

                def _on_spin(_sp, text):
                    state[key] = text

                sp.bind(text=_on_spin)
                input_widget = sp
            row.add_widget(input_widget)

        row.add_widget(title_box)
        build_input_for(idx)
        container.add_widget(row)

        nav = BoxLayout(
            orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
        )
        btn_back = GoldButton(text="Atrás", size_hint=(1, None), height=dp(40))
        btn_next = GoldButton(text="Siguiente", size_hint=(1, None), height=dp(40))
        btn_cancel = GoldButton(text="Cancelar", size_hint=(1, None), height=dp(40))
        nav.add_widget(btn_back)
        nav.add_widget(btn_cancel)
        nav.add_widget(btn_next)
        container.add_widget(nav)

        p = Popup(
            title="Creador de personaje",
            content=container,
            size_hint=(None, None),
            size=(dp(540), dp(420)),
        )

        def refresh_buttons():
            btn_back.disabled = idx == 0
            btn_next.text = "Finalizar" if idx == len(steps) - 1 else "Siguiente"

        def on_next(*_):
            nonlocal idx, input_widget
            # Guardar valor actual
            label, key, kind, _values = steps[idx]
            if kind == "text":
                try:
                    state[key] = (input_widget.text_input.text or "").strip()
                except Exception:
                    state[key] = (input_widget.text or "").strip()
            else:
                state[key] = str(getattr(input_widget, "text", "") or "")
            # Avanzar o finalizar
            if idx < len(steps) - 1:
                idx += 1
                build_input_for(idx)
                refresh_buttons()
            else:
                ctx = {
                    "nombre": state.get("nombre") or "Personaje",
                    "raza": state.get("raza") or "",
                    "oficio": (state.get("oficio") or "")
                    .replace("Ninguno", "")
                    .replace("Esta raza no aprende oficio", "")
                    .strip(),
                    "clase": state.get("clase") or "",
                    "subclase": (state.get("subclase") or "")
                    .replace("Ninguna", "")
                    .replace("Esta clase no tiene subclases", "")
                    .replace("Este arquetipo no tiene especialidades", "")
                    .strip(),
                    "raza_especial": (state.get("raza_especial") or "").replace("Ninguna", "").strip(),
                }
                try:
                    self._apply_new_character_from_ctx(ctx)
                except Exception:
                    pass
                p.dismiss()

        def on_back(*_):
            nonlocal idx
            if idx == 0:
                return
            # Guardar valor actual antes de retroceder
            label, key, kind, _values = steps[idx]
            if kind == "text":
                try:
                    state[key] = (input_widget.text_input.text or "").strip()
                except Exception:
                    state[key] = (input_widget.text or "").strip()
            else:
                state[key] = str(getattr(input_widget, "text", "") or "")
            idx -= 1
            build_input_for(idx)
            refresh_buttons()

        btn_next.bind(on_release=on_next)
        btn_back.bind(on_release=on_back)
        btn_cancel.bind(on_release=lambda *_: p.dismiss())
        refresh_buttons()
        p.open()

    def _open_simple_create_popup(self):
        box = BoxLayout(orientation="vertical", spacing=6, padding=8)
        # Fila con tÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­tulo y entrada estilizada como en la hoja
        row = BoxLayout(
            orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
        )
        row.add_widget(self._make_title("Nombre"))
        name_in = self._make_input()
        row.add_widget(name_in)
        box.add_widget(row)
        actions = BoxLayout(
            orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
        )
        btn_ok = GoldButton(text="Crear", size_hint=(1, None), height=dp(40))
        btn_cancel = GoldButton(text="Cancelar", size_hint=(1, None), height=dp(40))
        actions.add_widget(btn_cancel)
        actions.add_widget(btn_ok)
        box.add_widget(actions)
        p = Popup(
            title="Crear personaje",
            content=box,
            size_hint=(None, None),
            size=(dp(420), dp(200)),
        )

        def _do_create(*_):
            ctx = {
                "nombre": name_in.text_input.text.strip() or "Personaje",
                "raza": "Humano",
                "oficio": "",
                "clase": "",
                "subclase": "",
            }
            self._apply_new_character_from_ctx(ctx)
            p.dismiss()

        btn_ok.bind(on_release=_do_create)
        btn_cancel.bind(on_release=lambda *_: p.dismiss())
        p.open()

    def show_message_popup(self, title: str, message: str):
        try:
            box = BoxLayout(orientation="vertical", spacing=6, padding=8)
            lbl = Label(text=message, color=(1, 1, 1, 1))
            box.add_widget(lbl)
            btn = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
            box.add_widget(btn)
            p = Popup(
                title=title,
                content=box,
                size_hint=(None, None),
                size=(dp(360), dp(200)),
            )
            btn.bind(on_release=lambda *_: p.dismiss())
            p.open()
        except Exception:
            pass

    def on_tier_changed(self, spinner, text):
        try:
            new_tier = int(str(text).strip() or "0")
        except Exception:
            new_tier = 0
        ok = False
        try:
            ok = bool(self.inventory_slots.set_tier(new_tier))
        except Exception:
            ok = False
        if ok:
            self._current_tier = new_tier
            try:
                self._update_tier_icon()
            except Exception:
                pass
        else:
            try:
                spinner.text = str(self._current_tier)
            except Exception:
                pass

    def _update_tier_icon(self):
        try:
            if hasattr(self, "tier_icon") and self.tier_icon:
                self.tier_icon.source = self._asset(f"tier{int(self._current_tier)}.png")
                self.tier_icon.reload()
        except Exception:
            pass

    def _build_side_menu(self):
        self._side_menu_open = False
        self._side_menu_layer = FloatLayout(size_hint=(1, 1))
        self.add_widget(self._side_menu_layer)

        self._side_menu_scrim = Button(
            text="",
            background_normal="",
            background_color=(0, 0, 0, 0),
            size_hint=(None, None),
            size=(0, 0),
            pos=(-10000, -10000),
            opacity=0,
            disabled=True,
        )
        self._side_menu_scrim.bind(on_release=lambda *_: self._close_side_menu())
        self._side_menu_layer.add_widget(self._side_menu_scrim)

        self._side_menu_panel = BoxLayout(
            orientation="vertical",
            spacing=6,
            padding=8,
            size_hint=(None, None),
            width=dp(220),
            height=dp(308),
        )
        with self._side_menu_panel.canvas.before:
            Color(0.16, 0.10, 0.09, 0.97)
            self._side_menu_panel_bg = RoundedRectangle(
                pos=self._side_menu_panel.pos,
                size=self._side_menu_panel.size,
                radius=[12],
            )
        with self._side_menu_panel.canvas.after:
            Color(0.90, 0.76, 0.62, 0.18)
            self._side_menu_panel_border = Line(
                rounded_rectangle=(self._side_menu_panel.x, self._side_menu_panel.y, self._side_menu_panel.width, self._side_menu_panel.height, 12),
                width=1.1,
            )
            Color(0.44, 0.30, 0.24, 0.28)
            self._side_menu_panel_inner = Line(
                rounded_rectangle=(self._side_menu_panel.x + dp(4), self._side_menu_panel.y + dp(4), self._side_menu_panel.width - dp(8), self._side_menu_panel.height - dp(8), 10),
                width=0.9,
            )
        self._side_menu_panel.bind(
            pos=lambda inst, _v: (
                setattr(self._side_menu_panel_bg, "pos", inst.pos),
                setattr(self._side_menu_panel_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 12)),
                setattr(self._side_menu_panel_inner, "rounded_rectangle", (inst.x + dp(4), inst.y + dp(4), max(0, inst.width - dp(8)), max(0, inst.height - dp(8)), 10)),
            )
        )
        self._side_menu_panel.bind(
            size=lambda inst, _v: (
                setattr(self._side_menu_panel_bg, "size", inst.size),
                setattr(self._side_menu_panel_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 12)),
                setattr(self._side_menu_panel_inner, "rounded_rectangle", (inst.x + dp(4), inst.y + dp(4), max(0, inst.width - dp(8)), max(0, inst.height - dp(8)), 10)),
            )
        )

        def _style_side_button(btn, fill=(0.29, 0.18, 0.15, 0.95)):
            with btn.canvas.before:
                Color(0, 0, 0, 0.18)
                btn._rf_shadow = RoundedRectangle(pos=btn.pos, size=btn.size, radius=[10])
                Color(*fill)
                btn._rf_fill = RoundedRectangle(pos=btn.pos, size=btn.size, radius=[10])
            with btn.canvas.after:
                Color(0.95, 0.80, 0.70, 0.16)
                btn._rf_border = Line(rounded_rectangle=(btn.x, btn.y, btn.width, btn.height, 10), width=1.0)
                Color(0.98, 0.92, 0.84, 0.06)
                btn._rf_top = Line(points=[btn.x + dp(8), btn.y + btn.height - dp(6), btn.x + btn.width - dp(8), btn.y + btn.height - dp(6)], width=1.0)
            btn.color = (0.98, 0.93, 0.86, 1)
            btn.bind(
                pos=lambda inst, _v: (
                    setattr(btn._rf_shadow, "pos", (inst.x, inst.y - dp(2))),
                    setattr(btn._rf_fill, "pos", inst.pos),
                    setattr(btn._rf_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 10)),
                    setattr(btn._rf_top, "points", [inst.x + dp(8), inst.y + inst.height - dp(6), inst.x + inst.width - dp(8), inst.y + inst.height - dp(6)]),
                ),
                size=lambda inst, _v: (
                    setattr(btn._rf_shadow, "size", (inst.width, inst.height + dp(2))),
                    setattr(btn._rf_fill, "size", inst.size),
                    setattr(btn._rf_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 10)),
                    setattr(btn._rf_top, "points", [inst.x + dp(8), inst.y + inst.height - dp(6), inst.x + inst.width - dp(8), inst.y + inst.height - dp(6)]),
                ),
            )

        btn_new = GoldButton(text="Crear Pj", size_hint=(1, None), height=dp(40))
        btn_save = GoldButton(text="Guardar", size_hint=(1, None), height=dp(40))
        btn_load = GoldButton(text="Cargar", size_hint=(1, None), height=dp(40))
        btn_notes = GoldButton(text="Notas", size_hint=(1, None), height=dp(40))
        btn_system = GoldButton(text="Sistema", size_hint=(1, None), height=dp(40))
        btn_session = GoldButton(text="Partida", size_hint=(1, None), height=dp(40))
        btn_menu = GoldButton(text="Menu", size_hint=(1, None), height=dp(40))
        btn_new.bind(on_release=lambda *_: self._on_side_new_character())
        btn_save.bind(on_release=lambda *_: self._on_side_save_character())
        btn_load.bind(on_release=lambda *_: self._on_side_load_character())
        btn_notes.bind(on_release=lambda *_: self._on_side_notes())
        btn_system.bind(on_release=lambda *_: self._on_side_system())
        btn_session.bind(on_release=lambda *_: self._on_side_go_session())
        btn_menu.bind(on_release=lambda *_: self._on_side_go_menu())
        for _btn in (btn_new, btn_save, btn_load, btn_notes, btn_system, btn_session, btn_menu):
            _style_side_button(_btn)
        self._side_menu_panel.add_widget(btn_new)
        self._side_menu_panel.add_widget(btn_save)
        self._side_menu_panel.add_widget(btn_load)
        self._side_menu_panel.add_widget(btn_notes)
        self._side_menu_panel.add_widget(btn_system)
        self._side_menu_panel.add_widget(btn_session)
        self._side_menu_panel.add_widget(btn_menu)
        self._side_menu_layer.add_widget(self._side_menu_panel)

        self._side_menu_toggle = GoldButton(
            text="≡",
            size_hint=(None, None),
            width=dp(46),
            height=dp(46),
        )
        _style_side_button(self._side_menu_toggle, fill=(0.36, 0.18, 0.18, 0.96))
        self._side_menu_toggle.bind(on_release=lambda *_: self._toggle_side_menu())
        self._side_menu_layer.add_widget(self._side_menu_toggle)

        self.bind(size=lambda *_: self._layout_side_menu(), pos=lambda *_: self._layout_side_menu())
        self._layout_side_menu()

    def _layout_side_menu(self):
        try:
            panel_y = self.height - self._side_menu_panel.height - dp(10)
            panel_x = dp(10) if getattr(self, "_side_menu_open", False) else -self._side_menu_panel.width
            self._side_menu_panel.pos = (panel_x, panel_y)
            toggle_x = panel_x + self._side_menu_panel.width + dp(6) if self._side_menu_open else dp(10)
            self._side_menu_toggle.pos = (toggle_x, self.height - self._side_menu_toggle.height - dp(10))
        except Exception:
            pass

    def _toggle_side_menu(self):
        if getattr(self, "_side_menu_open", False):
            self._close_side_menu()
        else:
            self._open_side_menu()

    def _open_side_menu(self):
        self._side_menu_open = True
        try:
            self._side_menu_scrim.disabled = False
            self._side_menu_scrim.opacity = 1
            self._side_menu_scrim.size = self.size
            self._side_menu_scrim.pos = self.pos
        except Exception:
            pass
        self._layout_side_menu()

    def _close_side_menu(self):
        self._side_menu_open = False
        try:
            self._side_menu_scrim.disabled = True
            self._side_menu_scrim.opacity = 0
            self._side_menu_scrim.size = (0, 0)
            self._side_menu_scrim.pos = (-10000, -10000)
        except Exception:
            pass
        self._layout_side_menu()

    def _reset_character_sheet(self):
        try:
            for key, field in (getattr(self, "char_fields", {}) or {}).items():
                if field is None:
                    continue
                if key == "puntos_disponibles":
                    field.text = "0"
                else:
                    field.text = ""
        except Exception:
            pass
        try:
            self._level = 1
            self._xp_accum = 0
            if hasattr(self, "_update_lvl_ui"):
                self._update_lvl_ui()
        except Exception:
            pass
        try:
            self._default_hp = 0
            self._default_alma = 0
            self.hp_default_display.children[0].text = "HP default: 0"
            self.alma_default_display.children[0].text = "Alma default: 0"
        except Exception:
            pass
        try:
            self._race_bonus_applied = {}
            self._attr_state = "creacion"
            for key in ("fue", "des", "con", "int", "sab", "car"):
                self.attr_values[key] = 0
                self._attr_baseline[key] = 0
                if key in self.attr_fields:
                    self.attr_fields[key].text = "0"
                if key in getattr(self, "attr_mod_fields", {}):
                    self.attr_mod_fields[key].text = "0"
            if getattr(self, "btn_est", None) is not None:
                self.btn_est.disabled = False
        except Exception:
            pass
        try:
            self._current_tier = 0
            self.tier_spinner.text = "0"
            self.inventory_slots.set_tier(0)
            for btn in list(getattr(self.inventory_slots.grid, "children", []) or []):
                btn.slot_data = None
                btn.text = ""
            self._update_tier_icon()
        except Exception:
            pass
        try:
            if getattr(self, "gold_input", None) is not None:
                self.gold_input.text = "0"
            if getattr(self, "emerald_input", None) is not None:
                self.emerald_input.text = "0"
        except Exception:
            pass
        try:
            self._bundle_items = []
            self._render_bundle_slots_content()
        except Exception:
            pass
        try:
            self._refresh_dnd_modifiers()
            self._apply_system_mode_ui(False)
        except Exception:
            pass
        try:
            self.rarity_spinner.text = "comun"
            self.type_spinner.text = "Objeto"
            self.qty_input.text = "1"
            self.set_spinner.text = "Ninguno"
            self.inventory_input.text_input.text = ""
        except Exception:
            pass
        try:
            slots = getattr(getattr(self, "equipped_grid", None), "slots", {}) or {}
            for slot_name in list(slots.keys()):
                try:
                    self.equipped_grid.unequip_item(slot_name)
                except Exception:
                    pass
        except Exception:
            pass
        try:
            self._recalc_combat_stats()
        except Exception:
            pass
        self._loaded_character_path = None

    def _on_side_new_character(self):
        self._close_side_menu()
        self._reset_character_sheet()
        Clock.schedule_once(lambda _dt: self._open_character_creator_wizard(), 0)

    def _on_side_load_character(self):
        self._close_side_menu()
        Clock.schedule_once(lambda _dt: self._open_character_loader(), 0)

    def _on_side_notes(self):
        self._close_side_menu()
        self.open_notes_window()

    def _on_side_save_character(self):
        self._close_side_menu()
        self._save_character_file()

    def _on_side_system(self):
        self._close_side_menu()
        self._open_system_popup()

    def _on_side_go_session(self):
        self._close_side_menu()
        try:
            app = App.get_running_app()
            root = getattr(app, "root", None)
            if root is not None:
                root.current = "map_session"
        except Exception:
            pass

    def _on_side_go_menu(self):
        self._close_side_menu()
        try:
            app = App.get_running_app()
            root = getattr(app, "root", None)
            if root is not None:
                root.current = "menu"
        except Exception:
            pass

    def open_notes_window(self):
        if self._campaign_notes_window is None:
            self._campaign_notes_window = CampaignNotesWindow(
                notes_only=True,
            )
        self._campaign_notes_window.open()

    def _inventory_snapshot(self):
        items = []
        try:
            grid = getattr(self.inventory_slots, "grid", None)
            for btn in reversed(list(getattr(grid, "children", []) or [])):
                data = getattr(btn, "slot_data", None)
                if isinstance(data, dict):
                    items.append(dict(data))
        except Exception:
            pass
        return items

    def _equipment_snapshot(self):
        equipment = {}
        try:
            slots = getattr(getattr(self, "equipped_grid", None), "slots", {}) or {}
            for slot_name, slot_widget in slots.items():
                data = getattr(slot_widget, "equipped_data", None)
                if isinstance(data, dict):
                    equipment[slot_name] = dict(data)
        except Exception:
            pass
        return equipment

    def _build_character_save_payload(self):
        current_system = str(getattr(self, "_system_mode", "DungeonCraft") or "DungeonCraft")
        alma_value = int((self.char_fields.get("alma").text if self.char_fields.get("alma") else "0") or 0)
        potencia_value = int((self.char_fields.get("potencia").text if self.char_fields.get("potencia") else "0") or 0)
        velocidad_value = int((self.char_fields.get("velocidad").text if self.char_fields.get("velocidad") else "0") or 0)
        payload = {
            "nombre": self.char_fields.get("nombre").text if self.char_fields.get("nombre") else "",
            "raza": self.char_fields.get("raza").text if self.char_fields.get("raza") else "",
            "raza_especial": self.char_fields.get("raza_especial").text if self.char_fields.get("raza_especial") else "",
            "oficio": self.char_fields.get("oficio").text if self.char_fields.get("oficio") else "",
            "clase": self.char_fields.get("clase").text if self.char_fields.get("clase") else "",
            "subclase": self.char_fields.get("subclase").text if self.char_fields.get("subclase") else "",
            "hp": int((self.char_fields.get("hp").text if self.char_fields.get("hp") else "0") or 0),
            "alma": alma_value,
            "ac": int((self.char_fields.get("ac").text if self.char_fields.get("ac") else "0") or 0),
            "nivel": int(getattr(self, "_level", 1) or 1),
            "xp_actual": int(getattr(self, "_xp_accum", 0) or 0),
            "xp_necesaria": int(self._xp_required_fn(self._level)) if hasattr(self, "_xp_required_fn") else 300,
            "puntos_atributo": int((self.char_fields.get("puntos_disponibles").text if self.char_fields.get("puntos_disponibles") else "0") or 0),
            "potencia": potencia_value,
            "velocidad": velocidad_value,
            "Vel": velocidad_value,
            "sistema": [current_system],
            "Fue": int(self.attr_values.get("fue", 0) or 0),
            "Des": int(self.attr_values.get("des", 0) or 0),
            "Con": int(self.attr_values.get("con", 0) or 0),
            "Int": int(self.attr_values.get("int", 0) or 0),
            "Sab": int(self.attr_values.get("sab", 0) or 0),
            "Car": int(self.attr_values.get("car", 0) or 0),
            "inventory": self._inventory_snapshot(),
            "equipment": self._equipment_snapshot(),
            "tier_mochila": int(getattr(self, "_current_tier", 0) or 0),
            "inventory_tier": int(getattr(self, "_current_tier", 0) or 0),
            "oro": int((getattr(self, "gold_input", None).text if getattr(self, "gold_input", None) else "0") or 0),
            "esmeraldas": int((getattr(self, "emerald_input", None).text if getattr(self, "emerald_input", None) else "0") or 0),
            "bundle_slots": self._bundle_snapshot(),
            "sombras": list(getattr(self, "_shadows", []) or []),
            "shadows": list(getattr(self, "_shadows", []) or []),
            "familiares": list(getattr(self, "_linked_familiars", []) or []),
            "familiares_vinculados": list(getattr(self, "_linked_familiars", []) or []),
            "invocaciones": list(getattr(self, "_linked_invocations", []) or []),
            "invocaciones_vinculadas": list(getattr(self, "_linked_invocations", []) or []),
            "entidades_pactadas": list(getattr(self, "_pacted_entities", []) or []),
            "mecanicas_estado": dict(getattr(self, "_mechanics_state", {}) or {}),
            "hp_default": int(getattr(self, "_default_hp", 0) or 0),
            "alma_default": int(getattr(self, "_default_alma", 0) or 0),
            "_default_hp": int(getattr(self, "_default_hp", 0) or 0),
            "_default_alma": int(getattr(self, "_default_alma", 0) or 0),
        }
        if current_system == "D&D":
            payload["velocidad"] = alma_value
            payload["competencia"] = potencia_value
        return payload

    def _make_character_filename(self, payload):
        name = str(payload.get("nombre", "") or "Personaje").strip()
        clase = str(payload.get("clase", "") or "").strip()
        nivel = int(payload.get("nivel", 1) or 1)
        class_code = "Pj"
        if clase:
            first_word = clase.split()[0]
            class_code = first_word[:3]
        safe_name = "".join(ch for ch in name if ch.isalnum() or ch in ("_", "-")).strip() or "Personaje"
        safe_class = "".join(ch for ch in class_code if ch.isalnum()).strip() or "Pj"
        return f"{safe_name}{safe_class}{nivel}.json"

    def _write_character_file(self, path):
        payload = self._build_character_save_payload()
        desired_name = self._make_character_filename(payload)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        self._loaded_character_path = path
        try:
            if desired_name and os.path.basename(path) != desired_name:
                target_path = saves_path(desired_name)
                if os.path.abspath(target_path) != os.path.abspath(path):
                    os.makedirs(os.path.dirname(target_path), exist_ok=True)
                    try:
                        if os.path.exists(target_path) and os.path.abspath(target_path) != os.path.abspath(path):
                            os.remove(target_path)
                    except Exception:
                        pass
                    try:
                        os.replace(path, target_path)
                        self._loaded_character_path = target_path
                        try:
                            self.show_message_popup("Guardar", f"Archivo renombrado a {os.path.basename(target_path)}")
                        except Exception:
                            pass
                    except Exception:
                        pass
        except Exception:
            pass
        try:
            self._write_autosave()
        except Exception:
            pass

    def _save_character_file(self):
        payload = self._build_character_save_payload()
        loaded_path = getattr(self, "_loaded_character_path", None)
        if loaded_path and os.path.basename(str(loaded_path)).lower() != "autosave.json":
            box = BoxLayout(orientation="vertical", spacing=6, padding=8)
            box.add_widget(
                Label(
                    text="Este personaje fue cargado previamente.\n¿Quieres sobreescribir el archivo actual?",
                    color=(1, 1, 1, 1),
                    font_name="MonBold",
                    halign="center",
                    valign="middle",
                    text_size=(dp(320), None),
                    size_hint_y=None,
                )
            )
            row = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40))
            b_yes = GoldButton(text="Sobreescribir", size_hint=(1, None), height=dp(40))
            b_no = GoldButton(text="Cancelar", size_hint=(1, None), height=dp(40))
            row.add_widget(b_yes)
            row.add_widget(b_no)
            box.add_widget(row)
            popup = Popup(title="Guardar", content=box, size_hint=(None, None), size=(dp(400), dp(220)))

            def _overwrite(*_):
                try:
                    self._write_character_file(loaded_path)
                    self.show_message_popup("Guardar", "Personaje guardado.")
                except Exception:
                    self.show_message_popup("Guardar", "No se pudo guardar el personaje.")
                popup.dismiss()

            b_yes.bind(on_release=_overwrite)
            b_no.bind(on_release=lambda *_: popup.dismiss())
            popup.open()
            return
        try:
            filename = self._make_character_filename(payload)
            path = saves_path(filename)

            def _save_new_target():
                try:
                    self._write_character_file(path)
                    self.show_message_popup("Guardar", f"Personaje guardado como {os.path.basename(path)}")
                except Exception:
                    self.show_message_popup("Guardar", "No se pudo guardar el personaje.")

            if os.path.exists(path):
                box = BoxLayout(orientation="vertical", spacing=6, padding=8)
                box.add_widget(
                    Label(
                        text=f"Ya existe {os.path.basename(path)}.\n¿Quieres sobreescribirlo?",
                        color=(1, 1, 1, 1),
                        font_name="MonBold",
                        halign="center",
                        valign="middle",
                        text_size=(dp(320), None),
                        size_hint_y=None,
                    )
                )
                row = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40))
                b_yes = GoldButton(text="Sobreescribir", size_hint=(1, None), height=dp(40))
                b_no = GoldButton(text="Cancelar", size_hint=(1, None), height=dp(40))
                row.add_widget(b_yes)
                row.add_widget(b_no)
                box.add_widget(row)
                popup = Popup(title="Guardar", content=box, size_hint=(None, None), size=(dp(400), dp(220)))

                def _confirm_new(*_):
                    _save_new_target()
                    popup.dismiss()

                b_yes.bind(on_release=_confirm_new)
                b_no.bind(on_release=lambda *_: popup.dismiss())
                popup.open()
                return

            _save_new_target()
        except Exception:
            self.show_message_popup("Guardar", "No se pudo guardar el personaje.")

    def _update_type_spinner_from_input(self, *_):
        try:
            raw = self.inventory_input.text_input.text
        except Exception:
            raw = ""
        low = str(raw or "").strip().lower()
        if getattr(self, "_system_mode", "DungeonCraft") == "D&D":
            try:
                row = self._dnd_equipment_row(raw)
                is_dnd_weapon = self._normalize_text((row or {}).get("Tipo", "")) == "arma"
                self.type_spinner.disabled = bool(is_dnd_weapon)
                return
            except Exception:
                pass
        is_weapon = any(
            low == (a or "").strip().lower() for a in (self.armas_list or [])
        )
        is_grimo = any(
            low == (g or "").strip().lower() for g in (self.grimorios_list or [])
        )
        try:
            self.type_spinner.disabled = bool(is_weapon or is_grimo)
        except Exception:
            pass

    def on_add_bundle_clicked(self, _instance):
        self.show_message_popup("Sacos", "Funcionalidad prÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³ximamente.")

    def on_add_inventory_item(self, _instance):
        try:
            raw = self.inventory_input.text_input.text
        except Exception:
            raw = ""
        name = str(raw or "").strip()
        dnd_row = None
        if getattr(self, "_system_mode", "DungeonCraft") == "D&D":
            try:
                dnd_row = self._dnd_equipment_row(name)
            except Exception:
                dnd_row = None
        # Resolver contra catÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¡logos
        low = name.lower()
        if dnd_row and self._normalize_text(dnd_row.get("Tipo", "")) == "arma":
            tipo = "arma"
            try:
                self.type_spinner.disabled = True
            except Exception:
                pass
        elif any(low == (a or "").strip().lower() for a in (self.armas_list or [])):
            tipo = "arma"
            try:
                self.type_spinner.disabled = True
            except Exception:
                pass
        elif any(low == (g or "").strip().lower() for g in (self.grimorios_list or [])):
            tipo = "grimorio"
            try:
                self.type_spinner.disabled = True
            except Exception:
                pass
        else:
            try:
                tipo = (self.type_spinner.text or "objeto").strip()
            except Exception:
                tipo = "objeto"
            try:
                self.type_spinner.disabled = False
            except Exception:
                pass
        try:
            qty = int(getattr(self, "qty_input", None).text or "1")
        except Exception:
            qty = 1
        try:
            rareza = (self.rarity_spinner.text or "comun").strip().lower()
        except Exception:
            rareza = "comun"
        try:
            set_name = (self.set_spinner.text or "").strip()
            if set_name.lower() == "ninguno":
                set_name = ""
        except Exception:
            set_name = ""
        obj = {
            "nombre": name or "Objeto",
            "tipo": tipo,
            "rareza": rareza,
            "set": set_name,
            "cantidad": max(1, int(qty or 1)),
            "slot_excel": "",
        }
        if dnd_row:
            try:
                obj["dnd_tipo"] = str(dnd_row.get("Tipo") or "").strip()
                obj["dnd_subtipo"] = str(dnd_row.get("Subtipo") or "").strip()
                obj["dnd_danoac"] = str(dnd_row.get("DanioAC") or "").strip()
                obj["dnd_propiedades"] = str(dnd_row.get("Propiedades") or "").strip()
                obj["dnd_fuente"] = str(dnd_row.get("Fuente") or "").strip()
                obj["dnd_descripcion"] = str(dnd_row.get("DescripcionCorta") or "").strip()
                if not name:
                    obj["nombre"] = str(dnd_row.get("Nombre") or "Objeto").strip()
            except Exception:
                pass
        ok = False
        try:
            ok = bool(self.inventory_slots.add_object(obj))
        except Exception:
            ok = False
        if not ok:
            self.show_message_popup(
                "Inventario",
                "No hay espacio disponible para aÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â±adir el objeto.",
            )
            return
        try:
            self.inventory_input.text_input.text = ""
        except Exception:
            pass
        try:
            self._update_type_spinner_from_input()
        except Exception:
            pass

    def open_item_menu(self, slot_button):
        slot = getattr(slot_button, "slot_data", None)
        if not isinstance(slot, dict):
            return
        name = str(slot.get("nombre", "Objeto"))
        tipo = str(slot.get("tipo", "") or "").strip().lower()
        box = BoxLayout(orientation="vertical", spacing=6, padding=8)
        box.add_widget(
            Label(text=name, color=(1, 1, 1, 1), font_name="MonBold", size_hint_y=None, height=dp(32))
        )

        def _add_action(text, callback):
            btn = GoldButton(text=text, size_hint=(1, None), height=dp(40))
            btn.bind(on_release=callback)
            box.add_widget(btn)
            return btn

        p = Popup(
            title="Objeto", content=box, size_hint=(None, None), size=(dp(420), dp(420))
        )

        _add_action("Eliminar", lambda *_: (p.dismiss(), self._prompt_delete_inventory_item(slot)))
        _add_action("Meter al saco", lambda *_: (p.dismiss(), self._move_inventory_item_to_bundle(slot)))

        if tipo in ("arma", "grimorio"):
            _add_action("Equipar primaria", lambda *_: (p.dismiss(), self._equip_inventory_item(slot, "Arma primaria")))
            _add_action("Equipar secundaria", lambda *_: (p.dismiss(), self._equip_inventory_item(slot, "Arma secundaria")))
            _add_action("Ver detalles", lambda *_: (p.dismiss(), self._open_item_detail_window(slot)))
        elif tipo in (
            "casco",
            "pechera",
            "leggins",
            "botas",
            "brazalete",
            "collar",
            "pulsera",
            "pendientes",
        ):
            _add_action("Equipar", lambda *_: (p.dismiss(), self._equip_inventory_item(slot, self._equip_slot_name_for_type(tipo))))
            _add_action("Ver detalles", lambda *_: (p.dismiss(), self._open_item_detail_window(slot)))

        btn_close = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
        btn_close.bind(on_release=lambda *_: p.dismiss())
        box.add_widget(btn_close)
        p.open()

    def _refresh_inventory_slot_button(self, slot):
        try:
            for btn in list(getattr(self.inventory_slots.grid, "children", []) or []):
                if getattr(btn, "slot_data", None) is slot:
                    qty = max(1, int(slot.get("cantidad", 1) or 1))
                    btn.text = f"{slot.get('nombre', 'Objeto')} x{qty}"
                    return btn
        except Exception:
            pass
        return None

    def _take_one_from_inventory(self, slot):
        try:
            qty = max(1, int(slot.get("cantidad", 1) or 1))
        except Exception:
            qty = 1
        moved = dict(slot)
        moved["cantidad"] = 1
        if qty <= 1:
            try:
                self.inventory_slots.remove_object(slot)
            except Exception:
                pass
        else:
            slot["cantidad"] = qty - 1
            self._refresh_inventory_slot_button(slot)
        return moved

    def _return_item_to_inventory(self, item):
        try:
            restored = dict(item)
            restored["cantidad"] = max(1, int(restored.get("cantidad", 1) or 1))
            return bool(self.inventory_slots.add_object(restored))
        except Exception:
            return False

    def _bundle_snapshot(self):
        return [dict(item) for item in list(getattr(self, "_bundle_items", []) or [])]

    def _bundle_add_object(self, item):
        try:
            incoming = dict(item)
        except Exception:
            return False
        key = (
            str(incoming.get("nombre", "")).strip().lower(),
            str(incoming.get("tipo", "")).strip().lower(),
            str(incoming.get("rareza", "")).strip().lower(),
            str(incoming.get("set", "") or "").strip().lower(),
            str(incoming.get("slot_excel", "") or "").strip().lower(),
        )
        try:
            qty = max(1, int(incoming.get("cantidad", 1) or 1))
        except Exception:
            qty = 1
        for existing in self._bundle_items:
            ex_key = (
                str(existing.get("nombre", "")).strip().lower(),
                str(existing.get("tipo", "")).strip().lower(),
                str(existing.get("rareza", "")).strip().lower(),
                str(existing.get("set", "") or "").strip().lower(),
                str(existing.get("slot_excel", "") or "").strip().lower(),
            )
            if ex_key == key:
                existing["cantidad"] = int(existing.get("cantidad", 1) or 1) + qty
                return True
        incoming["cantidad"] = qty
        self._bundle_items.append(incoming)
        return True

    def _move_inventory_item_to_bundle(self, slot):
        try:
            item = dict(slot)
            if not self.inventory_slots.remove_object(slot):
                return
            if not self._bundle_add_object(item):
                self.inventory_slots.add_object(item)
                return
            self._write_autosave()
            try:
                self._render_bundle_slots_content()
            except Exception:
                pass
        except Exception:
            self.show_message_popup("Saco", "No se pudo mover el objeto al saco.")

    def _remove_bundle_item(self, item, qty):
        try:
            qty = max(1, int(qty or 1))
        except Exception:
            qty = 1
        if item not in self._bundle_items:
            return
        item["cantidad"] = int(item.get("cantidad", 1) or 1) - qty
        if item["cantidad"] <= 0:
            try:
                self._bundle_items.remove(item)
            except Exception:
                pass
        self._write_autosave()
        self._render_bundle_slots_content()

    def _confirm_remove_bundle_item(self, item):
        box = BoxLayout(orientation="vertical", spacing=6, padding=8)
        name = str(item.get("nombre", "Objeto"))
        qty = int(item.get("cantidad", 1) or 1)
        box.add_widget(
            Label(
                text=f"Eliminar {name} x{qty} del saco?",
                color=(1, 1, 1, 1),
                font_name="MonBold",
            )
        )
        row = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40))
        by = GoldButton(text="Eliminar", size_hint=(1, None), height=dp(40))
        bn = GoldButton(text="Cancelar", size_hint=(1, None), height=dp(40))
        row.add_widget(by)
        row.add_widget(bn)
        box.add_widget(row)
        pop = Popup(title="Saco", content=box, size_hint=(None, None), size=(dp(360), dp(180)))

        def _confirm(*_):
            self._remove_bundle_item(item, qty)
            pop.dismiss()

        by.bind(on_release=_confirm)
        bn.bind(on_release=lambda *_: pop.dismiss())
        pop.open()

    def _render_bundle_slots_content(self):
        grid = getattr(self, "_bundle_grid", None)
        if not grid:
            return
        slot_widgets = list(getattr(self, "_bundle_slot_widgets", []) or [])
        if not slot_widgets:
            return
        items = list(getattr(self, "_bundle_items", []) or [])
        per_page = 9
        page = max(0, int(getattr(self, "_bundle_page", 0) or 0))
        total_pages = max(1, (len(items) + per_page - 1) // per_page)
        if page >= total_pages:
            page = total_pages - 1
            self._bundle_page = page
        start_idx = page * per_page
        visible_items = items[start_idx:start_idx + per_page]
        for idx, slot_ref in enumerate(slot_widgets):
            item = visible_items[idx] if idx < len(visible_items) else None
            root = slot_ref["root"]
            icon = slot_ref["icon"]
            qty_lbl = slot_ref["qty"]
            if item:
                root._bundle_item = item
                icon.source = map_icon(item.get("tipo", "objeto"))
                qty_lbl.text = f"x{int(item.get('cantidad', 1) or 1)}"
                icon.opacity = 1
                qty_lbl.opacity = 1
                root.disabled = False
                root.opacity = 1
            else:
                root._bundle_item = None
                icon.source = ""
                qty_lbl.text = ""
                icon.opacity = 0
                qty_lbl.opacity = 0
                root.disabled = True
                root.opacity = 1
        self._bundle_page_count = total_pages
        try:
            self._bundle_page_label.text = f"{page + 1}/{total_pages}"
        except Exception:
            pass
        try:
            self._bundle_prev_btn.disabled = page <= 0
            self._bundle_next_btn.disabled = page >= (total_pages - 1)
        except Exception:
            pass

    def _ensure_bundle_slot_widgets(self):
        grid = getattr(self, "_bundle_grid", None)
        if not grid:
            return
        if getattr(self, "_bundle_slot_widgets", None):
            return
        self._bundle_slot_widgets = []
        for _idx in range(9):
            slot = BundleSlot(size_hint_y=None, height=dp(74))
            slot._bundle_item = None
            slot.disabled = True
            icon = Image(
                source="",
                size_hint=(None, None),
                size=(dp(40), dp(40)),
                allow_stretch=True,
                keep_ratio=True,
                opacity=0,
            )
            icon.pos_hint = {"center_x": 0.5, "center_y": 0.58}
            qty_lbl = Label(
                text="",
                color=(1, 1, 1, 1),
                font_name="MonBold",
                font_size="12sp",
                size_hint=(1, None),
                height=dp(18),
                pos_hint={"x": 0, "y": 0.02},
                opacity=0,
            )
            slot.bind(on_release=lambda inst: self._on_bundle_slot_release(inst))
            slot.add_widget(icon)
            slot.add_widget(qty_lbl)
            grid.add_widget(slot)
            self._bundle_slot_widgets.append({
                "root": slot,
                "icon": icon,
                "qty": qty_lbl,
            })

    def _on_bundle_slot_release(self, slot):
        item = getattr(slot, "_bundle_item", None)
        if item:
            self.open_bundle_item_menu(item)

    def _bundle_prev_page(self, *_):
        self._bundle_page = max(0, int(getattr(self, "_bundle_page", 0) or 0) - 1)
        self._render_bundle_slots_content()

    def _bundle_next_page(self, *_):
        total = max(1, int(getattr(self, "_bundle_page_count", 1) or 1))
        self._bundle_page = min(total - 1, int(getattr(self, "_bundle_page", 0) or 0) + 1)
        self._render_bundle_slots_content()

    def _take_one_from_bundle(self, item):
        try:
            qty = max(1, int(item.get("cantidad", 1) or 1))
        except Exception:
            qty = 1
        moved = dict(item)
        moved["cantidad"] = 1
        if qty <= 1:
            try:
                self._bundle_items.remove(item)
            except Exception:
                pass
        else:
            item["cantidad"] = qty - 1
        self._write_autosave()
        self._render_bundle_slots_content()
        return moved

    def _equip_bundle_item(self, item, target_slot):
        if not target_slot or not item:
            return
        try:
            moved = self._take_one_from_bundle(item)
            previous = self.equipped_grid.equip_item(target_slot, moved)
            if previous:
                self._bundle_add_object(previous)
            self._recalc_combat_stats()
            self._write_autosave()
            self._render_bundle_slots_content()
        except Exception:
            self.show_message_popup("Saco", "No se pudo equipar el objeto.")

    def _discard_bundle_item_confirmed(self, item):
        try:
            qty = max(1, int(item.get("cantidad", 1) or 1))
        except Exception:
            qty = 1
        self._remove_bundle_item(item, qty)

    def _confirm_discard_bundle_item(self, item):
        box = BoxLayout(orientation="vertical", spacing=6, padding=8)
        box.add_widget(
            Label(
                text="¿Estás seguro? No podrás recuperar el objeto.",
                color=(1, 1, 1, 1),
                font_name="MonBold",
            )
        )
        row = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40))
        by = GoldButton(text="Eliminar", size_hint=(1, None), height=dp(40))
        bn = GoldButton(text="Cancelar", size_hint=(1, None), height=dp(40))
        row.add_widget(by)
        row.add_widget(bn)
        box.add_widget(row)
        pop = Popup(title="Saco", content=box, size_hint=(None, None), size=(dp(380), dp(180)))
        by.bind(on_release=lambda *_: (self._discard_bundle_item_confirmed(item), pop.dismiss()))
        bn.bind(on_release=lambda *_: pop.dismiss())
        pop.open()

    def _prompt_inventory_full_for_bundle(self, item):
        box = BoxLayout(orientation="vertical", spacing=6, padding=8)
        box.add_widget(
            Label(
                text="Tu inventario está lleno, ¿tirar objeto?",
                color=(1, 1, 1, 1),
                font_name="MonBold",
            )
        )
        row = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40))
        by = GoldButton(text="Sí", size_hint=(1, None), height=dp(40))
        bn = GoldButton(text="No", size_hint=(1, None), height=dp(40))
        row.add_widget(by)
        row.add_widget(bn)
        box.add_widget(row)
        pop = Popup(title="Inventario", content=box, size_hint=(None, None), size=(dp(380), dp(180)))
        by.bind(on_release=lambda *_: (pop.dismiss(), self._confirm_discard_bundle_item(item)))
        bn.bind(on_release=lambda *_: pop.dismiss())
        pop.open()

    def _move_bundle_item_to_inventory(self, item):
        try:
            restored = dict(item)
            restored["cantidad"] = max(1, int(restored.get("cantidad", 1) or 1))
        except Exception:
            restored = dict(item or {})
            restored["cantidad"] = 1
        try:
            ok = bool(self.inventory_slots.add_object(restored))
        except Exception:
            ok = False
        if ok:
            try:
                self._bundle_items.remove(item)
            except Exception:
                pass
            self._write_autosave()
            self._render_bundle_slots_content()
            return
        self._prompt_inventory_full_for_bundle(item)

    def open_bundle_item_menu(self, item):
        if not isinstance(item, dict):
            return
        name = str(item.get("nombre", "Objeto"))
        tipo = str(item.get("tipo", "") or "").strip().lower()
        box = BoxLayout(orientation="vertical", spacing=6, padding=8)
        box.add_widget(
            Label(text=name, color=(1, 1, 1, 1), font_name="MonBold", size_hint_y=None, height=dp(32))
        )

        def _add_action(text, callback):
            btn = GoldButton(text=text, size_hint=(1, None), height=dp(40))
            btn.bind(on_release=callback)
            box.add_widget(btn)
            return btn

        p = Popup(title="Objeto", content=box, size_hint=(None, None), size=(dp(420), dp(420)))

        _add_action("Eliminar", lambda *_: (p.dismiss(), self._confirm_remove_bundle_item(item)))
        _add_action("Sacar del saco", lambda *_: (p.dismiss(), self._move_bundle_item_to_inventory(item)))

        if tipo in ("arma", "grimorio"):
            _add_action("Equipar primaria", lambda *_: (p.dismiss(), self._equip_bundle_item(item, "Arma primaria")))
            _add_action("Equipar secundaria", lambda *_: (p.dismiss(), self._equip_bundle_item(item, "Arma secundaria")))
            _add_action("Ver detalles", lambda *_: (p.dismiss(), self._open_item_detail_window(item)))
        elif tipo in (
            "casco",
            "pechera",
            "leggins",
            "botas",
            "brazalete",
            "collar",
            "pulsera",
            "pendientes",
        ):
            _add_action("Equipar", lambda *_: (p.dismiss(), self._equip_bundle_item(item, self._equip_slot_name_for_type(tipo))))
            _add_action("Ver detalles", lambda *_: (p.dismiss(), self._open_item_detail_window(item)))

        btn_close = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
        btn_close.bind(on_release=lambda *_: p.dismiss())
        box.add_widget(btn_close)
        p.open()

    def _bundle_tooltip_text(self, item):
        name = str(item.get("nombre", "Objeto") or "Objeto").strip()
        rareza = str(item.get("rareza", "") or "").strip()
        return f"{name}\nRareza: {rareza}" if rareza else name

    def _hide_bundle_tooltip(self, *_):
        tooltip = getattr(self, "_bundle_tooltip", None)
        if tooltip:
            tooltip.opacity = 0

    def _on_bundle_mouse_pos(self, _window, pos):
        panel = getattr(self, "_bundle_panel", None)
        tooltip = getattr(self, "_bundle_tooltip", None)
        if not panel or not tooltip or not panel.parent:
            return
        px, py = pos
        hovered = None
        for slot_ref in list(getattr(self, "_bundle_slot_widgets", []) or []):
            root = slot_ref.get("root")
            if not root or not root.get_root_window():
                continue
            item = getattr(root, "_bundle_item", None)
            if not item:
                continue
            local_x, local_y = root.to_widget(px, py, relative=False)
            if root.collide_point(local_x, local_y):
                hovered = root
                break
        if not hovered:
            tooltip.opacity = 0
            return
        tooltip.text = self._bundle_tooltip_text(getattr(hovered, "_bundle_item", {}) or {})
        tooltip.texture_update()
        tooltip.size = (
            min(max(tooltip.texture_size[0] + dp(18), dp(120)), dp(220)),
            tooltip.texture_size[1] + dp(14),
        )
        tooltip.pos = (
            min(px + dp(14), Window.width - tooltip.width - dp(8)),
            min(py + dp(14), Window.height - tooltip.height - dp(8)),
        )
        tooltip.opacity = 1

    def _close_bundle_panel(self, *_):
        try:
            Window.unbind(mouse_pos=self._on_bundle_mouse_pos)
        except Exception:
            pass
        self._hide_bundle_tooltip()
        panel = getattr(self, "_bundle_panel", None)
        try:
            if panel is not None and panel.parent:
                self.remove_widget(panel)
        except Exception:
            pass
        self._bundle_panel = None

    def open_bundle_slots_window(self):
        try:
            if getattr(self, "_bundle_panel", None) is not None and self._bundle_panel.parent:
                self._close_bundle_panel()
        except Exception:
            pass

        panel = BoxLayout(
            orientation="vertical",
            spacing=6,
            padding=6,
            size_hint=(None, None),
            width=dp(430),
            height=dp(620),
        )
        try:
            panel.pos = ((Window.width - panel.width) // 2, (Window.height - panel.height) // 2)
        except Exception:
            panel.pos = (dp(40), dp(40))
        with panel.canvas.before:
            Color(0.05, 0.05, 0.05, 0.72)
            panel._rect = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[8])
        panel.bind(pos=lambda inst, _: setattr(panel._rect, "pos", panel.pos))
        panel.bind(size=lambda inst, _: setattr(panel._rect, "size", panel.size))

        drag = {"active": False, "dx": 0, "dy": 0}
        def _within_title(touch):
            x, y = touch.pos
            return panel.x <= x <= panel.right and (panel.top - dp(40)) <= y <= panel.top
        def on_td(inst, touch):
            if _within_title(touch):
                drag["active"] = True
                drag["dx"] = touch.x - panel.x
                drag["dy"] = touch.y - panel.y
                return True
            return False
        def on_tm(inst, touch):
            if drag["active"]:
                panel.pos = (touch.x - drag["dx"], touch.y - drag["dy"])
                return True
            return False
        def on_tu(inst, touch):
            drag["active"] = False
            return False
        panel.bind(on_touch_down=on_td, on_touch_move=on_tm, on_touch_up=on_tu)

        panel.add_widget(
            Label(
                text="Saco",
                color=(0.97, 0.84, 0.41, 1),
                font_name="MonBold",
                size_hint_y=None,
                height=dp(34),
            )
        )

        body = FloatLayout(size_hint=(1, 1))
        bag_image = Image(
            source=self._asset("bundle_inventory.png"),
            size_hint=(1, 1),
            pos_hint={"x": 0, "y": 0},
            allow_stretch=True,
            keep_ratio=True,
        )
        body.add_widget(bag_image)

        self._bundle_grid = GridLayout(
            cols=3,
            rows=3,
            spacing=6,
            padding=6,
            size_hint=(None, None),
        )
        body.add_widget(self._bundle_grid)

        self._bundle_prev_btn = Button(
            background_normal=self._asset("preview.png"),
            background_down=self._asset("preview.png"),
            background_disabled_normal=self._asset("preview.png"),
            background_disabled_down=self._asset("preview.png"),
            background_color=(1, 1, 1, 1),
            border=(0, 0, 0, 0),
            size_hint=(None, None),
            size=(dp(34), dp(34)),
        )
        self._bundle_next_btn = Button(
            background_normal=self._asset("next.png"),
            background_down=self._asset("next.png"),
            background_disabled_normal=self._asset("next.png"),
            background_disabled_down=self._asset("next.png"),
            background_color=(1, 1, 1, 1),
            border=(0, 0, 0, 0),
            size_hint=(None, None),
            size=(dp(34), dp(34)),
        )
        self._bundle_page_label = Label(
            text="1/1",
            color=(1, 1, 1, 1),
            font_name="MonBold",
            size_hint=(None, None),
            size=(dp(60), dp(24)),
        )
        self._bundle_prev_btn.bind(on_release=self._bundle_prev_page)
        self._bundle_next_btn.bind(on_release=self._bundle_next_page)
        body.add_widget(self._bundle_prev_btn)
        body.add_widget(self._bundle_next_btn)
        body.add_widget(self._bundle_page_label)

        tooltip = Label(
            text="",
            color=(1, 1, 1, 1),
            font_name="MonSemiBold",
            halign="left",
            valign="middle",
            text_size=(None, None),
            size_hint=(None, None),
            opacity=0,
        )
        with tooltip.canvas.before:
            Color(0.08, 0.08, 0.08, 0.94)
            tooltip._rect = RoundedRectangle(pos=tooltip.pos, size=tooltip.size, radius=[6])
        tooltip.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
        tooltip.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))
        body.add_widget(tooltip)
        self._bundle_tooltip = tooltip

        def _update_bundle_interior(*_):
            bw, bh = body.size
            bx, by = body.pos
            grid_w = bw * 0.52
            grid_h = bh * 0.43
            grid_x = bx + bw * 0.24
            grid_y = by + bh * 0.22
            self._bundle_grid.size = (grid_w, grid_h)
            self._bundle_grid.pos = (grid_x, grid_y)
            slot_h = (grid_h - dp(12) - dp(18)) / 3.0
            for slot_ref in list(getattr(self, "_bundle_slot_widgets", []) or []):
                try:
                    slot_ref["root"].height = max(dp(60), slot_h)
                except Exception:
                    pass
            nav_y = grid_y + grid_h + slot_h
            self._bundle_prev_btn.pos = (grid_x, nav_y)
            self._bundle_next_btn.pos = (grid_x + grid_w - self._bundle_next_btn.width, nav_y)
            self._bundle_page_label.pos = (
                grid_x + (grid_w - self._bundle_page_label.width) / 2.0,
                nav_y + dp(5),
            )

        body.bind(pos=_update_bundle_interior, size=_update_bundle_interior)
        _update_bundle_interior()

        panel.add_widget(body)
        btn_close = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
        btn_close.bind(on_release=self._close_bundle_panel)
        panel.add_widget(btn_close)
        self.add_widget(panel)
        self._bundle_panel = panel
        self._bundle_slot_widgets = []
        self._bundle_page = 0
        self._bundle_page_count = 1
        self._ensure_bundle_slot_widgets()
        self._render_bundle_slots_content()
        try:
            Window.unbind(mouse_pos=self._on_bundle_mouse_pos)
        except Exception:
            pass
        Window.bind(mouse_pos=self._on_bundle_mouse_pos)

    def open_bundle_window(self, _slot=None):
        self.open_bundle_slots_window()

    def _equip_slot_name_for_type(self, tipo):
        mapping = {
            "casco": "Casco",
            "pechera": "Pechera",
            "leggins": "Leggins",
            "botas": "Botas",
            "brazalete": "Brazalete",
            "collar": "Collar",
            "pulsera": "Pulsera",
            "pendientes": "Pendientes",
        }
        return mapping.get(str(tipo or "").strip().lower(), "")

    def _equip_inventory_item(self, slot, target_slot):
        if not target_slot:
            return
        try:
            moved = self._take_one_from_inventory(slot)
            previous = self.equipped_grid.equip_item(target_slot, moved)
            if previous and not self._return_item_to_inventory(previous):
                self.equipped_grid.equip_item(target_slot, previous)
                self._return_item_to_inventory(moved)
                self.show_message_popup("Equipo", "No hay espacio para devolver el objeto equipado.")
                return
            self._recalc_combat_stats()
            self._write_autosave()
        except Exception:
            self.show_message_popup("Equipo", "No se pudo equipar el objeto.")

    def _prompt_delete_inventory_item(self, slot):
        try:
            current_qty = max(1, int(slot.get("cantidad", 1) or 1))
        except Exception:
            current_qty = 1
        box = BoxLayout(orientation="vertical", spacing=6, padding=8)
        box.add_widget(Label(text="Cantidad a eliminar", color=(1, 1, 1, 1), font_name="MonBold", size_hint_y=None, height=dp(32)))
        qty_input = TextInput(
            text=str(current_qty),
            multiline=False,
            input_filter="int",
            font_name="MonBold",
            background_normal="",
            background_active="",
            background_color=(0.2, 0.2, 0.2, 1),
            foreground_color=(1, 1, 1, 1),
            size_hint_y=None,
            height=dp(40),
        )
        box.add_widget(qty_input)
        row = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40))
        btn_ok = GoldButton(text="Eliminar", size_hint=(1, None), height=dp(40))
        btn_cancel = GoldButton(text="Cancelar", size_hint=(1, None), height=dp(40))
        row.add_widget(btn_ok)
        row.add_widget(btn_cancel)
        box.add_widget(row)
        p = Popup(title="Eliminar objeto", content=box, size_hint=(None, None), size=(dp(360), dp(220)))

        def _confirm(*_):
            try:
                remove_qty = max(1, int(qty_input.text or "1"))
            except Exception:
                remove_qty = 1
            try:
                qty = max(1, int(slot.get("cantidad", 1) or 1))
                if remove_qty >= qty:
                    self.inventory_slots.remove_object(slot)
                else:
                    slot["cantidad"] = qty - remove_qty
                    self._refresh_inventory_slot_button(slot)
                self._write_autosave()
            finally:
                p.dismiss()

        btn_ok.bind(on_release=_confirm)
        btn_cancel.bind(on_release=lambda *_: p.dismiss())
        qty_input.bind(on_text_validate=_confirm)
        p.open()

    def _normalize_text(self, value):
        text = str(value or "").strip().lower()
        try:
            text = unicodedata.normalize("NFKD", text)
            text = "".join(ch for ch in text if not unicodedata.combining(ch))
        except Exception:
            pass
        return text

    def _find_sheet(self, wb, *names):
        wanted = {self._normalize_text(name) for name in names}
        for sheet_name in wb.sheetnames:
            if self._normalize_text(sheet_name) in wanted:
                return wb[sheet_name]
        return None

    def _sheet_header_map(self, ws):
        headers = {}
        try:
            first = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
        except Exception:
            return headers
        for idx, value in enumerate(first):
            headers[self._normalize_text(value)] = idx
        return headers

    def _get_character_race_row(self, race_name):
        if not race_name:
            return None
        try:
            wb = load_workbook(os.path.join(DATA_DIR, "characters.xlsx"), data_only=True)
            ws = wb["Razas"]
            headers = self._sheet_header_map(ws)
            i_name = headers.get("raza", 0)
            target = self._normalize_text(race_name)
            for row in ws.iter_rows(min_row=2, values_only=True):
                if self._normalize_text(row[i_name] if i_name < len(row) else "") == target:
                    return {
                        "Raza": row[i_name] if i_name < len(row) else "",
                        "AC_Base": row[1] if len(row) > 1 else None,
                        "Vida_Base": row[2] if len(row) > 2 else None,
                        "Bonus_Fijo": row[3] if len(row) > 3 else None,
                        "Bonus_Opcional": row[4] if len(row) > 4 else None,
                        "Bonus_Puntos": row[5] if len(row) > 5 else None,
                        "Depende_Oficio": row[6] if len(row) > 6 else None,
                    }
        except Exception:
            pass
        return None

    def _weapon_damage_for_item(self, item):
        if getattr(self, "_system_mode", "DungeonCraft") == "D&D":
            damage = item.get("dnd_danoac", item.get("danioac", ""))
            if damage not in (None, ""):
                return damage
        try:
            wb = load_workbook(os.path.join(DATA_DIR, "Objetos.xlsx"), data_only=True)
            ws = self._find_sheet(wb, "InfoArmas")
            if not ws:
                return ""
            headers = self._sheet_header_map(ws)
            i_name = headers.get("arma", headers.get("nombre", 0))
            i_damage = headers.get("daño", headers.get("dano", headers.get("danio", 1)))
            target = self._normalize_text(item.get("nombre", ""))
            for row in ws.iter_rows(min_row=2, values_only=True):
                if self._normalize_text(row[i_name] if i_name < len(row) else "") == target:
                    return row[i_damage] if i_damage is not None and i_damage < len(row) else ""
        except Exception:
            pass
        damage = item.get("daño", item.get("dano", item.get("danio")))
        if damage not in (None, ""):
            return damage
        return ""

    def _available_weapon_properties_for_item(self, item):
        available = []
        try:
            wb = load_workbook(os.path.join(DATA_DIR, "Objetos.xlsx"), data_only=True)
            ws = self._find_sheet(wb, "Propiedades")
            if not ws:
                return available
            headers = self._sheet_header_map(ws)
            i_name = headers.get("propiedad", headers.get("nombre", 0))
            i_rarity = headers.get("rareza", 1)
            i_weapon = headers.get("arma", 2)
            i_desc = headers.get("descripcion", 3)
            weapon_name = self._normalize_text(item.get("nombre", ""))
            item_rarity = self._normalize_text(item.get("rareza", ""))
            already = {
                str(prop).strip()
                for prop in (
                    list(item.get("propiedades", []) or [])
                    + list(item.get("propiedades_aplicadas", []) or [])
                )
            }
            for row in ws.iter_rows(min_row=2, values_only=True):
                if not row:
                    continue
                name = str(row[i_name] if i_name < len(row) else "" or "").strip()
                if not name or name in already:
                    continue
                rarity_cell = self._normalize_text(row[i_rarity] if i_rarity < len(row) else "")
                weapon_cell_raw = str(row[i_weapon] if i_weapon < len(row) else "" or "")
                desc = str(row[i_desc] if i_desc < len(row) else "" or "")
                rarity_tokens = [
                    self._normalize_text(part)
                    for part in weapon_cell_raw.replace(";", ",").split(",")
                ]
                rarity_values = [
                    self._normalize_text(part)
                    for part in str(row[i_rarity] if i_rarity < len(row) else "" or "").replace(";", ",").split(",")
                ]
                weapon_tokens = [
                    self._normalize_text(part)
                    for part in weapon_cell_raw.replace(";", ",").split(",")
                ]
                rarity_match = (not item_rarity) or (item_rarity in rarity_values)
                weapon_match = any(token and token == weapon_name for token in weapon_tokens)
                if not weapon_match and self._normalize_text(weapon_cell_raw) in ("todas", "todo", "all"):
                    weapon_match = True
                if rarity_match and weapon_match:
                    available.append({"nombre": name, "descripcion": desc})
        except Exception:
            pass
        return available

    def _grimorio_descripcion_por_rareza(self, item):
        rareza = self._normalize_text(item.get("rareza", "comun"))
        column_candidates = {
            "comun": "comun",
            "raro": "raro",
            "epico": "epico",
            "legendario": "legendario",
        }
        target_col = column_candidates.get(rareza, "comun")
        try:
            wb = load_workbook(os.path.join(DATA_DIR, "Objetos.xlsx"), data_only=True)
            ws = self._find_sheet(wb, "InfoGrimorios", "Grimorios")
            if not ws:
                return ""
            headers = self._sheet_header_map(ws)
            i_name = headers.get("nombre", 0)
            i_desc = headers.get(target_col)
            if i_desc is None:
                return ""
            target = self._normalize_text(item.get("nombre", ""))
            for row in ws.iter_rows(min_row=2, values_only=True):
                if self._normalize_text(row[i_name] if i_name < len(row) else "") == target:
                    return str(row[i_desc] if i_desc < len(row) else "" or "")
        except Exception:
            pass
        return ""

    def _hechizo_descripciones(self):
        result = {}
        try:
            wb = load_workbook(os.path.join(DATA_DIR, "Objetos.xlsx"), data_only=True)
            ws = self._find_sheet(wb, "Hechizos")
            if not ws:
                return result
            headers = self._sheet_header_map(ws)
            i_name = headers.get("hechizo", headers.get("nombre", 0))
            i_desc = headers.get("descripcion", 3)
            for row in ws.iter_rows(min_row=2, values_only=True):
                name = str(row[i_name] if i_name < len(row) else "" or "").strip()
                if name:
                    result[name] = str(row[i_desc] if i_desc < len(row) else "" or "")
        except Exception:
            pass
        return result

    def _grimorio_subelementos_for_item(self, item):
        subelements = []
        for key in ("subelementos",):
            for value in list(item.get(key, []) or []):
                text = str(value or "").strip()
                if text and text not in subelements:
                    subelements.append(text)
        single = str(item.get("subelemento", "") or "").strip()
        if single and self._normalize_text(single) not in ("hasta uno", "hasta tres"):
            if single not in subelements:
                subelements.append(single)
        if subelements:
            return subelements
        try:
            wb = load_workbook(os.path.join(DATA_DIR, "Objetos.xlsx"), data_only=True)
            ws = self._find_sheet(wb, "InfoGrimorios")
            if not ws:
                return []
            headers = self._sheet_header_map(ws)
            i_name = headers.get("nombre", 0)
            i_sub = headers.get("subelemento", 1)
            target = self._normalize_text(item.get("nombre", ""))
            for row in ws.iter_rows(min_row=2, values_only=True):
                if self._normalize_text(row[i_name] if i_name < len(row) else "") == target:
                    value = str(row[i_sub] if i_sub < len(row) else "" or "").strip()
                    if value and self._normalize_text(value) not in ("hasta uno", "hasta tres"):
                        return [value]
                    return []
        except Exception:
            pass
        return []

    def _grimorio_mode_for_item(self, item):
        try:
            wb = load_workbook(os.path.join(DATA_DIR, "Objetos.xlsx"), data_only=True)
            ws = self._find_sheet(wb, "InfoGrimorios")
            if not ws:
                return "fijo"
            headers = self._sheet_header_map(ws)
            i_name = headers.get("nombre", 0)
            i_sub = headers.get("subelemento", 1)
            target = self._normalize_text(item.get("nombre", ""))
            for row in ws.iter_rows(min_row=2, values_only=True):
                if self._normalize_text(row[i_name] if i_name < len(row) else "") == target:
                    value = self._normalize_text(row[i_sub] if i_sub < len(row) else "")
                    if value == "hasta uno":
                        return "hasta_uno"
                    if value == "hasta tres":
                        return "hasta_tres"
                    return "fijo"
        except Exception:
            pass
        return "fijo"

    def _all_spell_subelements(self):
        values = []
        seen = set()
        try:
            wb = load_workbook(os.path.join(DATA_DIR, "Objetos.xlsx"), data_only=True)
            ws = self._find_sheet(wb, "Hechizos")
            if not ws:
                return values
            headers = self._sheet_header_map(ws)
            i_sub = headers.get("subelemento", 1)
            for row in ws.iter_rows(min_row=2, values_only=True):
                value = str(row[i_sub] if i_sub < len(row) else "" or "").strip()
                norm = self._normalize_text(value)
                if value and norm not in seen:
                    seen.add(norm)
                    values.append(value)
        except Exception:
            pass
        return values

    def _available_grimorio_spells_for_item(self, item):
        available = []
        subelements = {self._normalize_text(v) for v in self._grimorio_subelementos_for_item(item)}
        if not subelements:
            return available
        learned = set()
        for key in ("hechizos_aprendidos", "hechizos_extra", "hechizos"):
            for value in list(item.get(key, []) or []):
                learned.add(str(value or "").strip())
        try:
            current_level = int(getattr(self, "_level", 1) or 1)
        except Exception:
            current_level = 1
        try:
            wb = load_workbook(os.path.join(DATA_DIR, "Objetos.xlsx"), data_only=True)
            ws = self._find_sheet(wb, "Hechizos")
            if not ws:
                return available
            headers = self._sheet_header_map(ws)
            i_name = headers.get("hechizo", headers.get("nombre", 0))
            i_sub = headers.get("subelemento", 1)
            i_level = headers.get("nivel", headers.get("nivelrequerido", 2))
            i_desc = headers.get("descripcion", 3)
            for row in ws.iter_rows(min_row=2, values_only=True):
                if not row:
                    continue
                name = str(row[i_name] if i_name < len(row) else "" or "").strip()
                if not name or name in learned:
                    continue
                sub = self._normalize_text(row[i_sub] if i_sub < len(row) else "")
                try:
                    req_level = int(row[i_level] if i_level < len(row) and row[i_level] is not None else 1)
                except Exception:
                    req_level = 1
                if sub in subelements and req_level <= current_level:
                    available.append(
                        {
                            "nombre": name,
                            "descripcion": str(row[i_desc] if i_desc < len(row) else "" or ""),
                            "nivel": req_level,
                        }
                    )
        except Exception:
            pass
        return available

    def _available_legendary_extra_spells_for_item(self, item):
        available = []
        base_subelements = {self._normalize_text(v) for v in self._grimorio_subelementos_for_item(item)}
        learned = set()
        for key in ("hechizos_aprendidos", "hechizos_extra", "hechizos"):
            for value in list(item.get(key, []) or []):
                learned.add(str(value or "").strip())
        try:
            current_level = int(getattr(self, "_level", 1) or 1)
        except Exception:
            current_level = 1
        try:
            wb = load_workbook(os.path.join(DATA_DIR, "Objetos.xlsx"), data_only=True)
            ws = self._find_sheet(wb, "Hechizos")
            if not ws:
                return available
            headers = self._sheet_header_map(ws)
            i_name = headers.get("hechizo", headers.get("nombre", 0))
            i_sub = headers.get("subelemento", 1)
            i_level = headers.get("nivel", headers.get("nivelrequerido", 2))
            i_desc = headers.get("descripcion", 3)
            for row in ws.iter_rows(min_row=2, values_only=True):
                if not row:
                    continue
                name = str(row[i_name] if i_name < len(row) else "" or "").strip()
                if not name or name in learned:
                    continue
                sub = self._normalize_text(row[i_sub] if i_sub < len(row) else "")
                if sub in base_subelements:
                    continue
                try:
                    req_level = int(row[i_level] if i_level < len(row) and row[i_level] is not None else 1)
                except Exception:
                    req_level = 1
                if req_level <= current_level:
                    available.append(
                        {
                            "nombre": name,
                            "descripcion": str(row[i_desc] if i_desc < len(row) else "" or ""),
                            "nivel": req_level,
                            "subelemento": str(row[i_sub] if i_sub < len(row) else "" or "").strip(),
                        }
                    )
        except Exception:
            pass
        return available

    def _available_equipable_enchantments_for_item(self, item):
        available = []
        applied = set()
        for key in ("encantamientos", "encantamientos_aplicados", "hechizos"):
            for value in list(item.get(key, []) or []):
                applied.add(str(value or "").strip())
        try:
            wb = load_workbook(os.path.join(DATA_DIR, "Objetos.xlsx"), data_only=True)
            ws = self._find_sheet(wb, "Encantamientos", "EncantamientosArmadura")
            if not ws:
                return available
            headers = self._sheet_header_map(ws)
            i_name = headers.get("nombre", 0)
            i_desc = headers.get("descripcion", headers.get("descripcion", 1))
            for row in ws.iter_rows(min_row=2, values_only=True):
                if not row:
                    continue
                name = str(row[i_name] if i_name < len(row) else "" or "").strip()
                if not name or name in applied:
                    continue
                available.append(
                    {
                        "nombre": name,
                        "descripcion": str(row[i_desc] if i_desc < len(row) else "" or ""),
                    }
                )
        except Exception:
            pass
        return available

    def _equipable_enchantment_descriptions(self):
        result = {}
        try:
            wb = load_workbook(os.path.join(DATA_DIR, "Objetos.xlsx"), data_only=True)
            ws = self._find_sheet(wb, "Encantamientos", "EncantamientosArmadura")
            if not ws:
                return result
            headers = self._sheet_header_map(ws)
            i_name = headers.get("nombre", 0)
            i_desc = headers.get("descripcion", 1)
            for row in ws.iter_rows(min_row=2, values_only=True):
                if not row:
                    continue
                name = str(row[i_name] if i_name < len(row) else "" or "").strip()
                if name:
                    result[name] = str(row[i_desc] if i_desc < len(row) else "" or "")
        except Exception:
            pass
        return result

    def _close_item_detail_window(self):
        try:
            if getattr(self, "_item_detail_panel", None) is not None and self._item_detail_panel.parent:
                self.remove_widget(self._item_detail_panel)
        except Exception:
            pass
        self._item_detail_panel = None

    def _open_detail_panel(self, title):
        from kivy.core.window import Window
        from kivy.graphics import Color, RoundedRectangle
        from kivy.uix.scrollview import ScrollView

        self._close_item_detail_window()
        panel = BoxLayout(
            orientation="vertical",
            spacing=6,
            padding=8,
            size_hint=(None, None),
            width=dp(420),
            height=dp(520),
        )
        try:
            panel.pos = ((Window.width - panel.width) // 2, (Window.height - panel.height) // 2)
        except Exception:
            panel.pos = (dp(40), dp(40))
        with panel.canvas.before:
            Color(0.1, 0.1, 0.1, 1)
            panel._bg = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[8])
        panel.bind(pos=lambda inst, _v: setattr(inst._bg, "pos", inst.pos))
        panel.bind(size=lambda inst, _v: setattr(inst._bg, "size", inst.size))

        drag = {"active": False, "dx": 0, "dy": 0}
        def on_td(inst, touch):
            if panel.collide_point(*touch.pos):
                drag["active"] = True
                drag["dx"] = touch.x - panel.x
                drag["dy"] = touch.y - panel.y
            return False
        def on_tm(inst, touch):
            if drag["active"]:
                panel.pos = (touch.x - drag["dx"], touch.y - drag["dy"])
            return False
        def on_tu(inst, touch):
            drag["active"] = False
            return False
        panel.bind(on_touch_down=on_td, on_touch_move=on_tm, on_touch_up=on_tu)

        panel.add_widget(Label(text=title, color=(1, 0.84, 0, 1), font_name="MonBold", size_hint_y=None, height=dp(34)))
        scroll = ScrollView(size_hint=(1, 1))
        content = BoxLayout(orientation="vertical", spacing=6, padding=6, size_hint_y=None)
        content.bind(minimum_height=content.setter("height"))
        scroll.add_widget(content)
        panel.add_widget(scroll)
        btn_close = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
        btn_close.bind(on_release=lambda *_: self._close_item_detail_window())
        panel.add_widget(btn_close)
        self.add_widget(panel)
        self._item_detail_panel = panel
        return content

    def _add_detail_line(self, parent, text, color=(1, 1, 1, 1), bold=False):
        lbl = Label(
            text=text,
            color=color,
            font_name="MonBold" if bold else "MonSemiBold",
            halign="left",
            valign="top",
            size_hint_y=None,
            text_size=(dp(380), None),
            markup=True,
        )
        lbl.texture_update()
        lbl.height = max(dp(24), lbl.texture_size[1])
        parent.add_widget(lbl)

    def _open_item_detail_window(self, item):
        tipo = self._normalize_text(item.get("tipo", ""))
        content = self._open_detail_panel(str(item.get("nombre", "Objeto")))
        rareza = str(item.get("rareza", "común")).strip()
        self._add_detail_line(content, f"[b]Nombre:[/b] {item.get('nombre', 'Objeto')}", bold=False)
        if getattr(self, "_system_mode", "DungeonCraft") == "D&D":
            dnd_tipo = str(item.get("dnd_tipo", "") or "").strip()
            dnd_subtipo = str(item.get("dnd_subtipo", "") or "").strip()
            dnd_desc = str(item.get("dnd_descripcion", "") or "").strip()
            dnd_props = str(item.get("dnd_propiedades", "") or "").strip()
            dnd_fuente = str(item.get("dnd_fuente", "") or "").strip()
            dnd_danoac = str(item.get("dnd_danoac", "") or "").strip()
            if dnd_tipo:
                self._add_detail_line(content, f"[b]Tipo:[/b] {dnd_tipo}")
            if dnd_subtipo:
                self._add_detail_line(content, f"[b]Subtipo:[/b] {dnd_subtipo}")
            if tipo == "arma":
                damage = self._weapon_damage_for_item(item)
                if damage:
                    self._add_detail_line(content, f"[b]Daño:[/b] {damage}")
            else:
                if dnd_danoac:
                    self._add_detail_line(content, f"[b]AC / Dato base:[/b] {dnd_danoac}")
            if dnd_props and dnd_props != "-":
                self._add_detail_line(content, f"[b]Propiedades:[/b] {dnd_props}")
            if dnd_desc:
                self._add_detail_line(content, dnd_desc)
            if dnd_fuente:
                self._add_detail_line(content, f"[b]Fuente:[/b] {dnd_fuente}")
            return
        self._add_detail_line(content, f"[b]Rareza:[/b] {rareza}")

        if tipo in ("arma", "grimorio"):
            if tipo == "arma":
                damage = self._weapon_damage_for_item(item)
                if damage not in ("", None):
                    self._add_detail_line(content, f"[b]Daño:[/b] {damage}")
                props = list(item.get("propiedades", []) or item.get("propiedades_aplicadas", []) or [])
                if props:
                    self._add_detail_line(content, "[b]Propiedades:[/b]", color=(1, 0.84, 0, 1))
                    for prop in props:
                        self._add_detail_line(content, f"[b]- {prop}[/b]", color=(1, 0.84, 0, 1))
                        desc = ""
                        try:
                            desc = self.inventory_slots.get_descripcion_propiedad(prop)
                        except Exception:
                            desc = ""
                        if desc:
                            self._add_detail_line(content, desc)
            else:
                desc = self._grimorio_descripcion_por_rareza(item)
                if desc:
                    self._add_detail_line(content, desc)
                all_spell_desc = self._hechizo_descripciones()
                spells = []
                for key in ("hechizos_aprendidos", "hechizos_extra", "hechizos"):
                    for spell in list(item.get(key, []) or []):
                        if spell not in spells:
                            spells.append(spell)
                if spells:
                    self._add_detail_line(content, "[b]Hechizos aplicados:[/b]", color=(1, 0.84, 0, 1))
                    for spell in spells:
                        self._add_detail_line(content, f"[b]- {spell}[/b]", color=(1, 0.84, 0, 1))
                        if spell in all_spell_desc:
                            self._add_detail_line(content, all_spell_desc[spell])
        else:
            enchants = []
            enchant_desc = self._equipable_enchantment_descriptions()
            set_name = str(item.get("set", "") or "").strip()
            if set_name:
                piece_bonus = self._get_set_piece_ac_bonus(item)
                self._add_detail_line(content, f"[b]Set:[/b] {set_name}")
                if piece_bonus:
                    if float(piece_bonus).is_integer():
                        piece_bonus_text = str(int(piece_bonus))
                    else:
                        piece_bonus_text = str(piece_bonus)
                    self._add_detail_line(
                        content,
                        f"[b]Bonus de A.C. por esta pieza:[/b] +{piece_bonus_text}",
                    )
            for key in ("encantamientos", "encantamientos_aplicados", "hechizos"):
                for enc in list(item.get(key, []) or []):
                    if enc not in enchants:
                        enchants.append(enc)
            if enchants:
                self._add_detail_line(content, "[b]Encantamientos aplicados:[/b]", color=(1, 0.84, 0, 1))
                for enc in enchants:
                    self._add_detail_line(content, f"[b]- {enc}[/b]", color=(1, 0.84, 0, 1))
                    if enc in enchant_desc:
                        self._add_detail_line(content, enchant_desc[enc])
            else:
                self._add_detail_line(content, "Este objeto no tiene encantamientos aplicados.")

    def show_equipped_popup(self, slot_name, data):
        box = BoxLayout(orientation="vertical", spacing=6, padding=8)
        box.add_widget(Label(text=f"{slot_name}: {data.get('nombre', 'Objeto')}", color=(1, 1, 1, 1), font_name="MonBold"))
        btn_details = GoldButton(text="Ver detalles", size_hint=(1, None), height=dp(40))
        btn_unequip = GoldButton(text="Desequipar", size_hint=(1, None), height=dp(40))
        btn_close = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
        box.add_widget(btn_details)
        box.add_widget(btn_unequip)
        box.add_widget(btn_close)
        p = Popup(title="Objeto equipado", content=box, size_hint=(None, None), size=(dp(420), dp(260)))

        def _do_unequip(*_):
            try:
                item = self.equipped_grid.unequip_item(slot_name)
                if item and not self._return_item_to_inventory(item):
                    self.equipped_grid.equip_item(slot_name, item)
                    self.show_message_popup("Equipo", "No hay espacio en el inventario.")
                    return
                self._recalc_combat_stats()
                self._write_autosave()
            finally:
                p.dismiss()

        btn_details.bind(on_release=lambda *_: (p.dismiss(), self._open_item_detail_window(data)))
        btn_unequip.bind(on_release=_do_unequip)
        btn_close.bind(on_release=lambda *_: p.dismiss())
        p.open()

    def _invoke_upgrade(self, *_):
        try:
            return self._open_upgrade_window_old()
        except Exception:
            try:
                self.show_message_popup("Mejorar", "Módulo de mejora no disponible.")
            except Exception:
                pass
            return

    def _on_race_or_job_changed(self, *_):
        if getattr(self, "_system_mode", "DungeonCraft") == "D&D":
            try:
                self._refresh_dnd_modifiers()
            except Exception:
                pass
            return
        try:
            self._apply_race_attribute_bonus()
        except Exception:
            pass
        try:
            self._recalc_combat_stats()
        except Exception:
            pass
        try:
            self._update_potencia()
        except Exception:
            pass
        return

    def _update_potencia(self):
        if getattr(self, "_system_mode", "DungeonCraft") == "D&D":
            return
        try:
            pot_field = (getattr(self, "char_fields", {}) or {}).get("potencia")
            if pot_field is None:
                return
            alma_field = (getattr(self, "char_fields", {}) or {}).get("alma")
            try:
                alma = int((alma_field.text if alma_field is not None else "0") or 0)
            except Exception:
                alma = 0
            intel = int((getattr(self, "attr_values", {}) or {}).get("int", 0) or 0)
            sab = int((getattr(self, "attr_values", {}) or {}).get("sab", 0) or 0)
            potencia = (alma / 10.0) + ((sab + intel) / 2.0)
            potencia = int(math.floor(potencia + 0.5))
            pot_field.text = str(max(0, potencia))
        except Exception:
            pass

    def _apply_race_attribute_bonus(self):
        if getattr(self, "_system_mode", "DungeonCraft") == "D&D":
            return
        attr_map = {
            "Fue": "fue",
            "Des": "des",
            "Con": "con",
            "Int": "int",
            "Sab": "sab",
            "Car": "car",
        }
        previous = dict(getattr(self, "_race_bonus_applied", {}) or {})
        try:
            for key, amount in previous.items():
                if key in self.attr_values:
                    self.attr_values[key] = int(self.attr_values.get(key, 0) or 0) - int(amount or 0)
                    if key in self.attr_fields:
                        self.attr_fields[key].text = str(self.attr_values[key])
                if key in getattr(self, "_attr_baseline", {}):
                    self._attr_baseline[key] = int(self._attr_baseline.get(key, 0) or 0) - int(amount or 0)
        except Exception:
            pass
        self._race_bonus_applied = {}

        try:
            raza = str(self.char_fields.get("raza").text if self.char_fields.get("raza") else "").strip()
        except Exception:
            raza = ""
        try:
            oficio = str(self.char_fields.get("oficio").text if self.char_fields.get("oficio") else "").strip()
        except Exception:
            oficio = ""
        try:
            raza_especial = str(
                self.char_fields.get("raza_especial").text
                if self.char_fields.get("raza_especial")
                else ""
            ).strip()
        except Exception:
            raza_especial = ""
        if oficio == "Esta raza no aprende oficio":
            oficio = ""
        if not raza and not raza_especial:
            return

        try:
            dm = getattr(self, "data_manager", None)
            race_data = (getattr(dm, "race_data", {}) or {}).get(raza, {}) if dm else {}
        except Exception:
            race_data = {}

        fixed_bonus = {}
        try:
            if race_data and bool(race_data.get("Depende_Oficio")):
                raw_points = race_data.get("Bonus_Puntos", 0)
                try:
                    points = int(raw_points or 0)
                except Exception:
                    points = 0
                villager_map = getattr(dm, "villager_bonus", {}) or {}
                attrs = list(villager_map.get(oficio, []) or [])
                for attr_name in attrs:
                    attr_name = str(attr_name or "").strip()
                    if attr_name:
                        fixed_bonus[attr_name] = points
            else:
                bonus_data = dm.get_race_attribute_bonus(raza, oficio) if dm and hasattr(dm, "get_race_attribute_bonus") else None
                fixed_bonus = dict((bonus_data or {}).get("fixed", {}) or {})
        except Exception:
            fixed_bonus = {}

        try:
            special_data = self._get_character_race_row(raza_especial) if raza_especial else None
            if special_data and self._normalize_text(special_data.get("Depende_Oficio")) == "especial":
                raw_optional = str(special_data.get("Bonus_Opcional", "") or "").strip()
                if raw_optional:
                    extra_bonus = {}
                    for part in raw_optional.split(","):
                        if ":" not in part:
                            continue
                        attr_name, amount = part.split(":", 1)
                        attr_name = str(attr_name or "").strip()
                        try:
                            extra_bonus[attr_name] = int(str(amount or "").strip() or "0")
                        except Exception:
                            extra_bonus[attr_name] = 0
                    for key, value in extra_bonus.items():
                        fixed_bonus[key] = int(fixed_bonus.get(key, 0) or 0) + int(value or 0)
        except Exception:
            pass

        applied = {}
        for source_key, amount in fixed_bonus.items():
            target_key = attr_map.get(str(source_key).strip())
            if not target_key:
                continue
            try:
                delta = int(amount or 0)
            except Exception:
                delta = 0
            if not delta:
                continue
            self.attr_values[target_key] = int(self.attr_values.get(target_key, 0) or 0) + delta
            if target_key in self.attr_fields:
                self.attr_fields[target_key].text = str(self.attr_values[target_key])
            if target_key in getattr(self, "_attr_baseline", {}):
                self._attr_baseline[target_key] = int(self._attr_baseline.get(target_key, 0) or 0) + delta
            applied[target_key] = applied.get(target_key, 0) + delta
        self._race_bonus_applied = applied

    def _get_equipped_set_ac_bonus(self):
        total_bonus = 0.0
        try:
            slots = getattr(getattr(self, "equipped_grid", None), "slots", {}) or {}
            for _slot_name, slot_widget in slots.items():
                item = getattr(slot_widget, "equipped_data", None)
                if not isinstance(item, dict):
                    continue
                item_type = self._normalize_text(item.get("tipo", ""))
                if item_type in ("arma", "grimorio", ""):
                    continue
                set_name = self._normalize_text(item.get("set", ""))
                if not set_name:
                    continue
                set_total = float((getattr(self, "set_ac_bonus_map", {}) or {}).get(set_name, 0.0) or 0.0)
                total_bonus += set_total / 4.0
        except Exception:
            pass
        try:
            return int(total_bonus)
        except Exception:
            return 0

    def _get_set_piece_ac_bonus(self, item):
        try:
            item_type = self._normalize_text(item.get("tipo", ""))
            if item_type in ("arma", "grimorio", ""):
                return 0.0
            set_name = self._normalize_text(item.get("set", ""))
            if not set_name:
                return 0.0
            set_total = float((getattr(self, "set_ac_bonus_map", {}) or {}).get(set_name, 0.0) or 0.0)
            return set_total / 4.0
        except Exception:
            return 0.0

    def _get_dnd_equipped_ac_bonus(self):
        try:
            dex_score = int(self.attr_values.get("des", 0) or 0)
        except Exception:
            dex_score = 0
        dex_mod = (dex_score - 10) // 2
        base_ac = 10 + dex_mod
        shield_bonus = 0
        best_armor_ac = None

        try:
            slots = getattr(getattr(self, "equipped_grid", None), "slots", {}) or {}
            for _slot_name, slot_widget in slots.items():
                item = getattr(slot_widget, "equipped_data", None)
                if not isinstance(item, dict):
                    continue
                dnd_tipo = self._normalize_text(item.get("dnd_tipo", ""))
                dnd_subtipo = self._normalize_text(item.get("dnd_subtipo", ""))
                raw_value = str(item.get("dnd_danoac", "") or "").strip()
                if not raw_value:
                    continue
                upper = raw_value.upper()
                if "AC" not in upper:
                    continue
                digits = "".join(ch for ch in raw_value if ch.isdigit() or ch in "+-")
                if not digits:
                    continue
                try:
                    ac_value = int(digits)
                except Exception:
                    continue

                if dnd_tipo == "escudo" or dnd_subtipo == "escudo":
                    shield_bonus += ac_value
                    continue

                if dnd_tipo != "armadura":
                    continue

                armor_total = ac_value
                if dnd_subtipo == "ligera":
                    armor_total += dex_mod
                elif dnd_subtipo == "media":
                    armor_total += max(-5, min(2, dex_mod))
                elif dnd_subtipo == "pesada":
                    armor_total += 0
                else:
                    armor_total += dex_mod

                if best_armor_ac is None or armor_total > best_armor_ac:
                    best_armor_ac = armor_total
        except Exception:
            pass

        final_ac = best_armor_ac if best_armor_ac is not None else base_ac
        final_ac += shield_bonus
        return int(final_ac)

    def _recalc_combat_stats(self, *_):
        if getattr(self, "_system_mode", "DungeonCraft") == "D&D":
            try:
                self._refresh_dnd_modifiers()
            except Exception:
                pass
            try:
                ac_in = self.char_fields.get("ac")
                if ac_in is not None:
                    ac_in.text = str(self._get_dnd_equipped_ac_bonus())
            except Exception:
                pass
            return
        try:
            hp_in = self.char_fields.get("hp")
            alma_in = self.char_fields.get("alma")
            ac_in = self.char_fields.get("ac")
            raza = str(
                self.char_fields.get("raza").text
                if self.char_fields.get("raza")
                else ""
            ).strip()
            raza_especial = str(
                self.char_fields.get("raza_especial").text
                if self.char_fields.get("raza_especial")
                else ""
            ).strip()
            race_row = self._get_character_race_row(raza) if raza else None
            special_row = self._get_character_race_row(raza_especial) if raza_especial else None

            try:
                vida_base = int((race_row or {}).get("Vida_Base") or 0)
            except Exception:
                vida_base = 0
            try:
                ac_base = int((race_row or {}).get("AC_Base") or 0)
            except Exception:
                ac_base = 0

            try:
                special_vida = int((special_row or {}).get("Vida_Base") or 0)
            except Exception:
                special_vida = 0
            try:
                special_ac = int((special_row or {}).get("AC_Base") or 0)
            except Exception:
                special_ac = 0

            try:
                con_points = int(self.attr_values.get("con", 0) or 0)
            except Exception:
                con_points = 0

            new_default_hp = int(vida_base) + int(special_vida) + int(con_points) * 10
            new_default_alma = int(round(new_default_hp / 2.0))
            set_ac_bonus = self._get_equipped_set_ac_bonus()
            new_ac = int(ac_base) + int(special_ac) + int(set_ac_bonus)

            old_default_hp = int(getattr(self, "_default_hp", 0) or 0)
            old_default_alma = int(getattr(self, "_default_alma", 0) or 0)
            self._default_hp = new_default_hp
            self._default_alma = new_default_alma
            self._race_hp_base = int(vida_base) + int(special_vida)
            self._race_ac_base = new_ac
            try:
                if getattr(self, "hp_default_display", None) is not None:
                    self.hp_default_display.children[0].text = f"HP default: {new_default_hp}"
                if getattr(self, "alma_default_display", None) is not None:
                    self.alma_default_display.children[0].text = f"Alma default: {new_default_alma}"
            except Exception:
                pass

            if hp_in is not None:
                try:
                    current_hp = int(hp_in.text or 0)
                except Exception:
                    current_hp = old_default_hp
                if not str(hp_in.text or "").strip() or current_hp == old_default_hp:
                    hp_in.text = str(new_default_hp)

            if alma_in is not None:
                try:
                    current_alma = int(alma_in.text or 0)
                except Exception:
                    current_alma = old_default_alma
                if not str(alma_in.text or "").strip() or current_alma == old_default_alma:
                    alma_in.text = str(new_default_alma)

            if ac_in is not None:
                ac_in.text = str(new_ac)
        except Exception:
            pass
        return

    def _on_heal_pressed(self):
        try:
            hp_in = self.char_fields.get("hp")
            alma_in = self.char_fields.get("alma")
            current_hp = int((hp_in.text if hp_in else "0") or 0)
            default_hp = int(getattr(self, "_default_hp", 0) or 0)
            default_alma = int(getattr(self, "_default_alma", 0) or 0)
        except Exception:
            return

        if hp_in is None:
            return

        if current_hp < default_hp:
            hp_in.text = str(default_hp)
            try:
                if alma_in is not None:
                    alma_in.text = str(default_alma)
            except Exception:
                pass
            return

        if current_hp > default_hp:
            box = BoxLayout(orientation="vertical", spacing=6, padding=8)
            lbl = Label(
                text="Tu HP es más alta ahora, ¿quieres establecer este valor como default?",
                color=(1, 1, 1, 1),
                font_name="MonBold",
                halign="center",
                valign="middle",
                text_size=(dp(320), None),
                size_hint_y=None,
            )
            lbl.texture_update()
            lbl.height = max(dp(60), lbl.texture_size[1] + dp(10))
            box.add_widget(lbl)
            row = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40))
            btn_yes = GoldButton(text="Sí", size_hint=(1, None), height=dp(40))
            btn_no = GoldButton(text="No", size_hint=(1, None), height=dp(40))
            row.add_widget(btn_yes)
            row.add_widget(btn_no)
            box.add_widget(row)
            popup = Popup(
                title="Curar",
                content=box,
                size_hint=(None, None),
                size=(dp(380), dp(220)),
            )

            def _accept(*_):
                self._default_hp = current_hp
                self._default_alma = int(round(current_hp / 2.0))
                try:
                    if getattr(self, "hp_default_display", None) is not None:
                        self.hp_default_display.children[0].text = f"HP default: {self._default_hp}"
                    if getattr(self, "alma_default_display", None) is not None:
                        self.alma_default_display.children[0].text = f"Alma default: {self._default_alma}"
                    if alma_in is not None:
                        alma_in.text = str(self._default_alma)
                except Exception:
                    pass
                popup.dismiss()

            btn_yes.bind(on_release=_accept)
            btn_no.bind(on_release=lambda *_: popup.dismiss())
            popup.open()

        try:
            self._update_class_buttons()
        except Exception:
            pass
        try:
            self._write_autosave()
        except Exception:
            pass

    def _write_autosave(self):
        try:
            payload = {
                "nombre": (
                    self.char_fields.get("nombre").text
                    if self.char_fields.get("nombre")
                    else ""
                ),
                "raza": (
                    self.char_fields.get("raza").text
                    if self.char_fields.get("raza")
                    else ""
                ),
                "clase": (
                    self.char_fields.get("clase").text
                    if self.char_fields.get("clase")
                    else ""
                ),
                "subclase": (
                    self.char_fields.get("subclase").text
                    if self.char_fields.get("subclase")
                    else ""
                ),
                "hp": (
                    self.char_fields.get("hp").text
                    if self.char_fields.get("hp")
                    else ""
                ),
                "alma": (
                    self.char_fields.get("alma").text
                    if self.char_fields.get("alma")
                    else ""
                ),
                "ac": (
                    self.char_fields.get("ac").text
                    if self.char_fields.get("ac")
                    else ""
                ),
                "sistema": [str(getattr(self, "_system_mode", "DungeonCraft") or "DungeonCraft")],
                "tier_mochila": int(getattr(self, "_current_tier", 0) or 0),
                "inventory_tier": int(getattr(self, "_current_tier", 0) or 0),
                "oro": int((getattr(self, "gold_input", None).text if getattr(self, "gold_input", None) else "0") or 0),
                "esmeraldas": int((getattr(self, "emerald_input", None).text if getattr(self, "emerald_input", None) else "0") or 0),
                "bundle_slots": self._bundle_snapshot(),
            }
            base = saves_path()
            os.makedirs(base, exist_ok=True)
            with open(saves_path("autosave.json"), "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _open_character_loader(self):
        # Busca *.json en carpetas de guardado y permite elegir uno
        candidates = []
        seen = set()
        for path in (
            saves_path(),
            os.path.join("characterworkbench", "saves"),
            "saves",
        ):
            try:
                absdir = os.path.abspath(path)
                os.makedirs(absdir, exist_ok=True)
                for fn in os.listdir(absdir):
                    if fn.lower().endswith(".json"):
                        if fn.lower() in ("autosave.json", "ui_prefs.json"):
                            continue
                        fp = os.path.abspath(os.path.join(absdir, fn))
                        if fp in seen:
                            continue
                        try:
                            with open(fp, "r", encoding="utf-8") as fh:
                                raw = json.load(fh)
                            if not isinstance(raw, dict):
                                continue
                            looks_like_character = any(
                                key in raw
                                for key in (
                                    "nombre",
                                    "clase",
                                    "raza",
                                    "hp",
                                    "alma",
                                    "inventory",
                                    "equipment",
                                )
                            )
                            if not looks_like_character:
                                continue
                            name = str(
                                (
                                    raw.get("nombre")
                                    if isinstance(raw, dict)
                                    else os.path.splitext(fn)[0]
                                )
                                or os.path.splitext(fn)[0]
                            )
                            raw_system = raw.get("sistema", raw.get("system", "DungeonCraft")) if isinstance(raw, dict) else "DungeonCraft"
                            save_systems = raw_system if isinstance(raw_system, list) else [raw_system]
                            save_systems = [str(item or "").strip() for item in save_systems if str(item or "").strip()]
                            current_system = str(getattr(self, "_system_mode", "DungeonCraft") or "DungeonCraft")
                            if current_system not in save_systems:
                                continue
                            candidates.append({"name": name, "path": fp, "data": raw, "system": save_systems})
                            seen.add(fp)
                        except Exception:
                            continue
            except Exception:
                pass
        uniq = {}
        for ent in candidates:
            k = (ent["name"] or "").strip().lower()
            if k not in uniq:
                uniq[k] = ent
        candidates = list(uniq.values())
        # UI de carga
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        with box.canvas.before:
            Color(0.18, 0.12, 0.10, 0.96)
            box._bg = RoundedRectangle(pos=box.pos, size=box.size, radius=[12])
        with box.canvas.after:
            Color(0.90, 0.76, 0.62, 0.16)
            box._border = Line(rounded_rectangle=(box.x, box.y, box.width, box.height, 12), width=1.1)
            Color(0.44, 0.30, 0.24, 0.28)
            box._inner = Line(rounded_rectangle=(box.x + dp(4), box.y + dp(4), box.width - dp(8), box.height - dp(8), 10), width=0.9)
        box.bind(
            pos=lambda inst, _v: (
                setattr(box._bg, "pos", inst.pos),
                setattr(box._border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 12)),
                setattr(box._inner, "rounded_rectangle", (inst.x + dp(4), inst.y + dp(4), max(0, inst.width - dp(8)), max(0, inst.height - dp(8)), 10)),
            ),
            size=lambda inst, _v: (
                setattr(box._bg, "size", inst.size),
                setattr(box._border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 12)),
                setattr(box._inner, "rounded_rectangle", (inst.x + dp(4), inst.y + dp(4), max(0, inst.width - dp(8)), max(0, inst.height - dp(8)), 10)),
            ),
        )
        header = Label(
            text="Selecciona un personaje",
            color=(0.98, 0.93, 0.86, 1),
            font_name="MonBold",
            size_hint=(1, None),
            height=dp(32),
        )
        box.add_widget(header)
        if not candidates:
            box.add_widget(
                Label(
                    text=f"No hay personajes guardados para {getattr(self, '_system_mode', 'DungeonCraft')}",
                    color=(0.96, 0.91, 0.84, 1),
                    font_name="MonSemiBold",
                )
            )
            btn_close = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
            btn_close.bind(
                on_release=lambda *_: p.dismiss() if "p" in locals() else None
            )
            box.add_widget(btn_close)
        else:
            from functools import partial

            sv = ScrollView(size_hint=(1, 1))
            grid = GridLayout(cols=1, spacing=6, size_hint_y=None)
            grid.bind(minimum_height=grid.setter("height"))
            with sv.canvas.before:
                Color(0.13, 0.09, 0.08, 0.92)
                sv._bg = RoundedRectangle(pos=sv.pos, size=sv.size, radius=[10])
            with sv.canvas.after:
                Color(0.90, 0.76, 0.62, 0.12)
                sv._border = Line(rounded_rectangle=(sv.x, sv.y, sv.width, sv.height, 10), width=1.0)
            sv.bind(
                pos=lambda inst, _v: (
                    setattr(sv._bg, "pos", inst.pos),
                    setattr(sv._border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 10)),
                ),
                size=lambda inst, _v: (
                    setattr(sv._bg, "size", inst.size),
                    setattr(sv._border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 10)),
                ),
            )

            def _style_loader_btn(btn):
                with btn.canvas.before:
                    Color(0, 0, 0, 0.18)
                    btn._rf_shadow = RoundedRectangle(pos=btn.pos, size=btn.size, radius=[10])
                    Color(0.26, 0.17, 0.14, 0.96)
                    btn._rf_fill = RoundedRectangle(pos=btn.pos, size=btn.size, radius=[10])
                with btn.canvas.after:
                    Color(0.94, 0.80, 0.70, 0.16)
                    btn._rf_border = Line(rounded_rectangle=(btn.x, btn.y, btn.width, btn.height, 10), width=1.0)
                    Color(0.98, 0.92, 0.84, 0.05)
                    btn._rf_top = Line(points=[btn.x + dp(8), btn.y + btn.height - dp(6), btn.x + btn.width - dp(8), btn.y + btn.height - dp(6)], width=1.0)
                btn.color = (0.98, 0.93, 0.86, 1)
                btn.bind(
                    pos=lambda inst, _v: (
                        setattr(btn._rf_shadow, "pos", (inst.x, inst.y - dp(2))),
                        setattr(btn._rf_fill, "pos", inst.pos),
                        setattr(btn._rf_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 10)),
                        setattr(btn._rf_top, "points", [inst.x + dp(8), inst.y + inst.height - dp(6), inst.x + inst.width - dp(8), inst.y + inst.height - dp(6)]),
                    ),
                    size=lambda inst, _v: (
                        setattr(btn._rf_shadow, "size", (inst.width, inst.height + dp(2))),
                        setattr(btn._rf_fill, "size", inst.size),
                        setattr(btn._rf_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 10)),
                        setattr(btn._rf_top, "points", [inst.x + dp(8), inst.y + inst.height - dp(6), inst.x + inst.width - dp(8), inst.y + inst.height - dp(6)]),
                    ),
                )

            def _on_pick(_btn, entry):
                try:
                    data = entry.get("data") if isinstance(entry, dict) else None
                    if isinstance(data, dict):
                        raw_system = data.get("sistema", data.get("system", "DungeonCraft"))
                        save_systems = raw_system if isinstance(raw_system, list) else [raw_system]
                        save_systems = [str(item or "").strip() for item in save_systems if str(item or "").strip()]
                        current_system = str(getattr(self, "_system_mode", "DungeonCraft") or "DungeonCraft")
                        if current_system not in save_systems:
                            self.show_message_popup("Cargar", f"Este personaje no pertenece a {current_system}.")
                            return
                        self._loaded_character_path = entry.get("path")
                        self._apply_character_dict(data)
                except Exception:
                    pass
                try:
                    p.dismiss()
                except Exception:
                    pass

            for ent in candidates:
                btn = GoldButton(
                    text=str(ent.get("name", "Personaje")),
                    size_hint=(1, None),
                    height=dp(40),
                )
                try:
                    btn.font_size = dp(14)
                    btn.color = (0.98, 0.93, 0.86, 1)
                except Exception:
                    pass
                _style_loader_btn(btn)
                btn.bind(on_release=partial(_on_pick, entry=ent))
                grid.add_widget(btn)
            sv.add_widget(grid)
            box.add_widget(sv)
            btn_cancel = GoldButton(text="Cancelar", size_hint=(1, None), height=dp(40))
            _style_loader_btn(btn_cancel)
            btn_cancel.bind(on_release=lambda *_: p.dismiss())
            box.add_widget(btn_cancel)
        p = Popup(
            title="Cargar personaje",
            content=box,
            size_hint=(None, None),
            size=(dp(460), dp(360)),
        )
        p.open()


# --- injected helper to avoid missing method crash ---


def _ms_open_class_skills_window(self):
    dm = getattr(self, "data_manager", None)
    if getattr(self, "_system_mode", "DungeonCraft") == "D&D":
        try:
            return self._open_dnd_skills_window()
        except Exception:
            pass
    try:
        clase = str(
            self.char_fields.get("clase").text if self.char_fields.get("clase") else ""
        ).strip()
        subclase = str(
            self.char_fields.get("subclase").text
            if self.char_fields.get("subclase")
            else ""
        ).strip()
    except Exception:
        clase = ""
        subclase = ""
    import unicodedata as _ud

    def _norm2(s):
        try:
            s = str(s or "")
            s = _ud.normalize("NFKD", s)
            return "".join(ch for ch in s if not _ud.combining(ch)).strip().lower()
        except Exception:
            return str(s or "").strip().lower()

    sel_c = _norm2(clase)
    sel_sc = _norm2(subclase)
    items = []
    if getattr(self, "_system_mode", "DungeonCraft") == "D&D":
        try:
            items = list(self._dnd_collect_traits(clase, subclase))
        except Exception:
            items = []
    else:
        try:
            src = list(getattr(dm, "skills_list", []) or []) if dm else []
            for it in src:
                c = _norm2(it.get("Clase"))
                sc = _norm2(it.get("Subclase"))
                if c != sel_c:
                    continue
                if sel_sc and sc and sc != sel_sc:
                    continue
                items.append(it)
        except Exception:
            items = []
    # filtrar por nivel del personaje
    cur_lvl = int(getattr(self, "_level", 1) or 1)

    def _lv_of(it):
        v = (
            it.get("NivelRequerido")
            or it.get("nivelrequerido")
            or it.get("Nivel Requerido")
            or it.get("nivel_requerido")
            or it.get("Nivel")
            or it.get("nivel")
            or it.get("Lv")
            or it.get("Level")
            or 0
        )
        try:
            if isinstance(v, (int, float)):
                return int(v)
            s = str(v).strip()
            return int(float(s)) if s else 0
        except Exception:
            return 0

    items = [it for it in items if _lv_of(it) <= cur_lvl]
    # agrupar por nivel
    groups = {}
    for it in items:
        groups.setdefault(_lv_of(it), []).append(it)
    for k in list(groups.keys()):
        groups[k].sort(key=lambda x: str(x.get("Nombre") or x.get("Habilidad") or ""))
    # limpiar panel previo (no overlay)
    try:
        if (
            getattr(self, "_skills_panel", None) is not None
            and self._skills_panel.parent
        ):
            self.remove_widget(self._skills_panel)
    except Exception:
        pass
    from kivy.graphics import Color, RoundedRectangle
    from kivy.uix.floatlayout import FloatLayout
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.gridlayout import GridLayout
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.label import Label
    from kivy.core.window import Window

    panel = BoxLayout(
        orientation="vertical",
        spacing=6,
        padding=8,
        size_hint=(None, None),
        width=dp(400),
        height=dp(600),
    )
    # posicion inicial centro
    try:
        panel.pos = (
            (Window.width - panel.width) // 2,
            (Window.height - panel.height) // 2,
        )
    except Exception:
        panel.pos = (dp(40), dp(40))
    with panel.canvas.before:
        Color(0.1, 0.1, 0.1, 1)
        panel._rect = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[8])
    panel.bind(pos=lambda inst, _: setattr(panel._rect, "pos", panel.pos))
    panel.bind(size=lambda inst, _: setattr(panel._rect, "size", panel.size))
    panel.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
    panel.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))
    # Drag support dentro de la franja superior
    drag = {"active": False, "dx": 0, "dy": 0}

    def _within_title(touch):
        x, y = touch.pos
        return panel.x <= x <= panel.right and (panel.top - dp(40)) <= y <= panel.top

    def on_touch_down(inst, touch):
        if _within_title(touch):
            drag["active"] = True
            drag["dx"] = touch.x - panel.x
            drag["dy"] = touch.y - panel.y
            return True
        return False

    def on_touch_move(inst, touch):
        if drag["active"]:
            new_x = touch.x - drag["dx"]
            new_y = touch.y - drag["dy"]
            m = dp(6)
            try:
                new_x = min(max(m, new_x), max(m, Window.width - panel.width - m))
                new_y = min(max(m, new_y), max(m, Window.height - panel.height - m))
            except Exception:
                pass
            panel.pos = (new_x, new_y)
            return True
        return False

    def on_touch_up(inst, touch):
        drag["active"] = False
        return False

    panel.bind(
        on_touch_down=on_touch_down,
        on_touch_move=on_touch_move,
        on_touch_up=on_touch_up,
    )
    # T?tulo
    gold = (0.97, 0.84, 0.41, 1)
    title = Label(
        text=("Habilidades" if getattr(self, "_system_mode", "DungeonCraft") == "D&D" else "Habilidades de clase"),
        color=gold,
        font_name="MonBold",
        size_hint_y=None,
        height=dp(34),
    )
    panel.add_widget(title)
    # Contenido con agrupaci?n por nivel
    # Contenedor grande con fondo y scroll
    content_wrap = BoxLayout(
        orientation="vertical", spacing=6, padding=(6, 6, 6, 6), size_hint=(1, 1)
    )
    with content_wrap.canvas.before:
        Color(0.0, 0.0, 0.0, 0.25)
        content_wrap._rect = RoundedRectangle(
            pos=content_wrap.pos, size=content_wrap.size, radius=[6]
        )
    content_wrap.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
    content_wrap.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))
    sv = ScrollView(size_hint=(1, 1))
    list_box = BoxLayout(
        orientation="vertical", spacing=6, size_hint_y=None, padding=(2, 0, 2, 6)
    )
    list_box.bind(minimum_height=list_box.setter("height"))
    if not groups:
        list_box.add_widget(
            Label(
                text="No hay habilidades para la selección actual",
                color=(1, 1, 1, 1),
                font_name="MonSemiBold",
                size_hint_y=None,
                height=dp(28),
            )
        )
    else:
        for lvl in sorted(groups.keys()):
            if lvl > cur_lvl:
                continue
            # Encabezado de secci?n por nivel
            h = Label(
                text=f"Nivel {lvl}",
                color=(0.97, 0.84, 0.41, 1),
                font_name="MonBold",
                size_hint_y=None,
            )
            h.bind(
                texture_size=lambda inst, val: setattr(
                    inst, "height", max(dp(24), val[1])
                )
            )
            list_box.add_widget(h)
            for it in groups.get(lvl, []):
                name = str(it.get("Nombre") or it.get("Habilidad") or "Habilidad")
                desc = str(it.get("Descripcion") or it.get("Descripci?n") or "")
                # Item: t?tulo + descripci?n ajustada al ancho
                t = Label(
                    text=f"{lvl} - {name}",
                    color=(0.97, 0.84, 0.41, 1),
                    font_name="MonBold",
                    size_hint_y=None,
                )
                t.bind(
                    texture_size=lambda inst, val: setattr(
                        inst, "height", max(dp(24), val[1])
                    )
                )
                d = Label(
                    text=desc,
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                    size_hint_y=None,
                )

                def _fit_lbl(_inst=None, _val=None, _lbl=d):
                    try:
                        avail = max(10, panel.width - dp(24))
                        _lbl.text_size = (avail, None)
                        _lbl.texture_update()
                        _lbl.height = max(dp(32), _lbl.texture_size[1])
                    except Exception:
                        pass

                panel.bind(size=_fit_lbl)
                _fit_lbl()
                list_box.add_widget(t)
                list_box.add_widget(d)
    sv.add_widget(list_box)
    panel.add_widget(content_wrap)
    content_wrap.add_widget(sv)
    # BotÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n cerrar
    from widgets.visual_widgets import GoldButton

    btn_close = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
    btn_close.bind(on_release=lambda *_: (self.remove_widget(panel)))
    panel.add_widget(btn_close)
    # a?adir panel directo (sin overlay), permitiendo interacci?n con el resto
    self.add_widget(panel)
    self._skills_panel = panel


try:
    MainScreen._open_class_skills_window = _ms_open_class_skills_window
except Exception:
    pass


def _ms_dnd_load_workbooks(self):
    out = []
    for filename in ("DnD_Publico.xlsx", "DnD_Manual.xlsx"):
        try:
            path = os.path.join(DATA_DIR, filename)
            if os.path.exists(path):
                out.append(load_workbook(path, data_only=True))
        except Exception:
            pass
    return out


def _ms_dnd_sheet_rows(self, sheet_name):
    rows = []
    for wb in self._dnd_load_workbooks():
        try:
            if sheet_name not in wb.sheetnames:
                continue
            ws = wb[sheet_name]
            headers = [str(c.value or "").strip() for c in next(ws.iter_rows(min_row=1, max_row=1))]
            for raw in ws.iter_rows(min_row=2, values_only=True):
                if not raw:
                    continue
                item = {}
                for idx, header in enumerate(headers):
                    if not header:
                        continue
                    item[header] = raw[idx] if idx < len(raw) else None
                if any(str(v or "").strip() for v in item.values()):
                    rows.append(item)
        except Exception:
            pass
    return rows


def _ms_dnd_collect_traits(self, class_name, subclass_name):
    import unicodedata as _ud

    def _norm(value):
        try:
            txt = _ud.normalize("NFKD", str(value or ""))
            return "".join(ch for ch in txt if not _ud.combining(ch)).strip().lower()
        except Exception:
            return str(value or "").strip().lower()

    classes = list(self._dnd_sheet_rows("Clases"))
    subclasses = list(self._dnd_sheet_rows("Subclases"))
    traits = list(self._dnd_sheet_rows("Rasgos_Clase"))

    class_id = ""
    for row in classes:
        if _norm(row.get("Nombre")) == _norm(class_name):
            class_id = str(row.get("ID") or "").strip()
            break

    subclass_id = ""
    if class_id and subclass_name:
        for row in subclasses:
            if _norm(row.get("ClaseID")) != _norm(class_id):
                continue
            if _norm(row.get("Nombre")) == _norm(subclass_name):
                subclass_id = str(row.get("ID") or "").strip()
                break

    out = []
    for row in traits:
        row_class_id = str(row.get("ClaseID") or "").strip()
        row_subclass_id = str(row.get("SubclaseID") or "").strip()
        if class_id and _norm(row_class_id) != _norm(class_id):
            continue
        if row_subclass_id:
            if not subclass_id or _norm(row_subclass_id) != _norm(subclass_id):
                continue
        out.append(
            {
                "Clase": class_name,
                "Subclase": subclass_name if row_subclass_id else "",
                "Nombre": str(row.get("Nombre") or "Rasgo").strip(),
                "Descripcion": str(row.get("Descripcion") or "").strip(),
                "Nivel": row.get("Nivel") or 0,
                "NivelRequerido": row.get("Nivel") or 0,
            }
        )
    return out


def _ms_dnd_equipment_row(self, item_name):
    target = self._normalize_text(item_name)
    if not target:
        return None
    for row in self._dnd_sheet_rows("Equipo"):
        if self._normalize_text(row.get("Nombre", "")) == target:
            return row
    return None


def _ms_dnd_max_spell_level(self, class_name):
    try:
        level = int(getattr(self, "_level", 1) or 1)
    except Exception:
        level = 1
    cname = self._normalize_text(class_name)
    if cname in ("cleric", "druid", "sorcerer", "wizard", "bard"):
        table = [(1, 1), (3, 2), (5, 3), (7, 4), (9, 5), (11, 6), (13, 7), (15, 8), (17, 9)]
    elif cname in ("paladin", "ranger"):
        table = [(2, 1), (5, 2), (9, 3), (13, 4), (17, 5)]
    elif cname == "warlock":
        table = [(1, 1), (3, 2), (5, 3), (7, 4), (9, 5)]
    else:
        return 0
    current = 0
    for lvl_req, spell_lvl in table:
        if level >= lvl_req:
            current = spell_lvl
    return current


def _ms_dnd_collect_spells(self, class_name):
    class_norm = self._normalize_text(class_name)
    max_spell_level = self._dnd_max_spell_level(class_name)
    if max_spell_level <= 0:
        return []
    out = []
    for row in self._dnd_sheet_rows("Hechizos"):
        classes_raw = str(row.get("ClaseLista") or "").strip()
        classes = [self._normalize_text(part) for part in classes_raw.replace(";", ",").split(",") if str(part).strip()]
        if class_norm not in classes:
            continue
        try:
            spell_level = int(row.get("Nivel") or 0)
        except Exception:
            spell_level = 0
        if spell_level > max_spell_level:
            continue
        out.append(
            {
                "Nombre": str(row.get("Nombre") or "Hechizo").strip(),
                "Nivel": spell_level,
                "Descripcion": str(row.get("DescripcionCorta") or "").strip(),
                "Escuela": str(row.get("Escuela") or "").strip(),
                "Tiempo": str(row.get("TiempoLanzamiento") or "").strip(),
                "Alcance": str(row.get("Alcance") or "").strip(),
                "Duracion": str(row.get("Duracion") or "").strip(),
                "Componentes": str(row.get("Componentes") or "").strip(),
            }
        )
    out.sort(key=lambda it: (int(it.get("Nivel", 0) or 0), str(it.get("Nombre", "")).lower()))
    return out


def _ms_open_dnd_skills_window(self):
    try:
        clase = str(self.char_fields.get("clase").text if self.char_fields.get("clase") else "").strip()
    except Exception:
        clase = ""
    try:
        subclase = str(self.char_fields.get("subclase").text if self.char_fields.get("subclase") else "").strip()
    except Exception:
        subclase = ""
    traits = list(self._dnd_collect_traits(clase, subclase))
    spells = list(self._dnd_collect_spells(clase))

    try:
        if getattr(self, "_skills_panel", None) is not None and self._skills_panel.parent:
            self.remove_widget(self._skills_panel)
    except Exception:
        pass

    from kivy.graphics import Color, RoundedRectangle
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.label import Label
    from kivy.core.window import Window

    panel = BoxLayout(orientation="vertical", spacing=6, padding=8, size_hint=(None, None), width=dp(430), height=dp(620))
    try:
        panel.pos = ((Window.width - panel.width) // 2, (Window.height - panel.height) // 2)
    except Exception:
        panel.pos = (dp(40), dp(40))
    with panel.canvas.before:
        Color(0.1, 0.1, 0.1, 1)
        panel._rect = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[8])
    panel.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
    panel.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))

    gold = (0.97, 0.84, 0.41, 1)
    title = Label(text="Habilidades", color=gold, font_name="MonBold", size_hint_y=None, height=dp(34))
    panel.add_widget(title)

    content_wrap = BoxLayout(orientation="vertical", spacing=6, padding=(6, 6, 6, 6), size_hint=(1, 1))
    with content_wrap.canvas.before:
        Color(0.0, 0.0, 0.0, 0.25)
        content_wrap._rect = RoundedRectangle(pos=content_wrap.pos, size=content_wrap.size, radius=[6])
    content_wrap.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
    content_wrap.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))

    sv = ScrollView(size_hint=(1, 1))
    list_box = BoxLayout(orientation="vertical", spacing=6, size_hint_y=None, padding=(2, 0, 2, 6))
    list_box.bind(minimum_height=list_box.setter("height"))

    def _add_section_header(text):
        h = Label(text=text, color=gold, font_name="MonBold", size_hint_y=None)
        h.bind(texture_size=lambda inst, val: setattr(inst, "height", max(dp(24), val[1])))
        list_box.add_widget(h)

    def _add_body(title_text, desc_text):
        t = Label(text=title_text, color=gold, font_name="MonBold", size_hint_y=None)
        t.bind(texture_size=lambda inst, val: setattr(inst, "height", max(dp(24), val[1])))
        d = Label(text=desc_text, color=(1, 1, 1, 1), font_name="MonSemiBold", size_hint_y=None)
        def _fit(_inst=None, _val=None, _lbl=d):
            try:
                avail = max(10, panel.width - dp(24))
                _lbl.text_size = (avail, None)
                _lbl.texture_update()
                _lbl.height = max(dp(28), _lbl.texture_size[1])
            except Exception:
                pass
        panel.bind(size=_fit)
        _fit()
        list_box.add_widget(t)
        list_box.add_widget(d)

    if traits:
        _add_section_header("Rasgos")
        groups = {}
        for it in traits:
            lvl = int(it.get("NivelRequerido") or it.get("Nivel") or 0)
            groups.setdefault(lvl, []).append(it)
        for lvl in sorted(groups.keys()):
            _add_section_header(f"Nivel {lvl}")
            for it in groups[lvl]:
                _add_body(f"{lvl} - {it.get('Nombre','Rasgo')}", str(it.get("Descripcion") or ""))

    if spells:
        _add_section_header("Hechizos")
        groups = {}
        for it in spells:
            lvl = int(it.get("Nivel") or 0)
            groups.setdefault(lvl, []).append(it)
        for lvl in sorted(groups.keys()):
            _add_section_header("Cantrips" if lvl == 0 else f"Hechizos de nivel {lvl}")
            for it in groups[lvl]:
                meta = " · ".join([v for v in (it.get("Escuela"), it.get("Tiempo"), it.get("Alcance")) if v])
                desc = str(it.get("Descripcion") or "")
                if meta:
                    desc = f"{meta}\n{desc}" if desc else meta
                _add_body(str(it.get("Nombre") or "Hechizo"), desc)

    if not traits and not spells:
        _add_body("Sin datos", "No hay rasgos ni hechizos disponibles para la selección actual.")

    sv.add_widget(list_box)
    content_wrap.add_widget(sv)
    panel.add_widget(content_wrap)
    btn_close = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
    btn_close.bind(on_release=lambda *_: self.remove_widget(panel))
    panel.add_widget(btn_close)
    self.add_widget(panel)
    self._skills_panel = panel

    def _open_class_mech_window(self):
        return _ms_open_class_mech_window(self)

    def _open_familiars_window(self):
        # Ventana secundaria (no overlay), 400x600, draggable, lista con scroll
        from kivy.uix.boxlayout import BoxLayout
        from kivy.uix.scrollview import ScrollView
        from kivy.uix.gridlayout import GridLayout
        from kivy.uix.label import Label
        from kivy.graphics import Color, RoundedRectangle
        from kivy.core.window import Window

        try:
            clase = (
                self.char_fields.get("clase").text
                if self.char_fields.get("clase")
                else ""
            ).strip()
            subclase = (
                self.char_fields.get("subclase").text
                if self.char_fields.get("subclase")
                else ""
            ).strip()
        except Exception:
            subclase = ""
        try:
            fams = self.mechanics.get_familiars(DATA_DIR, subclase)
        except Exception:
            fams = []
        # limpiar panel previo si existe
        try:
            if getattr(self, "_fam_panel", None) is not None and self._fam_panel.parent:
                self.remove_widget(self._fam_panel)
        except Exception:
            pass
        panel = BoxLayout(
            orientation="vertical",
            spacing=6,
            padding=8,
            size_hint=(None, None),
            width=dp(400),
            height=dp(600),
        )
        try:
            panel.pos = (
                (Window.width - panel.width) // 2,
                (Window.height - panel.height) // 2,
            )
        except Exception:
            panel.pos = (dp(40), dp(40))
        with panel.canvas.before:
            Color(0.1, 0.1, 0.1, 1)
            panel._rect = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[8])
        panel.bind(pos=lambda inst, _: setattr(panel._rect, "pos", panel.pos))
        panel.bind(size=lambda inst, _: setattr(panel._rect, "size", panel.size))
        # drag

        # drag
        drag = {"active": False, "dx": 0, "dy": 0}

        def _within_title(touch):
            x, y = touch.pos
            return (
                panel.x <= x <= panel.right and (panel.top - dp(40)) <= y <= panel.top
            )

        def on_touch_down(inst, touch):
            if _within_title(touch):
                drag["active"] = True
                drag["dx"] = touch.x - panel.x
                drag["dy"] = touch.y - panel.y
                return True
            return False

        def on_touch_move(inst, touch):
            if drag["active"]:
                m = dp(6)
                try:
                    nx = min(
                        max(m, touch.x - drag["dx"]),
                        max(m, Window.width - panel.width - m),
                    )
                    ny = min(
                        max(m, touch.y - drag["dy"]),
                        max(m, Window.height - panel.height - m),
                    )
                except Exception:
                    nx = touch.x - drag["dx"]
                    ny = touch.y - drag["dy"]
                panel.pos = (nx, ny)
                return True
            return False

        def on_touch_up(inst, touch):
            drag["active"] = False
            return False

        panel.bind(
            on_touch_down=on_touch_down,
            on_touch_move=on_touch_move,
            on_touch_up=on_touch_up,
        )
        # tÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­tulo
        gold = (0.97, 0.84, 0.41, 1)
        panel.add_widget(
            Label(
                text="Familiares",
                color=gold,
                font_name="MonBold",
                size_hint_y=None,
                height=dp(34),
            )
        )
        # contenedor lista
        content_wrap = BoxLayout(
            orientation="vertical", spacing=6, padding=(6, 6, 6, 6), size_hint=(1, 1)
        )
        with content_wrap.canvas.before:
            Color(0, 0, 0, 0.25)
            content_wrap._rect = RoundedRectangle(
                pos=content_wrap.pos, size=content_wrap.size, radius=[6]
            )
        content_wrap.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
        content_wrap.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))
        sv = ScrollView(size_hint=(1, 1))
        box = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=(2, 0, 2, 6))
        box.bind(minimum_height=box.setter("height"))
        if not fams:
            box.add_widget(
                Label(
                    text="No hay familiares para esta subclase",
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                    size_hint_y=None,
                    height=dp(28),
                )
            )
        else:
            for f in fams:
                name = str(f.get("nombre") or "Familiar")
                ac = str(f.get("ac") or "")
                hab = str(f.get("habilidades") or "")
                ad = str(f.get("adiestramiento") or "")
                # bloque
                row = BoxLayout(
                    orientation="vertical", spacing=2, size_hint_y=None, padding=(6, 4)
                )
                t = Label(text=name, color=gold, font_name="MonBold", size_hint_y=None)
                t.bind(
                    texture_size=lambda inst, val: setattr(
                        inst, "height", max(dp(24), val[1])
                    )
                )

                def _mk(lbl_text):
                    lb = Label(
                        text=lbl_text,
                        color=(1, 1, 1, 1),
                        font_name="MonSemiBold",
                        size_hint_y=None,
                    )

                    def _fit(_i=None, _v=None, _l=lb):
                        try:
                            avail = max(10, panel.width - dp(24))
                            _l.text_size = (avail, None)
                            _l.texture_update()
                            _l.height = max(dp(28), _l.texture_size[1])
                        except Exception:
                            pass

                    panel.bind(size=_fit)
                    _fit()
                    return lb

                l_ac = _mk(f"A.C: {ac}" if ac else "")
                l_h = _mk(f"Habilidades: {hab}" if hab else "")
                l_ad = _mk(f"Adiestramiento: {ad}" if ad else "")
                row.add_widget(t)
                if l_ac.text:
                    row.add_widget(l_ac)
                if l_h.text:
                    row.add_widget(l_h)
                if l_ad.text:
                    row.add_widget(l_ad)
                # fondo
                from kivy.graphics import Color, RoundedRectangle

                with row.canvas.before:
                    Color(0, 0, 0, 0.18)
                    row._rect = RoundedRectangle(pos=row.pos, size=row.size, radius=[6])
                row.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))

                def _sync(_i=None, _v=None, _r=row, _t=t, _a=l_ac, _h=l_h, _d=l_ad):
                    try:
                        _r.height = (
                            _t.height
                            + (_a.height if _a.text else 0)
                            + (_h.height if _h.text else 0)
                            + (_d.height if _d.text else 0)
                            + dp(8)
                        )
                    except Exception:
                        pass

                row.bind(size=_sync)
                panel.bind(size=_sync)
                _sync()
                box.add_widget(row)
        sv.add_widget(box)
        panel.add_widget(content_wrap)
        content_wrap.add_widget(sv)
        from widgets.visual_widgets import GoldButton

        btn_close = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
        btn_close.bind(on_release=lambda *_: (self.remove_widget(panel)))
        panel.add_widget(btn_close)
        self.add_widget(panel)
        self._fam_panel = panel

    def _open_class_mech_window(self):
        return _ms_open_class_mech_window(self)

    def _open_familiars_window(self):
        # Ventana secundaria (no overlay), 400x600, draggable, lista con scroll
        from kivy.uix.boxlayout import BoxLayout
        from kivy.uix.scrollview import ScrollView
        from kivy.uix.gridlayout import GridLayout
        from kivy.uix.label import Label
        from kivy.graphics import Color, RoundedRectangle
        from kivy.core.window import Window

        try:
            clase = (
                self.char_fields.get("clase").text
                if self.char_fields.get("clase")
                else ""
            ).strip()
            subclase = (
                self.char_fields.get("subclase").text
                if self.char_fields.get("subclase")
                else ""
            ).strip()
        except Exception:
            subclase = ""
        try:
            fams = self.mechanics.get_familiars(DATA_DIR, subclase)
        except Exception:
            fams = []
        # limpiar panel previo si existe
        try:
            if getattr(self, "_fam_panel", None) is not None and self._fam_panel.parent:
                self.remove_widget(self._fam_panel)
        except Exception:
            pass
        panel = BoxLayout(
            orientation="vertical",
            spacing=6,
            padding=8,
            size_hint=(None, None),
            width=dp(400),
            height=dp(600),
        )
        try:
            panel.pos = (
                (Window.width - panel.width) // 2,
                (Window.height - panel.height) // 2,
            )
        except Exception:
            panel.pos = (dp(40), dp(40))
        with panel.canvas.before:
            Color(0.1, 0.1, 0.1, 1)
            panel._rect = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[8])
        panel.bind(pos=lambda inst, _: setattr(panel._rect, "pos", panel.pos))
        panel.bind(size=lambda inst, _: setattr(panel._rect, "size", panel.size))

        panel.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))
        # drag
        drag = {"active": False, "dx": 0, "dy": 0}

        def _within_title(touch):
            x, y = touch.pos
            return (
                panel.x <= x <= panel.right and (panel.top - dp(40)) <= y <= panel.top
            )

        def on_touch_down(inst, touch):
            if _within_title(touch):
                drag["active"] = True
                drag["dx"] = touch.x - panel.x
                drag["dy"] = touch.y - panel.y
                return True
            return False

        def on_touch_move(inst, touch):
            if drag["active"]:
                m = dp(6)
                try:
                    nx = min(
                        max(m, touch.x - drag["dx"]),
                        max(m, Window.width - panel.width - m),
                    )
                    ny = min(
                        max(m, touch.y - drag["dy"]),
                        max(m, Window.height - panel.height - m),
                    )
                except Exception:
                    nx = touch.x - drag["dx"]
                    ny = touch.y - drag["dy"]
                panel.pos = (nx, ny)
                return True
            return False

        def on_touch_up(inst, touch):
            drag["active"] = False
            return False

        panel.bind(
            on_touch_down=on_touch_down,
            on_touch_move=on_touch_move,
            on_touch_up=on_touch_up,
        )
        # tÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­tulo
        gold = (0.97, 0.84, 0.41, 1)
        panel.add_widget(
            Label(
                text="Familiares",
                color=gold,
                font_name="MonBold",
                size_hint_y=None,
                height=dp(34),
            )
        )
        # contenedor lista
        content_wrap = BoxLayout(
            orientation="vertical", spacing=6, padding=(6, 6, 6, 6), size_hint=(1, 1)
        )
        with content_wrap.canvas.before:
            Color(0, 0, 0, 0.25)
            content_wrap._rect = RoundedRectangle(
                pos=content_wrap.pos, size=content_wrap.size, radius=[6]
            )
        content_wrap.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
        content_wrap.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))
        sv = ScrollView(size_hint=(1, 1))
        box = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=(2, 0, 2, 6))
        box.bind(minimum_height=box.setter("height"))
        if not fams:
            box.add_widget(
                Label(
                    text="No hay familiares para esta subclase",
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                    size_hint_y=None,
                    height=dp(28),
                )
            )
        else:
            for f in fams:
                name = str(f.get("nombre") or "Familiar")
                ac = str(f.get("ac") or "")
                hab = str(f.get("habilidades") or "")
                ad = str(f.get("adiestramiento") or "")
                # bloque
                row = BoxLayout(
                    orientation="vertical", spacing=2, size_hint_y=None, padding=(6, 4)
                )
                t = Label(text=name, color=gold, font_name="MonBold", size_hint_y=None)
                t.bind(
                    texture_size=lambda inst, val: setattr(
                        inst, "height", max(dp(24), val[1])
                    )
                )

                def _mk(lbl_text):
                    lb = Label(
                        text=lbl_text,
                        color=(1, 1, 1, 1),
                        font_name="MonSemiBold",
                        size_hint_y=None,
                    )

                    def _fit(_i=None, _v=None, _l=lb):
                        try:
                            avail = max(10, panel.width - dp(24))
                            _l.text_size = (avail, None)
                            _l.texture_update()
                            _l.height = max(dp(28), _l.texture_size[1])
                        except Exception:
                            pass

                    panel.bind(size=_fit)
                    _fit()
                    return lb

                l_ac = _mk(f"A.C: {ac}" if ac else "")
                l_h = _mk(f"Habilidades: {hab}" if hab else "")
                l_ad = _mk(f"Adiestramiento: {ad}" if ad else "")
                row.add_widget(t)
                if l_ac.text:
                    row.add_widget(l_ac)
                if l_h.text:
                    row.add_widget(l_h)
                if l_ad.text:
                    row.add_widget(l_ad)
                # fondo
                from kivy.graphics import Color, RoundedRectangle

                with row.canvas.before:
                    Color(0, 0, 0, 0.18)
                    row._rect = RoundedRectangle(pos=row.pos, size=row.size, radius=[6])
                row.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))

                def _sync(_i=None, _v=None, _r=row, _t=t, _a=l_ac, _h=l_h, _d=l_ad):
                    try:
                        _r.height = (
                            _t.height
                            + (_a.height if _a.text else 0)
                            + (_h.height if _h.text else 0)
                            + (_d.height if _d.text else 0)
                            + dp(8)
                        )
                    except Exception:
                        pass

                row.bind(size=_sync)
                panel.bind(size=_sync)
                _sync()
                box.add_widget(row)
        sv.add_widget(box)
        panel.add_widget(content_wrap)
        content_wrap.add_widget(sv)
        from widgets.visual_widgets import GoldButton

        btn_close = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
        btn_close.bind(on_release=lambda *_: (self.remove_widget(panel)))
        panel.add_widget(btn_close)
        self.add_widget(panel)
        self._fam_panel = panel


# ===== Helper: ventana de mecÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¡nicas de clase (Familiares) =====


def _ms_open_class_mech_window(self):
    def _norm(value):
        text = str(value or "").strip().lower()
        try:
            text = unicodedata.normalize("NFKD", text)
            text = "".join(ch for ch in text if not unicodedata.combining(ch))
        except Exception:
            pass
        return text

    try:
        clase = (
            self.char_fields.get("clase").text if self.char_fields.get("clase") else ""
        ).strip()
        subclase = (
            self.char_fields.get("subclase").text
            if self.char_fields.get("subclase")
            else ""
        ).strip()
    except Exception:
        clase = ""
        subclase = ""
    mech = "No"
    try:
        mech = self.mechanics.get_mechanic_name_for(clase, subclase) or "No"
    except Exception:
        mech = "No"
    mech_norm = _norm(mech)
    if mech_norm == "familiares":
        return _ms_open_familiars_window(self)
    if mech_norm == "invocaciones":
        return _ms_open_invocations_window(self)
    if mech_norm == "entidades":
        return _ms_open_entities_window(self)
    if mech_norm == "sombras":
        return _ms_open_shadows_window(self)
    # Fallback
    self.show_message_popup(
        "Mecánicas",
        "No hay mecánicas disponibles para esta clase.",
    )
    return


def _ms_open_familiars_window(self):
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.gridlayout import GridLayout
    from kivy.uix.label import Label
    from kivy.graphics import Color, RoundedRectangle
    from kivy.core.window import Window
    from widgets.visual_widgets import GoldButton as _Btn
    from kivy.animation import Animation

    # Datos base
    try:
        subclase = (
            self.char_fields.get("subclase").text
            if self.char_fields.get("subclase")
            else ""
        ).strip()
    except Exception:
        subclase = ""
    try:
        fams_all = list(self.mechanics.get_familiars(DATA_DIR, subclase) or [])
    except Exception:
        fams_all = []
    # Panel ra?z (reusar si existe)
    try:
        if getattr(self, "_fam_panel", None) is not None and self._fam_panel.parent:
            self.remove_widget(self._fam_panel)
    except Exception:
        pass
    panel = BoxLayout(
        orientation="vertical",
        spacing=6,
        padding=8,
        size_hint=(None, None),
        width=dp(400),
        height=dp(600),
    )
    try:
        panel.pos = (
            (Window.width - panel.width) // 2,
            (Window.height - panel.height) // 2,
        )
    except Exception:
        panel.pos = (dp(40), dp(40))
    with panel.canvas.before:
        Color(0.1, 0.1, 0.1, 1)
        panel._rect = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[8])
    panel.bind(pos=lambda inst, _: setattr(panel._rect, "pos", panel.pos))
    panel.bind(size=lambda inst, _: setattr(panel._rect, "size", panel.size))
    panel.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
    panel.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))
    # Drag solo en franja superior
    drag = {"active": False, "dx": 0, "dy": 0}

    def _within_title(touch):
        x, y = touch.pos
        return panel.x <= x <= panel.right and (panel.top - dp(40)) <= y <= panel.top

    def on_touch_down(inst, touch):
        if _within_title(touch):
            drag["active"] = True
            drag["dx"] = touch.x - panel.x
            drag["dy"] = touch.y - panel.y
            return True
        return False

    def on_touch_move(inst, touch):
        if drag["active"]:
            m = dp(6)
            try:
                nx = min(
                    max(m, touch.x - drag["dx"]), max(m, Window.width - panel.width - m)
                )
                ny = min(
                    max(m, touch.y - drag["dy"]),
                    max(m, Window.height - panel.height - m),
                )
            except Exception:
                nx = touch.x - drag["dx"]
                ny = touch.y - drag["dy"]
            panel.pos = (nx, ny)
            return True
        return False

    def on_touch_up(inst, touch):
        drag["active"] = False
        return False

    panel.bind(
        on_touch_down=on_touch_down,
        on_touch_move=on_touch_move,
        on_touch_up=on_touch_up,
    )
    # T?tulo
    gold = (0.97, 0.84, 0.41, 1)
    panel.add_widget(
        Label(
            text="Familiares",
            color=gold,
            font_name="MonBold",
            size_hint_y=None,
            height=dp(34),
        )
    )
    # ?rea de contenido (se reemplaza seg?n vista)
    content = BoxLayout(orientation="vertical", spacing=6, size_hint=(1, 1))
    panel.add_widget(content)

    def _clear():
        try:
            content.clear_widgets()
        except Exception:
            pass

    def _mk_list(items, show_element=False, allow_bind=False):
        # Lista con filas expandibles; si allow_bind=True, muestra BotÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n Vincular dentro del detalle
        wrap = BoxLayout(
            orientation="vertical", spacing=6, padding=(6, 6, 6, 6), size_hint=(1, 1)
        )
        with wrap.canvas.before:
            Color(0, 0, 0, 0.25)
            wrap._rect = RoundedRectangle(pos=wrap.pos, size=wrap.size, radius=[6])
        wrap.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
        wrap.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))
        sv = ScrollView(size_hint=(1, 1))
        box = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=(2, 0, 2, 6))
        box.bind(minimum_height=box.setter("height"))
        if not items:
            box.add_widget(
                Label(
                    text="No hay disponibles" if allow_bind else "No tienes Familiares",
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                    size_hint_y=None,
                    height=dp(28),
                )
            )
        else:
            for f in items:
                name = str(f.get("nombre") or f.get("entidad") or "Familiar")
                ele = str(f.get("elemento") or "")
                title = f"{ele} - {name}" if (show_element and ele) else name
                # fila contenedora
                row = BoxLayout(
                    orientation="vertical", spacing=2, size_hint_y=None, padding=(6, 4)
                )
                # cabecera (BotÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n nombre)
                btn = _Btn(text=title, size_hint=(1, None), height=dp(40))
                row.add_widget(btn)
                # detalle oculto inicialmente
                detail = BoxLayout(orientation="vertical", spacing=4, size_hint_y=None)
                detail.height = 0
                detail.opacity = 0
                detail.disabled = True
                ac = str(f.get("ac") or "")
                hab = str(f.get("habilidades") or "")
                ad = str(f.get("adiestramiento") or "")

                def _mk(lbl_text):
                    if not lbl_text:
                        return None
                    lb = Label(
                        text=lbl_text,
                        color=(1, 1, 1, 1),
                        font_name="MonSemiBold",
                        size_hint_y=None,
                    )

                    def _fit(_i=None, _v=None, _l=lb):
                        try:
                            avail = max(10, panel.width - dp(24))
                            _l.text_size = (avail, None)
                            _l.texture_update()
                            _l.height = max(dp(28), _l.texture_size[1])
                        except Exception:
                            pass

                    panel.bind(size=_fit)
                    _fit()
                    return lb

                l_ac = _mk(f"A.C: {ac}" if ac else "")
                # habilidades en lista (separadas por '|')
                _hab_items = [
                    it.strip()
                    for it in (hab.split(".,") if hab else [])
                    if it and it.strip()
                ]
                if _hab_items:
                    detail.add_widget(_mk("Habilidades:"))
                    for _it in _hab_items:
                        _w = _mk(f"? {_it}")
                        if _w is not None:
                            detail.add_widget(_w)
                l_ad = (
                    _mk(f"Adiestramiento: {ad}" if ad else "") if allow_bind else None
                )
                for w in (l_ac, l_ad):
                    if w is not None:
                        detail.add_widget(w)
                # acciones dentro del detalle
                actions = BoxLayout(
                    orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
                )
                if allow_bind:
                    b_ok = _Btn(text="Vincular", size_hint=(1, None), height=dp(40))

                    def _ask_link(_btn=None, _nm=name):
                        boxp = BoxLayout(orientation="vertical", spacing=6, padding=8)
                        boxp.add_widget(
                            Label(
                                text="¿Quieres vincular esta criatura?",
                                color=(1, 1, 1, 1),
                                font_name="MonSemiBold",
                            )
                        )
                        actions_p = BoxLayout(
                            orientation="horizontal",
                            spacing=6,
                            size_hint_y=None,
                            height=dp(40),
                        )
                        b_cancel = _Btn(
                            text="Cancelar", size_hint=(1, None), height=dp(40)
                        )
                        b_ok2 = _Btn(
                            text="Vincular", size_hint=(1, None), height=dp(40)
                        )
                        actions_p.add_widget(b_cancel)
                        actions_p.add_widget(b_ok2)
                        boxp.add_widget(actions_p)
                        p3 = Popup(
                            title="ConfirmaciÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n",
                            content=boxp,
                            size_hint=(None, None),
                            size=(dp(380), dp(200)),
                        )
                        b_cancel.bind(on_release=lambda *_: p3.dismiss())

                        def _do_link(*_):
                            try:
                                self.mechanics.record_pact(_nm)
                            except Exception:
                                pass
                            try:
                                p3.dismiss()
                            except Exception:
                                pass
                            _view_vinculados()

                        b_ok2.bind(on_release=_do_link)
                        p3.open()

                    b_ok.bind(on_release=_ask_link)
                    actions.add_widget(b_ok)
                b_back = _Btn(text="Regresar", size_hint=(1, None), height=dp(40))
                b_back.bind(on_release=lambda *_: _view_home())
                actions.add_widget(b_back)
                detail.add_widget(actions)
                row.add_widget(detail)
                # toggle simple
                _expanded = {"v": False}

                def _toggle_simple(
                    *_,
                    _detail=detail,
                    _expanded=_expanded,
                    _b_ok=(b_ok if allow_bind else None),
                    _b_back=b_back,
                ):
                    new_state = not _expanded["v"]
                    if new_state:
                        _detail.disabled = False
                        hh = 0
                        for ch in _detail.children:
                            try:
                                hh += ch.height
                            except Exception:
                                hh += dp(30)
                        _detail.height = hh + dp(4)
                        _detail.opacity = 1
                    else:
                        _detail.height = 0
                        _detail.opacity = 0
                        _detail.disabled = True
                    if _b_ok is not None:
                        _b_ok.disabled = not new_state
                    if _b_back is not None:
                        _b_back.disabled = not new_state
                    _expanded["v"] = new_state

                btn.bind(on_release=_toggle_simple)
                # altura inicial y sync
                try:
                    row.height = btn.height + detail.height + dp(8)
                except Exception:
                    row.height = dp(48)

                def _sync_row(_i=None, _v=None, _r=row, _b=btn, _d=detail):
                    try:
                        _r.height = _b.height + _d.height + dp(8)
                    except Exception:
                        pass

                detail.bind(height=_sync_row)
                panel.bind(size=_sync_row)
                with row.canvas.before:
                    Color(0, 0, 0, 0.18)
                    row._rect = RoundedRectangle(pos=row.pos, size=row.size, radius=[6])
                row.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
                box.add_widget(row)
        sv.add_widget(box)
        wrap.add_widget(sv)
        return wrap

    def _view_home(*_):
        _clear()
        row = BoxLayout(orientation="vertical", spacing=6, size_hint_y=None)
        row.height = dp(2 * 40 + 6)
        b_v = _Btn(text="Vinculados", size_hint=(1, None), height=dp(40))
        b_d = _Btn(text="Disponibles", size_hint=(1, None), height=dp(40))
        b_v.bind(on_release=lambda *_: _view_vinculados())
        b_d.bind(on_release=lambda *_: _view_disponibles())
        row.add_widget(b_v)
        row.add_widget(b_d)
        content.add_widget(row)

    def _view_vinculados(*_):
        _clear()
        try:
            linked_names = list(self.mechanics.get_pacted_entities() or [])
        except Exception:
            linked_names = []
        idx = {str((f.get("nombre") or "")).strip().lower(): f for f in fams_all}
        items = []
        for nm in linked_names:
            key = str(nm or "").strip().lower()
            det = idx.get(key, {"nombre": nm})
            items.append(det)
        wrap = BoxLayout(
            orientation="vertical", spacing=6, padding=(6, 6, 6, 6), size_hint=(1, 1)
        )
        with wrap.canvas.before:
            Color(0, 0, 0, 0.25)
            wrap._rect = RoundedRectangle(pos=wrap.pos, size=wrap.size, radius=[6])
        wrap.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
        wrap.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))
        sv = ScrollView(size_hint=(1, 1))
        box = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=(2, 0, 2, 6))
        box.bind(minimum_height=box.setter("height"))
        if not items:
            box.add_widget(
                Label(
                    text="No tienes Familiares",
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                    size_hint_y=None,
                    height=dp(28),
                )
            )
        else:
            for f in items:
                name = str(f.get("nombre") or "Familiar")
                ac = str(f.get("ac") or "")
                hab = str(f.get("habilidades") or "")
                ad = str(f.get("adiestramiento") or "")
                row = BoxLayout(
                    orientation="vertical", spacing=4, size_hint_y=None, padding=(6, 6)
                )
                head = BoxLayout(
                    orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
                )
                lab = Label(text=name, color=(0.97, 0.84, 0.41, 1), font_name="MonBold")
                btn_del = _Btn(
                    text="Liberar", size_hint=(None, None), width=dp(120), height=dp(36)
                )

                def _ask_unlink(_btn=None, _nm=name):
                    boxp = BoxLayout(orientation="vertical", spacing=6, padding=8)
                    boxp.add_widget(
                        Label(
                            text="ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¿Quieres liberar a este familiar?",
                            color=(1, 1, 1, 1),
                            font_name="MonSemiBold",
                        )
                    )
                    actions = BoxLayout(
                        orientation="horizontal",
                        spacing=6,
                        size_hint_y=None,
                        height=dp(40),
                    )
                    b_cancel = _Btn(text="Cancelar", size_hint=(1, None), height=dp(40))
                    b_ok = _Btn(text="Liberar", size_hint=(1, None), height=dp(40))
                    actions.add_widget(b_cancel)
                    actions.add_widget(b_ok)
                    boxp.add_widget(actions)
                    p3 = Popup(
                        title="ConfirmaciÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n",
                        content=boxp,
                        size_hint=(None, None),
                        size=(dp(380), dp(200)),
                    )
                    b_cancel.bind(on_release=lambda *_: p3.dismiss())

                    def _do_ok(*_):
                        try:
                            st = self.mechanics._read_entities()
                            pset = set(st.get("pacted", []))
                            if _nm in pset:
                                pset.remove(_nm)
                            st["pacted"] = list(pset)
                            self.mechanics._write_entities(st)
                        except Exception:
                            pass
                        try:
                            p3.dismiss()
                        except Exception:
                            pass
                        _view_vinculados()

                    b_ok.bind(on_release=_do_ok)
                    p3.open()

                btn_del.bind(on_release=_ask_unlink)
                head.add_widget(lab)
                head.add_widget(btn_del)
                row.add_widget(head)

                def _mk(lbl_text):
                    if not lbl_text:
                        return None
                    lb = Label(
                        text=lbl_text,
                        color=(1, 1, 1, 1),
                        font_name="MonSemiBold",
                        size_hint_y=None,
                    )

                    def _fit(_i=None, _v=None, _l=lb):
                        try:
                            avail = max(10, panel.width - dp(24))
                            _l.text_size = (avail, None)
                            _l.texture_update()
                            _l.height = max(dp(28), _l.texture_size[1])
                        except Exception:
                            pass

                    panel.bind(size=_fit)
                    _fit()
                    return lb

                l_ac = _mk(f"A.C: {ac}" if ac else "")
                # habilidades en lista (separadas por '|')
                _hab_items = [
                    it.strip()
                    for it in (hab.split(".,") if hab else [])
                    if it and it.strip()
                ]
                if _hab_items:
                    row.add_widget(_mk("Habilidades:"))
                    for _it in _hab_items:
                        _w = _mk(f"? {_it}")
                        if _w is not None:
                            row.add_widget(_w)
                l_ad = _mk(f"Adiestramiento: {ad}" if ad else "")
                for w in (l_ac, l_ad):
                    if w is not None:
                        row.add_widget(w)
                with row.canvas.before:
                    Color(0, 0, 0, 0.18)
                    row._rect = RoundedRectangle(pos=row.pos, size=row.size, radius=[6])
                row.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))

                def _sync(_i=None, _v=None, _r=row, _h=head):
                    try:
                        total = (
                            _h.height
                            + sum(
                                (ch.height or 0) for ch in _r.children if ch is not _h
                            )
                            + dp(8)
                        )
                        _r.height = total
                    except Exception:
                        pass

                row.bind(size=_sync)
                panel.bind(size=_sync)
                _sync()
                box.add_widget(row)
        sv.add_widget(box)
        wrap.add_widget(sv)
        content.add_widget(wrap)
        back = _Btn(text="Regresar", size_hint=(1, None), height=dp(40))
        back.bind(on_release=lambda *_: _view_home())
        content.add_widget(back)

    def _view_disponibles(*_):
        _clear()
        try:
            linked = set(self.mechanics.get_pacted_entities() or [])
        except Exception:
            linked = set()
        disp = [
            f
            for f in fams_all
            if str(f.get("nombre") or "").strip()
            and str(f.get("nombre")).strip() not in linked
        ]
        # Contenedor con scroll
        wrap = BoxLayout(
            orientation="vertical", spacing=6, padding=(6, 6, 6, 6), size_hint=(1, 1)
        )
        with wrap.canvas.before:
            Color(0, 0, 0, 0.25)
            wrap._rect = RoundedRectangle(pos=wrap.pos, size=wrap.size, radius=[6])
        wrap.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
        wrap.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))
        sv = ScrollView(size_hint=(1, 1))
        box = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=(2, 0, 2, 6))
        box.bind(minimum_height=box.setter("height"))
        if not disp:
            box.add_widget(
                Label(
                    text="No hay disponibles",
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                    size_hint_y=None,
                    height=dp(28),
                )
            )
        else:
            for f in disp:
                name = str(f.get("nombre") or f.get("entidad") or "Familiar")
                ele = str(f.get("elemento") or "")
                title = f"{ele} - {name}" if ele else name
                ac = str(f.get("ac") or "")
                hab = str(f.get("habilidades") or "")
                ad = str(f.get("adiestramiento") or "")
                # Fila completa visible (como Vinculados)
                row = BoxLayout(
                    orientation="vertical", spacing=4, size_hint_y=None, padding=(6, 6)
                )
                head = BoxLayout(
                    orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
                )
                btn_name = _Btn(text=title, size_hint=(1, None), height=dp(40))

                def _ask_link(_btn=None, _nm=name):
                    boxp = BoxLayout(orientation="vertical", spacing=6, padding=8)
                    boxp.add_widget(
                        Label(
                            text="¿Quieres vincular esta criatura?",
                            color=(1, 1, 1, 1),
                            font_name="MonSemiBold",
                        )
                    )
                    actions_p = BoxLayout(
                        orientation="horizontal",
                        spacing=6,
                        size_hint_y=None,
                        height=dp(40),
                    )
                    b_cancel = _Btn(text="Cancelar", size_hint=(1, None), height=dp(40))
                    b_ok2 = _Btn(text="Vincular", size_hint=(1, None), height=dp(40))
                    actions_p.add_widget(b_cancel)
                    actions_p.add_widget(b_ok2)
                    boxp.add_widget(actions_p)
                    p3 = Popup(
                        title="ConfirmaciÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n",
                        content=boxp,
                        size_hint=(None, None),
                        size=(dp(380), dp(200)),
                    )
                    b_cancel.bind(on_release=lambda *_: p3.dismiss())

                    def _do_link(*_):
                        try:
                            self.mechanics.record_pact(_nm)
                        except Exception:
                            pass
                        try:
                            p3.dismiss()
                        except Exception:
                            pass
                        _view_vinculados()

                    b_ok2.bind(on_release=_do_link)
                    p3.open()

                btn_name.bind(on_release=_ask_link)
                head.add_widget(btn_name)
                row.add_widget(head)

                # Info visible
                def _mk(lbl_text):
                    if not lbl_text:
                        return None
                    lb = Label(
                        text=lbl_text,
                        color=(1, 1, 1, 1),
                        font_name="MonSemiBold",
                        size_hint_y=None,
                    )

                    def _fit(_i=None, _v=None, _l=lb):
                        try:
                            avail = max(10, panel.width - dp(24))
                            _l.text_size = (avail, None)
                            _l.texture_update()
                            _l.height = max(dp(28), _l.texture_size[1])
                        except Exception:
                            pass

                    panel.bind(size=_fit)
                    _fit()
                    return lb

                l_ac = _mk(f"A.C: {ac}" if ac else "")
                l_h = _mk(f"Habilidades: {hab}" if hab else "")
                l_ad = _mk(f"Adiestramiento: {ad}" if ad else "")
                for w in (l_ac, l_h, l_ad):
                    if w is not None:
                        row.add_widget(w)
                with row.canvas.before:
                    Color(0, 0, 0, 0.18)
                    row._rect = RoundedRectangle(pos=row.pos, size=row.size, radius=[6])
                row.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))

                def _sync(_i=None, _v=None, _r=row, _h=head, _a=l_ac, _hb=l_h, _d=l_ad):
                    try:
                        base = (
                            _h.height
                            + (
                                (_a.height if _a else 0)
                                + (_hb.height if _hb else 0)
                                + (_d.height if _d else 0)
                            )
                            + dp(8)
                        )
                        _r.height = base
                    except Exception:
                        pass

                row.bind(size=_sync)
                panel.bind(size=_sync)
                _sync()
                box.add_widget(row)
        sv.add_widget(box)
        wrap.add_widget(sv)
        content.add_widget(wrap)
        back = _Btn(text="Regresar", size_hint=(1, None), height=dp(40))
        back.bind(on_release=lambda *_: _view_home())
        content.add_widget(back)

    _view_home()
    from widgets.visual_widgets import GoldButton

    btn_close = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
    btn_close.bind(on_release=lambda *_: (self.remove_widget(panel)))
    panel.add_widget(btn_close)
    self.add_widget(panel)
    self._fam_panel = panel

    self._fam_panel = panel


try:
    MainScreen._open_class_mech_window = _ms_open_class_mech_window
    MainScreen._open_familiars_window = _ms_open_familiars_window
except Exception:
    pass


def _ms_open_invocations_window(self):
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.gridlayout import GridLayout
    from kivy.uix.label import Label
    from kivy.graphics import Color, RoundedRectangle
    from kivy.core.window import Window
    from widgets.visual_widgets import GoldButton as _Btn

    # Datos base
    try:
        subclase = (
            self.char_fields.get("subclase").text
            if self.char_fields.get("subclase")
            else ""
        ).strip()
    except Exception:
        subclase = ""
    try:
        inv_all = list(self.mechanics.get_invocations(DATA_DIR, subclase) or [])
    except Exception:
        inv_all = []
    # Reusar panel si existe
    try:
        if getattr(self, "_inv_panel", None) is not None and self._inv_panel.parent:
            self.remove_widget(self._inv_panel)
    except Exception:
        pass
    panel = BoxLayout(
        orientation="vertical",
        spacing=6,
        padding=8,
        size_hint=(None, None),
        width=dp(400),
        height=dp(600),
    )
    try:
        panel.pos = (
            (Window.width - panel.width) // 2,
            (Window.height - panel.height) // 2,
        )
    except Exception:
        panel.pos = (dp(40), dp(40))
    with panel.canvas.before:
        Color(0.1, 0.1, 0.1, 1)
        panel._rect = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[8])
    panel.bind(pos=lambda inst, _: setattr(panel._rect, "pos", panel.pos))
    panel.bind(size=lambda inst, _: setattr(panel._rect, "size", panel.size))
    panel.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
    panel.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))
    # Drag sÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³lo en parte superior
    drag = {"active": False, "dx": 0, "dy": 0}

    def _within_title(touch):
        x, y = touch.pos
        return panel.x <= x <= panel.right and (panel.top - dp(40)) <= y <= panel.top

    def on_touch_down(inst, touch):
        if _within_title(touch):
            drag["active"] = True
            drag["dx"] = touch.x - panel.x
            drag["dy"] = touch.y - panel.y
            return True
        return False

    def on_touch_move(inst, touch):
        if drag["active"]:
            panel.pos = (touch.x - drag["dx"], touch.y - drag["dy"])
            return True
        return False

    def on_touch_up(inst, touch):
        drag["active"] = False
        return False

    panel.bind(
        on_touch_down=on_touch_down,
        on_touch_move=on_touch_move,
        on_touch_up=on_touch_up,
    )
    gold = (0.97, 0.84, 0.41, 1)
    panel.add_widget(
        Label(
            text="Invocaciones",
            color=gold,
            font_name="MonBold",
            size_hint_y=None,
            height=dp(34),
        )
    )
    content = BoxLayout(orientation="vertical", spacing=6, size_hint=(1, 1))
    panel.add_widget(content)

    def _clear():
        try:
            content.clear_widgets()
        except Exception:
            pass

    # Helpers de UI
    def _mk(lbl_text):
        if not lbl_text:
            return None
        lb = Label(
            text=lbl_text, color=(1, 1, 1, 1), font_name="MonSemiBold", size_hint_y=None
        )

        def _fit(_i=None, _v=None, _l=lb):
            try:
                avail = max(10, panel.width - dp(24))
                _l.text_size = (avail, None)
                _l.texture_update()
                _l.height = max(dp(28), _l.texture_size[1])
            except Exception:
                pass

        panel.bind(size=_fit)
        _fit()
        return lb

    def _mk_list_linked(items):
        wrap = BoxLayout(
            orientation="vertical", spacing=6, padding=(6, 6, 6, 6), size_hint=(1, 1)
        )
        with wrap.canvas.before:
            Color(0, 0, 0, 0.25)
            wrap._rect = RoundedRectangle(pos=wrap.pos, size=wrap.size, radius=[6])
        wrap.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
        wrap.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))
        sv = ScrollView(size_hint=(1, 1))
        box = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=(2, 0, 2, 6))
        box.bind(minimum_height=box.setter("height"))
        if not items:
            box.add_widget(
                Label(
                    text="No tienes Invocaciones",
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                    size_hint_y=None,
                    height=dp(28),
                )
            )
        else:
            for inv in items:
                name = str(inv.get("nombre") or "InvocaciÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n")
                dmg = str(
                    inv.get("daÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â±o")
                    or inv.get("dano")
                    or inv.get("danio")
                    or ""
                )
                vel = str(inv.get("velocidad") or "")
                hab = str(inv.get("habilidad") or "")
                row = BoxLayout(
                    orientation="vertical", spacing=4, size_hint_y=None, padding=(6, 6)
                )
                head = BoxLayout(
                    orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
                )
                lab = Label(text=name, color=gold, font_name="MonBold")
                btn_del = _Btn(
                    text="Liberar", size_hint=(None, None), width=dp(120), height=dp(36)
                )

                def _ask_unlink(_btn=None, _rec=inv):
                    boxp = BoxLayout(orientation="vertical", spacing=6, padding=8)
                    boxp.add_widget(
                        Label(
                            text="ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¿Quieres liberar a esta invocaciÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n?",
                            color=(1, 1, 1, 1),
                            font_name="MonSemiBold",
                        )
                    )
                    actions = BoxLayout(
                        orientation="horizontal",
                        spacing=6,
                        size_hint_y=None,
                        height=dp(40),
                    )
                    b_cancel = _Btn(text="Cancelar", size_hint=(1, None), height=dp(40))
                    b_ok = _Btn(text="Liberar", size_hint=(1, None), height=dp(40))
                    actions.add_widget(b_cancel)
                    actions.add_widget(b_ok)
                    boxp.add_widget(actions)
                    p3 = Popup(
                        title="ConfirmaciÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n",
                        content=boxp,
                        size_hint=(None, None),
                        size=(dp(380), dp(200)),
                    )
                    b_cancel.bind(on_release=lambda *_: p3.dismiss())

                    def _do_ok(*_):
                        try:
                            self.mechanics.unlink_invocation(_rec)
                        except Exception:
                            pass
                        try:
                            p3.dismiss()
                        except Exception:
                            pass
                        _view_linked()

                    b_ok.bind(on_release=_do_ok)
                    p3.open()

                btn_del.bind(on_release=_ask_unlink)
                head.add_widget(lab)
                head.add_widget(btn_del)
                row.add_widget(head)
                l_dmg = _mk(f"DaÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â±o: {dmg}" if dmg else "")
                l_vel = _mk(f"Velocidad: {vel}" if vel else "")
                # habilidades separadas por '.,'
                _hab_items = [
                    it.strip()
                    for it in (hab.split(".,") if hab else [])
                    if it and it.strip()
                ]
                if _hab_items:
                    row.add_widget(_mk("Habilidades:"))
                    for _it in _hab_items:
                        _w = _mk("- " + str(_it))
                        _w = _mk("- " + str(_it))
                for w in (l_dmg, l_vel):
                    if w is not None:
                        row.add_widget(w)
                with row.canvas.before:
                    Color(0, 0, 0, 0.18)
                    row._rect = RoundedRectangle(pos=row.pos, size=row.size, radius=[6])
                row.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))

                def _sync(_i=None, _v=None, _r=row, _h=head):
                    try:
                        total = (
                            _h.height
                            + sum(
                                (ch.height or 0) for ch in _r.children if ch is not _h
                            )
                            + dp(8)
                        )
                        _r.height = total
                    except Exception:
                        pass

                row.bind(size=_sync)
                panel.bind(size=_sync)
                _sync()
                box.add_widget(row)
        sv.add_widget(box)
        wrap.add_widget(sv)
        return wrap

    def _view_home(*_):
        _clear()
        row = BoxLayout(orientation="vertical", spacing=6, size_hint_y=None)
        row.height = dp(2 * 40 + 6)
        b_v = _Btn(text="Vinculados", size_hint=(1, None), height=dp(40))
        b_d = _Btn(text="Disponibles", size_hint=(1, None), height=dp(40))
        b_v.bind(on_release=lambda *_: _view_linked())
        b_d.bind(on_release=lambda *_: _view_available())
        row.add_widget(b_v)
        row.add_widget(b_d)
        content.add_widget(row)

    def _view_linked(*_):
        _clear()
        try:
            linked_keys = set(self.mechanics.get_linked_invocations() or [])
        except Exception:
            linked_keys = set()
        idx = {
            (rec.get("key") or f"{rec.get('elemento','')}|{rec.get('nombre','')}"): rec
            for rec in inv_all
        }
        items = [idx[k] for k in linked_keys if k in idx]
        content.add_widget(_mk_list_linked(items))
        back = _Btn(text="Regresar", size_hint=(1, None), height=dp(40))
        back.bind(on_release=lambda *_: _view_home())
        content.add_widget(back)

    def _view_available(*_):
        _clear()
        try:
            linked_keys = set(self.mechanics.get_linked_invocations() or [])
        except Exception:
            linked_keys = set()
        disp = [
            rec
            for rec in inv_all
            if (rec.get("key") or f"{rec.get('elemento','')}|{rec.get('nombre','')}")
            not in linked_keys
        ]
        # Lista tipo Vinculados, pero con botÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n Vincular y mostrando tambiÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â©n Ritual
        wrap = BoxLayout(
            orientation="vertical", spacing=6, padding=(6, 6, 6, 6), size_hint=(1, 1)
        )
        with wrap.canvas.before:
            Color(0, 0, 0, 0.25)
            wrap._rect = RoundedRectangle(pos=wrap.pos, size=wrap.size, radius=[6])
        wrap.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
        wrap.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))
        sv = ScrollView(size_hint=(1, 1))
        box = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=(2, 0, 2, 6))
        box.bind(minimum_height=box.setter("height"))
        if not disp:
            box.add_widget(
                Label(
                    text="No hay disponibles",
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                    size_hint_y=None,
                    height=dp(28),
                )
            )
        else:
            for rec in disp:
                name = str(rec.get("nombre") or "InvocaciÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n")
                dmg = str(
                    rec.get("daÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â±o")
                    or rec.get("dano")
                    or rec.get("danio")
                    or ""
                )
                vel = str(rec.get("velocidad") or "")
                hab = str(rec.get("habilidad") or "")
                rit = str(rec.get("ritual") or "")
                row = BoxLayout(
                    orientation="vertical", spacing=4, size_hint_y=None, padding=(6, 6)
                )
                head = BoxLayout(
                    orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
                )
                btn_name = _Btn(text=name, size_hint=(1, None), height=dp(40))

                def _ask_link(_btn=None, _rec=rec):
                    boxp = BoxLayout(orientation="vertical", spacing=6, padding=8)
                    boxp.add_widget(
                        Label(
                            text="ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¿Quieres vincular esta invocaciÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n?",
                            color=(1, 1, 1, 1),
                            font_name="MonSemiBold",
                        )
                    )
                    actions_p = BoxLayout(
                        orientation="horizontal",
                        spacing=6,
                        size_hint_y=None,
                        height=dp(40),
                    )
                    b_cancel = _Btn(text="Cancelar", size_hint=(1, None), height=dp(40))
                    b_ok2 = _Btn(text="Vincular", size_hint=(1, None), height=dp(40))
                    actions_p.add_widget(b_cancel)
                    actions_p.add_widget(b_ok2)
                    boxp.add_widget(actions_p)
                    p3 = Popup(
                        title="ConfirmaciÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n",
                        content=boxp,
                        size_hint=(None, None),
                        size=(dp(380), dp(200)),
                    )
                    b_cancel.bind(on_release=lambda *_: p3.dismiss())

                    def _do_link(*_):
                        try:
                            self.mechanics.link_invocation(_rec)
                        except Exception:
                            pass
                        try:
                            p3.dismiss()
                        except Exception:
                            pass
                        _view_linked()

                    b_ok2.bind(on_release=_do_link)
                    p3.open()

                btn_name.bind(on_release=_ask_link)
                head.add_widget(btn_name)
                row.add_widget(head)
                l_dmg = _mk(f"DaÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â±o: {dmg}" if dmg else "")
                l_vel = _mk(f"Velocidad: {vel}" if vel else "")
                # habilidades separadas por '.,'
                _hab_items = [
                    it.strip()
                    for it in (hab.split(".,") if hab else [])
                    if it and it.strip()
                ]
                if _hab_items:
                    row.add_widget(_mk("Habilidades:"))
                    for _it in _hab_items:
                        _w = _mk("- " + str(_it))
                        _w = _mk("- " + str(_it))
                l_rit = _mk(f"Ritual: {rit}" if rit else "")
                for w in (l_dmg, l_vel, l_rit):
                    if w is not None:
                        row.add_widget(w)
                with row.canvas.before:
                    Color(0, 0, 0, 0.18)
                    row._rect = RoundedRectangle(pos=row.pos, size=row.size, radius=[6])
                row.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))

                def _sync(_i=None, _v=None, _r=row, _h=head):
                    try:
                        total = (
                            _h.height
                            + sum(
                                (ch.height or 0) for ch in _r.children if ch is not _h
                            )
                            + dp(8)
                        )
                        _r.height = total
                    except Exception:
                        pass

                row.bind(size=_sync)
                panel.bind(size=_sync)
                _sync()
                box.add_widget(row)
        sv.add_widget(box)
        wrap.add_widget(sv)
        content.add_widget(wrap)
        back = _Btn(text="Regresar", size_hint=(1, None), height=dp(40))
        back.bind(on_release=lambda *_: _view_home())
        content.add_widget(back)

    _view_home()
    # cerrar y montar panel
    btn_close = _Btn(text="Cerrar", size_hint=(1, None), height=dp(40))
    btn_close.bind(on_release=lambda *_: (self.remove_widget(panel)))
    panel.add_widget(btn_close)
    self.add_widget(panel)
    self._inv_panel = panel


def _ms_open_entities_window(self):
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.gridlayout import GridLayout
    from kivy.uix.label import Label
    from kivy.graphics import Color, RoundedRectangle
    from kivy.core.window import Window
    from widgets.visual_widgets import GoldButton as _Btn

    # Datos base
    try:
        level = int(getattr(self, "_level", 1) or 1)
    except Exception:
        level = 1
    try:
        ents_all = list(self.mechanics.get_entities(DATA_DIR) or [])
    except Exception:
        ents_all = []
    # Panel
    try:
        if getattr(self, "_ent_panel", None) is not None and self._ent_panel.parent:
            self.remove_widget(self._ent_panel)
    except Exception:
        pass
    panel = BoxLayout(
        orientation="vertical",
        spacing=6,
        padding=8,
        size_hint=(None, None),
        width=dp(400),
        height=dp(600),
    )
    try:
        panel.pos = (
            (Window.width - panel.width) // 2,
            (Window.height - panel.height) // 2,
        )
    except Exception:
        panel.pos = (dp(40), dp(40))
    with panel.canvas.before:
        Color(0.1, 0.1, 0.1, 1)
        panel._rect = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[8])
    panel.bind(pos=lambda inst, _: setattr(panel._rect, "pos", panel.pos))
    panel.bind(size=lambda inst, _: setattr(panel._rect, "size", panel.size))
    panel.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
    panel.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))
    # drag superior
    drag = {"active": False, "dx": 0, "dy": 0}

    def _within_title(touch):
        x, y = touch.pos
        return panel.x <= x <= panel.right and (panel.top - dp(40)) <= y <= panel.top

    def on_touch_down(inst, touch):
        if _within_title(touch):
            drag["active"] = True
            drag["dx"] = touch.x - panel.x
            drag["dy"] = touch.y - panel.y
            return True
        return False

    def on_touch_move(inst, touch):
        if drag["active"]:
            panel.pos = (touch.x - drag["dx"], touch.y - drag["dy"])
            return True
        return False

    def on_touch_up(inst, touch):
        drag["active"] = False
        return False

    panel.bind(
        on_touch_down=on_touch_down,
        on_touch_move=on_touch_move,
        on_touch_up=on_touch_up,
    )
    gold = (0.97, 0.84, 0.41, 1)
    panel.add_widget(
        Label(
            text="Entidades",
            color=gold,
            font_name="MonBold",
            size_hint_y=None,
            height=dp(34),
        )
    )
    content = BoxLayout(orientation="vertical", spacing=6, size_hint=(1, 1))
    panel.add_widget(content)

    def _clear():
        try:
            content.clear_widgets()
        except Exception:
            pass

    def _show_second_prompt_if_needed():
        try:
            if self.mechanics.should_prompt_second(level):
                self.mechanics.mark_second_prompt_shown()
                boxp = BoxLayout(orientation="vertical", spacing=6, padding=8)
                boxp.add_widget(
                    Label(
                        text="Una segunda entidad quiere pactar contigo",
                        color=(1, 1, 1, 1),
                        font_name="MonSemiBold",
                    )
                )
                b_ok = _Btn(text="Continuar", size_hint=(1, None), height=dp(40))
                boxp.add_widget(b_ok)
                p3 = Popup(
                    title="Entidades",
                    content=boxp,
                    size_hint=(None, None),
                    size=(dp(380), dp(180)),
                )
                b_ok.bind(on_release=lambda *_: p3.dismiss())
                p3.open()
        except Exception:
            pass

    def _view_options(*_):
        _clear()
        try:
            pacted = set(self.mechanics.get_pacted_entities() or [])
        except Exception:
            pacted = set()
        wrap = BoxLayout(
            orientation="vertical", spacing=6, padding=(6, 6, 6, 6), size_hint=(1, 1)
        )
        with wrap.canvas.before:
            Color(0, 0, 0, 0.25)
            wrap._rect = RoundedRectangle(pos=wrap.pos, size=wrap.size, radius=[6])
        wrap.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
        wrap.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))
        sv = ScrollView(size_hint=(1, 1))
        box = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=(2, 0, 2, 6))
        box.bind(minimum_height=box.setter("height"))
        if not ents_all:
            box.add_widget(
                Label(
                    text="No hay entidades",
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                    size_hint_y=None,
                    height=dp(28),
                )
            )
        else:
            for ent in ents_all:
                name = str(ent.get("entidad") or "")
                ele = str(ent.get("elemento") or "")
                title = f"{ele} - {name}" if ele else name
                btn = _Btn(text=title, size_hint=(1, None), height=dp(40))
                if name in pacted:
                    btn.disabled = True

                def _ask_pact(_b=None, _nm=name):
                    boxp = BoxLayout(orientation="vertical", spacing=6, padding=8)
                    boxp.add_widget(
                        Label(
                            text="ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¿Pactar con esta entidad?",
                            color=(1, 1, 1, 1),
                            font_name="MonSemiBold",
                        )
                    )
                    actions = BoxLayout(
                        orientation="horizontal",
                        spacing=6,
                        size_hint_y=None,
                        height=dp(40),
                    )
                    b_cancel = _Btn(text="Cancelar", size_hint=(1, None), height=dp(40))
                    b_ok = _Btn(text="Pactar", size_hint=(1, None), height=dp(40))
                    actions.add_widget(b_cancel)
                    actions.add_widget(b_ok)
                    boxp.add_widget(actions)
                    p4 = Popup(
                        title="Entidades",
                        content=boxp,
                        size_hint=(None, None),
                        size=(dp(380), dp(200)),
                    )
                    b_cancel.bind(on_release=lambda *_: p4.dismiss())

                    def _do_ok(*_):
                        try:
                            self.mechanics.record_pact(_nm)
                        except Exception:
                            pass
                        try:
                            p4.dismiss()
                        except Exception:
                            pass
                        _view_skills()

                    b_ok.bind(on_release=_do_ok)
                    p4.open()

                btn.bind(on_release=_ask_pact)
                box.add_widget(btn)
        sv.add_widget(box)
        wrap.add_widget(sv)
        content.add_widget(wrap)
        back = _Btn(text="Regresar", size_hint=(1, None), height=dp(40))
        back.bind(on_release=lambda *_: _view_skills())
        content.add_widget(back)

    def _view_skills(*_):
        _clear()
        try:
            pacted = list(self.mechanics.get_pacted_entities() or [])
        except Exception:
            pacted = []
        if not pacted:
            # Primera vez, mostrar opciones
            _view_options()
            return
        # Al entrar por primera vez al llegar a nivel 6, mostrar aviso
        _show_second_prompt_if_needed()
        # Listado de habilidades por entidad
        wrap = BoxLayout(
            orientation="vertical", spacing=6, padding=(6, 6, 6, 6), size_hint=(1, 1)
        )
        with wrap.canvas.before:
            Color(0, 0, 0, 0.25)
            wrap._rect = RoundedRectangle(pos=wrap.pos, size=wrap.size, radius=[6])
        wrap.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
        wrap.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))
        sv = ScrollView(size_hint=(1, 1))
        box = GridLayout(cols=1, spacing=10, size_hint_y=None, padding=(2, 0, 2, 6))
        box.bind(minimum_height=box.setter("height"))
        for ent_name in pacted:
            # TÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­tulo de la entidad
            box.add_widget(
                Label(
                    text=ent_name,
                    color=gold,
                    font_name="MonBold",
                    size_hint_y=None,
                    height=dp(28),
                )
            )
            skills = list(
                self.mechanics.get_entity_skills(DATA_DIR, ent_name, level) or []
            )
            # Ordenar por nivel ascendente
            try:
                skills.sort(key=lambda d: int(d.get("nivel", 0)))
            except Exception:
                pass
            if not skills:
                box.add_widget(
                    Label(
                        text="(Sin habilidades registradas)",
                        color=(1, 1, 1, 1),
                        font_name="MonSemiBold",
                        size_hint_y=None,
                        height=dp(24),
                    )
                )
            for sk in skills:
                nm = str(sk.get("habilidad") or "")
                desc = str(sk.get("descripcion") or "")
                lvl = sk.get("nivel")
                head = Label(
                    text=f"Nivel {lvl} - {nm}",
                    color=gold,
                    font_name="MonBold",
                    size_hint_y=None,
                )

                def _fit_head(_i=None, _v=None, _l=head):
                    try:
                        _l.texture_update()
                        _l.height = max(dp(22), _l.texture_size[1])
                    except Exception:
                        pass

                _fit_head()
                box.add_widget(head)
                body = Label(
                    text=desc,
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                    size_hint_y=None,
                )

                def _fit_body(_i=None, _v=None, _l=body):
                    try:
                        avail = max(10, panel.width - dp(24))
                        _l.text_size = (avail, None)
                        _l.texture_update()
                        _l.height = max(dp(28), _l.texture_size[1])
                    except Exception:
                        pass

                panel.bind(size=_fit_body)
                _fit_body()
                box.add_widget(body)
        sv.add_widget(box)
        wrap.add_widget(sv)
        content.add_widget(wrap)
        # Si solo hay 1 pactada y el nivel permite segunda, ofrecer botÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n para pactar segunda
        try:
            if self.mechanics.should_prompt_second(level):
                b_choose = _Btn(
                    text="Pactar segunda entidad", size_hint=(1, None), height=dp(40)
                )
                b_choose.bind(
                    on_release=lambda *_: (
                        _show_second_prompt_if_needed(),
                        _view_options(),
                    )
                )
                content.add_widget(b_choose)
        except Exception:
            pass
        back = _Btn(text="Regresar", size_hint=(1, None), height=dp(40))
        back.bind(on_release=lambda *_: self.remove_widget(panel))
        content.add_widget(back)

    # flujo inicial
    _view_skills()
    # cerrar ventana
    btn_close = _Btn(text="Cerrar", size_hint=(1, None), height=dp(40))
    btn_close.bind(on_release=lambda *_: (self.remove_widget(panel)))
    panel.add_widget(btn_close)
    self.add_widget(panel)
    self._ent_panel = panel


def _ms_open_shadows_window(self):
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.gridlayout import GridLayout
    from kivy.uix.label import Label
    from kivy.graphics import Color, RoundedRectangle
    from kivy.core.window import Window
    from widgets.visual_widgets import GoldButton as _Btn

    try:
        if int(getattr(self, "_level", 1) or 1) < 5:
            self.show_message_popup("Sombras", "Disponible a partir de nivel 5.")
            return
    except Exception:
        pass
    try:
        if (
            getattr(self, "_shadow_panel", None) is not None
            and self._shadow_panel.parent
        ):
            self.remove_widget(self._shadow_panel)
    except Exception:
        pass
    panel = BoxLayout(
        orientation="vertical",
        spacing=6,
        padding=8,
        size_hint=(None, None),
        width=dp(400),
        height=dp(600),
    )
    try:
        panel.pos = (
            (Window.width - panel.width) // 2,
            (Window.height - panel.height) // 2,
        )
    except Exception:
        panel.pos = (dp(40), dp(40))
    with panel.canvas.before:
        Color(0.1, 0.1, 0.1, 1)
        panel._rect = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[8])
    panel.bind(pos=lambda inst, _: setattr(panel._rect, "pos", panel.pos))
    panel.bind(size=lambda inst, _: setattr(panel._rect, "size", panel.size))

    # Drag en barra superior
    drag = {"active": False, "dx": 0, "dy": 0}

    def _within_title(touch):
        x, y = touch.pos
        return panel.x <= x <= panel.right and (panel.top - dp(40)) <= y <= panel.top

    def on_touch_down(inst, touch):
        if _within_title(touch):
            drag["active"] = True
            drag["dx"] = touch.x - panel.x
            drag["dy"] = touch.y - panel.y
            return True
        return False

    def on_touch_move(inst, touch):
        if drag["active"]:
            panel.pos = (touch.x - drag["dx"], touch.y - drag["dy"])
            return True
        return False

    def on_touch_up(inst, touch):
        drag["active"] = False
        return False

    panel.bind(
        on_touch_down=on_touch_down,
        on_touch_move=on_touch_move,
        on_touch_up=on_touch_up,
    )
    gold = (0.97, 0.84, 0.41, 1)
    panel.add_widget(
        Label(
            text="Sombras",
            color=gold,
            font_name="MonBold",
            size_hint_y=None,
            height=dp(34),
        )
    )
    content = BoxLayout(orientation="vertical", spacing=6, size_hint=(1, 1))
    panel.add_widget(content)

    def _clear():
        try:
            content.clear_widgets()
        except Exception:
            pass

    def _view_home(*_):
        _clear()
        row = BoxLayout(orientation="vertical", spacing=6, size_hint_y=None)
        row.height = dp(2 * 40 + 6)
        b_new = _Btn(text="Crear sombra", size_hint=(1, None), height=dp(40))
        b_saved = _Btn(text="Sombras guardadas", size_hint=(1, None), height=dp(40))
        b_new.bind(on_release=lambda *_: _view_create())
        b_saved.bind(on_release=lambda *_: _view_saved())
        row.add_widget(b_new)
        row.add_widget(b_saved)
        content.add_widget(row)

    def _mk_input_row(title):
        box = BoxLayout(
            orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
        )
        t = Label(
            text=title,
            color=gold,
            font_name="MonBold",
            size_hint=(None, None),
            height=dp(40),
            width=dp(140),
        )
        inp = TextInput(
            multiline=False,
            background_color=(0.14, 0.14, 0.14, 1),
            foreground_color=(1, 1, 1, 1),
            font_name="MonBold",
            size_hint=(1, None),
            height=dp(40),
            background_normal="",
            background_active="",
        )
        box.add_widget(t)
        box.add_widget(inp)
        return box, inp

    def _view_create(*_):
        _clear()
        box = BoxLayout(orientation="vertical", spacing=6)
        r1, in_nombre = _mk_input_row("Nombre")
        r2, in_raza = _mk_input_row("Raza")
        r3, in_clase = _mk_input_row("Clase")
        r4, in_sub = _mk_input_row("Subclase")
        box.add_widget(r1)
        box.add_widget(r2)
        box.add_widget(r3)
        box.add_widget(r4)
        actions = BoxLayout(
            orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
        )
        b_back = _Btn(text="Regresar", size_hint=(1, None), height=dp(40))
        b_save = _Btn(text="Guardar", size_hint=(1, None), height=dp(40))
        actions.add_widget(b_back)
        actions.add_widget(b_save)
        box.add_widget(actions)

        def _do_save(*_):
            rec = {
                "nombre": in_nombre.text.strip() or "Sombra",
                "raza": in_raza.text.strip(),
                "clase": in_clase.text.strip(),
                "subclase": in_sub.text.strip(),
                "arma": None,
            }
            try:
                self._shadows.append(rec)
                self._write_autosave()
            except Exception:
                pass
            ask = BoxLayout(orientation="vertical", spacing=6, padding=8)
            ask.add_widget(
                Label(
                    text="ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¿Seguir creando?",
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                )
            )
            rowb = BoxLayout(
                orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
            )
            b_no = _Btn(text="No", size_hint=(1, None), height=dp(40))
            b_si = _Btn(text="SÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­", size_hint=(1, None), height=dp(40))
            rowb.add_widget(b_no)
            rowb.add_widget(b_si)
            ask.add_widget(rowb)
            pop = Popup(
                title="Sombras",
                content=ask,
                size_hint=(None, None),
                size=(dp(340), dp(180)),
            )

            def _go_home(*_):
                try:
                    pop.dismiss()
                except Exception:
                    pass
                _view_home()

            def _more(*_):
                try:
                    pop.dismiss()
                except Exception:
                    pass
                in_nombre.text = ""
                in_raza.text = ""
                in_clase.text = ""
                in_sub.text = ""

            b_no.bind(on_release=_go_home)
            b_si.bind(on_release=_more)
            pop.open()

        b_save.bind(on_release=_do_save)
        b_back.bind(on_release=lambda *_: _view_home())
        content.add_widget(box)

    def _open_shadow_detail(shadow):
        pan = BoxLayout(
            orientation="vertical",
            spacing=6,
            padding=8,
            size_hint=(None, None),
            width=dp(400),
            height=dp(520),
        )
        with pan.canvas.before:
            Color(0.1, 0.1, 0.1, 1)
            pan._rect = RoundedRectangle(pos=pan.pos, size=pan.size, radius=[8])
        pan.bind(pos=lambda i, _: setattr(i._rect, "pos", i.pos))
        pan.bind(size=lambda i, _: setattr(i._rect, "size", i.size))
        # Drag en barra superior
        drag = {"active": False, "dx": 0, "dy": 0}

        def _within_title2(touch):
            x, y = touch.pos
            return pan.x <= x <= pan.right and (pan.top - dp(40)) <= y <= pan.top

        def on_td(i, touch):
            if _within_title2(touch):
                drag["active"] = True
                drag["dx"] = touch.x - pan.x
                drag["dy"] = touch.y - pan.y
                return True
            return False

        def on_tm(i, touch):
            if drag["active"]:
                pan.pos = (touch.x - drag["dx"], touch.y - drag["dy"])
                return True
            return False

        def on_tu(i, touch):
            drag["active"] = False
            return False

        pan.bind(on_touch_down=on_td, on_touch_move=on_tm, on_touch_up=on_tu)
        gold = (0.97, 0.84, 0.41, 1)
        pan.add_widget(
            Label(
                text=shadow.get("nombre", "Sombra"),
                color=gold,
                font_name="MonBold",
                size_hint_y=None,
                height=dp(30),
            )
        )
        char_attrs = dict(getattr(self, "attr_values", {}) or {})
        try:
            attrs = self.mechanics.compute_shadow_attributes(char_attrs)
        except Exception:
            attrs = {k: 0 for k in ("fue", "des", "con", "int", "sab", "car")}
        grid = GridLayout(cols=4, spacing=6, size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))

        def _add_pair(k1, l1, k2, l2):
            for k, label in ((k1, l1), (k2, l2)):
                grid.add_widget(
                    Label(
                        text=label,
                        color=gold,
                        font_name="MonBold",
                        size_hint_y=None,
                        height=dp(24),
                    )
                )
                grid.add_widget(
                    Label(
                        text=str(attrs.get(k, 0)),
                        color=(1, 1, 1, 1),
                        font_name="MonSemiBold",
                        size_hint_y=None,
                        height=dp(24),
                    )
                )

        _add_pair("fue", "FUE", "des", "DES")
        _add_pair("con", "CON", "int", "INT")
        _add_pair("sab", "SAB", "car", "CAR")
        pan.add_widget(grid)
        # Habilidades de la sombra (scroll, arriba del slot)
        skills_wrap = BoxLayout(
            orientation="vertical",
            spacing=4,
            size_hint=(1, None),
            height=dp(160),
            padding=(6, 6, 6, 6),
        )
        with skills_wrap.canvas.before:
            Color(0, 0, 0, 0.25)
            skills_wrap._rect = RoundedRectangle(
                pos=skills_wrap.pos, size=skills_wrap.size, radius=[6]
            )
        skills_wrap.bind(pos=lambda i, _: setattr(i._rect, "pos", i.pos))
        skills_wrap.bind(size=lambda i, _: setattr(i._rect, "size", i.size))
        sv_sk = ScrollView(size_hint=(1, 1))
        gl_sk = GridLayout(cols=1, spacing=4, size_hint_y=None)
        gl_sk.bind(minimum_height=gl_sk.setter("height"))
        sv_sk.add_widget(gl_sk)
        skills_wrap.add_widget(sv_sk)
        pan.add_widget(skills_wrap)

        def _render_skills():
            try:
                gl_sk.clear_widgets()
            except Exception:
                pass
            dm = getattr(self, "data_manager", None)
            skills = list(getattr(dm, "skills_list", []) or [])
            level = int(getattr(self, "_level", 1) or 1)
            clase_sombra = str(shadow.get("clase", "")).strip()

            def _ival(v):
                try:
                    return int(str(v).strip() or "0")
                except:
                    return 0

            for it in skills:
                if str(it.get("Clase") or "").strip() != clase_sombra:
                    continue
                if _ival(it.get("NivelRequerido")) > level:
                    continue
                titulo = "{} - {}:".format(
                    _ival(it.get("NivelRequerido")), str(it.get("Nombre") or "").strip()
                )
                desc = str(
                    it.get("DescripciÃƒÆ’Ã‚Â³n") or it.get("Descripcion") or ""
                ).strip()
                lb_t = Label(
                    text=titulo, color=gold, font_name="MonBold", size_hint_y=None
                )
                lb_d = Label(
                    text=desc,
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                    size_hint_y=None,
                )

                def _fit(lbl, wrap):
                    def _do(*_):
                        avail = max(10, wrap.width - dp(24))
                        lbl.text_size = (avail, None)
                        lbl.texture_update()
                        lbl.height = max(dp(22), lbl.texture_size[1])

                    wrap.bind(size=lambda *_: _do())
                    _do()

                _fit(lb_t, skills_wrap)
                _fit(lb_d, skills_wrap)
                gl_sk.add_widget(lb_t)
                gl_sk.add_widget(lb_d)

        _render_skills()
        try:
            self._shadow_skills_refresh = _render_skills
        except Exception:
            pass
        arma = shadow.get("arma")
        arma_txt = (
            arma.get("nombre") if isinstance(arma, dict) else "(vacÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­o)"
        )
        # BotÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n de arma: si hay arma, mostrar solo el nombre; si no, "Arma: (vacÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â­o)"
        b_weapon = _Btn(
            text=(
                arma.get("nombre") if isinstance(arma, dict) else f"Arma: {arma_txt}"
            ),
            size_hint=(1, None),
            height=dp(40),
        )

        # Bloque informativo del arma equipada
        info_box = BoxLayout(
            orientation="vertical", spacing=2, size_hint=(1, None), padding=(6, 6, 6, 6)
        )
        with info_box.canvas.before:
            Color(0, 0, 0, 0.25)
            info_box._rect = RoundedRectangle(
                pos=info_box.pos, size=info_box.size, radius=[6]
            )
        info_box.bind(pos=lambda i, _: setattr(i._rect, "pos", i.pos))
        info_box.bind(size=lambda i, _: setattr(i._rect, "size", i.size))

        def _render_weapon_info():
            try:
                info_box.clear_widgets()
            except Exception:
                pass
            ar = shadow.get("arma") if isinstance(shadow, dict) else None
            if not isinstance(ar, dict):
                info_box.height = dp(0)
                return
            rows = []
            rareza = str(ar.get("rareza", "")).strip()
            if rareza:
                rows.append(f"Rareza: {rareza}")
            dmg = str(
                ar.get("dano") or ar.get("danio") or ar.get("da\u00f1o") or ""
            ).strip()
            if dmg:
                rows.append(f"DaÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â±o: {dmg}")
            props = ar.get("propiedades") or ar.get("props") or ""
            if isinstance(props, list):
                props_str = ", ".join([str(p) for p in props if p])
            else:
                props_str = str(props or "").strip()
            if props_str:
                rows.append(f"Propiedades: {props_str}")
            for tx in rows:
                lb = Label(
                    text=tx,
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                    size_hint_y=None,
                )

                def _fit(lbl):
                    def _do(*_):
                        avail = max(10, info_box.width - dp(24))
                        lbl.text_size = (avail, None)
                        lbl.texture_update()
                        lbl.height = max(dp(20), lbl.texture_size[1])

                    info_box.bind(size=lambda *_: _do())
                    _do()

                _fit(lb)
                info_box.add_widget(lb)
            info_box.height = max(
                dp(60), sum([w.height for w in info_box.children]) + dp(12)
            )

        def _choose_weapon(*_):
            elig = []
            try:
                for btn in list(
                    getattr(self.inventory_slots, "grid", None).children or []
                ):
                    data = getattr(btn, "slot_data", None)
                    if isinstance(data, dict):
                        t = str(data.get("tipo", "")).strip().lower()
                        if (
                            t in ("arma", "grimorio")
                            and int(data.get("cantidad", 1) or 1) > 0
                        ):
                            elig.append(data)
            except Exception:
                elig = []
            if not elig:
                self.show_message_popup(
                    "Sombras", "No tienes armas/grimorios en el inventario"
                )
                return
            self.show_message_popup("Sombras", "Elige un arma en tu inventario")
            self.equip_shadow_mode = True
            # Pasamos callback para refrescar UI tras equipar
            self._equip_shadow_ctx = {
                "shadow": shadow,
                "button": b_weapon,
                "update": _render_weapon_info,
            }

        def _on_weapon_pressed(*_):
            cur = shadow.get("arma") if isinstance(shadow, dict) else None
            if isinstance(cur, dict):
                # MenÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Âº: Desequipar / Cambiar / Cerrar
                boxp = BoxLayout(orientation="vertical", spacing=6, padding=8)
                boxp.add_widget(
                    Label(
                        text=cur.get("nombre", "Objeto"),
                        color=(1, 1, 1, 1),
                        font_name="MonSemiBold",
                    )
                )
                row = BoxLayout(
                    orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
                )
                b_un = _Btn(text="Desequipar", size_hint=(1, None), height=dp(40))
                b_ch = _Btn(text="Cambiar", size_hint=(1, None), height=dp(40))
                b_cl = _Btn(text="Cerrar", size_hint=(1, None), height=dp(40))
                row.add_widget(b_un)
                row.add_widget(b_ch)
                boxp.add_widget(row)
                boxp.add_widget(b_cl)
                p2 = Popup(
                    title="Sombras",
                    content=boxp,
                    size_hint=(None, None),
                    size=(dp(360), dp(220)),
                )

                def _do_un(*__):
                    ar = shadow.get("arma")
                    try:
                        item = dict(ar)
                        item["cantidad"] = max(1, int(item.get("cantidad", 1) or 1))
                        if not self.inventory_slots.add_object(item):
                            self.show_message_popup(
                                "Inventario", "No hay espacio para devolver el arma"
                            )
                            return
                        shadow["arma"] = None
                        b_weapon.text = "Arma: (vacío)"
                        _render_weapon_info()
                        self._write_autosave()
                    finally:
                        try:
                            p2.dismiss()
                        except Exception:
                            pass

                b_un.bind(on_release=_do_un)
                b_ch.bind(on_release=lambda *_: (p2.dismiss(), _choose_weapon()))
                b_cl.bind(on_release=lambda *_: p2.dismiss())
                p2.open()
            else:
                _choose_weapon()

        b_weapon.bind(on_release=_on_weapon_pressed)
        pan.add_widget(b_weapon)
        pan.add_widget(info_box)
        _render_weapon_info()
        b_close = _Btn(text="Cerrar", size_hint=(1, None), height=dp(40))
        b_close.bind(
            on_release=lambda *_: (
                setattr(self, "_shadow_skills_refresh", None),
                self.remove_widget(pan),
            )
        )
        pan.add_widget(b_close)
        self.add_widget(pan)
        self._shadow_detail_panel = pan

    def _view_saved(*_):
        _clear()
        wrap = BoxLayout(
            orientation="vertical", spacing=6, padding=(6, 6, 6, 6), size_hint=(1, 1)
        )
        with wrap.canvas.before:
            Color(0, 0, 0, 0.25)
            wrap._rect = RoundedRectangle(pos=wrap.pos, size=wrap.size, radius=[6])
        wrap.bind(pos=lambda inst, _: setattr(inst._rect, "pos", inst.pos))
        wrap.bind(size=lambda inst, _: setattr(inst._rect, "size", inst.size))
        sv = ScrollView(size_hint=(1, 1))
        box = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=(2, 0, 2, 6))
        box.bind(minimum_height=box.setter("height"))
        sh = list(self._shadows or [])
        if not sh:
            box.add_widget(
                Label(
                    text="No hay sombras guardadas",
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                    size_hint_y=None,
                    height=dp(28),
                )
            )
        else:
            for rec in sh:
                title = f"{rec.get('nombre','Sombra')} - {rec.get('clase','')}"
                btn = _Btn(text=title, size_hint=(1, None), height=dp(40))
                btn.bind(on_release=lambda *_b, _r=rec: _open_shadow_detail(_r))
                box.add_widget(btn)
        sv.add_widget(box)
        wrap.add_widget(sv)
        content.add_widget(wrap)
        back = _Btn(text="Regresar", size_hint=(1, None), height=dp(40))
        back.bind(on_release=lambda *_: _view_home())
        content.add_widget(back)

    _view_home()
    btn_close = _Btn(text="Cerrar", size_hint=(1, None), height=dp(40))
    btn_close.bind(on_release=lambda *_: (self.remove_widget(panel)))
    panel.add_widget(btn_close)
    self.add_widget(panel)
    self._shadow_panel = panel


def equip_item_to_shadow(self, slot):
    try:
        if not getattr(self, "equip_shadow_mode", False):
            return
        data = slot if isinstance(slot, dict) else None
        if not isinstance(data, dict):
            return
        t = str(data.get("tipo", "")).strip().lower()
        if t not in ("arma", "grimorio"):
            return
        boxp = BoxLayout(orientation="vertical", spacing=6, padding=8)
        boxp.add_widget(
            Label(
                text="¿Equipar este objeto?",
                color=(1, 1, 1, 1),
                font_name="MonSemiBold",
            )
        )
        actions = BoxLayout(
            orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40)
        )
        b_cancel = GoldButton(text="Cancelar", size_hint=(1, None), height=dp(40))
        b_ok = GoldButton(text="Equipar", size_hint=(1, None), height=dp(40))
        actions.add_widget(b_cancel)
        actions.add_widget(b_ok)
        boxp.add_widget(actions)
        p3 = Popup(
            title="Sombras",
            content=boxp,
            size_hint=(None, None),
            size=(dp(360), dp(200)),
        )

        def _do(*_):
            try:
                ctx = getattr(self, "_equip_shadow_ctx", {}) or {}
                sh = ctx.get("shadow")
                if isinstance(sh, dict):
                    sh["arma"] = {
                        "nombre": data.get("nombre", "Objeto"),
                        "tipo": data.get("tipo", ""),
                        "rareza": data.get("rareza", "comun"),
                    }
                    try:
                        qty = int(data.get("cantidad", 1) or 1)
                        if qty > 1:
                            data["cantidad"] = qty - 1
                        else:
                            self.inventory_slots.remove_object(data)
                    except Exception:
                        pass
                    try:
                        btn = ctx.get("button")
                        if btn:
                            btn.text = f"Arma: {sh['arma'].get('nombre','Objeto')}"
                    except Exception:
                        pass
                    try:
                        self._write_autosave()
                    except Exception:
                        pass
            except Exception:
                pass
            finally:
                try:
                    p3.dismiss()
                except Exception:
                    pass
                self.equip_shadow_mode = False
                self._equip_shadow_ctx = None

        b_ok.bind(on_release=_do)
        b_cancel.bind(
            on_release=lambda *_: (
                setattr(self, "equip_shadow_mode", False),
                setattr(self, "_equip_shadow_ctx", None),
                p3.dismiss(),
            )
        )
        p3.open()
    except Exception:
        try:
            self.equip_shadow_mode = False
            self._equip_shadow_ctx = None
        except Exception:
            pass


# --- injected: bind missing creator/apply + intercept inventory for shadow equip ---
try:
    # Keep a reference to the original item menu
    if not hasattr(MainScreen, "_orig_open_item_menu"):
        MainScreen._orig_open_item_menu = MainScreen.open_item_menu

    def _ms_open_item_menu(self, slot_button):
        try:
            slot = getattr(slot_button, "slot_data", None)
        except Exception:
            slot = None
        # Si el modo de equipar a sombra estÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¡ activo, mostramos el popup con botÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n extra
        if getattr(self, "equip_shadow_mode", False) and isinstance(slot, dict):
            from kivy.metrics import dp

            box = BoxLayout(orientation="vertical", spacing=6, padding=8)
            name = str(slot.get("nombre", "Objeto"))
            box.add_widget(Label(text=name, color=(1, 1, 1, 1)))
            # BotÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â³n especial para equipar en sombra
            b_equip = GoldButton(
                text="Equipar en sombra", size_hint=(1, None), height=dp(40)
            )
            b_close = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
            box.add_widget(b_equip)
            box.add_widget(b_close)
            p = Popup(
                title="Objeto",
                content=box,
                size_hint=(None, None),
                size=(dp(420), dp(240)),
            )

            def _do_equip(*_):
                try:
                    self.equip_item_to_shadow(slot)
                finally:
                    try:
                        p.dismiss()
                    except Exception:
                        pass

            b_equip.bind(on_release=_do_equip)
            b_close.bind(on_release=lambda *_: p.dismiss())
            p.open()
            return
        # Comportamiento por defecto
        return MainScreen._orig_open_item_menu(self, slot_button)

    MainScreen.open_item_menu = _ms_open_item_menu
except Exception:
    pass


def _ms_apply_new_character_from_ctx(self, ctx: dict):
    try:
        if "nombre" in ctx and "nombre" in self.char_fields:
            self.char_fields["nombre"].text = str(ctx.get("nombre", ""))
        if "raza" in ctx and "raza" in self.char_fields:
            self.char_fields["raza"].text = str(ctx.get("raza", ""))
        if "raza_especial" in ctx and "raza_especial" in self.char_fields:
            self.char_fields["raza_especial"].text = str(ctx.get("raza_especial", ""))
        if "oficio" in ctx and "oficio" in self.char_fields:
            self.char_fields["oficio"].text = str(ctx.get("oficio", ""))
        if "clase" in ctx and "clase" in self.char_fields:
            self.char_fields["clase"].text = str(ctx.get("clase", ""))
        if "subclase" in ctx and "subclase" in self.char_fields:
            self.char_fields["subclase"].text = str(ctx.get("subclase", ""))
    except Exception:
        pass
    try:
        self._on_race_or_job_changed()
    except Exception:
        pass
    try:
        self._update_class_buttons()
    except Exception:
        pass
    try:
        # Reset sombras en nuevo personaje
        self._shadows = []
    except Exception:
        pass
    try:
        self._write_autosave()
    except Exception:
        pass


def _ms_apply_character_dict(self, data: dict):
    raw_target_system = data.get("sistema", data.get("system", "DungeonCraft"))
    if isinstance(raw_target_system, list):
        target_system = str(raw_target_system[0] if raw_target_system else "DungeonCraft")
    else:
        target_system = str(raw_target_system or "DungeonCraft")
    custom_payload = data.get("custom_sheet")
    if custom_payload or (
        str(target_system).strip().lower() not in ("dungeoncraft", "dungeon craft", "d&d", "dnd", "dungeons and dragons", "dungeon and dragons")
    ):
        if not custom_payload:
            entry = self._find_custom_system_entry(target_system)
            custom_payload = entry["payload"] if entry is not None else None
        if isinstance(custom_payload, dict):
            self._activate_custom_system(
                custom_payload,
                system_name=str(data.get("custom_system_name") or target_system or custom_payload.get("name") or "Sistema personalizado"),
                source_path=data.get("custom_system_path"),
                write_autosave=False,
            )
            return
    try:
        self._set_system_mode(target_system, False)
    except Exception:
        target_system = "DungeonCraft"
        pass
    mapping = {
        "nombre": "nombre",
        "raza": "raza",
        "raza_especial": "raza_especial",
        "oficio": "oficio",
        "clase": "clase",
        "subclase": "subclase",
        "hp": "hp",
        "alma": "velocidad" if target_system == "D&D" and ("velocidad" in data) else "alma",
        "ac": "ac",
    }
    for ui_key, src_key in mapping.items():
        try:
            if ui_key in self.char_fields:
                self.char_fields[ui_key].text = str(data.get(src_key, ""))
        except Exception:
            pass
    try:
        self._level = int(data.get("nivel", 1) or 1)
        self._xp_accum = int(data.get("xp_actual", 0) or 0)
        if hasattr(self, "_update_lvl_ui"):
            self._update_lvl_ui()
    except Exception:
        pass
    try:
        if self.char_fields.get("potencia"):
            if target_system == "D&D":
                self.char_fields["potencia"].text = str(data.get("competencia", data.get("potencia", self.char_fields["potencia"].text or "0")) or 0)
            else:
                self.char_fields["potencia"].text = str(data.get("potencia", self.char_fields["potencia"].text or "0") or 0)
        if self.char_fields.get("velocidad"):
            self.char_fields["velocidad"].text = str(data.get("velocidad", data.get("Vel", self.char_fields["velocidad"].text or "0")) or 0)
    except Exception:
        pass
    try:
        self.attr_values["fue"] = int(data.get("Fue", self.attr_values.get("fue", 0)) or 0)
        self.attr_values["des"] = int(data.get("Des", self.attr_values.get("des", 0)) or 0)
        self.attr_values["con"] = int(data.get("Con", self.attr_values.get("con", 0)) or 0)
        self.attr_values["int"] = int(data.get("Int", self.attr_values.get("int", 0)) or 0)
        self.attr_values["sab"] = int(data.get("Sab", self.attr_values.get("sab", 0)) or 0)
        self.attr_values["car"] = int(data.get("Car", self.attr_values.get("car", 0)) or 0)
        for key in ("fue", "des", "con", "int", "sab", "car"):
            if key in self.attr_fields:
                self.attr_fields[key].text = str(self.attr_values[key])
        if hasattr(self, "_refresh_dnd_modifiers"):
            self._refresh_dnd_modifiers()
    except Exception:
        pass
    try:
        if target_system != "D&D":
            self._update_potencia()
    except Exception:
        pass
    try:
        if "puntos_atributo" in data and "puntos_disponibles" in self.char_fields:
            self.char_fields["puntos_disponibles"].text = str(data.get("puntos_atributo", 0) or 0)
        if "potencia" in data and "potencia" in self.char_fields:
            self.char_fields["potencia"].text = str(data.get("potencia", 0) or 0)
        if ("velocidad" in data or "Vel" in data) and "velocidad" in self.char_fields:
            self.char_fields["velocidad"].text = str(data.get("velocidad", data.get("Vel", 0)) or 0)
    except Exception:
        pass
    try:
        self._default_hp = int(data.get("_default_hp", data.get("hp_default", data.get("hp", 0))) or 0)
        self._default_alma = int(data.get("_default_alma", data.get("alma_default", data.get("alma", 0))) or 0)
        if getattr(self, "hp_default_display", None) is not None:
            self.hp_default_display.children[0].text = f"HP default: {self._default_hp}"
        if getattr(self, "alma_default_display", None) is not None:
            self.alma_default_display.children[0].text = f"Alma default: {self._default_alma}"
    except Exception:
        pass
    try:
        if getattr(self, "gold_input", None) is not None:
            self.gold_input.text = str(data.get("oro", data.get("gold", 0)) or 0)
        if getattr(self, "emerald_input", None) is not None:
            self.emerald_input.text = str(data.get("esmeraldas", data.get("emeralds", 0)) or 0)
    except Exception:
        pass
    try:
        self._shadows = list(data.get("sombras", data.get("shadows", [])) or [])
    except Exception:
        self._shadows = []
    try:
        self._linked_familiars = list(data.get("familiares", data.get("familiares_vinculados", [])) or [])
    except Exception:
        self._linked_familiars = []
    try:
        self._linked_invocations = list(data.get("invocaciones", data.get("invocaciones_vinculadas", [])) or [])
    except Exception:
        self._linked_invocations = []
    try:
        self._bundle_items = list(data.get("bundle_slots", []) or [])
        self._render_bundle_slots_content()
    except Exception:
        self._bundle_items = []
    try:
        self._pacted_entities = list(data.get("entidades_pactadas", []) or [])
    except Exception:
        self._pacted_entities = []
    try:
        self._mechanics_state = dict(data.get("mecanicas_estado", {}) or {})
    except Exception:
        self._mechanics_state = {}
    try:
        loaded_tier = int(data.get("tier_mochila", data.get("inventory_tier", 0)) or 0)
    except Exception:
        loaded_tier = 0
    try:
        self._current_tier = loaded_tier
        self.inventory_slots.set_tier(loaded_tier)
        self.tier_spinner.text = str(loaded_tier)
        self._update_tier_icon()
    except Exception:
        pass
    try:
        for btn in list(getattr(self.inventory_slots.grid, "children", []) or []):
            btn.slot_data = None
            btn.text = ""
        for item in list(data.get("inventory", []) or []):
            try:
                self.inventory_slots.add_object(dict(item))
            except Exception:
                pass
    except Exception:
        pass
    try:
        slots = getattr(getattr(self, "equipped_grid", None), "slots", {}) or {}
        for slot_name in list(slots.keys()):
            try:
                self.equipped_grid.unequip_item(slot_name)
            except Exception:
                pass
        equipment = dict(data.get("equipment", {}) or {})
        for slot_name, item in equipment.items():
            if isinstance(item, dict):
                try:
                    self.equipped_grid.equip_item(slot_name, dict(item))
                except Exception:
                    pass
    except Exception:
        pass
    try:
        self._on_race_or_job_changed()
    except Exception:
        pass
    try:
        self._update_class_buttons()
    except Exception:
        pass
    try:
        self._write_autosave()
    except Exception:
        pass


try:
    MainScreen._apply_new_character_from_ctx = _ms_apply_new_character_from_ctx
    MainScreen._apply_character_dict = _ms_apply_character_dict
except Exception:
    pass


try:
    MainScreen.equip_item_to_shadow = equip_item_to_shadow
except Exception:
    pass


def _ms_fallback_update_class_buttons(self, *_args, **_kwargs):
    if getattr(self, "_system_mode", "DungeonCraft") == "D&D":
        try:
            if getattr(self, "btn_class_mech", None):
                self.btn_class_mech.text = "Mecánicas"
                self.btn_class_mech.disabled = True
            if getattr(self, "btn_class_sk", None):
                self.btn_class_sk.text = "Habilidades"
                self.btn_class_sk.disabled = False
        except Exception:
            pass
        return
    def _norm(value):
        text = str(value or "").strip().lower()
        try:
            text = unicodedata.normalize("NFKD", text)
            text = "".join(ch for ch in text if not unicodedata.combining(ch))
        except Exception:
            pass
        return text

    try:
        clase = (
            (self.char_fields.get("clase").text or "").strip()
            if self.char_fields.get("clase")
            else ""
        )
    except Exception:
        clase = ""
    try:
        subclase = (
            (self.char_fields.get("subclase").text or "").strip()
            if self.char_fields.get("subclase")
            else ""
        )
    except Exception:
        subclase = ""
    mechanic_name = ""
    try:
        if hasattr(self, "mechanics") and hasattr(self.mechanics, "get_mechanic_name_for"):
            mechanic_name = (
                self.mechanics.get_mechanic_name_for(clase, subclase) or ""
            ).strip()
    except Exception:
        mechanic_name = ""
    try:
        if getattr(self, "btn_class_mech", None):
            self.btn_class_mech.disabled = not bool(clase or mechanic_name)
            mechanic_norm = _norm(mechanic_name)
            if mechanic_norm == "familiares":
                self.btn_class_mech.text = "Familiares"
            elif mechanic_norm == "invocaciones":
                self.btn_class_mech.text = "Invocaciones"
            elif mechanic_norm == "entidades":
                self.btn_class_mech.text = "Entidades"
            elif mechanic_norm == "sombras":
                self.btn_class_mech.text = "Sombras"
            else:
                self.btn_class_mech.text = "Mecánicas de clase"
    except Exception:
        pass
    try:
        if getattr(self, "btn_class_sk", None):
            self.btn_class_sk.disabled = not bool(clase)
    except Exception:
        pass


try:
    if not hasattr(MainScreen, "_update_class_buttons"):
        MainScreen._update_class_buttons = _ms_fallback_update_class_buttons
except Exception:
    pass


def _ms_dnd_modifier(self, score):
    try:
        score = int(score or 0)
    except Exception:
        score = 0
    return (score - 10) // 2


def _ms_dnd_points_total_for_level(self, level):
    try:
        lvl = int(level or 1)
    except Exception:
        lvl = 1
    milestones = (4, 8, 12, 16, 19)
    return sum(2 for mark in milestones if lvl >= mark)


def _ms_refresh_dnd_modifiers(self):
    for key in ("fue", "des", "con", "int", "sab", "car"):
        try:
            value = int(self.attr_values.get(key, 0) or 0)
        except Exception:
            value = 0
        try:
            if key in getattr(self, "attr_mod_fields", {}):
                self.attr_mod_fields[key].text = str(self._dnd_modifier(value))
        except Exception:
            pass


def _ms_on_attr_text_changed(self, key, value):
    if getattr(self, "_system_mode", "DungeonCraft") != "D&D":
        return
    try:
        clean_value = max(0, int(value or 0))
    except Exception:
        clean_value = 0
    try:
        self.attr_values[key] = clean_value
    except Exception:
        pass
    try:
        if self.attr_fields.get(key) and self.attr_fields[key].text != str(clean_value):
            self.attr_fields[key].text = str(clean_value)
    except Exception:
        pass
    try:
        self._refresh_dnd_modifiers()
    except Exception:
        pass


def _ms_apply_system_mode_ui(self, recalc=True):
    mode = str(getattr(self, "_system_mode", "DungeonCraft") or "DungeonCraft")
    is_dnd = mode == "D&D"
    try:
        if getattr(self, "job_title_box", None) is not None:
            self.job_title_box.children[0].text = "Trasfondo" if is_dnd else "Oficio"
        if getattr(self, "class_title_box", None) is not None:
            self.class_title_box.children[0].text = "Arquetipo" if is_dnd else "Clase"
        if getattr(self, "subclass_title_box", None) is not None:
            self.subclass_title_box.children[0].text = "Especialidad" if is_dnd else "Subclase"
        if getattr(self, "special_race_title_box", None) is not None:
            self.special_race_title_box.children[0].text = "Dote" if is_dnd else "Raza especial"
        if getattr(self, "alma_title_box", None) is not None:
            self.alma_title_box.children[0].text = "Velocidad" if is_dnd else "Alma"
        if getattr(self, "pot_title_box", None) is not None:
            self.pot_title_box.children[0].text = "Competencia" if is_dnd else "Potencia"
        if getattr(self, "pd_title_box", None) is not None:
            self.pd_title_box.children[0].text = "Puntos a distribuir" if is_dnd else "Puntos disponibles"
        if getattr(self, "btn_class_mech", None) is not None and is_dnd:
            self.btn_class_mech.text = "Mecánicas"
        if getattr(self, "btn_class_sk", None) is not None and is_dnd:
            self.btn_class_sk.text = "Habilidades"
    except Exception:
        pass
    for key, parts in (getattr(self, "_attr_row_parts", {}) or {}).items():
        try:
            minus = parts.get("minus")
            plus = parts.get("plus")
            value = parts.get("value")
            mod = parts.get("mod")
            if is_dnd:
                if minus is not None:
                    minus.disabled = True
                    minus.opacity = 0
                    minus.width = 0
                if plus is not None:
                    plus.disabled = True
                    plus.opacity = 0
                    plus.width = 0
                if value is not None:
                    try:
                        value.text_input.readonly = False
                    except Exception:
                        pass
                    value.width = dp(52)
                if mod is not None:
                    mod.opacity = 1
                    mod.disabled = False
                    mod.width = dp(52)
            else:
                if minus is not None:
                    minus.disabled = False
                    minus.opacity = 1
                    minus.width = dp(40)
                if plus is not None:
                    plus.disabled = False
                    plus.opacity = 1
                    plus.width = dp(40)
                if value is not None:
                    try:
                        value.text_input.readonly = True
                    except Exception:
                        pass
                    value.width = dp(45)
                if mod is not None:
                    mod.opacity = 0
                    mod.disabled = True
                    mod.width = 0
        except Exception:
            pass
    try:
        self._refresh_dnd_modifiers()
    except Exception:
        pass
    try:
        if getattr(self, "char_fields", None):
            if is_dnd:
                prof = 2 + max(0, (int(getattr(self, "_level", 1) or 1) - 1) // 4)
                if self.char_fields.get("potencia"):
                    self.char_fields["potencia"].text = str(min(6, prof))
                if self.char_fields.get("puntos_disponibles") and not str(self.char_fields["puntos_disponibles"].text or "").strip():
                    self.char_fields["puntos_disponibles"].text = str(self._dnd_points_total_for_level(getattr(self, "_level", 1)))
            else:
                self._update_potencia()
    except Exception:
        pass
    try:
        self._update_class_buttons()
    except Exception:
        pass
    if recalc and not is_dnd:
        try:
            self._on_race_or_job_changed()
        except Exception:
            pass


def _ms_set_system_mode(self, mode, write_autosave=True):
    previous = str(getattr(self, "_system_mode", "DungeonCraft") or "DungeonCraft")
    mode_text = str(mode or "").strip()
    mode_key = mode_text.lower()
    if mode_key in ("d&d", "dnd", "dungeons and dragons", "dungeon and dragons"):
        self._restore_builtin_system_ui()
        self._system_mode = "D&D"
        self._custom_system_active = False
        self._custom_system_name = None
        self._custom_system_path = None
        self._custom_system_payload = None
    elif mode_key in ("dungeoncraft", "dungeon craft", ""):
        self._restore_builtin_system_ui()
        self._system_mode = "DungeonCraft"
        self._custom_system_active = False
        self._custom_system_name = None
        self._custom_system_path = None
        self._custom_system_payload = None
    else:
        entry = self._find_custom_system_entry(mode_text)
        if entry is not None:
            self._activate_custom_system(entry["payload"], system_name=entry["name"], source_path=entry["path"], write_autosave=write_autosave)
            return
        self._restore_builtin_system_ui()
        self._system_mode = "DungeonCraft"
        self._custom_system_active = False
        self._custom_system_name = None
        self._custom_system_path = None
        self._custom_system_payload = None
    if self._system_mode != previous:
        try:
            for key in ("fue", "des", "con", "int", "sab", "car"):
                self.attr_values[key] = 0
                if key in getattr(self, "attr_fields", {}):
                    self.attr_fields[key].text = "0"
                if key in getattr(self, "attr_mod_fields", {}):
                    self.attr_mod_fields[key].text = "0"
                if key in getattr(self, "_attr_baseline", {}):
                    self._attr_baseline[key] = 0
            if self.char_fields.get("puntos_disponibles"):
                if self._system_mode == "D&D":
                    self.char_fields["puntos_disponibles"].text = str(self._dnd_points_total_for_level(getattr(self, "_level", 1)))
                else:
                    self.char_fields["puntos_disponibles"].text = "0"
        except Exception:
            pass
    try:
        self._apply_system_mode_ui(True)
    except Exception:
        pass
    if write_autosave:
        try:
            self._write_autosave()
        except Exception:
            pass


def _ms_open_system_popup(self):
    box = BoxLayout(orientation="vertical", spacing=6, padding=8)
    current = str(getattr(self, "_custom_system_name", None) or getattr(self, "_system_mode", "DungeonCraft") or "DungeonCraft")
    box.add_widget(
        Label(
            text=f"Sistema actual: {current}",
            color=(1, 1, 1, 1),
            font_name="MonBold",
            size_hint_y=None,
            height=dp(32),
        )
    )
    btn_dc = GoldButton(text="DungeonCraft", size_hint=(1, None), height=dp(40))
    btn_dnd = GoldButton(text="D&D", size_hint=(1, None), height=dp(40))
    box.add_widget(btn_dc)
    box.add_widget(btn_dnd)

    entries = self._list_custom_system_entries()
    if entries:
        box.add_widget(
            Label(
                text="Sistemas del creador",
                color=(0.97, 0.92, 0.84, 1),
                font_name="MonBold",
                size_hint_y=None,
                height=dp(28),
            )
        )
        scroll = ScrollView(size_hint=(1, None), height=min(dp(220), dp(44) * max(2, len(entries))))
        list_box = BoxLayout(orientation="vertical", spacing=dp(6), padding=(0, 0, 0, dp(4)), size_hint_y=None)
        list_box.bind(minimum_height=list_box.setter("height"))
        scroll.add_widget(list_box)
        box.add_widget(scroll)
        for entry in entries:
            btn = GoldButton(text=entry["name"], size_hint=(1, None), height=dp(40))
            btn.bind(on_release=lambda *_args, e=entry: (self._activate_custom_system(e["payload"], e["name"], e["path"]), p.dismiss()))
            list_box.add_widget(btn)

    btn_close = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
    box.add_widget(btn_close)
    popup_h = dp(240) if not entries else min(dp(520), dp(260) + dp(46) * len(entries))
    p = Popup(title="Sistema", content=box, size_hint=(None, None), size=(dp(420), popup_h))
    btn_dc.bind(on_release=lambda *_: (self._set_system_mode("DungeonCraft"), p.dismiss()))
    btn_dnd.bind(on_release=lambda *_: (self._set_system_mode("D&D"), p.dismiss()))
    btn_close.bind(on_release=lambda *_: p.dismiss())
    p.open()


class _CustomSystemPayloadItem:
    def __init__(self, data):
        self._data = copy.deepcopy(data)

    def serialize(self):
        return copy.deepcopy(self._data)


class _CustomSystemRuntimeSource:
    def __init__(self, payload):
        self._sheet_bg_color = payload.get("sheet_bg_color", "#1a1b24ff")
        self._logic_dictionaries = copy.deepcopy(payload.get("logic_dictionaries", {}) or {})
        self._fields = [_CustomSystemPayloadItem(item) for item in payload.get("fields", [])]
        self._texts = [_CustomSystemPayloadItem(item) for item in payload.get("texts", [])]


def _ms_list_custom_system_entries(self):
    systems_dir = os.path.join("saves", "systems")
    os.makedirs(systems_dir, exist_ok=True)
    entries = []
    for filename in sorted(os.listdir(systems_dir), key=lambda item: item.lower()):
        if not filename.lower().endswith(".json"):
            continue
        path = os.path.join(systems_dir, filename)
        try:
            with open(path, "r", encoding="utf-8") as fh:
                payload = json.load(fh)
        except Exception:
            continue
        if not isinstance(payload, dict):
            continue
        if not isinstance(payload.get("fields"), list):
            continue
        name = str(payload.get("name") or os.path.splitext(filename)[0]).strip() or os.path.splitext(filename)[0]
        entries.append({"name": name, "path": path, "payload": payload})
    return entries


def _ms_find_custom_system_entry(self, system_name):
    target = str(system_name or "").strip().lower()
    if not target:
        return None
    for entry in self._list_custom_system_entries():
        if entry["name"].strip().lower() == target:
            return entry
    return None


def _ms_restore_builtin_system_ui(self):
    root = getattr(self, "_sheet_root", None)
    if root is None:
        return
    for child in list(root.children):
        root.remove_widget(child)
    for widget in getattr(self, "_static_sheet_widgets", []) or []:
        if widget.parent is not None:
            widget.parent.remove_widget(widget)
        root.add_widget(widget)
    self._custom_runtime_host = None
    self._custom_runtime_preview = None
    self._custom_runtime_controller = None


def _ms_activate_custom_system(self, payload, system_name=None, source_path=None, write_autosave=True):
    from screens.system_maker import SheetPreview, RuntimePreviewController, DESIGN_W, DESIGN_H, hex_to_rgba

    root = getattr(self, "_sheet_root", None)
    if root is None:
        return

    for child in list(root.children):
        root.remove_widget(child)

    self._custom_system_active = True
    self._custom_system_name = str(system_name or payload.get("name") or "Sistema personalizado").strip() or "Sistema personalizado"
    self._custom_system_path = source_path
    self._custom_system_payload = copy.deepcopy(payload)
    self._system_mode = self._custom_system_name

    host = AnchorLayout(anchor_x="center", anchor_y="center", padding=dp(4))

    preview = SheetPreview(self, size_hint=(None, None), size=(DESIGN_W, DESIGN_H))
    preview.is_runtime = True
    preview.set_bg_color(hex_to_rgba(payload.get("sheet_bg_color"), (0.10, 0.11, 0.15, 1)))
    host.add_widget(preview)

    source = _CustomSystemRuntimeSource(payload)
    controller = RuntimePreviewController(source)
    controller.attach_preview(preview)

    def _fit_runtime(*_args):
        available_w = max(dp(180), host.width - dp(8))
        available_h = max(dp(180), host.height - dp(8))
        preview.update_scale(available_w, available_h)
        preview._update_canvas()

    host.bind(size=_fit_runtime, pos=lambda *_: preview._update_canvas())
    host.bind(size=_fit_runtime)
    Clock.schedule_once(lambda *_: _fit_runtime(), 0)

    root.add_widget(host)
    self._custom_runtime_host = host
    self._custom_runtime_preview = preview
    self._custom_runtime_controller = controller
    try:
        if hasattr(self, "info_bar") and self.info_bar is not None:
            self.info_bar.text = f"Sistema cargado: {self._custom_system_name}"
    except Exception:
        pass
    if write_autosave:
        try:
            self._write_autosave()
        except Exception:
            pass


def _ms_custom_runtime_value(self, key, default=""):
    controller = getattr(self, "_custom_runtime_controller", None)
    if controller is None:
        return default
    wanted = str(key or "").strip().lower()
    for data in getattr(controller, "fields_data", []) or []:
        aliases = [
            str(data.get("logical_id") or "").strip().lower(),
            str(data.get("text") or "").strip().lower(),
            str(data.get("id") or "").strip().lower(),
        ]
        if wanted in aliases:
            return data.get("current_value", data.get("default_value", default))
    return default


_orig_build_character_save_payload = MainScreen._build_character_save_payload


def _ms_build_character_save_payload(self):
    if not getattr(self, "_custom_system_active", False):
        return _orig_build_character_save_payload(self)
    controller = getattr(self, "_custom_runtime_controller", None)
    payload = {
        "nombre": str(self._ms_custom_runtime_value("nombre", "")),
        "raza": str(self._ms_custom_runtime_value("raza", "")),
        "raza_especial": str(self._ms_custom_runtime_value("raza_especial", "")),
        "oficio": str(self._ms_custom_runtime_value("oficio", "")),
        "clase": str(self._ms_custom_runtime_value("clase", "")),
        "subclase": str(self._ms_custom_runtime_value("subclase", "")),
        "hp": self._ms_custom_runtime_value("hp", 0),
        "alma": self._ms_custom_runtime_value("alma", 0),
        "ac": self._ms_custom_runtime_value("ac", 0),
        "nivel": self._ms_custom_runtime_value("nivel", 1),
        "xp_actual": self._ms_custom_runtime_value("xp_actual", 0),
        "puntos_atributo": self._ms_custom_runtime_value("puntos_disponibles", 0),
        "potencia": self._ms_custom_runtime_value("potencia", 0),
        "sistema": str(getattr(self, "_custom_system_name", None) or getattr(self, "_system_mode", "Sistema personalizado")),
        "custom_system": True,
        "custom_system_name": getattr(self, "_custom_system_name", None),
        "custom_system_path": getattr(self, "_custom_system_path", None),
        "custom_sheet": {
            "name": getattr(self, "_custom_system_name", None) or getattr(self, "_system_mode", "Sistema personalizado"),
            "sheet_bg_color": getattr(controller, "sheet_bg_color", "#1a1b24ff"),
            "logic_dictionaries": copy.deepcopy(getattr(controller, "logic_dictionaries", {}) or {}),
            "fields": copy.deepcopy(getattr(controller, "fields_data", []) or []),
            "texts": copy.deepcopy(getattr(controller, "texts_data", []) or []),
        },
    }
    return payload


try:
    MainScreen._dnd_modifier = _ms_dnd_modifier
    MainScreen._dnd_points_total_for_level = _ms_dnd_points_total_for_level
    MainScreen._refresh_dnd_modifiers = _ms_refresh_dnd_modifiers
    MainScreen._on_attr_text_changed = _ms_on_attr_text_changed
    MainScreen._apply_system_mode_ui = _ms_apply_system_mode_ui
    MainScreen._restore_builtin_system_ui = _ms_restore_builtin_system_ui
    MainScreen._list_custom_system_entries = _ms_list_custom_system_entries
    MainScreen._find_custom_system_entry = _ms_find_custom_system_entry
    MainScreen._activate_custom_system = _ms_activate_custom_system
    MainScreen._ms_custom_runtime_value = _ms_custom_runtime_value
    MainScreen._set_system_mode = _ms_set_system_mode
    MainScreen._open_system_popup = _ms_open_system_popup
    MainScreen._build_character_save_payload = _ms_build_character_save_payload
    MainScreen._dnd_load_workbooks = _ms_dnd_load_workbooks
    MainScreen._dnd_sheet_rows = _ms_dnd_sheet_rows
    MainScreen._dnd_collect_traits = _ms_dnd_collect_traits
    MainScreen._dnd_equipment_row = _ms_dnd_equipment_row
    MainScreen._dnd_max_spell_level = _ms_dnd_max_spell_level
    MainScreen._dnd_collect_spells = _ms_dnd_collect_spells
    MainScreen._open_dnd_skills_window = _ms_open_dnd_skills_window
except Exception:
    pass

    def _open_upgrade_window_old(self):
        from kivy.uix.boxlayout import BoxLayout
        from kivy.uix.scrollview import ScrollView
        from kivy.uix.gridlayout import GridLayout
        from kivy.uix.label import Label
        from kivy.graphics import Color, RoundedRectangle
        from kivy.core.window import Window
        from widgets.visual_widgets import GoldButton as _Btn

        try:
            if (
                getattr(self, "_upgrade_panel", None) is not None
                and self._upgrade_panel.parent
            ):
                self.remove_widget(self._upgrade_panel)
        except Exception:
            pass
        panel = BoxLayout(
            orientation="vertical",
            spacing=6,
            padding=8,
            size_hint=(None, None),
            width=dp(420),
            height=dp(600),
        )
        try:
            panel.pos = (
                (Window.width - panel.width) // 2,
                (Window.height - panel.height) // 2,
            )
        except Exception:
            panel.pos = (dp(40), dp(40))
        with panel.canvas.before:
            Color(0.1, 0.1, 0.1, 1)
            panel._rect = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[8])
        panel.bind(pos=lambda inst, _: setattr(panel._rect, "pos", panel.pos))
        panel.bind(size=lambda inst, _: setattr(panel._rect, "size", panel.size))
        drag = {"active": False, "dx": 0, "dy": 0}

        def _within_title(touch):
            x, y = touch.pos
            return (
                panel.x <= x <= panel.right and (panel.top - dp(40)) <= y <= panel.top
            )

        def on_td(inst, touch):
            if _within_title(touch):
                drag["active"] = True
                drag["dx"] = touch.x - panel.x
                drag["dy"] = touch.y - panel.y
                return True
            return False

        def on_tm(inst, touch):
            if drag["active"]:
                panel.pos = (touch.x - drag["dx"], touch.y - drag["dy"])
                return True
            return False

        def on_tu(inst, touch):
            drag["active"] = False
            return False

        panel.bind(on_touch_down=on_td, on_touch_move=on_tm, on_touch_up=on_tu)
        gold = (0.97, 0.84, 0.41, 1)
        panel.add_widget(
            Label(
                text="Mejorar objeto",
                color=gold,
                font_name="MonBold",
                size_hint_y=None,
                height=dp(34),
            )
        )
        content = BoxLayout(orientation="vertical", spacing=6, size_hint=(1, 1))
        panel.add_widget(content)

        def _clear():
            try:
                content.clear_widgets()
            except Exception:
                pass

        def _inventory_by_type(tname):
            items = []
            try:
                grid = getattr(self.inventory_slots, "grid", None)
                for btn in list(grid.children or []):
                    data = getattr(btn, "slot_data", None)
                    if isinstance(data, dict):
                        t = str(data.get("tipo", "")).strip().lower()
                        if (tname == "arma" and t == "arma") or (
                            tname == "grimorio" and t == "grimorio"
                        ):
                            items.append(data)
                        elif tname == "equipable" and t in (
                            "casco",
                            "pechera",
                            "leggins",
                            "botas",
                            "brazalete",
                            "collar",
                            "pulsera",
                            "pendientes",
                            "objeto",
                            "equipable",
                            "armadura",
                        ):
                            items.append(data)
            except Exception:
                pass
            return list(reversed(items))


def _ms_open_upgrade_window_old(self):
    from kivy.core.window import Window
    from kivy.graphics import Color, RoundedRectangle
    from kivy.uix.scrollview import ScrollView

    try:
        if getattr(self, "_upgrade_panel", None) is not None and self._upgrade_panel.parent:
            self.remove_widget(self._upgrade_panel)
    except Exception:
        pass

    panel = BoxLayout(
        orientation="vertical",
        spacing=6,
        padding=8,
        size_hint=(None, None),
        width=dp(420),
        height=dp(600),
    )
    try:
        panel.pos = ((Window.width - panel.width) // 2, (Window.height - panel.height) // 2)
    except Exception:
        panel.pos = (dp(40), dp(40))

    with panel.canvas.before:
        Color(0.1, 0.1, 0.1, 1)
        panel._rect = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[8])
    panel.bind(pos=lambda inst, _: setattr(panel._rect, "pos", panel.pos))
    panel.bind(size=lambda inst, _: setattr(panel._rect, "size", panel.size))

    drag = {"active": False, "dx": 0, "dy": 0}

    def _within_title(touch):
        x, y = touch.pos
        return panel.x <= x <= panel.right and (panel.top - dp(40)) <= y <= panel.top

    def on_td(inst, touch):
        if _within_title(touch):
            drag["active"] = True
            drag["dx"] = touch.x - panel.x
            drag["dy"] = touch.y - panel.y
            return True
        return False

    def on_tm(inst, touch):
        if drag["active"]:
            panel.pos = (touch.x - drag["dx"], touch.y - drag["dy"])
            return True
        return False

    def on_tu(inst, touch):
        drag["active"] = False
        return False

    panel.bind(on_touch_down=on_td, on_touch_move=on_tm, on_touch_up=on_tu)
    panel.add_widget(
        Label(
            text="Mejorar objeto",
            color=(0.97, 0.84, 0.41, 1),
            font_name="MonBold",
            size_hint_y=None,
            height=dp(34),
        )
    )
    content = BoxLayout(orientation="vertical", spacing=6, size_hint=(1, 1))
    panel.add_widget(content)

    def _clear():
        try:
            content.clear_widgets()
        except Exception:
            pass

    def _inventory_by_type(tname):
        items = []
        try:
            grid = getattr(self.inventory_slots, "grid", None)
            for btn in list(getattr(grid, "children", []) or []):
                data = getattr(btn, "slot_data", None)
                if not isinstance(data, dict):
                    continue
                tipo = str(data.get("tipo", "")).strip().lower()
                if tname == "arma" and tipo == "arma":
                    items.append(data)
                elif tname == "grimorio" and tipo == "grimorio":
                    items.append(data)
                elif tname == "equipable" and tipo in (
                    "casco",
                    "pechera",
                    "leggins",
                    "botas",
                    "brazalete",
                    "collar",
                    "pulsera",
                    "pendientes",
                    "objeto",
                    "equipable",
                    "armadura",
                ):
                    items.append(data)
        except Exception:
            pass
        return list(reversed(items))

    def _view_items(kind):
        _clear()
        top = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40))
        btn_back = GoldButton(text="Volver", size_hint=(1, None), height=dp(40))
        btn_close = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
        top.add_widget(btn_back)
        top.add_widget(btn_close)
        content.add_widget(top)
        btn_back.bind(on_release=lambda *_: _view_home())
        btn_close.bind(on_release=lambda *_: self.remove_widget(panel))

        items = _inventory_by_type(kind)
        if not items:
            content.add_widget(
                Label(
                    text="No hay objetos disponibles.",
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                )
            )
            return

        sv = ScrollView(size_hint=(1, 1))
        lst = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=2)
        lst.bind(minimum_height=lst.setter("height"))
        for item in items:
            btn = GoldButton(
                text=str(item.get("nombre", "Objeto")),
                size_hint_y=None,
                height=dp(40),
            )
            if kind == "arma":
                btn.bind(on_release=lambda _inst, it=item: _view_weapon_properties(it))
            elif kind == "grimorio":
                btn.bind(on_release=lambda _inst, it=item: _view_grimorio_spells(it))
            else:
                btn.bind(on_release=lambda _inst, it=item: self._open_item_detail_window(it))
            lst.add_widget(btn)
        sv.add_widget(lst)
        content.add_widget(sv)

    def _view_weapon_properties(item):
        _clear()
        top = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40))
        btn_back = GoldButton(text="Volver", size_hint=(1, None), height=dp(40))
        btn_close = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
        btn_back.bind(on_release=lambda *_: _view_items("arma"))
        btn_close.bind(on_release=lambda *_: self.remove_widget(panel))
        top.add_widget(btn_back)
        top.add_widget(btn_close)
        content.add_widget(top)

        content.add_widget(
            Label(
                text=str(item.get("nombre", "Arma")),
                color=(1, 0.84, 0, 1),
                font_name="MonBold",
                size_hint_y=None,
                height=dp(32),
            )
        )

        props = self._available_weapon_properties_for_item(item)
        if not props:
            content.add_widget(
                Label(
                    text="No hay propiedades disponibles para esta arma.",
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                )
            )
            return

        sv = ScrollView(size_hint=(1, 1))
        lst = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=2)
        lst.bind(minimum_height=lst.setter("height"))
        sv.add_widget(lst)
        content.add_widget(sv)

        for prop in props:
            btn = GoldButton(
                text=prop["nombre"],
                size_hint_y=None,
                height=dp(40),
            )
            lst.add_widget(btn)
            desc = Label(
                text=prop.get("descripcion", ""),
                color=(1, 1, 1, 1),
                font_name="MonSemiBold",
                halign="left",
                valign="top",
                size_hint_y=None,
                text_size=(dp(360), None),
            )
            desc.texture_update()
            desc.height = max(dp(24), desc.texture_size[1])
            lst.add_widget(desc)

            def _confirm_apply(_instance, weapon=item, prop_name=prop["nombre"]):
                box = BoxLayout(orientation="vertical", spacing=6, padding=8)
                box.add_widget(
                    Label(
                        text=f"¿Aplicar esta propiedad?\n\n{prop_name}",
                        color=(1, 1, 1, 1),
                        font_name="MonBold",
                    )
                )
                row = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40))
                b_ok = GoldButton(text="Aplicar", size_hint=(1, None), height=dp(40))
                b_no = GoldButton(text="Cancelar", size_hint=(1, None), height=dp(40))
                row.add_widget(b_ok)
                row.add_widget(b_no)
                box.add_widget(row)
                popup = Popup(
                    title="Confirmación",
                    content=box,
                    size_hint=(None, None),
                    size=(dp(360), dp(220)),
                )

                def _do_apply(*__):
                    try:
                        weapon.setdefault("propiedades", [])
                        if prop_name not in weapon["propiedades"]:
                            weapon["propiedades"].append(prop_name)
                        weapon.setdefault("propiedades_aplicadas", [])
                        if prop_name not in weapon["propiedades_aplicadas"]:
                            weapon["propiedades_aplicadas"].append(prop_name)
                        self._write_autosave()
                    finally:
                        popup.dismiss()
                    _view_weapon_properties(weapon)

                b_ok.bind(on_release=_do_apply)
                b_no.bind(on_release=lambda *_: popup.dismiss())
                popup.open()

            btn.bind(on_release=_confirm_apply)

    def _view_grimorio_spells(item):
        _clear()
        top = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40))
        btn_back = GoldButton(text="Volver", size_hint=(1, None), height=dp(40))
        btn_close = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
        btn_back.bind(on_release=lambda *_: _view_items("grimorio"))
        btn_close.bind(on_release=lambda *_: self.remove_widget(panel))
        top.add_widget(btn_back)
        top.add_widget(btn_close)
        content.add_widget(top)

        content.add_widget(
            Label(
                text=str(item.get("nombre", "Grimorio")),
                color=(1, 0.84, 0, 1),
                font_name="MonBold",
                size_hint_y=None,
                height=dp(32),
            )
        )

        mode = self._grimorio_mode_for_item(item)
        selected_subelements = self._grimorio_subelementos_for_item(item)
        legendary = self._normalize_text(item.get("rareza", "")) == "legendario"

        if selected_subelements:
            content.add_widget(
                Label(
                    text="Subelementos: " + ", ".join(selected_subelements),
                    color=(1, 1, 1, 1),
                    font_name="MonBold",
                    size_hint_y=None,
                    height=dp(28),
                )
            )
        elif mode == "fijo":
            content.add_widget(
                Label(
                    text="Subelemento: no definido",
                    color=(1, 1, 1, 1),
                    font_name="MonBold",
                    size_hint_y=None,
                    height=dp(28),
                )
            )

        def _confirm_set_subelement(choice):
            box = BoxLayout(orientation="vertical", spacing=6, padding=8)
            box.add_widget(
                Label(
                    text=f"¿Establecer este subelemento?\n\n{choice}",
                    color=(1, 1, 1, 1),
                    font_name="MonBold",
                )
            )
            row = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40))
            b_ok = GoldButton(text="Aplicar", size_hint=(1, None), height=dp(40))
            b_no = GoldButton(text="Cancelar", size_hint=(1, None), height=dp(40))
            row.add_widget(b_ok)
            row.add_widget(b_no)
            box.add_widget(row)
            popup = Popup(
                title="Confirmación",
                content=box,
                size_hint=(None, None),
                size=(dp(360), dp(220)),
            )

            def _do_apply(*__):
                try:
                    if mode == "hasta_uno":
                        item["subelemento"] = choice
                        item["subelementos"] = [choice]
                    else:
                        item.setdefault("subelementos", [])
                        if choice not in item["subelementos"]:
                            item["subelementos"].append(choice)
                    self._write_autosave()
                finally:
                    popup.dismiss()
                _view_grimorio_spells(item)

            b_ok.bind(on_release=_do_apply)
            b_no.bind(on_release=lambda *_: popup.dismiss())
            popup.open()

        if mode in ("hasta_uno", "hasta_tres"):
            max_count = 1 if mode == "hasta_uno" else 3
            if len(selected_subelements) < max_count:
                content.add_widget(
                    Label(
                        text="Selecciona subelemento(s) para este grimorio",
                        color=(1, 1, 1, 1),
                        font_name="MonSemiBold",
                        size_hint_y=None,
                        height=dp(28),
                    )
                )
                if selected_subelements:
                    content.add_widget(
                        Label(
                            text="Elegidos: " + ", ".join(selected_subelements),
                            color=(1, 0.84, 0, 1),
                            font_name="MonBold",
                            size_hint_y=None,
                            height=dp(28),
                        )
                    )
                choices = [
                    sub
                    for sub in self._all_spell_subelements()
                    if sub not in selected_subelements
                ]
                if choices:
                    sv = ScrollView(size_hint=(1, 1))
                    lst = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=2)
                    lst.bind(minimum_height=lst.setter("height"))
                    sv.add_widget(lst)
                    content.add_widget(sv)
                    for sub in choices:
                        btn_sub = GoldButton(
                            text=sub,
                            size_hint_y=None,
                            height=dp(40),
                        )
                        btn_sub.bind(on_release=lambda _inst, choice=sub: _confirm_set_subelement(choice))
                        lst.add_widget(btn_sub)
                else:
                    content.add_widget(
                        Label(
                            text="No hay subelementos disponibles.",
                            color=(1, 1, 1, 1),
                            font_name="MonSemiBold",
                        )
                    )
                if mode == "hasta_tres" and selected_subelements:
                    btn_continue = GoldButton(text="Ver hechizos", size_hint=(1, None), height=dp(40))
                    btn_continue.bind(on_release=lambda *_: _view_grimorio_spells(item))
                    content.add_widget(btn_continue)
                return

        spells = self._available_grimorio_spells_for_item(item)

        sv = ScrollView(size_hint=(1, 1))
        lst = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=2)
        lst.bind(minimum_height=lst.setter("height"))
        sv.add_widget(lst)
        content.add_widget(sv)

        if not spells:
            lst.add_widget(
                Label(
                    text="No hay hechizos disponibles para este grimorio.",
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                    size_hint_y=None,
                    height=dp(32),
                )
            )

        for spell in spells:
            btn = GoldButton(
                text=f"Nivel {spell['nivel']} - {spell['nombre']}",
                size_hint_y=None,
                height=dp(40),
            )
            lst.add_widget(btn)
            desc = Label(
                text=spell.get("descripcion", ""),
                color=(1, 1, 1, 1),
                font_name="MonSemiBold",
                halign="left",
                valign="top",
                size_hint_y=None,
                text_size=(dp(360), None),
            )
            desc.texture_update()
            desc.height = max(dp(24), desc.texture_size[1])
            lst.add_widget(desc)

            def _confirm_apply_spell(_instance, grimorio=item, spell_name=spell["nombre"]):
                box = BoxLayout(orientation="vertical", spacing=6, padding=8)
                box.add_widget(
                    Label(
                        text=f"¿Aplicar este hechizo?\n\n{spell_name}",
                        color=(1, 1, 1, 1),
                        font_name="MonBold",
                    )
                )
                row = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40))
                b_ok = GoldButton(text="Aplicar", size_hint=(1, None), height=dp(40))
                b_no = GoldButton(text="Cancelar", size_hint=(1, None), height=dp(40))
                row.add_widget(b_ok)
                row.add_widget(b_no)
                box.add_widget(row)
                popup = Popup(
                    title="Confirmación",
                    content=box,
                    size_hint=(None, None),
                    size=(dp(360), dp(220)),
                )

                def _do_apply(*__):
                    try:
                        grimorio.setdefault("hechizos_aprendidos", [])
                        if spell_name not in grimorio["hechizos_aprendidos"]:
                            grimorio["hechizos_aprendidos"].append(spell_name)
                        self._write_autosave()
                    finally:
                        popup.dismiss()
                    _view_grimorio_spells(grimorio)

                b_ok.bind(on_release=_do_apply)
                b_no.bind(on_release=lambda *_: popup.dismiss())
                popup.open()

            btn.bind(on_release=_confirm_apply_spell)

        if legendary:
            extra_spells = self._available_legendary_extra_spells_for_item(item)
            extra_count = len(list(item.get("hechizos_extra", []) or []))
            btn_extra = GoldButton(
                text=f"Hechizos extra ({extra_count}/3)",
                size_hint_y=None,
                height=dp(40),
            )
            lst.add_widget(btn_extra)

            def _view_legendary_extra(*_):
                _clear()
                top2 = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40))
                btn_back2 = GoldButton(text="Volver", size_hint=(1, None), height=dp(40))
                btn_close2 = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
                btn_back2.bind(on_release=lambda *_: _view_grimorio_spells(item))
                btn_close2.bind(on_release=lambda *_: self.remove_widget(panel))
                top2.add_widget(btn_back2)
                top2.add_widget(btn_close2)
                content.add_widget(top2)
                content.add_widget(
                    Label(
                        text="Hechizos extra",
                        color=(1, 0.84, 0, 1),
                        font_name="MonBold",
                        size_hint_y=None,
                        height=dp(32),
                    )
                )
                if extra_count >= 3:
                    content.add_widget(
                        Label(
                            text="Ya elegiste los 3 hechizos extra permitidos.",
                            color=(1, 1, 1, 1),
                            font_name="MonSemiBold",
                        )
                    )
                    return
                if not extra_spells:
                    content.add_widget(
                        Label(
                            text="No hay hechizos extra disponibles.",
                            color=(1, 1, 1, 1),
                            font_name="MonSemiBold",
                        )
                    )
                    return
                sv2 = ScrollView(size_hint=(1, 1))
                lst2 = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=2)
                lst2.bind(minimum_height=lst2.setter("height"))
                sv2.add_widget(lst2)
                content.add_widget(sv2)
                for spell in extra_spells:
                    btn2 = GoldButton(
                        text=f"{spell['subelemento']} · Nivel {spell['nivel']} - {spell['nombre']}",
                        size_hint_y=None,
                        height=dp(40),
                    )
                    lst2.add_widget(btn2)
                    desc2 = Label(
                        text=spell.get("descripcion", ""),
                        color=(1, 1, 1, 1),
                        font_name="MonSemiBold",
                        halign="left",
                        valign="top",
                        size_hint_y=None,
                        text_size=(dp(360), None),
                    )
                    desc2.texture_update()
                    desc2.height = max(dp(24), desc2.texture_size[1])
                    lst2.add_widget(desc2)

                    def _confirm_extra(_instance, grimorio=item, spell_name=spell["nombre"]):
                        box = BoxLayout(orientation="vertical", spacing=6, padding=8)
                        box.add_widget(
                            Label(
                                text=f"¿Aplicar este hechizo extra?\n\n{spell_name}",
                                color=(1, 1, 1, 1),
                                font_name="MonBold",
                            )
                        )
                        row = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40))
                        b_ok = GoldButton(text="Aplicar", size_hint=(1, None), height=dp(40))
                        b_no = GoldButton(text="Cancelar", size_hint=(1, None), height=dp(40))
                        row.add_widget(b_ok)
                        row.add_widget(b_no)
                        box.add_widget(row)
                        popup = Popup(
                            title="Confirmación",
                            content=box,
                            size_hint=(None, None),
                            size=(dp(360), dp(220)),
                        )

                        def _do_apply_extra(*__):
                            try:
                                grimorio.setdefault("hechizos_extra", [])
                                if spell_name not in grimorio["hechizos_extra"]:
                                    grimorio["hechizos_extra"].append(spell_name)
                                self._write_autosave()
                            finally:
                                popup.dismiss()
                            _view_legendary_extra()

                        b_ok.bind(on_release=_do_apply_extra)
                        b_no.bind(on_release=lambda *_: popup.dismiss())
                        popup.open()

                    btn2.bind(on_release=_confirm_extra)

            btn_extra.bind(on_release=_view_legendary_extra)

    def _view_home():
        _clear()
        row = BoxLayout(orientation="vertical", spacing=6, size_hint_y=None)
        row.height = dp(3 * 40 + 12)
        b1 = GoldButton(text="Armas", size_hint=(1, None), height=dp(40))
        b2 = GoldButton(text="Grimorios", size_hint=(1, None), height=dp(40))
        b3 = GoldButton(text="Equipables", size_hint=(1, None), height=dp(40))
        b1.bind(on_release=lambda *_: _view_items("arma"))
        b2.bind(on_release=lambda *_: _view_items("grimorio"))
        b3.bind(on_release=lambda *_: _view_equipables())
        row.add_widget(b1)
        row.add_widget(b2)
        row.add_widget(b3)
        content.add_widget(row)

    def _view_equipables():
        _clear()
        top = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40))
        btn_back = GoldButton(text="Volver", size_hint=(1, None), height=dp(40))
        btn_close = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
        btn_back.bind(on_release=lambda *_: _view_home())
        btn_close.bind(on_release=lambda *_: self.remove_widget(panel))
        top.add_widget(btn_back)
        top.add_widget(btn_close)
        content.add_widget(top)

        items = _inventory_by_type("equipable")
        if not items:
            content.add_widget(
                Label(
                    text="No hay equipables disponibles.",
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                )
            )
            return

        sv = ScrollView(size_hint=(1, 1))
        lst = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=2)
        lst.bind(minimum_height=lst.setter("height"))
        for item in items:
            btn = GoldButton(
                text=str(item.get("nombre", "Equipable")),
                size_hint_y=None,
                height=dp(40),
            )
            btn.bind(on_release=lambda _inst, it=item: _view_equipable_enchantments(it))
            lst.add_widget(btn)
        sv.add_widget(lst)
        content.add_widget(sv)

    def _view_equipable_enchantments(item):
        _clear()
        top = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40))
        btn_back = GoldButton(text="Volver", size_hint=(1, None), height=dp(40))
        btn_close = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
        btn_back.bind(on_release=lambda *_: _view_equipables())
        btn_close.bind(on_release=lambda *_: self.remove_widget(panel))
        top.add_widget(btn_back)
        top.add_widget(btn_close)
        content.add_widget(top)

        content.add_widget(
            Label(
                text=str(item.get("nombre", "Equipable")),
                color=(1, 0.84, 0, 1),
                font_name="MonBold",
                size_hint_y=None,
                height=dp(32),
            )
        )

        enchantments = self._available_equipable_enchantments_for_item(item)
        if not enchantments:
            content.add_widget(
                Label(
                    text="No hay encantamientos disponibles para este equipable.",
                    color=(1, 1, 1, 1),
                    font_name="MonSemiBold",
                )
            )
            return

        sv = ScrollView(size_hint=(1, 1))
        lst = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=2)
        lst.bind(minimum_height=lst.setter("height"))
        sv.add_widget(lst)
        content.add_widget(sv)

        for enc in enchantments:
            btn = GoldButton(
                text=enc["nombre"],
                size_hint_y=None,
                height=dp(40),
            )
            lst.add_widget(btn)
            desc = Label(
                text=enc.get("descripcion", ""),
                color=(1, 1, 1, 1),
                font_name="MonSemiBold",
                halign="left",
                valign="top",
                size_hint_y=None,
                text_size=(dp(360), None),
            )
            desc.texture_update()
            desc.height = max(dp(24), desc.texture_size[1])
            lst.add_widget(desc)

            def _confirm_apply_enc(_instance, equipable=item, enc_name=enc["nombre"]):
                box = BoxLayout(orientation="vertical", spacing=6, padding=8)
                box.add_widget(
                    Label(
                        text=f"¿Aplicar este encantamiento?\n\n{enc_name}",
                        color=(1, 1, 1, 1),
                        font_name="MonBold",
                    )
                )
                row = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=dp(40))
                b_ok = GoldButton(text="Aplicar", size_hint=(1, None), height=dp(40))
                b_no = GoldButton(text="Cancelar", size_hint=(1, None), height=dp(40))
                row.add_widget(b_ok)
                row.add_widget(b_no)
                box.add_widget(row)
                popup = Popup(
                    title="Confirmación",
                    content=box,
                    size_hint=(None, None),
                    size=(dp(360), dp(220)),
                )

                def _do_apply_enc(*__):
                    try:
                        equipable.setdefault("encantamientos_aplicados", [])
                        if enc_name not in equipable["encantamientos_aplicados"]:
                            equipable["encantamientos_aplicados"].append(enc_name)
                        equipable.setdefault("encantamientos", [])
                        if enc_name not in equipable["encantamientos"]:
                            equipable["encantamientos"].append(enc_name)
                        self._write_autosave()
                    finally:
                        popup.dismiss()
                    _view_equipable_enchantments(equipable)

                b_ok.bind(on_release=_do_apply_enc)
                b_no.bind(on_release=lambda *_: popup.dismiss())
                popup.open()

            btn.bind(on_release=_confirm_apply_enc)

    btn_bottom = GoldButton(text="Cerrar", size_hint=(1, None), height=dp(40))
    btn_bottom.bind(on_release=lambda *_: self.remove_widget(panel))
    panel.add_widget(btn_bottom)
    self.add_widget(panel)
    self._upgrade_panel = panel
    _view_home()


try:
    MainScreen._open_upgrade_window_old = _ms_open_upgrade_window_old
except Exception:
    pass
