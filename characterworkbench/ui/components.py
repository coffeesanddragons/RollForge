from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.graphics import Color, Rectangle, RoundedRectangle, Line
from kivy.properties import StringProperty
from widgets.visual_widgets import SoundButton as Button
from kivy.properties import NumericProperty
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.dropdown import DropDown
from kivy.uix.spinner import Spinner
from kivy.uix.image import Image
from characterworkbench.ui.ui_widgets import MontserratLabel
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.anchorlayout import AnchorLayout
from kivy.metrics import dp
from widgets.visual_widgets import StyledPopup as Popup
from functools import partial
from kivy.properties import ObjectProperty
from kivy.uix.widget import Widget
from functools import partial
from kivy.app import App
import os
import json
from characterworkbench.ui.utils import resource_path
from characterworkbench.ui.utils import data_path, saves_path
from widgets.inventory_sprites import map_icon
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior

# Antes: from ui.components import ColoredBox  # Ã¢ÂÅ’ circular
from characterworkbench.ui.ui_widgets import ColoredBox
from kivy.utils import get_color_from_hex

GREEN_UI = get_color_from_hex("#4F6D7A")  # Azul grisaseo UI
GRAY_LOCKED = get_color_from_hex("#7A2B3D")  # Rojo tenue para botones bloqueados

BUTTON_COLOR_ACTIVE = get_color_from_hex("#5A1E2F")  # Rojo activo
BUTTON_COLOR_LOCKED = get_color_from_hex("#7A2B3D")  # Rojo bloqueado

DATA_DIR = data_path("data")
CW_ASSET = lambda name: resource_path(os.path.join("assets", "images", name))
CW_SAVES_DIR = saves_path()

TITLE_BG = (75 / 255, 85 / 255, 99 / 255, 1)
SCROLL_BG = (79 / 255, 109 / 255, 122 / 255, 1)
BUTTON_RED = (90 / 255, 30 / 255, 47 / 255, 1)


class LabeledInput(BoxLayout):

    def __init__(self, label_text="", input_filter=None, **kwargs):
        super().__init__(**kwargs)
        self.orientation = "horizontal"
        self.size_hint_y = None
        self.height = dp(45)
        self.spacing = 6

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ LABEL BOX Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        label_box = BoxLayout(size_hint_x=0.35)

        with label_box.canvas.before:
            Color(*TITLE_BG)  # azul grisaseo
            self.label_rect = RoundedRectangle(radius=[dp(6)])

        label_box.bind(size=self._update_label_rect, pos=self._update_label_rect)

        label = Label(
            text=label_text,
            color=(1, 1, 1, 1),
            font_name="MonBold",
            font_size="16sp",
        )  # texto blanco

        label_box.add_widget(label)

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ INPUT BOX Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        input_box = BoxLayout()

        with input_box.canvas.before:
            Color(0.2, 0.2, 0.2, 1)  # gris oscuro agradable
            self.input_rect = RoundedRectangle(radius=[dp(6)])

        input_box.bind(size=self._update_input_rect, pos=self._update_input_rect)

        self.input = TextInput(
            multiline=False,
            background_color=(0, 0, 0, 0),  # quitamos blanco
            foreground_color=(1, 1, 1, 1),  # texto blanco
            cursor_color=(0.95, 0.96, 0.97, 1),
            input_filter=input_filter,
        )

        input_box.add_widget(self.input)

        self.add_widget(label_box)
        self.add_widget(input_box)
        self.input.write_tab = False

    def _update_label_rect(self, instance, value):
        self.label_rect.size = instance.size
        self.label_rect.pos = instance.pos

    def _update_input_rect(self, instance, value):
        self.input_rect.size = instance.size
        self.input_rect.pos = instance.pos

    def get_text(self):
        return self.input.text


class DoubleNumberInput(BoxLayout):
    def __init__(self, label1, label2, **kwargs):
        super().__init__(**kwargs)
        self.orientation = "horizontal"
        self.size_hint_y = None
        self.height = dp(45)
        self.spacing = 8

        self.input1 = LabeledInput(label1, input_filter="int")
        self.input2 = LabeledInput(label2, input_filter="int")

        self.add_widget(self.input1)
        self.add_widget(self.input2)


class XPRow(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(
            orientation="horizontal",
            spacing=6,
            size_hint_y=None,
            height=dp(42),
            **kwargs,
        )

        # label XP actual
        self.xp_label = Label(text="XP 0 / 300", size_hint_x=0.45, font_size="16sp")

        # input para aÃƒÂ±adir XP
        self.input_xp = TextInput(
            hint_text="+XP",
            multiline=False,
            input_filter="int",
            size_hint_x=0.25,
        )

        # botÃƒÂ³n aÃƒÂ±adir XP
        self.btn_add = Button(text="+Lvl", size_hint_x=0.15)

        self.add_widget(self.xp_label)
        self.add_widget(self.input_xp)
        self.add_widget(self.btn_add)

        # callback externo
        self._callback = None

        # evento del botÃƒÂ³n
        self.btn_add.bind(on_release=self._on_add_pressed)

    # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
    # API PÃƒÅ¡BLICA DEL WIDGET
    # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬

    def set_values(self, xp, xp_necesaria):
        """Actualizar texto XP"""
        self.xp_label.text = f"XP {xp} / {xp_necesaria}"

    def bind_on_add(self, callback):
        """Permite a MainScreen escuchar el botÃƒÂ³n"""
        self._callback = callback

    # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬

    def _on_add_pressed(self, *args):
        if not self._callback:
            return

        if not self.input_xp.text:
            return

        amount = int(self.input_xp.text)
        self.input_xp.text = ""

        self._callback(amount)


class PotencyLevelRow(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(30),
            spacing=6,
            **kwargs,
        )

        # Label nivel
        self.level_label = Label(text="Nivel 1", size_hint_x=0.25, font_size="16sp")

        # Input de XP a aÃƒÂ±adir
        self.xp_input = TextInput(
            text="0", multiline=False, input_filter="int", size_hint_x=0.2
        )

        # Texto XP actual
        self.xp_label = Label(text="0 / 300 XP", size_hint_x=0.35, font_size="16sp")

        # BotÃƒÂ³n subir nivel
        self.level_button = Button(text="+Lvl", size_hint_x=0.2)
        self.level_button.bind(on_release=self._on_level_button_pressed)

        self.add_widget(self.level_label)
        self.add_widget(self.xp_input)
        self.add_widget(self.xp_label)
        self.add_widget(self.level_button)

    # -------------------------------------------------
    # MÃƒâ€°TODOS QUE MAINSCREEN ESPERA
    # -------------------------------------------------

    def set_level(self, nivel):
        self.level_label.text = f"Nivel {nivel}"

    def set_xp(self, xp_actual, xp_necesaria):
        self.xp_label.text = f"{xp_actual} / {xp_necesaria} XP"

    def get_xp_input(self):
        try:
            value = int(self.xp_input.text)
            self.xp_input.text = "0"
            return value
        except:
            return None

    def _on_level_button_pressed(self, instance):

        # Si la pantalla conectÃƒÂ³ una funciÃƒÂ³n Ã¢â€ â€™ llamarla
        if hasattr(self, "on_level_up") and self.on_level_up:
            self.on_level_up()


class FixedValueField(BoxLayout):
    def __init__(self, label_text, value, **kwargs):
        super().__init__(**kwargs)
        self.orientation = "horizontal"
        self.size_hint_y = None
        self.height = dp(42)

        field = LabeledInput(label_text)
        field.input.text = str(value)
        field.input.readonly = True

        self.add_widget(field)


class AttributeControl(BoxLayout):
    def __init__(self, label_text, **kwargs):
        super().__init__(**kwargs)
        self.points_provider = None
        self.value = 0
        self.base_value = 0
        self.orientation = "horizontal"
        self.spacing = 6
        self.size_hint_y = None
        self.height = dp(40)

        label = Label(text=label_text, size_hint_x=0.25, font_size="16sp")

        self.btn_minus = Button(
            text="-", size_hint_x=0.2, background_color=BUTTON_COLOR_ACTIVE
        )
        self.btn_minus.bind(on_release=self.decrease)

        self.value_label = Label(text="0", size_hint_x=0.3, font_size="16sp")

        self.btn_plus = Button(
            text="+", size_hint_x=0.2, background_color=BUTTON_COLOR_ACTIVE
        )
        self.btn_plus.bind(on_release=self.increase)

        self.add_widget(label)
        self.add_widget(self.btn_minus)
        self.add_widget(self.value_label)
        self.add_widget(self.btn_plus)
        self.racial_class_bonus = 0
        self.base_cap = 6

    def get_current_cap(self):
        return max(0, self.base_cap)

    def set_points_provider(self, provider):
        self.points_provider = provider

    def lock_base_value(self):
        """Se llama cuando se presiona 'Establecer'"""
        self.base_value = self.value
        self.update_buttons()

    def update_buttons(self):
        """Actualiza visual y funcionalidad de los botones"""
        if not self.points_provider:
            return
        # "-" bloqueado si valor es base
        self.btn_minus.disabled = (
            self.points_provider.locked and self.value <= self.base_value
        )
        self.btn_minus.background_color = (
            BUTTON_COLOR_LOCKED if self.btn_minus.disabled else BUTTON_COLOR_ACTIVE
        )

        # "+" bloqueado si no hay puntos disponibles y estamos bloqueados
        self.btn_plus.disabled = (
            self.points_provider.locked and self.points_provider._available_points <= 0
        )
        self.btn_plus.background_color = (
            BUTTON_COLOR_LOCKED if self.btn_plus.disabled else BUTTON_COLOR_ACTIVE
        )

    def increase(self, instance):

        # Ã°Å¸Å¸Â¢ FASE CREACIÃƒâ€œN (antes de bloquear)
        if not self.points_provider.locked:
            if self.value >= self.get_current_cap():
                return
            self.value += 1
            self.update_total_display()
            self.update_buttons()
            if hasattr(self, "on_change_callback") and self.on_change_callback:
                self.on_change_callback()
            return

        # Ã°Å¸â€Âµ FASE PROGRESIÃƒâ€œN (nivel)
        if self.points_provider._available_points <= 0:
            return

        self.points_provider._available_points -= 1
        self.points_provider.update_label()

        self.value += 1
        self.update_total_display()
        self.update_buttons()

        if hasattr(self, "on_change_callback") and self.on_change_callback:
            self.on_change_callback()

    def decrease(self, instance):

        # Ã°Å¸â€â€™ Nunca bajar del valor base si estÃƒ¡ bloqueado
        if self.points_provider.locked and self.value <= self.base_value:
            return

        if self.value <= 0:
            return

        # Ã°Å¸Å¸Â¢ FASE CREACIÃƒâ€œN
        if not self.points_provider.locked:
            self.value -= 1
            self.update_total_display()
            self.update_buttons()
            if hasattr(self, "on_change_callback") and self.on_change_callback:
                self.on_change_callback()
            return

        # Ã°Å¸â€Âµ FASE PROGRESIÃƒâ€œN Ã¢â€ â€™ devolver punto
        self.value -= 1
        self.points_provider._available_points += 1
        self.points_provider.update_label()

        self.update_total_display()
        self.update_buttons()

        if hasattr(self, "on_change_callback") and self.on_change_callback:
            self.on_change_callback()

    # =========================================================
    # Recibir bonus de raza/clase
    # =========================================================
    def add_racial_or_class_bonus(self, cantidad):
        self.racial_class_bonus += cantidad
        self.update_total_display()

    def reset_racial_class_bonus(self):
        self.racial_class_bonus = 0
        self.update_total_display()

    # =========================================================
    # Ã°Å¸â€Â¢ CALCULAR TOTAL MOSTRADO
    # =========================================================
    def update_total_display(self):
        total = self.value + self.racial_class_bonus
        self.value_label.text = str(total)


class AttributesBlock(BoxLayout):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.orientation = "vertical"
        self.spacing = 8
        self.size_hint_y = 1

        self.on_change_callback = None  # Nuevo callback para stats derivados

        # ===== SISTEMA DE ATRIBUTOS =====
        self.available_points = 0
        self.attributes_locked = False

        self.attribute_values = {
            "Fue": 0,
            "Des": 0,
            "Con": 0,
            "Int": 0,
            "Sab": 0,
            "Car": 0,
        }

        # =====================================================
        # FILA SUPERIOR Ã¢â‚¬â€ PUNTOS DISPONIBLES
        # =====================================================
        self.points_row = PointsRow()
        self.points_row.on_lock_toggle = self.on_lock_toggle
        self.points_row.attributes_block = self
        self.points_row.size_hint_y = None
        self.points_row.height = dp(45)
        self.points_row.update_label()
        self.add_widget(self.points_row)

        # Lista de filas de atributos (para poder bloquearlas)
        self.attribute_rows = []

        # =====================================================
        # GRID DE ATRIBUTOS (2 COLUMNAS)
        # =====================================================
        grid = GridLayout(cols=2, spacing=6, size_hint_y=1)

        # Crear controles de atributo
        self.controls = {
            "Fue": AttributeControl("Fue"),
            "Des": AttributeControl("Des"),
            "Con": AttributeControl("Con"),
            "Int": AttributeControl("Int"),
            "Sab": AttributeControl("Sab"),
            "Car": AttributeControl("Car"),
        }

        # AÃƒÂ±adir al grid y registrar cada control como "fila"
        for control in self.controls.values():
            grid.add_widget(control)
            self.attribute_rows.append(control)  # Ã¢Å“â€¦ AquÃƒÂ­ guardamos cada fila

        self.add_widget(grid)

        for control in self.controls.values():
            control.set_points_provider(self.points_row)
            control.on_change_callback = self.notify_attribute_change

        # =====================================================
        # CONECTAR ATRIBUTOS CON LOS PUNTOS
        # =====================================================
        for control in self.controls.values():
            control.set_points_provider(self.points_row)

        self.points_row.update_label()

    # =========================================================
    # Ã°Å¸Å’Å¸ APLICAR BONUS DE RAZA / CLASE (NUEVO SISTEMA)
    # =========================================================
    def apply_race_and_class_bonus(self, bonus_data):

        if not bonus_data:
            return

        # BONUS FIJO
        for atributo, cantidad in bonus_data["fixed"].items():
            if atributo in self.controls:
                control = self.controls[atributo]
                control.racial_class_bonus += cantidad
                control.update_total_display()

        # BONUS OPCIONAL
        if bonus_data["optional"]:
            atributo = bonus_data["optional"]
            puntos = bonus_data["optional_points"]

            if atributo in self.controls:
                control = self.controls[atributo]
                control.racial_class_bonus += puntos
                control.update_total_display()

    # =====================================================
    # APLICAR BONUS DE RAZA / OFICIO
    # =====================================================
    def apply_race_bonus(self, bonus_data):

        if not bonus_data:
            return

        # Ã°Å¸Å¸Â¢ BONUS FIJOS
        for atributo, puntos in bonus_data["fixed"].items():
            if atributo in self.controls:
                control = self.controls[atributo]
                control.value += puntos
                control.value_label.text = str(control.value)

        # Ã°Å¸Å¸¡ BONUS OPCIONAL (auto-elegido por ahora)
        if bonus_data["optional"]:
            attr = bonus_data["optional"]
            puntos = bonus_data["optional_points"]

            if attr in self.controls:
                control = self.controls[attr]
                control.value += puntos
                control.value_label.text = str(control.value)

    def add_level_points(self, amount):
        # puntos ganados al subir nivel SIEMPRE se pueden usar
        self.available_points += amount
        self.points_row.update_label()

    def on_lock_toggle(self, locked):
        for row in self.attribute_rows:
            if hasattr(row, "set_locked"):
                row.set_locked(locked)

    def add_level_points(self, amount):
        # puntos ganados al subir nivel SIEMPRE se pueden usar
        self.available_points += amount
        self.points_row.update_label()

    def lock_attributes(self):
        for row in self.attribute_rows:
            if hasattr(row, "lock_base_value"):
                row.lock_base_value()

    def notify_attribute_change(self):
        if self.on_change_callback:
            self.on_change_callback()

    # =====================================================
    # Obtener valor de un atributo
    # =====================================================
    def get_value(self, attr_name):
        control = self.controls.get(attr_name)
        if control:
            return control.value
        return 0

    def get_total_value(self, attr_name):
        control = self.controls.get(attr_name)
        if control:
            return int(control.value) + int(control.racial_class_bonus)
        return 0

    def set_values(self, Fue, Des, Con, Int, Sab, Car):

        values = {
            "Fue": Fue,
            "Des": Des,
            "Con": Con,
            "Int": Int,
            "Sab": Sab,
            "Car": Car,
        }

        for attr, val in values.items():
            if attr in self.controls:
                control = self.controls[attr]
                control.value = val
                control.base_value = val
                control.update_total_display()
                control.update_buttons()


class SectionTitle(BoxLayout):
    def __init__(self, text, **kwargs):
        super().__init__(**kwargs)
        self.size_hint_y = None
        self.height = dp(40)

        # Un solo rectángulo redondeado y bien ligado a pos/size
        with self.canvas.before:
            self.shadow_color = Color(0, 0, 0, 0.22)
            self.shadow = RoundedRectangle(radius=[dp(12)])
            self.bg_color = Color(0.30, 0.20, 0.18, 0.90)
            self.bg = RoundedRectangle(radius=[dp(12)])
            self.glow_color = Color(1.0, 0.94, 0.86, 0.05)
            self.glow = RoundedRectangle(radius=[dp(10)])
        with self.canvas.after:
            self.border_color = Color(0.90, 0.76, 0.62, 0.18)
            self.border = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(12)))
        self.bind(size=self._update_bg, pos=self._update_bg)

        label = Label(
            text=text,
            color=(0.98, 0.93, 0.86, 1),
            font_name="MonExtraBold",
            bold=True,
            font_size="18sp",
        )

        self.add_widget(label)

    def _update_bg(self, *args):
        x, y = self.pos
        w, h = self.size
        self.shadow.pos = (x, y - dp(1))
        self.shadow.size = (w, h)
        self.bg.size = (w, h)
        self.bg.pos = (x, y)
        self.glow.pos = (x + dp(4), y + h * 0.55)
        self.glow.size = (max(0, w - dp(8)), max(0, h * 0.18))
        self.border.rounded_rectangle = (x, y, w, h, dp(12))


class PointsRow(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.spacing = 6
        self.attributes_block = None
        self._available_points = 0
        self.attributes = []
        self.racial_class_bonus = {}
        self.creation_locked = False

        # Widgets
        self.title = Label(text="Puntos disponibles", size_hint_x=0.5)
        self.counter = Label(text="0", size_hint_x=0.2)
        self.lock_button = Button(
            text="Establecer", size_hint_x=0.4, background_color=GREEN_UI
        )
        self.add_widget(self.title)
        self.add_widget(self.counter)
        self.add_widget(self.lock_button)

        self.lock_button.bind(on_release=self.establecer)

        # Estado
        self.creation_locked = False

    @property
    def locked(self):
        return self.creation_locked

    def add_points(self, amount):
        self._available_points += amount
        self.update_label()
        # Si se agregan puntos por nivel, permite gastar en atributos
        if amount > 0:
            for row in self.attributes_block.attribute_rows:
                if hasattr(row, "update_buttons"):
                    row.update_buttons()

    def reset_racial_and_class_points(self):
        # Diccionario donde guardamos bonus raciales/de oficio
        if hasattr(self, "racial_class_bonus"):
            self.racial_class_bonus.clear()
        else:
            self.racial_class_bonus = {}

    def spend_point(self):
        if self._available_points <= 0:
            return False
        self._available_points -= 1
        self.update_label()
        # Actualizar botones
        for row in self.attributes_block.attribute_rows:
            if hasattr(row, "update_buttons"):
                row.update_buttons()
        return True

    def refund_point(self):
        self._available_points += 1
        self.update_label()
        for row in self.attributes_block.attribute_rows:
            if hasattr(row, "update_buttons"):
                row.update_buttons()

    def update_label(self):
        self.counter.text = str(self._available_points)

    def establecer(self, instance):
        """Se llama al presionar 'Establecer' durante la creaciÃƒÂ³n"""
        self.creation_locked = True
        self.lock_button.text = "Establecido"
        self.lock_button.background_color = GREEN_UI  # color verde sÃƒÂ³lido

        # Bloquear atributos de creaciÃƒÂ³n
        for row in self.attributes_block.attribute_rows:
            if hasattr(row, "lock_base_value"):
                row.lock_base_value()

    # =========================================================
    # AÃƒÂ±adir bonus externo (raza/clase)
    # =========================================================
    def add_racial_or_class_points(self, atributo, cantidad):
        if atributo not in self.attribute_widgets:
            return

        attr_widget = self.attribute_widgets[atributo]
        attr_widget.racial_class_bonus += cantidad

    # =========================================================
    # Recalcular todos los totales visibles
    # =========================================================
    def recalculate_totals(self):
        """
        Ya no recalcula widgets directamente.
        Solo notifica al AttributesBlock que los atributos cambiaron.
        """
        if self.attributes_block:
            self.attributes_block.notify_attribute_change()


class CharacterButton(BoxLayout):
    """BotÃƒÂ³n grande reutilizable tipo DarkButton para acciones de personaje"""

    def __init__(self, text, callback=None, **kwargs):
        super().__init__(**kwargs)

        self.size_hint_y = None
        self.height = dp(30)

        self.btn = Button(
            text=text,
            background_color=BUTTON_RED,
            color=(1, 1, 1, 1),
            bold=True,
        )

        if callback:
            self.btn.bind(on_press=lambda instance: self.on_slot_pressed(instance), on_release=callback)

        self.add_widget(self.btn)


class InfoBox(BoxLayout):
    """Panel simple de información para inventario y popups relacionados."""

    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", spacing=dp(6), padding=dp(6), **kwargs)
        self.size_hint_y = None
        if not getattr(self, "height", None):
            self.height = dp(160)
        self.parent_screen = None

        with self.canvas.before:
            self.shadow_color = Color(0, 0, 0, 0.18)
            self.shadow_rect = RoundedRectangle(radius=[dp(10)])
            self.fill_color = Color(0.18, 0.14, 0.14, 0.86)
            self.fill_rect = RoundedRectangle(radius=[dp(10)])
            self.glow_color = Color(0.98, 0.84, 0.70, 0.04)
            self.glow_rect = RoundedRectangle(radius=[dp(8)])
        with self.canvas.after:
            self.border_color = Color(0.88, 0.74, 0.60, 0.16)
            self.border_line = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(10)))
        self.bind(pos=self._update_bg, size=self._update_bg)

        self.title = Label(
            text="Información",
            size_hint_y=None,
            height=dp(28),
            color=(0.98, 0.93, 0.86, 1),
            font_name="MonBold",
            font_size="16sp",
            halign="left",
            valign="middle",
        )
        self.title.bind(size=lambda inst, val: setattr(inst, "text_size", val))

        self.body = Label(
            text="",
            color=(0.94, 0.90, 0.84, 1),
            font_name="MonSemiBold",
            halign="left",
            valign="top",
            markup=True,
            size_hint_y=None,
        )
        self.body.bind(
            texture_size=lambda inst, val: setattr(inst, "height", max(dp(24), val[1])),
            size=lambda inst, val: setattr(inst, "text_size", (val[0], None)),
        )

        self.scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        self.scroll.add_widget(self.body)

        self.add_widget(self.title)
        self.add_widget(self.scroll)

    def _update_bg(self, *_args):
        x, y = self.pos
        w, h = self.size
        self.shadow_rect.pos = (x, y - dp(2))
        self.shadow_rect.size = (w, h + dp(2))
        self.fill_rect.pos = (x, y)
        self.fill_rect.size = (w, h)
        self.glow_rect.pos = (x + dp(3), y + dp(3))
        self.glow_rect.size = (max(0, w - dp(6)), max(0, h - dp(6)))
        self.border_line.rounded_rectangle = (x, y, w, h, dp(10))

    def set_text(self, text):
        self.body.text = str(text or "")

    def clear(self):
        self.body.text = ""


class InventoryTitle(BoxLayout):
    """Título del inventario o mochila"""

    def __init__(self, text="Inventario", **kwargs):
        super().__init__(**kwargs)
        self.size_hint_y = None
        self.height = dp(46)
        self.padding = [dp(6), dp(4), dp(6), dp(4)]

        with self.canvas.before:
            self.shadow_color = Color(0, 0, 0, 0.24)
            self.shadow_rect = RoundedRectangle(radius=[dp(14)])
            self.fill_color = Color(0.24, 0.16, 0.15, 0.88)
            self.bg = RoundedRectangle(radius=[dp(14)])
            self.glow_color = Color(0.96, 0.82, 0.66, 0.08)
            self.glow_rect = RoundedRectangle(radius=[dp(11)])
        with self.canvas.after:
            self.border_color = Color(0.92, 0.78, 0.62, 0.22)
            self.border_line = Line(width=1.1, rounded_rectangle=(0, 0, 0, 0, dp(14)))
        self.bind(pos=self._update_bg, size=self._update_bg)

        label = Label(
            text=text,
            color=(0.98, 0.93, 0.86, 1),
            font_name="MonExtraBold",
            bold=True,
            font_size="18sp",
        )
        self.add_widget(label)

    def _update_bg(self, *args):
        x, y = self.pos
        w, h = self.size
        self.shadow_rect.pos = (x, y - dp(3))
        self.shadow_rect.size = (w, h + dp(3))
        self.bg.pos = (x, y)
        self.bg.size = (w, h)
        self.glow_rect.pos = (x + dp(3), y + h * 0.48)
        self.glow_rect.size = (max(0, w - dp(6)), max(0, h * 0.34))
        self.border_line.rounded_rectangle = (x, y, w, h, dp(14))


class InventoryInputRow(BoxLayout):
    """Fila con campo editable y autocompletado de armas/grimorios."""

    def __init__(
        self, inventory_slots, armas_list, grimorios_list, propiedades_list, **kwargs
    ):
        super().__init__(**kwargs)
        self.orientation = "horizontal"
        self.spacing = 6
        self.size_hint_y = None
        self.height = dp(42)
        self.padding = [0, dp(2), 0, dp(2)]

        self.inventory_slots = inventory_slots
        self._autocomplete_guard = False
        self._known_objects = sorted(
            {str(x).strip() for x in (armas_list + grimorios_list) if str(x).strip()},
            key=lambda x: x.lower(),
        )

        self.input_wrap = BoxLayout()
        with self.input_wrap.canvas.before:
            self.input_shadow_color = Color(0, 0, 0, 0.18)
            self.input_shadow_rect = RoundedRectangle(radius=[dp(10)])
            self.input_fill_color = Color(0.88, 0.80, 0.68, 0.92)
            self.input_fill_rect = RoundedRectangle(radius=[dp(10)])
            self.input_glow_color = Color(1.0, 0.96, 0.88, 0.08)
            self.input_glow_rect = RoundedRectangle(radius=[dp(8)])
        with self.input_wrap.canvas.after:
            self.input_border_color = Color(0.62, 0.46, 0.32, 0.22)
            self.input_border_line = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(10)))
        self.input_wrap.bind(pos=self._update_input_wrap, size=self._update_input_wrap)

        self.text_input = TextInput(
            multiline=False,
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            foreground_color=(0.20, 0.14, 0.12, 1),
            hint_text="Nombre del objeto",
            hint_text_color=(0.42, 0.32, 0.26, 0.9),
            cursor_color=(0.35, 0.22, 0.18, 1),
            font_name="MonBold",
            padding=[dp(12), dp(10), dp(8), dp(8)],
        )
        self.text_input.bind(text=self._autocomplete_inventory_name)
        self.text_input.bind(on_text_validate=self.forward_add)
        self.input_wrap.add_widget(self.text_input)
        self.add_widget(self.input_wrap)

        self.add_btn = Button(
            text="+ Añadir",
            size_hint_x=0.25,
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0),
            color=(1, 1, 1, 1),
            bold=True,
            font_name="MonSemiBold",
        )
        with self.add_btn.canvas.before:
            self.add_btn_shadow_color = Color(0, 0, 0, 0.20)
            self.add_btn_shadow = RoundedRectangle(radius=[dp(10)])
            self.add_btn_fill_color = Color(0.24, 0.42, 0.29, 0.96)
            self.add_btn_fill = RoundedRectangle(radius=[dp(10)])
            self.add_btn_glow_color = Color(0.82, 0.98, 0.88, 0.12)
            self.add_btn_glow = RoundedRectangle(radius=[dp(8)])
        with self.add_btn.canvas.after:
            self.add_btn_border_color = Color(0.84, 0.96, 0.88, 0.20)
            self.add_btn_border = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(10)))
        self.add_btn.bind(
            pos=lambda *_: self._update_action_button(),
            size=lambda *_: self._update_action_button(),
            state=lambda *_: self._update_action_button(),
        )
        self.add_btn.bind(on_release=self.forward_add)
        self.add_widget(self.add_btn)

        from kivy.metrics import dp as _dp
        from kivy.uix.button import Button as KButton

        _h = _dp(36)
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        icon_path = os.path.join(root_dir, "assets", "images", "bundle.png")
        if os.path.exists(icon_path):
            bundle_btn = KButton(
                text="",
                size_hint=(None, None),
                width=_h,
                height=_h,
                background_normal="",
                background_down="",
                border=(0, 0, 0, 0),
            )
            with bundle_btn.canvas.before:
                bundle_btn._bundle_icon_color = Color(1, 1, 1, 1)
                bundle_btn._bundle_icon_rect = Rectangle(source=icon_path, pos=bundle_btn.pos, size=bundle_btn.size)
            with bundle_btn.canvas.after:
                bundle_btn._bundle_press_color = Color(1, 1, 1, 0)
                bundle_btn._bundle_press_rect = RoundedRectangle(pos=bundle_btn.pos, size=bundle_btn.size, radius=[dp(8)])

            def _update_bundle_btn(*_args):
                bundle_btn._bundle_icon_rect.pos = bundle_btn.pos
                bundle_btn._bundle_icon_rect.size = bundle_btn.size
                bundle_btn._bundle_press_rect.pos = bundle_btn.pos
                bundle_btn._bundle_press_rect.size = bundle_btn.size
                bundle_btn._bundle_press_color.a = 0.10 if bundle_btn.state == "down" else 0.0

            bundle_btn.bind(pos=_update_bundle_btn, size=_update_bundle_btn, state=_update_bundle_btn)
            _update_bundle_btn()
        else:
            bundle_btn = KButton(text="Bundle", size_hint=(None, None), width=_h, height=_h)
        self._bundle_btn = bundle_btn
        try:
            bundle_btn.background_color = (0, 0, 0, 0)
        except Exception:
            pass
        bundle_btn.bind(on_release=self._on_bundle_press)
        self.add_widget(bundle_btn)

    def _update_input_wrap(self, *_args):
        x, y = self.input_wrap.pos
        w, h = self.input_wrap.size
        self.input_shadow_rect.pos = (x, y - dp(2))
        self.input_shadow_rect.size = (w, h + dp(2))
        self.input_fill_rect.pos = (x, y)
        self.input_fill_rect.size = (w, h)
        self.input_glow_rect.pos = (x + dp(3), y + h * 0.52)
        self.input_glow_rect.size = (max(0, w - dp(6)), max(0, h * 0.26))
        self.input_border_line.rounded_rectangle = (x, y, w, h, dp(10))

    def _update_action_button(self):
        btn = self.add_btn
        x, y = btn.pos
        w, h = btn.size
        pressed = getattr(btn, "state", "normal") == "down"
        offset = dp(1.5) if pressed else 0
        self.add_btn_shadow.pos = (x, y - dp(3))
        self.add_btn_shadow.size = (w, h + dp(3))
        self.add_btn_fill.pos = (x, y - offset)
        self.add_btn_fill.size = (w, h)
        self.add_btn_fill_color.rgba = (0.16, 0.30, 0.21, 0.98) if pressed else (0.24, 0.42, 0.29, 0.96)
        self.add_btn_glow.pos = (x + dp(3), y + dp(3) - offset)
        self.add_btn_glow.size = (max(0, w - dp(6)), max(0, h * 0.42))
        self.add_btn_glow_color.rgba = (0.82, 0.98, 0.88, 0.07 if pressed else 0.12)
        self.add_btn_border.rounded_rectangle = (x, y - offset, w, h, dp(10))

    def forward_add(self, instance):
        if hasattr(self, "on_add_callback") and self.on_add_callback:
            self.on_add_callback(instance)

    def forward_add_bundle(self, instance):
        if hasattr(self, "on_add_bundle_callback") and self.on_add_bundle_callback:
            self.on_add_bundle_callback(instance)

    def _on_bundle_press(self, _instance):
        try:
            ps = getattr(self.inventory_slots, "parent_screen", None)
            if ps and hasattr(ps, "open_bundle_slots_window"):
                ps.open_bundle_slots_window()
                return
        except Exception:
            pass
        if hasattr(self, "on_add_bundle_callback") and self.on_add_bundle_callback:
            self.on_add_bundle_callback(self)

    def resolve_inventory_name(self, raw_name):
        text = str(raw_name or "").strip()
        if not text:
            return ""
        lower_text = text.lower()
        for name in self._known_objects:
            if name.lower() == lower_text:
                return name
        for name in self._known_objects:
            if name.lower().startswith(lower_text):
                return name
        return text

    def _autocomplete_inventory_name(self, _instance, value):
        if self._autocomplete_guard or not self.text_input.focus:
            return
        raw_text = str(value or "")
        if not raw_text:
            return
        cursor_col = int(getattr(self.text_input, "cursor_col", len(raw_text)) or 0)
        if cursor_col < 0 or cursor_col > len(raw_text):
            return
        if cursor_col != len(raw_text):
            return
        typed_prefix = raw_text[:cursor_col]
        match = self.resolve_inventory_name(typed_prefix)
        if (
            not match
            or match.lower() == typed_prefix.lower()
            or not match.lower().startswith(typed_prefix.lower())
        ):
            return
        try:
            self._autocomplete_guard = True
            self.text_input.text = match
            self.text_input.cursor = (len(typed_prefix), 0)
            self.text_input.select_text(len(typed_prefix), len(match))
        finally:
            self._autocomplete_guard = False


class InventorySlotButton(ButtonBehavior, BoxLayout):
    text = StringProperty("")
    slot_data = ObjectProperty(None, allownone=True)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = "horizontal"
        self.spacing = 6
        self.padding = [dp(6), dp(4), dp(6), dp(4)]
        self.size_hint_y = None
        self.height = dp(40)
        self._cw_inventory_slot = True

        self._slot_base = (0.34, 0.24, 0.20, 0.86)
        self._slot_pressed = (0.24, 0.17, 0.14, 0.94)
        self._slot_border = (0.86, 0.74, 0.60, 0.20)
        self._slot_glow = (0.98, 0.88, 0.74, 0.06)

        with self.canvas.before:
            self.shadow_color = Color(0, 0, 0, 0.18)
            self.shadow_rect = RoundedRectangle(radius=[dp(8)])
            self.fill_color = Color(*self._slot_base)
            self.fill_rect = RoundedRectangle(radius=[dp(8)])
            self.glow_color = Color(*self._slot_glow)
            self.glow_rect = RoundedRectangle(radius=[dp(6)])
        with self.canvas.after:
            self.border_color = Color(*self._slot_border)
            self.border_line = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(8)))
        self.bind(pos=self._update_bg, size=self._update_bg, state=self._update_bg)

        self.icon = Image(
            source=CW_ASSET("item.png"),
            size_hint=(None, 1),
            width=dp(26),
            allow_stretch=True,
            keep_ratio=True,
        )
        self.label = Label(
            text="",
            color=(0.97, 0.93, 0.88, 1),
            font_name="MonSemiBold",
            halign="left",
            valign="middle",
            shorten=True,
            shorten_from="right",
        )
        self.label.bind(size=lambda inst, val: setattr(inst, "text_size", val))

        self.add_widget(self.icon)
        self.add_widget(self.label)
        self.bind(text=self._sync_text, slot_data=self._sync_icon)
        self._sync_text()
        self._sync_icon()

    def _update_bg(self, *_):
        x, y = self.pos
        w, h = self.size
        pressed = getattr(self, 'state', 'normal') == 'down'
        offset = dp(1.2) if pressed else 0
        self.shadow_rect.pos = (x, y - dp(2))
        self.shadow_rect.size = (w, h + dp(2))
        self.fill_rect.pos = (x, y - offset)
        self.fill_rect.size = (w, h)
        self.fill_color.rgba = self._slot_pressed if pressed else self._slot_base
        self.glow_rect.pos = (x + dp(3), y + h * 0.50 - offset)
        self.glow_rect.size = (max(0, w - dp(6)), max(0, h * 0.26))
        self.border_line.rounded_rectangle = (x, y - offset, w, h, dp(8))

    def _sync_text(self, *_):
        self.label.text = self.text or ""

    def _sync_icon(self, *_):
        data = self.slot_data or {}
        tipo = str(data.get("tipo", "") or "").strip().lower()
        if tipo == "bundle":
            self.icon.source = CW_ASSET("bundle_inventory.png")
        else:
            self.icon.source = resource_path(map_icon(tipo))


class InventorySlots(BoxLayout):
    """Slots de inventario como botones interactivos"""

    def __init__(self, tier=0, num_cols=2, parent_screen=None, **kwargs):
        super().__init__(**kwargs)

        self.parent_screen = parent_screen
        self.orientation = "vertical"
        self.size_hint_y = 1
        self.spacing = 6
        self.padding = 4

        with self.canvas.before:
            self.shadow_color = Color(0, 0, 0, 0.18)
            self.shadow_rect = RoundedRectangle(radius=[dp(12)])
            self.fill_color = Color(0.90, 0.82, 0.70, 0.12)
            self.bg_rect = RoundedRectangle(radius=[dp(12)])
            self.inner_glow_color = Color(1.0, 0.94, 0.84, 0.04)
            self.inner_glow_rect = RoundedRectangle(radius=[dp(10)])
        with self.canvas.after:
            self.border_color = Color(0.74, 0.58, 0.42, 0.16)
            self.border_line = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(12)))

        self.bind(pos=self._update_bg, size=self._update_bg)

        self.scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        self.add_widget(self.scroll)

        self.grid = GridLayout(cols=num_cols, spacing=6, size_hint_y=None, padding=4)
        self.grid.bind(minimum_height=self.grid.setter("height"))
        self.scroll.add_widget(self.grid)

        self.slots_data = []
        self.equip_callback = None

        self.set_tier(tier)

    def is_full(self):
        """Devuelve True si todos los slots estÃƒ¡n ocupados"""
        for btn in self.grid.children:
            if btn.text == "":
                return False
        return True

    def first_empty_slot(self):
        """Devuelve el primer botÃƒÂ³n vacÃƒÂ­o, o None si todos estÃƒ¡n llenos"""
        for btn in reversed(self.grid.children):  # children va de atrÃƒ¡s hacia adelante
            if btn.text == "":
                return btn
        return None

    def _update_bg(self, *args):
        x, y = self.pos
        w, h = self.size
        self.shadow_rect.pos = (x, y - dp(2))
        self.shadow_rect.size = (w, h + dp(2))
        self.bg_rect.pos = (x, y)
        self.bg_rect.size = (w, h)
        self.inner_glow_rect.pos = (x + dp(3), y + dp(3))
        self.inner_glow_rect.size = (max(0, w - dp(6)), max(0, h - dp(6)))
        self.border_line.rounded_rectangle = (x, y, w, h, dp(12))

    def remove_object(self, obj):
        for btn in self.grid.children:
            if getattr(btn, "slot_data", None) is obj:
                btn.text = ""
                btn.slot_data = None
                return True
        return False

    def add_object(self, obj):
        """Añade un objeto apilando con iguales (máx 64 por slot).
        "Igual" = mismo nombre, tipo, rareza, set y slot_excel.
        Si cantidad excede 64, reparte en pilas adicionales.
        """
        def stack_key(o):
            return (
                str(o.get('nombre','')).strip().lower(),
                str(o.get('tipo','')).strip().lower(),
                str(o.get('rareza','')).strip().lower(),
                str(o.get('set','') or '').strip().lower(),
                str(o.get('slot_excel','') or '').strip().lower(),
            )
        try:
            incoming = dict(obj)
        except Exception:
            return False
        qty = int(incoming.get('cantidad', 1) or 1)
        if qty <= 0:
            qty = 1
        key = stack_key(incoming)
        # 1) Intentar apilar en pilas existentes
        for btn in self.grid.children:
            data = getattr(btn, 'slot_data', None)
            if not isinstance(data, dict):
                continue
            if stack_key(data) == key:
                cur = int(data.get('cantidad', 1) or 1)
                to_add = min(64 - cur, qty)
                if to_add > 0:
                    new_qty = cur + to_add
                    data['cantidad'] = new_qty
                    btn.text = f"{data.get('nombre','Objeto')} x{new_qty}"
                    qty -= to_add
                if qty <= 0:
                    return True
        # 2) Si sobra, crear nuevas pilas en slots vacíos
        while qty > 0:
            btn = self.first_empty_slot()
            if not btn:
                return False
            put = min(64, qty)
            new_obj = dict(incoming)
            new_obj['cantidad'] = put
            btn.slot_data = new_obj
            btn.text = f"{new_obj.get('nombre','Objeto')} x{put}"
            qty -= put
        return True

    def get_descripcion_propiedad(self, nombre_prop):
        try:
            from openpyxl import load_workbook

            wb = load_workbook(os.path.join(DATA_DIR, "Objetos.xlsx"), data_only=True)
            ws = wb["Propiedades"]

            for row in ws.iter_rows(min_row=2, values_only=True):
                if not row or len(row) < 4:
                    continue
                nombre = row[0]
                descripcion = row[3]
                if str(nombre or "").strip() == str(nombre_prop or "").strip():
                    return str(descripcion or "")
            return ""
        except Exception as e:
            print("Error leyendo descripcion:", e)
            return ""

    def set_tier(self, tier):
        """Actualizar slots según tier, preservando objetos y bloqueando reducciones inválidas."""
        # Capturar objetos actuales en orden visual
        current_items = []
        try:
            for btn in reversed(self.grid.children):
                data = getattr(btn, "slot_data", None)
                txt = str(getattr(btn, "text", "") or "").strip()
                if data and txt:
                    current_items.append(data)
        except Exception:
            current_items = []
        # Calcular nuevo número de slots
        num_slots = min(7 + tier * 5, 32)
        # Si reducción no cabe, avisar y no cambiar
        if num_slots < len(current_items):
            ps = getattr(self, "parent_screen", None)
            try:
                if ps and hasattr(ps, "show_message_popup"): ps.show_message_popup("Tienes demasiados objetos", "Reduce tus objetos antes de bajar de tier.")
            except Exception: pass
            return False
        # Limpiar y reconstruir grid
        self.grid.clear_widgets()
        self.slots_data.clear()

        for _ in range(num_slots):
            btn = InventorySlotButton()
            btn.bind(on_release=lambda instance: self.on_slot_pressed(instance))
            self.grid.add_widget(btn)
            self.slots_data.append(None)
        # Recolocar objetos
        for i, item in enumerate(current_items):
            if i >= len(self.grid.children): break
            # children está en orden inverso a la grilla visible
            btn = list(reversed(self.grid.children))[i]
            btn.slot_data = item
            name = str(item.get("nombre", "Objeto"))
            qty = int(item.get("cantidad", 1) or 1)
            btn.text = f"{name} x{qty}"
        return True

    def on_slot_click(self, instance):
        ps = getattr(self, "parent_screen", None)
        
        try:
            if ps and hasattr(ps, "open_item_menu"):
                ps.open_item_menu(instance)
                return
        except Exception:
            pass
        return



    def on_slot_pressed(self, instance):


        # Abrir inventario de bundle directamente
        slot = getattr(instance, "slot_data", None)
        if slot and slot.get("tipo") == "bundle":
            ps = getattr(self, "parent_screen", None)
            if slot.get("bundle_locked"):
                ly = BoxLayout(orientation='vertical', spacing=6, padding=6)
                ly.add_widget(Label(text="Este saco esta bloqueado."))
                ok = Button(text='Aceptar', size_hint_y=None, height=36)
                ly.add_widget(ok)
                pop = Popup(title='Sacos', content=ly, size_hint=(None,None), size=(420,200))
                ok.bind(on_release=pop.dismiss)
                pop.open()
                return
            if ps and hasattr(ps, "open_bundle_window"):
                ps.open_bundle_window(slot)
                return

        slot = getattr(instance, "slot_data", None)
        if not slot:
            return

        # Priorizar modos especiales usando parent_screen
        ps = getattr(self, 'parent_screen', None)
        try:
            if ps and getattr(ps, 'equip_shadow_mode', False):
                ps.equip_item_to_shadow(slot)
                return
            if ps and getattr(ps, 'equip_invoc_mode', False):
                ps.equip_item_to_invocation(slot)
                return
            if ps and getattr(ps, 'equip_fam_mode', False):
                ps.equip_item_to_familiar(slot)
                return
        except Exception:
            pass

        # Ã°Å¸Å¸Â¢ MODO NORMAL
        self.on_slot_click(instance)

    def get_encantamientos_armadura(self):
        try:
            from openpyxl import load_workbook

            wb = load_workbook(os.path.join(DATA_DIR, "Objetos.xlsx"), data_only=True)
            ws = wb["EncantamientosArmadura"]

            encantamientos = []

            for row in ws.iter_rows(min_row=2, values_only=True):
                nombre, descripcion = row
                if nombre:
                    encantamientos.append(
                        {"nombre": nombre, "descripcion": descripcion}
                    )

            return encantamientos
        except:
            return []

    def popup_encantamientos(self, slot):

        content = BoxLayout(orientation="horizontal", spacing=10, padding=10)

        left_layout = BoxLayout(orientation="vertical", spacing=5)
        left_layout.add_widget(Label(text="Disponibles"))

        right_layout = BoxLayout(orientation="vertical", spacing=5)
        right_layout.add_widget(Label(text="AÃƒÂ±adidos"))

        left_box = BoxLayout(orientation="vertical", size_hint_y=None)
        left_box.bind(minimum_height=left_box.setter("height"))

        right_box = BoxLayout(orientation="vertical", size_hint_y=None)
        right_box.bind(minimum_height=right_box.setter("height"))

        if "hechizos" not in slot or slot["hechizos"] is None:
            slot["hechizos"] = []

        encantamientos = self.get_encantamientos_armadura()

        def refresh():
            left_box.clear_widgets()
            right_box.clear_widgets()

            for enc in encantamientos:
                if enc["nombre"] not in slot["hechizos"]:
                    btn = Button(
                        text=enc["nombre"],
                        font_name="MonBold",
                        size_hint_y=None,
                        height=36,
                    )
                    btn.bind(on_press=lambda instance: self.on_slot_pressed(instance), on_release=lambda b, e=enc["nombre"]: add_enc(e))
                    left_box.add_widget(btn)

            for enc in slot["hechizos"]:
                btn = Button(
                    text=enc,
                    font_name="MonBold",
                    size_hint_y=None,
                    height=36,
                )
                btn.bind(on_press=lambda instance: self.on_slot_pressed(instance), on_release=lambda b, e=enc: remove_enc(e))
                right_box.add_widget(btn)

        def add_enc(nombre):
            slot["hechizos"].append(nombre)
            refresh()

        def remove_enc(nombre):
            slot["hechizos"].remove(nombre)
            refresh()

        refresh()

        scroll_left = ScrollView()
        scroll_left.add_widget(left_box)
        left_layout.add_widget(scroll_left)

        scroll_right = ScrollView()
        scroll_right.add_widget(right_box)
        right_layout.add_widget(scroll_right)

        content.add_widget(left_layout)
        content.add_widget(right_layout)

        popup = Popup(
            title=f"Hechizos - {slot['nombre']}",
            content=content,
            size_hint=(0.85, 0.7),
        )

        popup.open()


class ResourceField(BoxLayout):
    """Campo editable para Oro y Esmeraldas con tÃƒÂ­tulo en cuadro verde"""

    def __init__(self, label_text, width=120, **kwargs):
        super().__init__(**kwargs)
        self.orientation = "horizontal"
        self.size_hint_x = None
        self.width = width
        self.height = dp(42)
        self.spacing = 4

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ TÃƒÂ­tulo en cuadro verde Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        title_box = BoxLayout(size_hint_x=1.5)
        with title_box.canvas.before:
            Color(*TITLE_BG)  # azul grisaseo
            self.title_rect = RoundedRectangle(radius=[6])
        title_box.bind(pos=self._update_rect, size=self._update_rect)

        title_label = Label(
            text=label_text,
            color=(1, 1, 1, 1),
            font_name="MonBold",
            bold=True,
            font_size="16sp",
        )
        title_box.add_widget(title_label)

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ Campo editable Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        input_box = BoxLayout()
        with input_box.canvas.before:
            Color(0.2, 0.2, 0.2, 1)  # gris oscuro
            self.input_rect = RoundedRectangle(radius=[6])
        input_box.bind(pos=self._update_input_rect, size=self._update_input_rect)

        self.input = TextInput(
            multiline=False,
            input_filter="int",
            text="0",
            background_color=(0, 0, 0, 0),
            foreground_color=(1, 1, 1, 1),
            halign="center",
        )
        input_box.add_widget(self.input)

        self.add_widget(title_box)
        self.add_widget(input_box)

    def _update_rect(self, instance, value):
        self.title_rect.pos = instance.pos
        self.title_rect.size = instance.size

    def _update_input_rect(self, instance, value):
        self.input_rect.pos = instance.pos
        self.input_rect.size = instance.size


class AmmunitionField(BoxLayout):
    """Campo editable para Municion con titulo en cuadro y cantidad al lado."""

    def __init__(self, width=None, **kwargs):
        super().__init__(**kwargs)
        self.orientation = "horizontal"
        if width is None:
            self.size_hint_x = 1
        else:
            self.size_hint_x = None
            self.width = width
        self.height = dp(42)
        self.spacing = 4

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ TÃƒÂ­tulo MuniciÃƒÂ³n Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        title_box = BoxLayout(size_hint_x=None, width=dp(140))
        with title_box.canvas.before:
            Color(*TITLE_BG)  # azul grisaseo
            self.title_rect = RoundedRectangle(radius=[6])
        title_box.bind(pos=self._update_rect, size=self._update_rect)

        title_label = Label(
            text="Munición",
            color=(1, 1, 1, 1),
            font_name="MonBold",
            bold=True,
            font_size="16sp",
        )
        title_box.add_widget(title_label)

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ Tipo Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        type_box = BoxLayout(size_hint_x=1)
        with type_box.canvas.before:
            Color(0.2, 0.2, 0.2, 1)
            self.type_rect = RoundedRectangle(radius=[6])
        type_box.bind(pos=self._update_type_rect, size=self._update_type_rect)

        self.type_input = TextInput(
            multiline=False,
            hint_text="Tipo",
            background_color=(0, 0, 0, 0),
            foreground_color=(1, 1, 1, 1),
            halign="center",
        )
        type_box.add_widget(self.type_input)

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ Cantidad Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        amount_box = BoxLayout(size_hint_x=None, width=dp(90))
        with amount_box.canvas.before:
            Color(0.2, 0.2, 0.2, 1)
            self.amount_rect = RoundedRectangle(radius=[6])
        amount_box.bind(pos=self._update_amount_rect, size=self._update_amount_rect)

        self.amount_input = TextInput(
            multiline=False,
            input_filter="int",
            text="0",
            background_color=(0, 0, 0, 0),
            foreground_color=(1, 1, 1, 1),
            halign="center",
        )
        amount_box.add_widget(self.amount_input)

        self.add_widget(title_box)
        self.add_widget(type_box)
        self.add_widget(amount_box)

    def _update_rect(self, instance, value):
        self.title_rect.pos = instance.pos
        self.title_rect.size = instance.size

    def _update_type_rect(self, instance, value):
        self.type_rect.pos = instance.pos
        self.type_rect.size = instance.size

    def _update_amount_rect(self, instance, value):
        self.amount_rect.pos = instance.pos
        self.amount_rect.size = instance.size


class EquippedItemBox(ButtonBehavior, BoxLayout):

    def __init__(self, title, **kwargs):
        super().__init__(orientation="horizontal", spacing=6, **kwargs)

        self.default_title = title
        self.equipped_data = None
        self.padding = [dp(4), dp(4), dp(4), dp(4)]
        with self.canvas.before:
            self._outer_fill_color = Color(0.19, 0.13, 0.12, 0.88)
            self._outer_fill = RoundedRectangle(radius=[8])
            self._outer_glow_color = Color(1.0, 0.92, 0.84, 0.04)
            self._outer_glow = RoundedRectangle(radius=[6])
        with self.canvas.after:
            self._outer_border_color = Color(0.92, 0.78, 0.64, 0.18)
            self._outer_border = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, 8))
            self._pressed_color = Color(1.0, 1.0, 1.0, 0.0)
            self._pressed_overlay = RoundedRectangle(radius=[8])
        self.bind(pos=self._update_outer_skin, size=self._update_outer_skin, state=self._update_outer_skin)

        # Caja izquierda: título en rectángulo de título
        self.title_box = BoxLayout(size_hint_x=0.4)
        with self.title_box.canvas.before:
            self._title_fill_color = Color(0.33, 0.23, 0.20, 0.90)
            self.title_rect = RoundedRectangle(radius=[6])
            self._title_glow_color = Color(1.0, 0.92, 0.84, 0.04)
            self._title_glow = RoundedRectangle(radius=[5])
        with self.title_box.canvas.after:
            self._title_border_color = Color(0.90, 0.77, 0.63, 0.15)
            self._title_border = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, 6))
        self.title_box.bind(pos=self._update_title_bg, size=self._update_title_bg)

        from kivy.uix.label import Label
        self.title_label = Label(text=title, bold=True, color=(0.98, 0.93, 0.86, 1), font_size="16sp", font_name="MonBold")
        self.title_box.add_widget(self.title_label)

        # Caja derecha: slot/objeto en su propio rectángulo
        self.item_box = BoxLayout()
        with self.item_box.canvas.before:
            self._item_fill_color = Color(0.23, 0.17, 0.16, 0.90)
            self.item_rect = RoundedRectangle(radius=[6])
            self._item_glow_color = Color(1.0, 0.94, 0.86, 0.03)
            self._item_glow = RoundedRectangle(radius=[5])
        with self.item_box.canvas.after:
            self._item_border_color = Color(0.88, 0.74, 0.60, 0.14)
            self._item_border = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, 6))
        self.item_box.bind(pos=self._update_item_bg, size=self._update_item_bg)

        self.item_label = Label(text="", color=(0.98, 0.95, 0.90, 1), font_size="16sp", font_name="MonSemiBold")
        self.item_box.add_widget(self.item_label)

        self.add_widget(self.title_box)
        self.add_widget(self.item_box)

    def _update_outer_skin(self, *args):
        x, y = self.pos
        w, h = self.size
        self._outer_fill.pos = (x, y)
        self._outer_fill.size = (w, h)
        self._outer_glow.pos = (x + dp(4), y + h * 0.56)
        self._outer_glow.size = (max(0, w - dp(8)), max(0, h * 0.18))
        self._outer_border.rounded_rectangle = (x, y, w, h, 8)
        self._pressed_overlay.pos = (x, y)
        self._pressed_overlay.size = (w, h)
        self._pressed_color.a = 0.08 if self.state == "down" else 0.0

    def _update_title_bg(self, *args):
        self.title_rect.pos = self.title_box.pos
        self.title_rect.size = self.title_box.size
        self._title_glow.pos = (self.title_box.x + dp(3), self.title_box.y + self.title_box.height * 0.55)
        self._title_glow.size = (max(0, self.title_box.width - dp(6)), max(0, self.title_box.height * 0.18))
        self._title_border.rounded_rectangle = (self.title_box.x, self.title_box.y, self.title_box.width, self.title_box.height, 6)

    def _update_item_bg(self, *args):
        self.item_rect.pos = self.item_box.pos
        self.item_rect.size = self.item_box.size
        self._item_glow.pos = (self.item_box.x + dp(3), self.item_box.y + self.item_box.height * 0.55)
        self._item_glow.size = (max(0, self.item_box.width - dp(6)), max(0, self.item_box.height * 0.18))
        self._item_border.rounded_rectangle = (self.item_box.x, self.item_box.y, self.item_box.width, self.item_box.height, 6)

    # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ HACEMOS QUE self.text SIGA FUNCIONANDO Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
    @property
    def text(self):
        return self.item_label.text

    @text.setter
    def text(self, value):
        self.item_label.text = value

    # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ TU FUNCIÃƒâ€œN ORIGINAL Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
    def on_click(self, instance):
        if not self.equipped_data:
            return

        data = self.equipped_data

        layout = BoxLayout(
            orientation="vertical", padding=8, spacing=6, size_hint_y=None
        )
        layout.bind(minimum_height=layout.setter("height"))

        scroll = ScrollView(size_hint=(1, 1))

        content = BoxLayout(
            orientation="vertical", size_hint_y=None, spacing=4, padding=4
        )
        content.bind(minimum_height=content.setter("height"))

        def add_label(texto):
            lbl = Label(
                text=texto,
                halign="left",
                valign="top",
                size_hint_y=None,
                text_size=(280, None),
                color=(1, 1, 1, 1),
            )
            lbl.texture_update()
            lbl.height = lbl.texture_size[1]
            content.add_widget(lbl)

        add_label(f"[b]{data['nombre']}[/b]")

        damage_value = data.get("daño", data.get("daÃƒÂ±o"))
        if damage_value is not None:
            add_label(f"Daño: {damage_value}")

        if data.get("propiedades"):
            add_label("Propiedades:")
            for p in data["propiedades"]:
                add_label(f"Ã¢â‚¬Â¢ {p}")

        if data.get("encantamientos"):
            add_label("Encantamientos:")
            for e in data["encantamientos"]:
                add_label(f"Ã¢â‚¬Â¢ {e}")

        scroll.add_widget(content)
        layout.add_widget(scroll)

        btn_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=6)

        btn_unequip = Button(text="Desequipar")
        btn_cancel = Button(text="Cancelar")

        btn_row.add_widget(btn_unequip)
        btn_row.add_widget(btn_cancel)

        layout.add_widget(btn_row)

        popup = Popup(
            title="Objeto equipado",
            content=layout,
            size_hint=(None, None),
            size=(320, 420),
        )

        btn_cancel.bind(on_release=popup.dismiss)

        popup.open()


class EquippedItemsGrid(BoxLayout):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = "vertical"
        self.spacing = 6
        self.size_hint_y = None
        self.height = dp(230)
        self.slots = {}  # Ã¢â€ Â SLOT LOGICO REAL

        items = [
            ("Arma primaria", "Arma secundaria"),
            ("Casco", "Pechera"),
            ("Leggins", "Botas"),
            ("Brazalete", "Collar"),
            ("Pulsera", "Pendientes"),
        ]

        for left, right in items:
            row = BoxLayout(
                orientation="horizontal", spacing=6, size_hint_y=None, height=dp(42)
            )

            left_box = EquippedItemBox(left)
            right_box = EquippedItemBox(right)
            left_box.bind(
                on_release=lambda instance, name=left: self.on_equipped_pressed(name)
            )
            right_box.bind(
                on_release=lambda instance, name=right: self.on_equipped_pressed(name)
            )

            self.slots[left] = left_box
            self.slots[right] = right_box

            row.add_widget(left_box)
            row.add_widget(right_box)
            self.add_widget(row)

    def equip_item(self, slot_name, objeto):

        slot_box = self.slots.get(slot_name)
        if not slot_box:
            return None

        anterior = slot_box.equipped_data

        slot_box.equipped_data = objeto

        slot_box.text = objeto["nombre"]
        slot_box.color = self.obtener_color_objeto(objeto["nombre"])

        return anterior

    def unequip_item(self, slot_name):
        slot_box = self.slots.get(slot_name)
        if not slot_box:
            return None

        objeto = slot_box.equipped_data
        slot_box.equipped_data = None
        slot_box.text = slot_box.default_title

        return objeto

    def on_equipped_pressed(self, slot_name):

        slot = self.slots.get(slot_name)
        if not slot:
            return

        if not slot.equipped_data:
            return

        if not self.parent_screen:
            return

        self.parent_screen.show_equipped_popup(slot_name, slot.equipped_data)

    def obtener_color_objeto(self, nombre):

        nombre_lower = nombre.lower()

        colores = {
            "diamante": (0.31, 0.76, 0.97, 1),  # azul cielo
            "hierro": (1, 1, 1, 1),  # blanco
            "oro": (1, 0.84, 0, 1),  # amarillo
            "cobre": (1, 0.55, 0.26, 1),  # naranja
            "madera": (0.55, 0.35, 0.17, 1),  # cafÃƒÂ©
            "netherita": (0.42, 0.1, 0.1, 1),  # rojo tinto
        }

        for palabra, color in colores.items():
            if palabra in nombre_lower:
                return color

        return (0.9, 0.76, 0.36, 1)  # amarillo suave default


# Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ CALCULADORA NUMÃƒâ€°RICA Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬


class CalculatorField(BoxLayout):
    """Calculadora de estilo simple con botones 0-9 y operaciones."""

    def __init__(
        self,
        title="Calculadora",
        display_label=None,
        bg_color=(0.1, 0.1, 0.1, 1),
        **kwargs,
    ):
        # No pasar bg_color a super().__init__, solo orientation y spacing
        super().__init__(orientation="vertical", spacing=4, **kwargs)

        self.display_label = display_label

        # Fondo del cuadro
        with self.canvas.before:
            from kivy.graphics import Color, RoundedRectangle

            Color(*bg_color)
            self.bg_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[6])
        self.bind(pos=self._update_bg, size=self._update_bg)

        # TÃƒÂ­tulo dentro del cuadro
        self.add_widget(
            Label(
                text=title,
                color=(1, 1, 1, 1),
                font_name="MonBold",
                bold=True,
                size_hint_y=None,
                height=dp(30),
            )
        )

        # Contenedor de botones
        buttons_layout = BoxLayout(orientation="vertical", spacing=4)

        for labels in [
            ["7", "8", "9", "/"],
            ["4", "5", "6", "*"],
            ["1", "2", "3", "-"],
            ["0", "C", "=", "+"],
        ]:
            row = BoxLayout(spacing=4, size_hint_y=None, height=dp(40))
            for label in labels:
                btn = Button(
                    text=label,
                    font_name="MonBold",
                )
                btn.bind(on_press=lambda instance: self.on_slot_pressed(instance), on_release=self.on_button_press)
                row.add_widget(btn)
            buttons_layout.add_widget(row)

        self.add_widget(buttons_layout)

        # OperaciÃƒÂ³n actual
        self.current = ""

    def _update_bg(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size

    def on_button_press(self, instance):
        text = instance.text
        if text == "C":
            self.current = ""
        elif text == "=":
            try:
                self.current = str(eval(self.current))
            except Exception:
                self.current = "ERR"
        else:
            self.current += text

        if self.display_label:
            self.display_label.text = self.current


# Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ BLOQUE DE HP Y ALMA Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬


class DiceRoller(ColoredBox):
    """Campo para tirar dados con selecciÃƒÂ³n de tipo de dado"""

    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", spacing=4, **kwargs)

        # Color de fondo armonizado (turquesa grisÃƒ¡ceo)
        self.bg_color = (0.25, 0.45, 0.5, 1)
        with self.canvas.before:
            from kivy.graphics import Color, RoundedRectangle

            Color(*self.bg_color)
            self.bg_rect = RoundedRectangle(radius=[6], pos=self.pos, size=self.size)
        self.bind(pos=self._update_bg, size=self._update_bg)

        # TÃƒÂ­tulo
        self.title = Label(
            text="Dados",
            color=(1, 1, 1, 1),
            font_name="MonBold",
            bold=True,
            size_hint_y=None,
            height=dp(30),
        )
        self.add_widget(self.title)

        # Selector de tipo de dado
        self.spinner = Spinner(
            text="d6",
            values=["d4", "d6", "d8", "d10", "d12", "d20"],
            size_hint_y=None,
            height=dp(40),
        )
        self.add_widget(self.spinner)

        # BotÃƒÂ³n tirar dado
        self.roll_button = Button(text="Tirar", size_hint_y=None, height=dp(40))
        self.add_widget(self.roll_button)

        # Resultado
        self.result = Label(
            text="0",
            color=(1, 1, 1, 1),
            font_name="MonBold",
            size_hint_y=None,
            height=dp(30),
        )
        self.add_widget(self.result)

    def _update_bg(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size


class StatusEffectsBox(ColoredBox):
    """SecciÃƒÂ³n para gestionar efectos de estado con UI consistente, sin cuadro verde de fondo."""

    def __init__(self, **kwargs):
        # Sin color de fondo general
        super().__init__(
            orientation="vertical",
            spacing=6,
            color=(0, 0, 0, 0),
            size_hint_y=1,
            **kwargs,
        )

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ TÃƒÂ­tulo en su propio cuadro (verde igual que HP) Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        title_box = ColoredBox(
            color=TITLE_BG, radius=6, size_hint_y=None, height=dp(40)
        )
        title_label = Label(
            text="Efectos de estado",
            color=(1, 1, 1, 1),
            font_name="MonBold",
            bold=True,
            halign="center",
            valign="middle",
            font_size="16sp",
        )
        title_label.bind(size=title_label.setter("text_size"))
        title_box.add_widget(title_label)
        self.add_widget(title_box)

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ Fila de inputs con tÃƒÂ­tulos en cuadro propio Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        input_box = BoxLayout(
            orientation="horizontal", spacing=4, size_hint_y=None, height=dp(50)
        )

        def create_labeled_input(title, input_hint, width=120):
            container = BoxLayout(
                orientation="horizontal", spacing=2, size_hint_x=None, width=width
            )
            label_box = ColoredBox(
                color=TITLE_BG, radius=6, size_hint_x=None, width=80
            )
            label = Label(
                text=title,
                color=(1, 1, 1, 1),
                font_name="MonBold",
                halign="center",
                valign="middle",
                font_size="16sp",
            )
            label.bind(size=label.setter("text_size"))
            label_box.add_widget(label)

            text_input = TextInput(
                hint_text=input_hint,
                multiline=False,
                background_color=(0.25, 0.25, 0.25, 1),
                foreground_color=(1, 1, 1, 1),
            )
            container.add_widget(label_box)
            container.add_widget(text_input)
            return container, text_input

        self.name_container, self.name_input = create_labeled_input(
            "Nombre", "Nombre", 640
        )
        self.damage_container, self.damage_input = create_labeled_input(
            "DaÃƒÂ±o", "DaÃƒÂ±o", 150
        )
        self.turns_container, self.turns_input = create_labeled_input(
            "Turnos", "Cant. turnos", 150
        )

        input_box.add_widget(self.name_container)
        input_box.add_widget(self.damage_container)
        input_box.add_widget(self.turns_container)

        # BotÃƒÂ³n aÃƒÂ±adir
        self.add_button = Button(text="Añadir", size_hint_x=None, width=80)
        input_box.add_widget(self.add_button)

        self.add_widget(input_box)

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ ÃƒÂrea scrollable para los efectos (color del Alma) Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        self.effects_container = ColoredBox(
            color=(0.204, 0.365, 0.4, 1), radius=6, size_hint_y=None, height=180
        )
        self.scroll = ScrollView(size_hint=(1, 1))
        self.effects_list = BoxLayout(
            orientation="vertical", spacing=4, size_hint_y=None
        )
        # Esto es clave: el height del BoxLayout se ajusta al contenido
        self.effects_list.bind(minimum_height=self.effects_list.setter("height"))

        self.scroll.add_widget(self.effects_list)
        self.effects_container.add_widget(self.scroll)
        self.add_widget(self.effects_container)

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ Bind del botÃƒÂ³n Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        self.add_button.bind(on_release=self.add_effect)

    def add_effect(self, instance):
        """AÃƒÂ±ade un efecto nuevo a la lista."""
        effect_row = BoxLayout(
            orientation="horizontal", spacing=4, size_hint_y=None, height=dp(30)
        )

        # Color de los cuadros
        box_color = (0.42, 0.15, 0.18, 1)  # #6b272d

        def make_colored_label(text, width=100):
            container = ColoredBox(
                color=box_color, radius=6, size_hint_x=None, width=width
            )
            label = Label(
                text=text,
                color=(1, 1, 1, 1),
                font_name="MonBold",
                halign="center",
                valign="middle",
                font_size="16sp",
            )
            label.bind(size=label.setter("text_size"))
            container.add_widget(label)
            return container

        # Efecto / Nombre
        name_box = make_colored_label(self.name_input.text, width=200)
        # DaÃƒÂ±o
        damage_box = make_colored_label(self.damage_input.text, width=80)
        # Turnos
        turns_box = make_colored_label(self.turns_input.text, width=80)
        # BotÃƒÂ³n aplicar
        apply_btn = Button(
            text="Aplicar",
            size_hint_x=None,
            width=80,
            background_normal="",
            background_color=box_color,
            color=(1, 1, 1, 1),
            font_name="MonBold",
        )

        # AÃƒÂ±adir todo a la fila
        effect_row.add_widget(name_box)
        effect_row.add_widget(damage_box)
        effect_row.add_widget(turns_box)
        effect_row.add_widget(apply_btn)

        # Agregar la fila al scroll
        self.effects_list.add_widget(effect_row)

        # Limpiar inputs
        self.name_input.text = ""
        self.damage_input.text = ""
        self.turns_input.text = ""


class ActiveMechanicsBox(ColoredBox):
    """SecciÃƒÂ³n para mostrar mecÃƒ¡nicas activas (invocaciones, familiares, etc.)"""

    def __init__(self, **kwargs):
        # Sin fondo general
        super().__init__(
            orientation="vertical",
            spacing=6,
            color=(0, 0, 0, 0),
            size_hint_y=1,
            **kwargs,
        )

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ TÃƒÂ­tulo en su propio cuadro (verde igual que HP) Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        title_box = ColoredBox(
            color=TITLE_BG, radius=6, size_hint_y=None, height=dp(40)
        )
        title_label = Label(
            text="MecÃƒ¡nicas Activas",
            color=(1, 1, 1, 1),
            font_name="MonBold",
            bold=True,
            halign="center",
            valign="middle",
            font_size="16sp",
        )
        title_label.bind(size=title_label.setter("text_size"))
        title_box.add_widget(title_label)
        self.add_widget(title_box)

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ ÃƒÂrea scrollable para las mecÃƒ¡nicas Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        self.mechanics_container = ColoredScrollArea(
            height=dp(240),
            bg_color=(0.204, 0.365, 0.4, 1),  # color Alma
            radius=6,
        )

        # BoxLayout interno real donde se agregan los elementos
        self.mechanics_list = self.mechanics_container.inner

        self.add_widget(self.mechanics_container)

    def add_mechanic(self, name):
        """Agrega un cuadro individual para una mecÃƒ¡nica activa."""
        box_color = (0.42, 0.15, 0.18, 1)  # mismo color que efectos de estado
        container = ColoredBox(
            color=box_color, radius=6, size_hint_y=None, height=dp(30)
        )
        label = Label(
            text=name,
            color=(1, 1, 1, 1),
            font_name="MonBold",
            halign="center",
            valign="middle",
            font_size="16sp",
        )
        label.bind(size=label.setter("text_size"))
        container.add_widget(label)
        self.mechanics_list.add_widget(container)


class SpellsBox(ColoredBox):
    """SecciÃƒÂ³n para mostrar hechizos del grimorio seleccionado."""

    def __init__(self, **kwargs):
        # Sin fondo general
        super().__init__(
            orientation="vertical",
            spacing=6,
            color=(0, 0, 0, 0),
            size_hint_y=1,
            **kwargs,
        )

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ TÃƒÂ­tulo en su propio cuadro (verde igual que HP) Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        title_box = ColoredBox(
            color=TITLE_BG, radius=6, size_hint_y=None, height=dp(40)
        )
        title_label = Label(
            text="Hechizos",
            color=(1, 1, 1, 1),
            font_name="MonBold",
            bold=True,
            halign="center",
            valign="middle",
            font_size="16sp",
        )
        title_label.bind(size=title_label.setter("text_size"))
        title_box.add_widget(title_label)
        self.add_widget(title_box)

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ Selector de grimorio (solo tÃƒÂ­tulo por ahora) Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        grimorio_box = ColoredBox(
            color=(0.204, 0.365, 0.4, 1),
            radius=6,
            size_hint_y=None,
            height=dp(40),  # Alma
        )
        grimorio_label = Label(
            text="Elige un grimorio",
            color=(1, 1, 1, 1),
            font_name="MonBold",
            halign="center",
            valign="middle",
            font_size="16sp",
        )
        grimorio_label.bind(size=grimorio_label.setter("text_size"))
        grimorio_box.add_widget(grimorio_label)
        self.add_widget(grimorio_box)

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ ÃƒÂrea scrollable para los hechizos Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        self.spells_container = ColoredScrollArea(
            height=dp(650),
            bg_color=(0.35, 0.2, 0.5, 1),  # tono mÃƒ¡gico: azul/morado
            radius=6,
        )

        # Esta lÃƒÂ­nea apunta al BoxLayout interno real
        self.spells_list = self.spells_container.inner

        self.add_widget(self.spells_container)

    def add_spell(self, name):
        """Agrega un hechizo dentro del scroll como un cuadro individual."""
        box_color = (0.45, 0.25, 0.7, 1)  # ligeramente mÃƒ¡s claro que el fondo
        spell_box = ColoredBox(
            color=box_color, radius=6, size_hint_y=None, height=dp(30)
        )
        label = Label(
            text=name,
            color=(1, 1, 1, 1),
            font_name="MonBold",
            halign="center",
            valign="middle",
            font_size="16sp",
        )
        label.bind(size=label.setter("text_size"))
        spell_box.add_widget(label)
        self.spells_list.add_widget(spell_box)


class SkillsBox(ColoredBox):
    """SecciÃƒÂ³n para mostrar habilidades de clase o de entidad con scroll."""

    def __init__(self, **kwargs):
        super().__init__(
            orientation="vertical",
            spacing=6,
            color=(0, 0, 0, 0),
            size_hint_y=1,
            **kwargs,
        )

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ TÃƒÂ­tulo Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        title_box = ColoredBox(
            color=TITLE_BG,  # verde igual que HP
            radius=6,
            size_hint_y=None,
            height=dp(40),
        )
        title_label = Label(
            text="Habilidades",
            color=(1, 1, 1, 1),
            font_name="MonBold",
            bold=True,
            halign="center",
            valign="middle",
            font_size="16sp",
        )
        title_label.bind(size=title_label.setter("text_size"))
        title_box.add_widget(title_label)
        self.add_widget(title_box)

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ Selector de Ãƒ¡rbol de habilidades con estÃƒÂ©tica consistente Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        self.spinner = Spinner(
            text="Elige Ãƒ¡rbol de habilidades",
            values=[],  # se llenarÃƒ¡ mÃƒ¡s adelante
            size_hint_y=None,
            height=dp(40),
            background_color=(0.25, 0.25, 0.25, 1),  # gris oscuro como los otros inputs
            color=(1, 1, 1, 1),  # texto blanco
        )
        self.add_widget(self.spinner)

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ ÃƒÂrea scrollable para habilidades Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        self.skills_container = ColoredScrollArea(
            height=dp(650),
            bg_color=(0.204, 0.365, 0.4, 1),  # color del Alma
            radius=6,
        )

        # Apunta al BoxLayout interno real
        self.skills_list = self.skills_container.inner

        self.add_widget(self.skills_container)


class ColoredScrollArea(FloatLayout):
    """Scroll interno con fondo coloreado y bordes redondeados."""

    def __init__(self, bg_color=(0.204, 0.365, 0.4, 1), radius=6, **kwargs):
        super().__init__(**kwargs)

        # Ã°Å¸â€Â¥ CAMBIO CLAVE
        self.size_hint = (1, 1)

        # Fondo coloreado
        with self.canvas.before:
            Color(*bg_color)
            self.rect = RoundedRectangle(size=self.size, pos=self.pos, radius=[radius])

        self.bind(pos=self.update_rect, size=self.update_rect)

        # Scroll
        self.scroll = ScrollView(size_hint=(1, 1))

        self.inner = BoxLayout(
            orientation="vertical",
            spacing=2,
            size_hint=(1, None),
        )

        self.inner.bind(minimum_height=self.inner.setter("height"))

        self.scroll.add_widget(self.inner)
        self.add_widget(self.scroll)

    def update_rect(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size


class EquippedItemsBox(ColoredBox):
    """SecciÃƒÂ³n centrada para mostrar armas y grimorios equipados con scroll."""

    def __init__(self, **kwargs):
        # Sin fondo general
        super().__init__(
            orientation="vertical",
            spacing=6,
            color=(0, 0, 0, 0),
            size_hint_y=1,
            **kwargs,
        )

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ TÃƒÂ­tulo en su propio cuadro verde Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        title_box = ColoredBox(
            color=TITLE_BG,  # verde igual que HP
            radius=6,
            size_hint_y=None,
            height=dp(40),
        )
        title_label = Label(
            text="Armas y Grimorios Equipados",
            color=(1, 1, 1, 1),
            font_name="MonBold",
            bold=True,
            halign="center",
            valign="middle",
            font_size="16sp",
        )
        title_label.bind(size=title_label.setter("text_size"))
        title_box.add_widget(title_label)
        self.add_widget(title_box)

        # Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬ ÃƒÂrea scrollable con color Alma Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
        self.items_container = ColoredScrollArea(
            height=dp(200), bg_color=(0.204, 0.365, 0.4, 1), radius=6  # color Alma
        )

        # Acceso directo al BoxLayout interno donde se agregarÃƒ¡n los items
        self.items_list = self.items_container.inner

        self.add_widget(self.items_container)


from openpyxl import load_workbook


class DerivedStats:
    def __init__(self, character, data_manager):
        self.character = character
        self.data_manager = data_manager
        self.hp = 0
        self.alma = 0
        self.ac = 0

    def recalc(self):
        """Recalcula HP, Alma y AC segÃƒÂºn raza y atributos actuales"""

        # Leer datos de Excel
        wb = load_workbook(os.path.join(DATA_DIR, "characters.xlsx"), data_only=True)
        ws = wb["Razas"]

        # Buscar la fila de la raza del personaje
        row_found = None
        for row in ws.iter_rows(min_row=2, values_only=True):
            raza_name, ac_base, vida_base = row
            if raza_name == self.character.raza:
                row_found = row
                break

        if not row_found:
            # Si no encuentra la raza, valores por defecto
            ac_base = 10
            vida_base = 50
        else:
            _, ac_base, vida_base = row_found

        # Atributos del personaje (por ejemplo self.character.con) suponiendo que lo tienes)
        con = getattr(self.character, "Con", 0)

        # Calcular
        self.hp = vida_base + (con * 10)
        self.alma = self.hp / 2
        self.ac = ac_base




















