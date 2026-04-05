from kivy.metrics import dp
from kivy.metrics import sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.utils import get_color_from_hex
from widgets.visual_widgets import GoldButton, RoundedBlock


COLOR_BG = get_color_from_hex("#4f6d7a")
COLOR_TEXT = get_color_from_hex("#f3f4f6")
FONT_NAME = "MonBold"
FONT_SCALE = 0.8


class DungeonCraftSheet(BoxLayout):
    def __init__(self, character=None, **kwargs):
        super().__init__(**kwargs)
        self.character = character
        self.size_hint = (1, 1)
        self.orientation = "vertical"
        self.padding = dp(6)
        self.spacing = dp(4)

        # Estado persistente de la hoja para popups/ventanas secundarias
        self.sheet_state = {
            "equipped_items": [],
            "selected_subelements": [],
            "selected_subclass": "",
            "spells_confirmed": False,
            "class_value": "",
        }

        self.build_layout()

    def _red_block(self, content_widget, size_hint_x=1, height=dp(32)):
        block = RoundedBlock(
            bg_color=COLOR_BG,
            size_hint_x=size_hint_x,
            size_hint_y=None,
            height=height,
            padding=dp(1),
        )
        block.add_widget(content_widget)
        return block

    def _styled_input(self, text="", hint="", numeric=False):
        ti = TextInput(
            text=text,
            hint_text=hint,
            multiline=False,
            input_filter="int" if numeric else None,
            font_name=FONT_NAME,
            foreground_color=COLOR_TEXT,
            background_color=(0, 0, 0, 0),
            cursor_color=COLOR_TEXT,
            halign="center",
        )
        ti.font_size = sp(13)
        return ti

    def _styled_label(self, text):
        lbl = Label(text=text, font_name=FONT_NAME, color=COLOR_TEXT)
        lbl.font_size = sp(12)
        lbl.halign = "center"
        lbl.valign = "middle"
        lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        return lbl

    def build_row1(self):
        row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(32),
            spacing=dp(4),
        )
        row.add_widget(self._red_block(self._styled_label("A.C.")))
        self.ac_input = self._styled_input(text="0", numeric=True)
        row.add_widget(self._red_block(self.ac_input))
        row.add_widget(self._red_block(self._styled_label("HP")))
        self.hp_input = self._styled_input(text="0", numeric=True)
        row.add_widget(self._red_block(self.hp_input))
        return row

    def build_row2(self):
        row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(32),
            spacing=dp(4),
        )
        row.add_widget(self._red_block(self._styled_label("Vel")))
        self.vel_input = self._styled_input(text="0", numeric=True)
        row.add_widget(self._red_block(self.vel_input))
        row.add_widget(self._red_block(self._styled_label("Ini")))
        self.ini_input = self._styled_input(text="0", numeric=True)
        row.add_widget(self._red_block(self.ini_input))
        return row

    def build_row3(self):
        row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(32),
            spacing=dp(4),
        )
        row.add_widget(self._red_block(self._styled_label("Lvl")))
        self.lvl_input = self._styled_input(text="1", numeric=True)
        row.add_widget(self._red_block(self.lvl_input))
        self.tag_input = self._styled_input(hint="Ej. Fue")
        self.tag_input.bind(text=lambda inst, value: setattr(inst, "text", value[:3]))
        row.add_widget(self._red_block(self.tag_input))

        self.attr_input = self._styled_input(numeric=True)
        row.add_widget(self._red_block(self.attr_input))
        return row

    def build_row4(self):
        row = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            height=dp(96),
            spacing=dp(4),
        )
        self.btn_arma = GoldButton(text="Arma", font_name="MonBold")
        self.btn_hechizos = GoldButton(text="Hechizos", font_name="MonBold")
        self.btn_arma.height = dp(28)
        self.btn_hechizos.height = dp(28)
        self.btn_habilidades = GoldButton(text="Habilidades", font_name="MonBold")
        self.btn_habilidades.height = dp(28)
        row.add_widget(self.btn_arma)
        row.add_widget(self.btn_hechizos)
        row.add_widget(self.btn_habilidades)
        return row

    def build_layout(self):
        self.row1 = self.build_row1()
        self.row2 = self.build_row2()
        self.row3 = self.build_row3()
        self.row4 = self.build_row4()
        self.add_widget(self.row1)
        self.add_widget(self.row2)
        self.add_widget(self.row3)
        self.add_widget(self.row4)

    def get_level_value(self):
        try:
            return int(self.lvl_input.text or 1)
        except Exception:
            return 1

    def get_class_value(self):
        return str(self.sheet_state.get("class_value", "") or "").strip()

    def set_class_value(self, value):
        self.sheet_state["class_value"] = str(value or "").strip()

    def get_state(self):
        return {
            "equipped_items": list(self.sheet_state.get("equipped_items", [])),
            "selected_subelements": list(
                self.sheet_state.get("selected_subelements", [])
            ),
            "selected_subclass": str(self.sheet_state.get("selected_subclass", "")),
            "spells_confirmed": bool(self.sheet_state.get("spells_confirmed", False)),
            "class_value": str(self.sheet_state.get("class_value", "")),
        }

    def set_state(self, state):
        if not isinstance(state, dict):
            return
        self.sheet_state["equipped_items"] = list(state.get("equipped_items", []))
        self.sheet_state["selected_subelements"] = list(
            state.get("selected_subelements", [])
        )
        self.sheet_state["selected_subclass"] = str(state.get("selected_subclass", ""))
        self.sheet_state["spells_confirmed"] = bool(
            state.get("spells_confirmed", False)
        )
        self.sheet_state["class_value"] = str(state.get("class_value", ""))
