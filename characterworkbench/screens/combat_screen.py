from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from widgets.visual_widgets import SoundButton as Button
from kivy.uix.label import Label
from kivy.animation import Animation
from characterworkbench.ui.components import (
    SectionTitle,
    ResourceField,
    CalculatorField,
    DiceRoller,
    StatusEffectsBox,
    ActiveMechanicsBox,
    SpellsBox,
    SkillsBox,
    EquippedItemsBox,
)
from characterworkbench.ui.ui_widgets import ColoredBox
from kivy.uix.textinput import TextInput
from characterworkbench.ui.ui_widgets import MontserratLabel
from characterworkbench.ui.data_manager import CharacterModel
from characterworkbench.ui.utils import data_path
from kivy.metrics import dp


class CombatScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        # ───────── ROOT ─────────
        root = BoxLayout(
            orientation="horizontal", spacing=10, padding=10, size_hint_y=1
        )

        # ───────── BLOQUE IZQUIERDO ─────────
        left_block = BoxLayout(orientation="vertical", spacing=6, size_hint_x=0.55)

        # ───────── FILA 1: Títulos de HP / Alma ─────────
        row1 = BoxLayout(
            orientation="horizontal", spacing=6, size_hint_y=None, height=dp(50)
        )

        # "Combate" → mismo ancho que área de dados
        cb_title = ColoredBox(size_hint_x=0.4)
        label = Label(
            text="Combate",
            color=(1, 1, 1, 1),
            bold=True,
            halign="center",
            valign="middle",
            font_size="16sp",
        )
        label.bind(size=lambda instance, value: setattr(instance, "text_size", value))
        cb_title.add_widget(label)
        row1.add_widget(cb_title)

        # HP Total
        cb_hp_total = ColoredBox(color=(75 / 255, 85 / 255, 99 / 255, 1), radius=6, size_hint_x=0.2)
        label_hp_total = Label(
            text="HP Total: 100",
            color=(1, 1, 1, 1),
            font_name="MonBold",
            halign="center",
            valign="middle",
        )
        label_hp_total.bind(
            size=lambda instance, value: setattr(instance, "text_size", value)
        )
        cb_hp_total.add_widget(label_hp_total)
        row1.add_widget(cb_hp_total)

        # HP Actual
        cb_hp_actual = ColoredBox(
            color=(75 / 255, 85 / 255, 99 / 255, 1), radius=6, size_hint_x=0.2
        )
        label_hp_actual = Label(
            text="HP Actual: 100",
            color=(1, 1, 1, 1),
            font_name="MonBold",
            halign="center",
            valign="middle",
        )
        label_hp_actual.bind(
            size=lambda instance, value: setattr(instance, "text_size", value)
        )
        cb_hp_actual.add_widget(label_hp_actual)
        row1.add_widget(cb_hp_actual)

        # Alma Total
        cb_alma_total = ColoredBox(size_hint_x=0.2)
        label_alma_total = Label(
            text="Alma Total: 100",
            color=(1, 1, 1, 1),
            font_name="MonBold",
            halign="center",
            valign="middle",
        )
        label_alma_total.bind(
            size=lambda instance, value: setattr(instance, "text_size", value)
        )
        cb_alma_total.add_widget(label_alma_total)
        row1.add_widget(cb_alma_total)

        # Alma Actual
        cb_alma_actual = ColoredBox(size_hint_x=0.2)
        label_alma_actual = Label(
            text="Alma Actual: 100",
            color=(1, 1, 1, 1),
            font_name="MonBold",
            halign="center",
            valign="middle",
        )
        label_alma_actual.bind(
            size=lambda instance, value: setattr(instance, "text_size", value)
        )
        cb_alma_actual.add_widget(label_alma_actual)
        row1.add_widget(cb_alma_actual)

        left_block.add_widget(row1)

        # ───────── FILA 2: Botón Finalizar + campos de calculadora ─────────
        row2 = BoxLayout(
            orientation="horizontal", spacing=6, size_hint_y=None, height=dp(50)
        )

        # Botón Finalizar → rojo, mismo ancho que "Combate"
        btn_finalizar_box = ColoredBox(
            color=(90 / 255, 30 / 255, 47 / 255, 1),
            radius=6,
            size_hint_x=0.4,
        )
        btn_finalizar = Button(
            text="Finalizar",
            background_normal="",  # quita la imagen por defecto
            background_color=(0, 0, 0, 0),  # transparente para mostrar el fondo
            color=(1, 1, 1, 1),
            font_name="MonBold",
        )
        btn_finalizar.bind(on_release=lambda x: self.return_to_main())

        btn_finalizar_box.add_widget(btn_finalizar)
        row2.add_widget(btn_finalizar_box)

        # Campo HP Actual → Label separado solo para mostrar los dígitos
        hp_display = ColoredBox(size_hint_x=0.4, color=(75 / 255, 85 / 255, 99 / 255, 1))
        hp_label_display = Label(
            text="0",
            color=(1, 1, 1, 1),
            bold=True,
            halign="center",
            valign="middle",
        )
        hp_label_display.bind(size=hp_label_display.setter("text_size"))
        hp_display.add_widget(hp_label_display)
        row2.add_widget(hp_display)

        # Campo Alma Actual → Label separado solo para mostrar los dígitos
        alma_display = ColoredBox(size_hint_x=0.4, color=(0.204, 0.365, 0.400, 1))
        alma_label_display = Label(
            text="0",
            color=(1, 1, 1, 1),
            bold=True,
            halign="center",
            valign="middle",
        )
        alma_label_display.bind(size=alma_label_display.setter("text_size"))
        alma_display.add_widget(alma_label_display)
        row2.add_widget(alma_display)

        # Añadimos la fila al bloque izquierdo
        left_block.add_widget(row2)

        # ───────── FILAS 3–6: Dados y Calculadoras ─────────
        dice_calc_block = BoxLayout(
            orientation="horizontal",
            spacing=6,
        )

        # Área de dados
        dice_area = DiceRoller()
        dice_calc_block.add_widget(dice_area)

        # Calculadora HP
        calc_hp = CalculatorField(
            title="HP Calculadora",
            bg_color=(75 / 255, 85 / 255, 99 / 255, 1),
            display_label=Label(
                text="0",
                color=(1, 1, 1, 1),
                bold=True,
                halign="center",
                valign="middle",
            ),
        )

        # Asegurarse de que el texto esté centrado
        calc_hp.display_label.bind(size=calc_hp.display_label.setter("text_size"))
        dice_calc_block.add_widget(calc_hp)

        # Calculadora Alma
        calc_alma = CalculatorField(
            title="Alma Calculadora",
            bg_color=(0.204, 0.365, 0.4, 1),
            display_label=Label(
                text="0",
                color=(1, 1, 1, 1),
                bold=True,
                halign="center",
                valign="middle",
            ),
        )
        calc_alma.display_label.bind(size=calc_alma.display_label.setter("text_size"))
        dice_calc_block.add_widget(calc_alma)

        # Agregar todo al bloque izquierdo
        left_block.add_widget(dice_calc_block)
        # ───────── BLOQUE EFECTOS DE ESTADO ─────────
        status_effects_box = StatusEffectsBox()
        left_block.add_widget(status_effects_box)

        # ───────── MECANICAS ACTIVAS ─────────
        active_mechanics_box = ActiveMechanicsBox()
        left_block.add_widget(active_mechanics_box)

        ######################################
        # ───────── BLOQUE DERECHO ───────── #
        ######################################
        right_block = BoxLayout(
            orientation="vertical",
            spacing=6,
            size_hint_x=0.45,
        )

        # Contenedor horizontal para dividir en 2 columnas
        right_columns = BoxLayout(orientation="horizontal", spacing=6)

        # ─── COLUMNA 1 (Hechizos) ───
        right_column1 = BoxLayout(orientation="vertical", spacing=6)
        spells_box = SpellsBox()
        right_column1.add_widget(spells_box)

        # ─── COLUMNA 2 (Habilidades) ───
        right_column2 = BoxLayout(orientation="vertical", spacing=6)
        skills_box = SkillsBox()
        right_column2.add_widget(skills_box)

        # Agregamos ambas columnas al contenedor horizontal
        right_columns.add_widget(right_column1)
        right_columns.add_widget(right_column2)

        # ─── SECCIÓN CENTRADA DE ARMAS Y GRIMORIOS EQUIPADOS ───
        equipped_items_box = EquippedItemsBox()
        equipped_items_box.size_hint_x = 1  # ancho completo

        # Agregamos las columnas al bloque derecho
        right_block.add_widget(right_columns)
        right_block.add_widget(equipped_items_box)

        # ─── AGREGAMOS BLOQUES A ROOT ───
        root.add_widget(left_block)
        root.add_widget(right_block)

        self.add_widget(root)

    def fade_in(self):
        self.opacity = 0
        Animation(opacity=1, duration=0.4).start(self)

    def fade_out(self, callback=None):
        anim = Animation(opacity=0, duration=0.4)
        if callback:
            anim.bind(on_complete=lambda *args: callback())
        anim.start(self)

    def return_to_main(self):
        sm = self.manager
        main_screen = sm.get_screen("main")

        def switch_screen(*args):
            sm.current = "main"
            main_screen.fade_in()

        anim = Animation(opacity=0, duration=0.3)  # fade-out CombatScreen
        anim.bind(on_complete=switch_screen)
        anim.start(self)  # animamos CombatScreen


class MainScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        # Inicializamos el manager de datos
        self.data_manager = CharacterModel(data_dir="data")

        # Ahora podemos acceder a todo desde cualquier método:
        # Ejemplos:
        # self.data_manager.get_character("Ragnar")
        # self.data_manager.get_skills_for_class("Guerrero")
