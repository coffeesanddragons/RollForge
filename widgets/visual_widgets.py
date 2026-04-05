from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.graphics import Color, RoundedRectangle, Rectangle, Line
from kivy.metrics import dp, sp
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.spinner import Spinner
from kivy.uix.scrollview import ScrollView
from kivy.uix.dropdown import DropDown
from kivy.uix.floatlayout import FloatLayout
from kivy.core.window import Window
from kivy.utils import get_color_from_hex
from kivy.uix.gridlayout import GridLayout
from kivy.uix.popup import Popup
from kivy.core.audio import SoundLoader
from kivy.app import App


# esto crea el widget que hereda el comportamiento de BoxLayout que viene por defecto con kivy#
class RoundedTitle(BoxLayout):
    def __init__(self, text="", bg_color=(1, 0, 0, 1), **kwargs):
        super().__init__(**kwargs)

        self.size_hint_y = None  # Si está en "None", nos permite establecer altura fija, si tiene algun valor como "1", kivy distribuye el espacio automaticamente
        self.height = dp(50)  # Altura base, de esta forma no es proporcional
        self.padding = dp(3)  # Sangría interna
        self.orientation = "vertical"

        # Dibujar fondo redondeado
        with self.canvas.before:  # con esto inicia el dibujado del fondo
            from kivy.graphics import Color, RoundedRectangle

            self.bg_color_instruction = Color(
                *bg_color
            )  # color(*bg_color) convierte la tupla en color activo.
            # kivy usa valores de 0 a 1 y se convierten dividiendo los valores del color entre 255
            # por ejemplo 217/255 = 0.85, 119/255 = 0.47, 6/255 = 0.02
            self.bg_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[8])
            # RoundedRectangle dibuja el fondo con esquinas redondeadas
            # radius=[] determina el radio de la circunferencia de la esquina
        # Actualizar posición y tamaño cuando cambie
        self.bind(pos=self.update_rect, size=self.update_rect)
        # ↑esta linea hace que el rectangulo se mueva y ajuste con el reescalado de la pantalla
        self.bind(size=self.update_font_size)
        # ↑Esto llama a la funcion que determina el tamaño de la fuente de letra
        # siendo relativa al tamaño del rectangulo

        # Crear label
        from kivy.uix.label import Label

        self.label = Label(
            text=text,
            color=(
                229 / 255,
                233 / 255,
                237 / 255,
                1,
            ),  # #f3f4f6 convertido a RGB normalizado
            bold=True,
            font_name="MonExtraBold",
            halign="center",  # Alineacion horizontal
            valign="center",  # Alineacion vertical
        )

        self.add_widget(self.label)

    def update_rect(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size

    def update_font_size(self, *args):
        self.label.font_size = sp(self.height * 0.6)
        # ↑self.height * 0.5 = la mitad de la altura del rectangulo
        # siendo de 0 a 1.


class RoundedTextInput(BoxLayout):
    def __init__(self, hint_text="", **kwargs):
        super().__init__(**kwargs)

        self.size_hint_y = None
        self.height = dp(30)
        self.padding = dp(1)
        self.orientation = "vertical"

        # 🎨 Fondo redondeado
        with self.canvas.before:
            self.bg_color = Color(34 / 255, 35 / 255, 45 / 255, 1)  # #2b2620
            self.bg_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[12])

        self.bind(pos=self.update_rect, size=self.update_rect)
        self.bind(size=self.update_font_size)

        # 📝 Campo de texto real
        self.text_input = TextInput(
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),  # transparente
            foreground_color=(0.72, 0.71, 0.66, 1),  # #b8b5a9
            cursor_color=(0.95, 0.96, 0.97, 1),
            multiline=False,
            size_hint=(1, 1),
            font_name="MonSemiBold",
            padding=[dp(5), dp(3), 0, dp(2)],  # ← 2px izquierda
            hint_text=hint_text,
            hint_text_color=(0.6, 0.6, 0.6, 1),  # color placeholder
        )
        self.text_input.line_height = 1
        self.add_widget(self.text_input)

    def update_rect(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size

    def update_font_size(self, *args):
        self.text_input.font_size = sp(14)
        # ↑self.height * 0.5 = la mitad de la altura del rectangulo
        # siendo de 0 a 1.


class RoundedButton(Button):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)

        self.color = (0.95, 0.96, 0.97, 1)
        self.font_name = "MonSemiBold"
        self.font_size = sp(14)

        with self.canvas.before:
            Color(31 / 255, 30 / 255, 40 / 255, 1)
            self.bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[12])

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


from kivy.uix.dropdown import DropDown
from kivy.uix.scrollview import ScrollView
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.metrics import dp, sp


class CustomDropdown(DropDown):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def update_options(self, options):
        self.clear_widgets()

        if not options:
            return

        scroll = ScrollView(size_hint=(1, None))

        max_visible = 5
        visible_height = min(len(options), max_visible) * dp(30)
        scroll.height = visible_height

        container = BoxLayout(orientation="vertical", size_hint_y=None)

        container.bind(minimum_height=container.setter("height"))

        for option in options:
            btn = Button(
                text=option,
                size_hint_y=None,
                height=dp(30),
                background_normal="",
                background_down="",
                background_color=(31 / 255, 30 / 255, 40 / 255, 0.8),
                color=(0.95, 0.96, 0.97, 1),
                font_name="MonSemiBold",
                font_size=sp(14),
            )

            btn.bind(on_release=lambda btn: self.select(btn.text))
            container.add_widget(btn)

        scroll.add_widget(container)
        self.add_widget(scroll)


class ScrollRoundedBlock(BoxLayout):
    def __init__(
        self, bg_color=(91 / 255, 91 / 255, 214 / 255, 1), radius=dp(8), **kwargs
    ):
        super().__init__(**kwargs)

        self.orientation = "vertical"
        self.padding = dp(6)
        self.spacing = dp(6)

        # 🎨 Fondo redondeado
        with self.canvas.before:
            Color(*bg_color)
            self.bg_rect = RoundedRectangle(radius=[radius])

        self.bind(pos=self.update_bg, size=self.update_bg)

        # 🧠 Scroll interno
        self.scroll = ScrollView(size_hint=(1, 1))

        # 📦 Contenedor donde irá el contenido dinámico
        self.content = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(6),
        )

        # Esto hace que el contenedor crezca automáticamente
        self.content.bind(minimum_height=self.content.setter("height"))

        self.scroll.add_widget(self.content)
        self.add_widget(self.scroll)

    def update_bg(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size


class GoldButton(Button):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.size_hint_y = None
        self.height = dp(30)

        self.color = (1, 1, 1, 1)  # texto oscuro para contraste
        self.font_name = "MonBold"
        self.font_size = sp(24)

        with self.canvas.before:
            Color(90 / 255, 30 / 255, 47 / 255, 1)  # #c9a227
            self.bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[12])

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


class CombatBoard(ScrollView):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.size_hint = (1, 1)

        self.container = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(6),
            padding=dp(6),
        )

        self.container.bind(minimum_height=self.container.setter("height"))

        self.add_widget(self.container)

    def add_block(self, block):
        self.container.add_widget(block)

    def move_up(self, block):
        children = self.container.children
        index = children.index(block)

        if index < len(children) - 1:
            self.container.remove_widget(block)
            self.container.add_widget(block, index=index + 1)

    def move_down(self, block):
        children = self.container.children
        index = children.index(block)

        if index > 0:
            self.container.remove_widget(block)
            self.container.add_widget(block, index=index - 1)


class CombatBlock(BoxLayout):
    def __init__(self, name="NPC", board=None, **kwargs):
        super().__init__(**kwargs)

        self.orientation = "horizontal"
        self.size_hint_y = None
        self.height = dp(60)
        self.spacing = dp(6)

        self.board = board

        self.add_widget(Label(text=name))

        btn_up = Button(text="↑", size_hint_x=None, width=dp(40))
        btn_down = Button(text="↓", size_hint_x=None, width=dp(40))

        btn_up.bind(on_release=lambda x: self.board.move_up(self))
        btn_down.bind(on_release=lambda x: self.board.move_down(self))

        self.add_widget(btn_up)
        self.add_widget(btn_down)


class RoundedBlock(BoxLayout):
    """
    BoxLayout con fondo redondeado.

    Lo hacemos clase separada para:
    - Reutilizar
    - Mantener limpio el código
    """

    def __init__(self, bg_color, radius=16, **kwargs):
        super().__init__(**kwargs)

        self.bg_color = bg_color
        self.radius = radius

        # Dibujamos el fondo ANTES del contenido
        with self.canvas.before:
            Color(*self.bg_color)
            self.bg_rect = RoundedRectangle(radius=[self.radius])

        # Actualizamos tamaño y posición
        self.bind(pos=self.update_bg, size=self.update_bg)

    def update_bg(self, *args):
        """
        Se ejecuta automáticamente cuando cambia
        tamaño o posición del widget.
        """
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size


class Calculator(BoxLayout):

    def __init__(self, **kwargs):
        self.display_height = kwargs.pop("display_height", dp(60))
        self.button_height = kwargs.pop("button_height", dp(45))
        super().__init__(**kwargs)

        self.orientation = "vertical"
        self.spacing = dp(8)
        self.padding = dp(8)

        self.current_expression = ""
        self._keyboard = None

        with self.canvas.before:
            self._calc_shadow_color = Color(0, 0, 0, 0.24)
            self._calc_shadow = RoundedRectangle(radius=[dp(18)])
            self._calc_bg_color = Color(0.16, 0.11, 0.16, 0.78)
            self._calc_bg = RoundedRectangle(radius=[dp(18)])
            self._calc_inner_color = Color(0.90, 0.55, 0.72, 0.05)
            self._calc_inner = RoundedRectangle(radius=[dp(14)])
        with self.canvas.after:
            self._calc_border_color = Color(0.90, 0.72, 0.82, 0.16)
            self._calc_border = Line(width=1.1, rounded_rectangle=(0, 0, 0, 0, dp(18)))

        self.bind(pos=self._update_calc_skin, size=self._update_calc_skin)

        # ==============================
        # FILA DE DISPLAYS
        # ==============================

        display_row = BoxLayout(size_hint_y=None, height=self.display_height, spacing=dp(8))

        # ---- Operación (izquierda, más ancho)
        self.operation_display = Label(
            text="",
            halign="right",
            valign="middle",
            font_size="18sp",
            color=(1, 1, 1, 1),
            size_hint=(1, 1),
            pos_hint={"center_x": 0.5, "center_y": 0.5},
        )
        self.operation_display.bind(size=self.operation_display.setter("text_size"))

        operation_box = FloatLayout(size_hint_x=0.7)

        with operation_box.canvas.before:
            self.operation_box_color = Color(0.29, 0.28, 0.48, 0.96)
            self.operation_bg = RoundedRectangle(
                pos=operation_box.pos,
                size=operation_box.size,
                radius=[12],
            )
            self.operation_glow_color = Color(0.58, 0.78, 1.0, 0.18)
            self.operation_glow = RoundedRectangle(
                pos=(operation_box.x + dp(2), operation_box.y + dp(2)),
                size=(max(0, operation_box.width - dp(4)), max(0, operation_box.height * 0.48)),
                radius=[10],
            )
        with operation_box.canvas.after:
            self.operation_border_color = Color(0.78, 0.90, 0.98, 0.20)
            self.operation_border = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(12)))

        operation_box.bind(
            pos=lambda i, *a: setattr(self.operation_bg, "pos", i.pos),
            size=lambda i, *a: setattr(self.operation_bg, "size", i.size),
        )
        operation_box.bind(pos=lambda i, *a: self._update_display_box_skin(i, "operation"), size=lambda i, *a: self._update_display_box_skin(i, "operation"))

        operation_box.add_widget(self.operation_display)

        # ---- Resultado (derecha, más angosto)
        self.result_display = Label(
            text="0",
            halign="center",
            valign="middle",
            font_size="20sp",
            bold=True,
            color=(1, 1, 1, 1),
            size_hint=(1, 1),
            pos_hint={"center_x": 0.5, "center_y": 0.5},
        )
        self.result_display.bind(size=self.result_display.setter("text_size"))

        result_box = FloatLayout(size_hint_x=0.3)

        with result_box.canvas.before:
            self.result_box_color = Color(0.20, 0.14, 0.22, 0.98)
            self.result_bg = RoundedRectangle(
                pos=result_box.pos,
                size=result_box.size,
                radius=[12],
            )
            self.result_glow_color = Color(0.98, 0.72, 0.84, 0.12)
            self.result_glow = RoundedRectangle(
                pos=(result_box.x + dp(2), result_box.y + dp(2)),
                size=(max(0, result_box.width - dp(4)), max(0, result_box.height * 0.48)),
                radius=[10],
            )
        with result_box.canvas.after:
            self.result_border_color = Color(0.98, 0.82, 0.90, 0.18)
            self.result_border = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(12)))

        result_box.bind(
            pos=lambda i, *a: setattr(self.result_bg, "pos", i.pos),
            size=lambda i, *a: setattr(self.result_bg, "size", i.size),
        )
        result_box.bind(pos=lambda i, *a: self._update_display_box_skin(i, "result"), size=lambda i, *a: self._update_display_box_skin(i, "result"))

        result_box.add_widget(self.result_display)

        display_row.add_widget(operation_box)
        display_row.add_widget(result_box)

        self.add_widget(display_row)

        # ==============================
        # GRID DE BOTONES
        # ==============================

        grid = GridLayout(cols=4, spacing=dp(8))

        buttons = [
            "7",
            "8",
            "9",
            "/",
            "4",
            "5",
            "6",
            "*",
            "1",
            "2",
            "3",
            "-",
            "0",
            "C",
            "=",
            "+",
        ]

        for text in buttons:

            btn = GoldButton(
                text=text,
                background_color=get_color_from_hex("#5a1e2f"),
                size_hint_y=None,
                height=self.button_height,
            )
            self._style_calc_button(btn, text)

            btn.bind(on_release=lambda inst, t=text: self.button_action(t))
            grid.add_widget(btn)

        self.add_widget(grid)

    # ==========================================
    # LÓGICA
    # ==========================================

    def button_action(self, value):

        if value == "C":
            self.clear()
            return

        if value == "=":
            self.calculate()
            return

        self.current_expression += value
        self.operation_display.text = self.current_expression
        self.update_result()

    def update_result(self):
        try:
            result = str(eval(self.current_expression))
            self.result_display.text = result
        except:
            pass

    def calculate(self):
        try:
            result = str(eval(self.current_expression))
            self.result_display.text = result
            self.current_expression = result
            self.operation_display.text = result
        except:
            self.result_display.text = "Error"
            self.current_expression = ""
            self.operation_display.text = ""

    def clear(self):
        self.current_expression = ""
        self.operation_display.text = ""
        self.result_display.text = "0"

    def _keyboard_closed(self):
        if self._keyboard:
            self._keyboard.unbind(on_key_down=self._on_key_down)
            self._keyboard = None

    def _on_key_down(self, keyboard, keycode, text, modifiers):

        key = keycode[1]

        # ----------------------------------
        # 1️⃣ Números y operadores normales
        # ----------------------------------
        if text and text in "0123456789+-*/.":
            self.button_action(text)
            return True

        # ----------------------------------
        # 2️⃣ NUMPAD (Windows / Kivy)
        # ----------------------------------
        # Detecta numpad1/numpadadd y kp_1/kp_add
        value = None
        if key.startswith("numpad"):
            value = key.replace("numpad", "")
            value = value.lstrip("_")
        elif key.startswith("kp_"):
            value = key.replace("kp_", "")

        if value is not None:

            if value.isdigit():
                self.button_action(value)
                return True

            if value in ("add", "plus"):
                self.button_action("+")
                return True

            if value in ("subtract", "substract", "minus"):
                self.button_action("-")
                return True

            if value in ("multiply", "asterisk", "star"):
                self.button_action("*")
                return True

            if value in ("divide", "slash"):
                self.button_action("/")
                return True

            if value == "decimal":
                self.button_action(".")
                return True

        # ----------------------------------
        # 3️⃣ Enter normal + numpad
        # ----------------------------------
        if key in ("enter", "numpadenter"):
            self.calculate()
            return True

        # ----------------------------------
        # 4️⃣ Backspace
        # ----------------------------------
        if key == "backspace":
            self.current_expression = self.current_expression[:-1]
            self.operation_display.text = self.current_expression
            self.update_result()
            return True

        # ----------------------------------
        # 5️⃣ Escape
        # ----------------------------------
        if key == "escape":
            self.clear()
            return True

        return False

    def request_keyboard_again(self):

        # Si existe teclado previo lo cerramos correctamente
        if self._keyboard is not None:
            self._keyboard.unbind(on_key_down=self._on_key_down)
            self._keyboard.release()
            self._keyboard = None

        # Pedimos uno nuevo
        self._keyboard = Window.request_keyboard(self._keyboard_closed, self)

        if self._keyboard:
            self._keyboard.bind(on_key_down=self._on_key_down)

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self.request_keyboard_again()
        return super().on_touch_down(touch)

    def _update_calc_skin(self, *_args):
        x, y = self.pos
        w, h = self.size
        self._calc_shadow.pos = (x, y - dp(4))
        self._calc_shadow.size = (w, h + dp(4))
        self._calc_bg.pos = (x, y)
        self._calc_bg.size = (w, h)
        self._calc_inner.pos = (x + dp(4), y + dp(4))
        self._calc_inner.size = (max(0, w - dp(8)), max(0, h - dp(8)))
        self._calc_border.rounded_rectangle = (x, y, w, h, dp(18))

    def _update_display_box_skin(self, box, kind):
        x, y = box.pos
        w, h = box.size
        if kind == "operation":
            self.operation_bg.pos = (x, y)
            self.operation_bg.size = (w, h)
            self.operation_glow.pos = (x + dp(3), y + h * 0.52)
            self.operation_glow.size = (max(0, w - dp(6)), max(0, h * 0.34))
            self.operation_border.rounded_rectangle = (x, y, w, h, dp(12))
        else:
            self.result_bg.pos = (x, y)
            self.result_bg.size = (w, h)
            self.result_glow.pos = (x + dp(3), y + h * 0.52)
            self.result_glow.size = (max(0, w - dp(6)), max(0, h * 0.34))
            self.result_border.rounded_rectangle = (x, y, w, h, dp(12))

    def _style_calc_button(self, btn, text):
        if text in {"C"}:
            base = (0.45, 0.16, 0.22, 0.96)
            pressed = (0.27, 0.09, 0.12, 0.98)
            glow = (0.98, 0.68, 0.72, 0.12)
            border = (0.98, 0.82, 0.84, 0.18)
        elif text in {"=", "+", "-", "*", "/"}:
            base = (0.44, 0.18, 0.36, 0.96)
            pressed = (0.26, 0.10, 0.20, 0.98)
            glow = (0.96, 0.76, 0.92, 0.14)
            border = (0.98, 0.86, 0.96, 0.18)
        else:
            base = (0.52, 0.18, 0.28, 0.96)
            pressed = (0.30, 0.10, 0.16, 0.98)
            glow = (0.98, 0.72, 0.78, 0.10)
            border = (0.98, 0.84, 0.88, 0.18)

        with btn.canvas.before:
            btn._calc_shadow_color = Color(0, 0, 0, 0.22)
            btn._calc_shadow = RoundedRectangle(radius=[dp(12)])
            btn._calc_fill_color = Color(*base)
            btn._calc_fill = RoundedRectangle(radius=[dp(12)])
            btn._calc_glow_color = Color(*glow)
            btn._calc_glow = RoundedRectangle(radius=[dp(10)])
        with btn.canvas.after:
            btn._calc_border_color = Color(*border)
            btn._calc_border = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(12)))

        def _update_btn(*_args):
            x, y = btn.pos
            w, h = btn.size
            pressed_state = getattr(btn, "state", "normal") == "down"
            offset = dp(1.5) if pressed_state else 0
            btn._calc_shadow.pos = (x, y - dp(3))
            btn._calc_shadow.size = (w, h + dp(3))
            btn._calc_fill.pos = (x, y - offset)
            btn._calc_fill.size = (w, h)
            btn._calc_fill_color.rgba = pressed if pressed_state else base
            btn._calc_glow.pos = (x + dp(3), y + dp(3) - offset)
            btn._calc_glow.size = (max(0, w - dp(6)), max(0, h * 0.42))
            btn._calc_glow_color.rgba = (glow[0], glow[1], glow[2], 0.08 if pressed_state else glow[3])
            btn._calc_border.rounded_rectangle = (x, y - offset, w, h, dp(12))

        btn.bind(pos=_update_btn, size=_update_btn, state=_update_btn)
        _update_btn()


class StyledPopup(Popup):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        # Overlay transparente para no “negrear” la pantalla
        self.background = ""
        self.background_color = (0, 0, 0, 0)
        self.title_color = (0.98, 0.93, 0.86, 1)
        self.title_font = "MonExtraBold"
        self.separator_color = (0.74, 0.58, 0.44, 0.65)

        with self.canvas.before:
            self.shadow_color = Color(0, 0, 0, 0.22)
            self.shadow = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(12)])
            self.bg_color = Color(0.18, 0.12, 0.12, 0.96)
            self.bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(12)])
            self.glow_color = Color(1.0, 0.94, 0.86, 0.05)
            self.glow = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
        with self.canvas.after:
            self.popup_border_color = Color(0.90, 0.76, 0.62, 0.18)
            self.popup_border_line = Line(rounded_rectangle=(0, 0, 0, 0, dp(12)), width=1.0)

        self.bind(pos=self._update_bg, size=self._update_bg)

    def _update_bg(self, *args):
        x, y = self.pos
        w, h = self.size
        self.shadow.pos = (x, y - dp(2))
        self.shadow.size = (w, h + dp(2))
        self.bg.pos = (x, y)
        self.bg.size = (w, h)
        self.glow.pos = (x + dp(4), y + h * 0.60)
        self.glow.size = (max(0, w - dp(8)), max(0, h * 0.16))
        self.popup_border_line.rounded_rectangle = (x, y, w, h, dp(12))

    def on_open(self):
        super().on_open()
        if self.content:
            self._apply_theme_recursive(self.content)

    def _apply_theme_recursive(self, widget):
        if isinstance(widget, Button):
            widget.background_normal = ""
            widget.background_down = ""
            widget.background_color = (0, 0, 0, 0)
            widget.color = (1, 1, 1, 1)
            widget.font_name = "MonBold"
            if not hasattr(widget, "_cw_btn_bg"):
                with widget.canvas.before:
                    Color(90 / 255, 30 / 255, 47 / 255, 1)
                    widget._cw_btn_bg = RoundedRectangle(
                        pos=widget.pos, size=widget.size, radius=[dp(6)]
                    )
                widget.bind(
                    pos=lambda instance, _value: setattr(
                        instance._cw_btn_bg, "pos", instance.pos
                    ),
                    size=lambda instance, _value: setattr(
                        instance._cw_btn_bg, "size", instance.size
                    ),
                )
        elif isinstance(widget, Label):
            widget.color = (0.95, 0.96, 0.97, 1)
            try:
                font_px = float(widget.font_size)
            except Exception:
                font_px = 0
            widget.font_name = "MonExtraBold" if font_px >= dp(22) else "MonSemiBold"
        elif isinstance(widget, TextInput):
            widget.font_name = "MonSemiBold"
            widget.background_normal = ""
            widget.background_active = ""
            widget.background_color = (0, 0, 0, 0)
            widget.foreground_color = (0.98, 0.93, 0.86, 1)
            widget.cursor_color = (0.98, 0.93, 0.86, 1)
        elif isinstance(widget, Spinner):
            widget.background_normal = ""
            widget.background_color = (0, 0, 0, 0)
            widget.color = (0.98, 0.93, 0.86, 1)
            widget.font_name = "MonSemiBold"

        for child in getattr(widget, "children", []):
            self._apply_theme_recursive(child)


class SoundButton(Button):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.color = (1, 1, 1, 1)
        if not getattr(self, "font_name", ""):
            self.font_name = "MonBold"
        if not hasattr(self, "_cw_btn_bg"):
            with self.canvas.before:
                Color(90 / 255, 30 / 255, 47 / 255, 1)
                self._cw_btn_bg = RoundedRectangle(
                    pos=self.pos, size=self.size, radius=[dp(6)]
                )
            self.bind(
                pos=lambda instance, _value: setattr(
                    instance._cw_btn_bg, "pos", instance.pos
                ),
                size=lambda instance, _value: setattr(
                    instance._cw_btn_bg, "size", instance.size
                ),
            )

    def on_press(self):
        if getattr(self, "disable_btn_sound", False):
            return super().on_press()
        app = App.get_running_app()
        if hasattr(app, "btn_sound") and app.btn_sound:
            app.btn_sound.stop()
            app.btn_sound.play()

        return super().on_press()
