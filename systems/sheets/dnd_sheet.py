from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.utils import get_color_from_hex
from widgets.visual_widgets import RoundedBlock
from kivy.uix.scrollview import ScrollView


COLOR_BG = get_color_from_hex("#4f6d7a")
COLOR_TEXT = get_color_from_hex("#f3f4f6")
FONT_NAME = "MonBold"
FONT_SCALE = 0.8


class DnDSheet(RoundedBlock):

    def __init__(self, character=None, **kwargs):
        super().__init__(bg_color=get_color_from_hex("#22232d"), **kwargs)

        self.character = character

        # Configuración del bloque contenedor
        self.size_hint_y = None
        self.height = dp(170)
        self.orientation = "vertical"
        self.padding = dp(6)
        self.spacing = dp(4)

        # Construir estructura
        self.build_layout()

    # ==================================================
    # CONSTRUCCIÓN GENERAL
    # ==================================================

    def build_layout(self):

        # 4 FILAS
        self.row1 = self.build_row1()
        self.row2 = self.build_row2()
        self.row3 = self.build_row3()
        self.row4 = self.build_row4()

        self.add_widget(self.row1)
        self.add_widget(self.row2)
        self.add_widget(self.row3)
        self.add_widget(self.row4)

    # ==================================================
    # FILA 1
    # ==================================================

    def build_row1(self):

        row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(30),
            spacing=dp(4),
        )

        # --------- Helper para crear bloque rojo ---------
        def red_block(content_widget, size_hint_x):
            block = RoundedBlock(
                bg_color=COLOR_BG,
                size_hint_x=size_hint_x,
                size_hint_y=None,
                height=dp(30),
                padding=dp(1),
            )
            block.add_widget(content_widget)
            return block

        # --------- Columna 1 - Nombre ---------
        name_label = TextInput(
            text="",
            hint_text="Nombre...",
            multiline=False,
            font_name=FONT_NAME,
            foreground_color=COLOR_TEXT,
            background_color=(0, 0, 0, 0),
            cursor_color=COLOR_TEXT,
            halign="center",
        )
        name_label.font_size *= FONT_SCALE

        col1 = red_block(name_label, 2)

        # --------- Columna 2 - A.C. título ---------
        ac_label = Label(
            text="A.C.",
            font_name=FONT_NAME,
            color=COLOR_TEXT,
        )
        ac_label.font_size *= FONT_SCALE

        col2 = red_block(ac_label, 1)

        # --------- Columna 3 - Campo editable AC ---------
        ac_input = TextInput(
            text="0",
            multiline=False,
            input_filter="int",
            font_name=FONT_NAME,
            foreground_color=COLOR_TEXT,
            background_color=(0, 0, 0, 0),
            cursor_color=COLOR_TEXT,
            halign="center",
        )
        ac_input.font_size *= FONT_SCALE

        col3 = red_block(ac_input, 1)

        # --------- Columna 4 - Vel título ---------
        vel_label = Label(
            text="Vel",
            font_name=FONT_NAME,
            color=COLOR_TEXT,
        )
        vel_label.font_size *= FONT_SCALE

        col4 = red_block(vel_label, 1)

        # --------- Columna 5 - Campo editable Vel ---------
        vel_input = TextInput(
            text="0",
            multiline=False,
            input_filter="int",
            font_name=FONT_NAME,
            foreground_color=COLOR_TEXT,
            background_color=(0, 0, 0, 0),
            cursor_color=COLOR_TEXT,
            halign="center",
        )
        vel_input.font_size *= FONT_SCALE

        col5 = red_block(vel_input, 1)

        # --------- Agregar columnas ---------
        row.add_widget(col1)
        row.add_widget(col2)
        row.add_widget(col3)
        row.add_widget(col4)
        row.add_widget(col5)

        return row

    # ==================================================
    # FILA 2
    # ==================================================

    def build_row2(self):

        row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(30),
            spacing=dp(4),
        )

        # --------- Helper bloque rojo reutilizable ---------
        def red_block(content_widget):
            block = RoundedBlock(
                bg_color=COLOR_BG,
                size_hint_x=1,
                size_hint_y=None,
                height=dp(30),
                padding=dp(1),
            )
            block.add_widget(content_widget)
            return block

        # --------- Col1 - Título HP ---------
        hp_label = Label(
            text="HP",
            font_name=FONT_NAME,
            color=COLOR_TEXT,
        )
        hp_label.font_size *= FONT_SCALE

        col1 = red_block(hp_label)

        # --------- Col2 - Campo numérico ---------
        hp_input = TextInput(
            text="0",
            multiline=False,
            input_filter="int",
            font_name=FONT_NAME,
            foreground_color=COLOR_TEXT,
            background_color=(0, 0, 0, 0),
            cursor_color=COLOR_TEXT,
            halign="center",
        )
        hp_input.font_size *= FONT_SCALE

        col2 = red_block(hp_input)

        # --------- Col3 - Texto máx 3 letras ---------
        tag_input = TextInput(
            text="",
            hint_text="Ej. Fue",
            multiline=False,
            font_name=FONT_NAME,
            foreground_color=COLOR_TEXT,
            hint_text_color=(1, 1, 1, 0.5),
            background_color=(0, 0, 0, 0),
            cursor_color=COLOR_TEXT,
            halign="center",
        )
        tag_input.font_size *= FONT_SCALE

        # Reducir tamaño del hint
        # tag_input.hint_text_font_size = attr_input.font_size * 0.7

        # limitar a 3 caracteres
        def limit_3_chars(instance, value):
            instance.text = value[:3]

        tag_input.bind(text=limit_3_chars)

        col3 = red_block(tag_input)

        # --------- Col4 - Numérico con hint_text pequeño ---------
        attr_input = TextInput(
            text="",
            multiline=False,
            input_filter="int",
            font_name=FONT_NAME,
            foreground_color=COLOR_TEXT,
            background_color=(0, 0, 0, 0),
            cursor_color=COLOR_TEXT,
            halign="center",
        )

        attr_input.font_size *= FONT_SCALE

        col4 = red_block(attr_input)

        # --------- Col5 - Título Lvl ---------
        lvl_label = Label(
            text="Lvl",
            font_name=FONT_NAME,
            color=COLOR_TEXT,
        )
        lvl_label.font_size *= FONT_SCALE

        col5 = red_block(lvl_label)

        # --------- Col6 - Campo numérico ---------
        lvl_input = TextInput(
            text="1",
            multiline=False,
            input_filter="int",
            font_name=FONT_NAME,
            foreground_color=COLOR_TEXT,
            background_color=(0, 0, 0, 0),
            cursor_color=COLOR_TEXT,
            halign="center",
        )
        lvl_input.font_size *= FONT_SCALE

        col6 = red_block(lvl_input)

        # --------- Agregar columnas ---------
        row.add_widget(col1)
        row.add_widget(col2)
        row.add_widget(col3)
        row.add_widget(col4)
        row.add_widget(col5)
        row.add_widget(col6)

        return row

    # ==================================================
    # FILA 3
    # ==================================================

    def build_row3(self):

        row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(30),
            spacing=dp(4),
        )

        # --------- Helper reutilizable ---------
        def red_block(content_widget):
            block = RoundedBlock(
                bg_color=COLOR_BG,
                size_hint_x=1,
                size_hint_y=None,
                height=dp(30),
                padding=dp(1),
            )
            block.add_widget(content_widget)
            return block

        # --------- Col1 - Arma/Hechizos ---------
        weapon_label = Label(
            text="Arma/Hechizos",
            font_name=FONT_NAME,
            color=COLOR_TEXT,
            halign="center",
            valign="middle",
        )
        weapon_label.font_size *= FONT_SCALE
        weapon_label.bind(
            size=lambda instance, value: setattr(instance, "text_size", value)
        )

        col1 = red_block(weapon_label)

        # --------- Col2 - Habilidades ---------
        skills_label = Label(
            text="Habilidades",
            font_name=FONT_NAME,
            color=COLOR_TEXT,
            halign="center",
            valign="middle",
        )
        skills_label.font_size *= FONT_SCALE
        skills_label.bind(
            size=lambda instance, value: setattr(instance, "text_size", value)
        )

        col2 = red_block(skills_label)

        # --------- Agregar columnas ---------
        row.add_widget(col1)
        row.add_widget(col2)

        return row

    # ==================================================
    # FILA 4
    # ==================================================

    def build_row4(self):

        row = BoxLayout(
            orientation="horizontal",
            size_hint_y=1,  # ← ocupa el espacio restante
            spacing=dp(4),
        )

        # --------- Helper bloque rojo expandible ---------
        def red_block_with_scroll(placeholder_text):

            block = RoundedBlock(
                bg_color=COLOR_BG,
                size_hint_x=1,
                size_hint_y=1,
                padding=dp(4),
            )

            scroll = ScrollView(
                size_hint=(1, 1),
                bar_width=dp(4),
            )

            container = BoxLayout(
                orientation="vertical",
                size_hint_y=None,
                spacing=dp(4),
            )
            container.bind(minimum_height=container.setter("height"))

            label = Label(
                text=placeholder_text,
                font_name=FONT_NAME,
                color=COLOR_TEXT,
                halign="left",
                valign="top",
                size_hint_y=None,
            )
            label.font_size *= FONT_SCALE
            label.bind(
                texture_size=lambda instance, value: setattr(
                    instance, "height", value[1]
                ),
                size=lambda instance, value: setattr(
                    instance, "text_size", (value[0], None)
                ),
            )

            container.add_widget(label)
            scroll.add_widget(container)
            block.add_widget(scroll)

            return block, container  # ← guardamos container para uso futuro

        # --------- Col1 - Hechizos / Armas ---------
        col1, self.spells_container = red_block_with_scroll("hechizos o armas")

        # --------- Col2 - Habilidades ---------
        col2, self.skills_container = red_block_with_scroll("Habilidades del pj")

        row.add_widget(col1)
        row.add_widget(col2)

        return row
