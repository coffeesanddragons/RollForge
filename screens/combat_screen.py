import json, os, random, unicodedata, sys



from openpyxl import load_workbook



from kivy.animation import Animation



from kivy.app import App



from kivy.clock import Clock



from kivy.core.window import Window



from kivy.graphics import Color, Rectangle, RoundedRectangle, Line



from kivy.metrics import dp, sp



from kivy.uix.boxlayout import BoxLayout
from kivy.uix.anchorlayout import AnchorLayout



from kivy.uix.dropdown import DropDown



from kivy.uix.floatlayout import FloatLayout



from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image



from kivy.uix.label import Label



from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget



from widgets.visual_widgets import StyledPopup as Popup



from kivy.uix.screenmanager import Screen



from widgets.visual_widgets import (



    GoldButton,



    RoundedBlock,



    RoundedTextInput,



    RoundedTitle,



    ScrollRoundedBlock,



    StyledPopup,



    SoundButton as Button,



)



from systems.campaign_notes_window import CampaignNotesWindow



from characterworkbench.ui.utils import saves_path



from characterworkbench.ui.components import (



    InventoryTitle,



    InventoryInputRow,



    InventorySlots,



    InfoBox,



)







ROOT_DIR = (



    os.path.dirname(sys.executable)



    if getattr(sys, "frozen", False)



    else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))



)



CW_DATA_DIR = os.path.join(ROOT_DIR, "data")







class CombatScreen(Screen):





    def _ensure_panel_inside(self, panel):
        try:
            from kivy.core.window import Window
            m = dp(10)
            new_x = min(max(panel.x, m), max(m, Window.width - panel.width - m))
            new_y = min(max(panel.y, m), max(m, Window.height - panel.height - m))
            panel.pos = (new_x, new_y)
        except Exception:
            pass

    def _apply_combat_skin(self, widget, fill=(0.17, 0.11, 0.10, 0.88), border=(0.92, 0.78, 0.64, 0.16), glow=(1.0, 0.92, 0.84, 0.05), radius=dp(10)):
        try:
            if hasattr(widget, "_rf_skin_applied"):
                return
            widget._rf_skin_applied = True
            with widget.canvas.before:
                widget._rf_shadow_color = Color(0, 0, 0, 0.18)
                widget._rf_shadow = RoundedRectangle(radius=[radius])
                widget._rf_fill_color = Color(*fill)
                widget._rf_fill = RoundedRectangle(radius=[radius])
            with widget.canvas.after:
                widget._rf_border_color = Color(*border)
                widget._rf_border = Line(rounded_rectangle=(0, 0, 0, 0, radius), width=1.2)
                widget._rf_inner_border_color = Color(0.44, 0.28, 0.22, 0.40)
                widget._rf_inner_border = Line(rounded_rectangle=(0, 0, 0, 0, max(dp(6), radius - dp(2))), width=0.9)
                widget._rf_highlight_color = Color(*glow)
                widget._rf_top_line = Line(points=[], width=1.0)

            def _update_skin(*_args):
                x, y = widget.pos
                w, h = widget.size
                widget._rf_shadow.pos = (x, y - dp(2))
                widget._rf_shadow.size = (w, h + dp(2))
                widget._rf_fill.pos = (x, y)
                widget._rf_fill.size = (w, h)
                widget._rf_border.rounded_rectangle = (x, y, w, h, radius)
                widget._rf_inner_border.rounded_rectangle = (
                    x + dp(4),
                    y + dp(4),
                    max(0, w - dp(8)),
                    max(0, h - dp(8)),
                    max(dp(6), radius - dp(2)),
                )
                widget._rf_top_line.points = [x + dp(8), y + h - dp(6), x + w - dp(8), y + h - dp(6)]

            widget.bind(pos=_update_skin, size=_update_skin)
            _update_skin()
        except Exception:
            pass

    def _combat_icon_source(self, filename):
        try:
            if not filename:
                return ""
            path = os.path.join(ROOT_DIR, "assets", "images", filename)
            return path if os.path.exists(path) else ""
        except Exception:
            return ""

    def _apply_title_icon_only(self, widget, filename, height=dp(52), icon_scale=0.72):
        try:
            source = self._combat_icon_source(filename)
            if not source:
                return
            widget.height = height
            if hasattr(widget, "label"):
                widget.label.text = ""
            if getattr(widget, "_rf_title_icon_only", False):
                if getattr(widget, "_rf_title_icon_widget", None):
                    widget._rf_title_icon_widget.source = source
                return
            widget._rf_title_icon_only = True
            widget.clear_widgets()
            anchor = AnchorLayout(anchor_x="center", anchor_y="center")
            icon = Image(
                source=source,
                allow_stretch=True,
                keep_ratio=True,
                size_hint=(None, None),
                opacity=0.98,
            )
            widget._rf_title_icon_widget = icon
            widget._rf_title_icon_anchor = anchor

            def _update_icon(*_args):
                icon_w = min(widget.width * 0.38, height * 1.15)
                icon_h = height * icon_scale
                icon.size = (icon_w, icon_h)

            widget.add_widget(anchor)
            anchor.add_widget(icon)
            widget.bind(pos=_update_icon, size=_update_icon)
            _update_icon()
        except Exception:
            pass

    def _set_bundle_button_state(self, opened):
        try:
            btn = getattr(self, "_bundle_btn", None)
            if not btn:
                return
            closed = getattr(self, "_bundle_icon_closed", None) or os.path.join(ROOT_DIR, "assets", "images", "bundle.png")
            opened_p = getattr(self, "_bundle_icon_open", None) or os.path.join(ROOT_DIR, "assets", "images", "Bundleopen.png")
            path = opened_p if (opened and os.path.exists(opened_p)) else closed
            btn.background_normal = path
            btn.background_down = path
        except Exception:
            pass



    def _update_bundle_anchor_height(self):
        pass
    def __init__(self, **kwargs):
        super().__init__(**kwargs)



        self.character_data, self.character_file_path = {}, None



        self.return_screen_name = "menu"



        self.hp_total = self.hp_current = self.alma_total = self.alma_current = 0



        self.hp_expression = self.alma_expression = ""



        self._keyboard, self.active_calc_is_hp = None, None



        self.combat_system = "DungeonCraft"



        self.available_systems = ["DungeonCraft", "Dungeons&Dragons"]



        self.selected_grimorio, self._grimorios_available = None, []



        self._skills_source = "class"



        self._all_spells_cache = self._class_skills_cache = self._entidades_cache = None



        self._grimorio_info_cache = None



        self._property_desc_cache = None



        self._weapon_info_cache = None



        self._mechanic_windows = {}



        self._mechanic_drag = None



        self._campaign_notes_window = None



        self._side_tab_open = False



        self._side_tab_rail_w = dp(42)



        self._side_tab_panel_w = dp(210)



        self._inventory_window_key = "inventory:window"



        self._inventory_ui = None







        with self.canvas.before:



            Color(20 / 255, 21 / 255, 28 / 255, 1)



            self.bg_rect = Rectangle(size=self.size, pos=self.pos)



        self.bind(size=self._update_bg, pos=self._update_bg)







        root = BoxLayout(orientation="horizontal", spacing=dp(6), padding=(dp(52), dp(10), dp(10), dp(10))



        )



        left_panel = self._build_left_panel()







        center_main = RoundedBlock(



            bg_color=(27 / 255, 28 / 255, 36 / 255, 1),



            orientation="vertical",



            spacing=dp(6),



            padding=dp(6),



            size_hint_x=0.40,



        )

        self._apply_combat_skin(center_main, fill=(0.14, 0.09, 0.08, 0.86), border=(0.90, 0.76, 0.62, 0.18), glow=(1.0, 0.92, 0.84, 0.05), radius=dp(12))

        self.system_title = RoundedTitle(



            text=self.combat_system, bg_color=(75 / 255, 85 / 255, 99 / 255, 1)



        )

        self._apply_combat_skin(self.system_title, fill=(0.30, 0.20, 0.17, 0.94), border=(0.95, 0.80, 0.70, 0.18), glow=(0.98, 0.92, 0.84, 0.06), radius=dp(10))

        self.system_title.height = dp(34)



        top_block = RoundedBlock(



            bg_color=(33 / 255, 35 / 255, 45 / 255, 1),



            orientation="horizontal",



            spacing=dp(6),



            padding=dp(6),



            size_hint_y=0.46,



        )

        self._apply_combat_skin(top_block, fill=(0.20, 0.13, 0.12, 0.90), border=(0.88, 0.74, 0.60, 0.15), glow=(1.0, 0.92, 0.84, 0.04), radius=dp(10))

        top_block.add_widget(self._build_stat_calculator("HP", is_hp=True))



        top_block.add_widget(self._build_stat_calculator("Alma", is_hp=False))



        center_block = self._build_effects_block()



        down_block = RoundedBlock(



            bg_color=(33 / 255, 35 / 255, 45 / 255, 1),



            orientation="vertical",



            spacing=dp(6),



            padding=dp(6),



            size_hint_y=0.28,



        )

        self._apply_combat_skin(down_block, fill=(0.20, 0.13, 0.12, 0.90), border=(0.88, 0.74, 0.60, 0.15), glow=(1.0, 0.92, 0.84, 0.04), radius=dp(10))

        mechanics_title = RoundedTitle(

            text="Mecánicas activas", bg_color=(75 / 255, 85 / 255, 99 / 255, 1)

        )

        self._apply_combat_skin(mechanics_title, fill=(0.28, 0.18, 0.16, 0.92), border=(0.92, 0.78, 0.64, 0.16), glow=(1.0, 0.92, 0.84, 0.05), radius=dp(10))

        down_block.add_widget(mechanics_title)



        self.active_mechanics_scroll = ScrollRoundedBlock(



            bg_color=(27 / 255, 28 / 255, 36 / 255, 1), size_hint_y=1



        )

        self._apply_combat_skin(self.active_mechanics_scroll, fill=(0.15, 0.10, 0.09, 0.92), border=(0.88, 0.74, 0.60, 0.12), glow=(1.0, 0.92, 0.84, 0.03), radius=dp(10))

        down_block.add_widget(self.active_mechanics_scroll)



        center_main.add_widget(self.system_title)



        center_main.add_widget(top_block)



        center_main.add_widget(center_block)



        center_main.add_widget(down_block)







        right_main = self._build_right_panel()



        root.add_widget(left_panel)



        root.add_widget(center_main)



        root.add_widget(right_main)



        self.add_widget(root)



        self.mechanics_window_layer = FloatLayout(size_hint=(1, 1))



        self.add_widget(self.mechanics_window_layer)



        self._build_side_tab()







    def _build_left_panel(self):

        def _apply_fantasy_skin(widget, fill=(0.17, 0.11, 0.10, 0.88), border=(0.92, 0.78, 0.64, 0.16), glow=(1.0, 0.92, 0.84, 0.05), radius=dp(10)):
            try:
                if hasattr(widget, "_rf_skin_applied"):
                    return
                widget._rf_skin_applied = True
                with widget.canvas.before:
                    widget._rf_shadow_color = Color(0, 0, 0, 0.18)
                    widget._rf_shadow = RoundedRectangle(radius=[radius])
                    widget._rf_fill_color = Color(*fill)
                    widget._rf_fill = RoundedRectangle(radius=[radius])
                with widget.canvas.after:
                    widget._rf_border_color = Color(*border)
                    widget._rf_border = Line(rounded_rectangle=(0, 0, 0, 0, radius), width=1.2)
                    widget._rf_inner_border_color = Color(0.44, 0.28, 0.22, 0.40)
                    widget._rf_inner_border = Line(rounded_rectangle=(0, 0, 0, 0, max(dp(6), radius - dp(2))), width=0.9)
                    widget._rf_highlight_color = Color(*glow)
                    widget._rf_top_line = Line(points=[], width=1.0)

                def _update_skin(*_args):
                    x, y = widget.pos
                    w, h = widget.size
                    widget._rf_shadow.pos = (x, y - dp(2))
                    widget._rf_shadow.size = (w, h + dp(2))
                    widget._rf_fill.pos = (x, y)
                    widget._rf_fill.size = (w, h)
                    widget._rf_border.rounded_rectangle = (x, y, w, h, radius)
                    widget._rf_inner_border.rounded_rectangle = (
                        x + dp(4),
                        y + dp(4),
                        max(0, w - dp(8)),
                        max(0, h - dp(8)),
                        max(dp(6), radius - dp(2)),
                    )
                    widget._rf_top_line.points = [x + dp(8), y + h - dp(6), x + w - dp(8), y + h - dp(6)]

                widget.bind(pos=_update_skin, size=_update_skin)
                _update_skin()
            except Exception:
                pass



        panel = RoundedBlock(



            bg_color=(27 / 255, 28 / 255, 36 / 255, 1),



            orientation="vertical",



            spacing=dp(6),



            padding=dp(6),



            size_hint_x=0.24,



        )



        _apply_fantasy_skin(panel, fill=(0.15, 0.10, 0.09, 0.84), border=(0.90, 0.76, 0.62, 0.18), glow=(1.0, 0.90, 0.82, 0.04), radius=dp(12))
        title = RoundedTitle(text="Combate", bg_color=(0.31, 0.20, 0.18, 0.92))
        _apply_fantasy_skin(title, fill=(0.28, 0.18, 0.16, 0.92), border=(0.92, 0.78, 0.64, 0.18), glow=(1.0, 0.92, 0.84, 0.05), radius=dp(10))
        try:
            title.label.color = (0.98, 0.93, 0.86, 1)
            title.label.font_size = sp(22)
        except Exception:
            pass
        panel.add_widget(title)







        attrs_block = RoundedBlock(



            bg_color=(40 / 255, 42 / 255, 54 / 255, 1),



            orientation="vertical",



            spacing=dp(4),



            padding=dp(6),



            size_hint_y=0.34,



        )



        _apply_fantasy_skin(attrs_block, fill=(0.20, 0.13, 0.12, 0.88), border=(0.88, 0.74, 0.60, 0.15), glow=(1.0, 0.90, 0.82, 0.04), radius=dp(10))
        attrs_rows = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=1)

        self.attr_value_labels = {}
        cell_title_color = (0.31, 0.22, 0.19, 0.94)
        cell_value_color = (0.24, 0.18, 0.17, 0.94)

        row_specs = [
            ("gauntlet.png", ("Fue", "Des")),
            ("leatherboot.png", ("Con", "Int")),
            ("book.png", ("Sab", "Car")),
            ("", ("Vel", "AC")),
        ]

        for icon_name, attrs_pair in row_specs:
            row = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint_y=1)

            if icon_name:
                icon_box = RoundedBlock(bg_color=(0.26, 0.15, 0.14, 0.92), orientation="vertical", size_hint_x=None, width=dp(42))
                _apply_fantasy_skin(icon_box, fill=(0.26, 0.15, 0.14, 0.92), border=(0.90, 0.76, 0.62, 0.16), glow=(1.0, 0.90, 0.82, 0.04), radius=dp(10))
                icon_anchor = AnchorLayout(anchor_x="center", anchor_y="center")
                icon = Image(
                    source=self._combat_icon_source(icon_name),
                    allow_stretch=True,
                    keep_ratio=True,
                    size_hint=(None, None),
                    size=(dp(22), dp(22)),
                    opacity=0.96,
                )
                icon_box.add_widget(icon_anchor)
                icon_anchor.add_widget(icon)
                row.add_widget(icon_box)
            else:
                row.add_widget(Widget(size_hint_x=None, width=dp(42)))

            for attr in attrs_pair:
                t = RoundedBlock(bg_color=cell_title_color, orientation="vertical")
                _apply_fantasy_skin(t, fill=cell_title_color, border=(0.88, 0.74, 0.60, 0.12), glow=(1.0, 0.92, 0.84, 0.04), radius=dp(10))
                tl = Label(
                    text=attr,
                    font_name="MonBold",
                    color=(0.95, 0.96, 0.97, 1),
                    halign="center",
                    valign="middle",
                )
                tl.bind(size=lambda i, _: setattr(i, "text_size", i.size))
                t.add_widget(tl)
                row.add_widget(t)

                v = RoundedBlock(bg_color=cell_value_color, orientation="vertical")
                _apply_fantasy_skin(v, fill=cell_value_color, border=(0.88, 0.74, 0.60, 0.12), glow=(1.0, 0.92, 0.84, 0.03), radius=dp(10))
                vl = Label(
                    text="0",
                    font_name="MonSemiBold",
                    color=(0.95, 0.96, 0.97, 1),
                    halign="center",
                    valign="middle",
                )
                vl.bind(size=lambda i, _: setattr(i, "text_size", i.size))
                v.add_widget(vl)
                row.add_widget(v)
                self.attr_value_labels[attr] = vl

            attrs_rows.add_widget(row)

        attrs_block.add_widget(attrs_rows)



        panel.add_widget(attrs_block)







        class_block = RoundedBlock(



            bg_color=(40 / 255, 42 / 255, 54 / 255, 1),



            orientation="vertical",



            size_hint_y=None,



            height=dp(36),



            padding=dp(6),



        )



        _apply_fantasy_skin(class_block, fill=(0.24, 0.17, 0.16, 0.92), border=(0.88, 0.74, 0.60, 0.14), glow=(1.0, 0.92, 0.84, 0.04), radius=dp(10))

        self.class_title_label = Label(



            text="-",



            font_name="MonBold",



            font_size=sp(11),



            color=(0.95, 0.96, 0.97, 1),



            halign="center",



            valign="middle",



            shorten=True,



            shorten_from="right",



        )



        self.class_title_label.bind(



            size=lambda i, _: setattr(i, "text_size", (max(0, i.width - dp(6)), None))



        )



        class_block.add_widget(self.class_title_label)



        panel.add_widget(class_block)







        dice_block = RoundedBlock(



            bg_color=(40 / 255, 42 / 255, 54 / 255, 1),



            orientation="vertical",



            spacing=dp(6),



            padding=dp(6),



            size_hint_y=0.56,



        )



        _apply_fantasy_skin(dice_block, fill=(0.20, 0.13, 0.12, 0.90), border=(0.88, 0.74, 0.60, 0.15), glow=(1.0, 0.92, 0.84, 0.04), radius=dp(10))

        self.dice_display = RoundedBlock(



            bg_color=(79 / 255, 109 / 255, 122 / 255, 1),



            orientation="vertical",



            size_hint_y=0.55,



            padding=dp(0),



        )



        _apply_fantasy_skin(self.dice_display, fill=(0.16, 0.11, 0.10, 0.95), border=(0.88, 0.74, 0.60, 0.12), glow=(1.0, 0.92, 0.84, 0.03), radius=dp(10))

        self.dice_results_grid = GridLayout(cols=1, spacing=dp(6), padding=dp(8), size_hint=(1, 1))



        self.dice_display.add_widget(self.dice_results_grid)



        dice_block.add_widget(self.dice_display)



        self._render_dice_results([("-", 0, 20)], animate=False)



        qty_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(36), spacing=dp(6), padding=(dp(6), 0))
        _apply_fantasy_skin(qty_row, fill=(0.24, 0.17, 0.16, 0.92), border=(0.88, 0.74, 0.60, 0.12), glow=(1.0, 0.92, 0.84, 0.03), radius=dp(10))



        qty_lbl = Label(text="Cantidad", font_name="MonBold", size_hint_x=0.55, color=(0.98, 0.93, 0.86, 1), halign="left", valign="middle")
        qty_lbl.bind(size=lambda i, _: setattr(i, "text_size", i.size))
        qty_row.add_widget(qty_lbl)



        dice_qty_input = RoundedTextInput(hint_text="")



        dice_qty_input.size_hint_x = 0.45



        self.dice_count_input = dice_qty_input.text_input



        self.dice_count_input.text = "1"



        self.dice_count_input.input_filter = "int"



        self.dice_count_input.halign = "center"



        self.dice_count_input.bind(text=lambda inst, val: self._normalize_dice_count_input(inst, val))



        qty_row.add_widget(dice_qty_input)



        dice_block.add_widget(qty_row)







        dice_grid = GridLayout(cols=3, spacing=dp(6), size_hint_y=0.45)



        for sides in (4, 6, 8, 10, 12, 20):



            b = GoldButton(text=f"d{sides}", font_size=sp(16))
            _apply_fantasy_skin(b, fill=(0.46, 0.18, 0.20, 0.96), border=(0.98, 0.82, 0.84, 0.18), glow=(0.98, 0.72, 0.74, 0.08), radius=dp(10))



            b.disable_btn_sound = True



            b.bind(on_release=lambda _b, s=sides: self.roll_dice(s))



            dice_grid.add_widget(b)

        dice_block.add_widget(dice_grid)

        panel.add_widget(dice_block)

        self.btn_notes = GoldButton(text="Notas", size_hint_y=None, height=dp(36), font_size=sp(14))
        _apply_fantasy_skin(self.btn_notes, fill=(0.33, 0.16, 0.18, 0.94), border=(0.95, 0.80, 0.70, 0.16), glow=(0.98, 0.90, 0.82, 0.08), radius=dp(10))



        self.btn_notes.bind(on_release=lambda _x: self.open_notes_window())



        self.btn_load_character = GoldButton(



            text="Cargar personaje", size_hint_y=None, height=dp(48), font_size=sp(12)



        )
        _apply_fantasy_skin(self.btn_load_character, fill=(0.28, 0.17, 0.14, 0.94), border=(0.95, 0.80, 0.70, 0.16), glow=(0.98, 0.90, 0.82, 0.08), radius=dp(10))



        self._enable_button_text_wrap(self.btn_load_character)



        self.btn_load_character.bind(on_release=lambda _x: self.open_character_selector())



        self.btn_inventory = GoldButton(text="Inventario", size_hint_y=None, height=dp(36))
        _apply_fantasy_skin(self.btn_inventory, fill=(0.28, 0.17, 0.14, 0.94), border=(0.95, 0.80, 0.70, 0.16), glow=(0.98, 0.90, 0.82, 0.08), radius=dp(10))



        self.btn_inventory.bind(on_release=lambda _x: self.open_inventory_window())



        



        self.btn_system = GoldButton(text="Sistema", size_hint_y=None, height=dp(36))
        _apply_fantasy_skin(self.btn_system, fill=(0.28, 0.17, 0.14, 0.94), border=(0.95, 0.80, 0.70, 0.16), glow=(0.98, 0.90, 0.82, 0.08), radius=dp(10))



        self.system_dropdown = DropDown()



        for system_name in self.available_systems:



            ob = Button(text=system_name, size_hint_y=None, height=dp(36))



            ob.bind(on_release=lambda btn, dd=self.system_dropdown: dd.select(btn.text))



            self.system_dropdown.add_widget(ob)



        self.system_dropdown.bind(on_select=self._on_system_selected)



        self.btn_system.bind(on_release=self.system_dropdown.open)



        self.btn_finish = GoldButton(text="Finalizar", size_hint_y=None, height=dp(36))
        _apply_fantasy_skin(self.btn_finish, fill=(0.40, 0.18, 0.18, 0.95), border=(0.98, 0.84, 0.76, 0.18), glow=(0.98, 0.88, 0.82, 0.08), radius=dp(10))



        self.btn_finish.bind(on_release=self.ask_finish_combat)



        return panel







    def _play_btn_sound(self):



        app = App.get_running_app()



        if hasattr(app, "btn_sound") and app.btn_sound:



            app.btn_sound.stop()



            app.btn_sound.play()







    def open_notes_window(self):



        if self._campaign_notes_window is None:



            self._campaign_notes_window = CampaignNotesWindow(



                play_sound_cb=self._play_btn_sound,



                notes_only=True,



            )



        self._campaign_notes_window.open()







    def _build_side_tab(self):



        self._side_tab_overlay = FloatLayout(size_hint=(1, 1))



        self.add_widget(self._side_tab_overlay)







        self._side_tab_rail = BoxLayout(size_hint=(None, 1), width=self._side_tab_rail_w)

        with self._side_tab_rail.canvas.before:

            self._side_tab_rail_fill = Color(0.22, 0.12, 0.11, 0.96)

            self._side_tab_rail_bg = RoundedRectangle(

                pos=self._side_tab_rail.pos, size=self._side_tab_rail.size, radius=[0, dp(10), dp(10), 0]

            )

        with self._side_tab_rail.canvas.after:

            self._side_tab_rail_border_color = Color(0.90, 0.76, 0.62, 0.18)

            self._side_tab_rail_border = Line(rounded_rectangle=(0, 0, 0, 0, dp(10)), width=1.1)

        self._side_tab_rail.bind(

            pos=lambda inst, _v: (setattr(self._side_tab_rail_bg, "pos", inst.pos), setattr(self._side_tab_rail_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, dp(10)))),

            size=lambda inst, _v: (setattr(self._side_tab_rail_bg, "size", inst.size), setattr(self._side_tab_rail_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, dp(10)))),

        )

        self._side_tab_overlay.add_widget(self._side_tab_rail)

        self._side_tab_panel = BoxLayout(

            orientation="vertical",

            spacing=dp(6),

            padding=dp(8),

            size_hint=(None, 1),

            width=self._side_tab_panel_w,

            pos=(-self._side_tab_panel_w, 0),

        )

        with self._side_tab_panel.canvas.before:

            self._side_tab_panel_fill = Color(0.14, 0.09, 0.08, 0.97)

            self._side_tab_panel_bg = RoundedRectangle(

                pos=self._side_tab_panel.pos, size=self._side_tab_panel.size, radius=[0, dp(12), dp(12), 0]

            )

        with self._side_tab_panel.canvas.after:

            self._side_tab_panel_border_color = Color(0.90, 0.76, 0.62, 0.18)

            self._side_tab_panel_border = Line(rounded_rectangle=(0, 0, 0, 0, dp(12)), width=1.2)

            self._side_tab_panel_inner_color = Color(0.46, 0.30, 0.24, 0.28)

            self._side_tab_panel_inner = Line(rounded_rectangle=(0, 0, 0, 0, dp(10)), width=0.9)

        self._side_tab_panel.bind(

            pos=lambda inst, _v: (
                setattr(self._side_tab_panel_bg, "pos", inst.pos),
                setattr(self._side_tab_panel_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, dp(12))),
                setattr(self._side_tab_panel_inner, "rounded_rectangle", (inst.x + dp(4), inst.y + dp(4), max(0, inst.width - dp(8)), max(0, inst.height - dp(8)), dp(10))),
            ),

            size=lambda inst, _v: (
                setattr(self._side_tab_panel_bg, "size", inst.size),
                setattr(self._side_tab_panel_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, dp(12))),
                setattr(self._side_tab_panel_inner, "rounded_rectangle", (inst.x + dp(4), inst.y + dp(4), max(0, inst.width - dp(8)), max(0, inst.height - dp(8)), dp(10))),
            ),

        )

        if not hasattr(self, "btn_session"):
            self.btn_session = GoldButton(text="Partida", size_hint_y=None, height=dp(40))
            self.btn_session.bind(on_release=lambda *_: self._go_session())
            self._apply_combat_skin(self.btn_session, fill=(0.28, 0.18, 0.24, 0.96), border=(0.95, 0.80, 0.70, 0.16))

        for btn in (self.btn_notes, self.btn_load_character, self.btn_inventory, self.btn_system, self.btn_session, self.btn_finish):

            if btn.parent:

                btn.parent.remove_widget(btn)

            btn.size_hint_y = None

            btn.height = dp(48) if btn is self.btn_load_character else dp(40)

            self._side_tab_panel.add_widget(btn)

        self._side_tab_panel.add_widget(Label(text="", size_hint_y=1))

        self._side_tab_overlay.add_widget(self._side_tab_panel)

        self._side_tab_handle = Button(

            text="?",

            size_hint=(None, None),

            size=(self._side_tab_rail_w, dp(54)),

            pos=(0, max(dp(16), self.height - dp(120))),

        )

        try:

            self._side_tab_handle.font_name = "MonBold"

            self._side_tab_handle.font_size = sp(18)

        except Exception:

            pass

        self._apply_combat_skin(self._side_tab_handle, fill=(0.36, 0.18, 0.18, 0.96), border=(0.95, 0.80, 0.70, 0.18), glow=(0.98, 0.90, 0.82, 0.08), radius=dp(10))

        self._side_tab_handle.bind(on_release=lambda _x: self.toggle_side_tab())

        self._side_tab_overlay.add_widget(self._side_tab_handle)

        self.bind(size=lambda *_: self._update_side_tab_geometry())



        self._update_side_tab_geometry()







    def _update_side_tab_geometry(self):



        if not hasattr(self, "_side_tab_panel"):



            return



        self._side_tab_rail.pos = (0, 0)



        self._side_tab_rail.height = self.height



        self._side_tab_panel.height = self.height



        self._side_tab_panel.y = 0



        self._side_tab_panel.x = 0 if self._side_tab_open else -self._side_tab_panel.width



        self._side_tab_handle.y = max(dp(16), self.height - dp(120))



        self._side_tab_handle.x = self._side_tab_panel.width if self._side_tab_open else 0







    def toggle_side_tab(self):



        if self._side_tab_open:



            self.close_side_tab()



        else:



            self.open_side_tab()







    def open_side_tab(self):



        self._side_tab_open = True



        Animation.cancel_all(self._side_tab_panel, "x")



        Animation.cancel_all(self._side_tab_handle, "x")



        Animation(x=0, duration=0.18).start(self._side_tab_panel)



        Animation(x=self._side_tab_panel.width, duration=0.18).start(self._side_tab_handle)







    def close_side_tab(self):



        self._side_tab_open = False



        Animation.cancel_all(self._side_tab_panel, "x")



        Animation.cancel_all(self._side_tab_handle, "x")



        Animation(x=-self._side_tab_panel.width, duration=0.18).start(self._side_tab_panel)



        Animation(x=0, duration=0.18).start(self._side_tab_handle)







    def on_leave(self):



        pass







    def _build_right_panel(self):



        right_main = RoundedBlock(



            bg_color=(27 / 255, 28 / 255, 36 / 255, 1),



            orientation="vertical",



            spacing=dp(6),



            padding=dp(6),



            size_hint_x=0.37,



        )

        self._apply_combat_skin(right_main, fill=(0.14, 0.09, 0.08, 0.86), border=(0.90, 0.76, 0.62, 0.18), glow=(1.0, 0.92, 0.84, 0.05), radius=dp(12))

        top = RoundedBlock(



            bg_color=(33 / 255, 35 / 255, 45 / 255, 1),



            orientation="horizontal",



            spacing=dp(6),



            padding=dp(6),



            size_hint_y=0.76,



        )

        self._apply_combat_skin(top, fill=(0.20, 0.13, 0.12, 0.90), border=(0.88, 0.74, 0.60, 0.15), glow=(1.0, 0.92, 0.84, 0.04), radius=dp(10))

        spells_block = RoundedBlock(



            bg_color=(40 / 255, 42 / 255, 54 / 255, 1),



            orientation="vertical",



            spacing=dp(6),



            padding=dp(6),



            size_hint_x=0.5,



        )

        self._apply_combat_skin(spells_block, fill=(0.20, 0.13, 0.12, 0.92), border=(0.90, 0.76, 0.62, 0.14), glow=(1.0, 0.92, 0.84, 0.04), radius=dp(10))

        spells_title = RoundedTitle(



            text="Hechizos", bg_color=(75 / 255, 85 / 255, 99 / 255, 1)



        )

        self._apply_combat_skin(spells_title, fill=(0.28, 0.18, 0.16, 0.92), border=(0.92, 0.78, 0.64, 0.16), glow=(1.0, 0.92, 0.84, 0.05), radius=dp(10))
        self._apply_title_icon_only(spells_title, "hat.png", height=dp(52), icon_scale=0.74)



        spells_block.add_widget(spells_title)



        self.grimorio_button = GoldButton(



            text="Elige un grimorio", size_hint_y=None, height=dp(164), font_size=sp(14)



        )

        self._apply_combat_skin(self.grimorio_button, fill=(0.28, 0.17, 0.14, 0.94), border=(0.95, 0.80, 0.70, 0.16), glow=(0.98, 0.90, 0.82, 0.08), radius=dp(10))

        # GoldButton pisa kwargs en su __init__; forzamos este boton puntual.



        self.grimorio_button.height = dp(50)



        self.grimorio_button.font_size = sp(16)



        self._enable_button_text_wrap(self.grimorio_button)



        self.grimorio_dropdown = DropDown()



        self.grimorio_button.bind(on_release=self.grimorio_dropdown.open)



        spells_block.add_widget(self.grimorio_button)



        self.grimorio_spells_scroll = ScrollRoundedBlock(



            bg_color=(79 / 255, 109 / 255, 122 / 255, 1), size_hint_y=1



        )

        self._apply_combat_skin(self.grimorio_spells_scroll, fill=(0.15, 0.10, 0.09, 0.92), border=(0.88, 0.74, 0.60, 0.12), glow=(1.0, 0.92, 0.84, 0.03), radius=dp(10))

        spells_block.add_widget(self.grimorio_spells_scroll)







        skills_block = RoundedBlock(



            bg_color=(40 / 255, 42 / 255, 54 / 255, 1),



            orientation="vertical",



            spacing=dp(6),



            padding=dp(6),



            size_hint_x=0.5,



        )

        self._apply_combat_skin(skills_block, fill=(0.20, 0.13, 0.12, 0.92), border=(0.90, 0.76, 0.62, 0.14), glow=(1.0, 0.92, 0.84, 0.04), radius=dp(10))

        skills_title = RoundedTitle(



            text="Habilidades", bg_color=(75 / 255, 85 / 255, 99 / 255, 1)



        )

        self._apply_combat_skin(skills_title, fill=(0.28, 0.18, 0.16, 0.92), border=(0.92, 0.78, 0.64, 0.16), glow=(1.0, 0.92, 0.84, 0.05), radius=dp(10))
        self._apply_title_icon_only(skills_title, "opengrimoire.png", height=dp(52), icon_scale=0.74)



        skills_block.add_widget(skills_title)



        self.skills_toggle_btn = GoldButton(



            text="Habilidades de clase",



            size_hint_y=None,



            height=dp(164),



            font_size=sp(14),



        )

        self._apply_combat_skin(self.skills_toggle_btn, fill=(0.28, 0.17, 0.14, 0.94), border=(0.95, 0.80, 0.70, 0.16), glow=(0.98, 0.90, 0.82, 0.08), radius=dp(10))

        # GoldButton pisa kwargs en su __init__; forzamos este boton puntual.



        self.skills_toggle_btn.height = dp(50)



        self.skills_toggle_btn.font_size = sp(16)



        self._enable_button_text_wrap(self.skills_toggle_btn)



        self.skills_toggle_btn.bind(on_release=self._toggle_skills_source)



        skills_block.add_widget(self.skills_toggle_btn)



        self.skills_scroll = ScrollRoundedBlock(



            bg_color=(79 / 255, 109 / 255, 122 / 255, 1), size_hint_y=1



        )

        self._apply_combat_skin(self.skills_scroll, fill=(0.15, 0.10, 0.09, 0.92), border=(0.88, 0.74, 0.60, 0.12), glow=(1.0, 0.92, 0.84, 0.03), radius=dp(10))

        skills_block.add_widget(self.skills_scroll)



        top.add_widget(spells_block)



        top.add_widget(skills_block)







        bot = RoundedBlock(



            bg_color=(33 / 255, 35 / 255, 45 / 255, 1),



            orientation="vertical",



            spacing=dp(6),



            padding=dp(6),



            size_hint_y=0.24,



        )

        self._apply_combat_skin(bot, fill=(0.20, 0.13, 0.12, 0.90), border=(0.88, 0.74, 0.60, 0.15), glow=(1.0, 0.92, 0.84, 0.04), radius=dp(10))

        equipped_title = RoundedTitle(

            text="Armas equipadas", bg_color=(75 / 255, 85 / 255, 99 / 255, 1)

        )

        self._apply_combat_skin(equipped_title, fill=(0.28, 0.18, 0.16, 0.92), border=(0.92, 0.78, 0.64, 0.16), glow=(1.0, 0.92, 0.84, 0.05), radius=dp(10))

        bot.add_widget(equipped_title)

        self.equipped_items_scroll = ScrollRoundedBlock(



            bg_color=(79 / 255, 109 / 255, 122 / 255, 1), size_hint_y=1



        )

        self._apply_combat_skin(self.equipped_items_scroll, fill=(0.15, 0.10, 0.09, 0.92), border=(0.88, 0.74, 0.60, 0.12), glow=(1.0, 0.92, 0.84, 0.03), radius=dp(10))

        bot.add_widget(self.equipped_items_scroll)



        right_main.add_widget(top)



        right_main.add_widget(bot)



        return right_main



    # ==============================



    # Inventario (ventana secundaria)



    # ==============================



    def _load_inventory_reference_data(self):



        armas_list, grimorios_list, propiedades_list = [], [], []



        self._bundle_limits = {}



        try:



            wb = load_workbook(os.path.join(CW_DATA_DIR, "Objetos.xlsx"), data_only=True)



            if "InfoArmas" in wb.sheetnames:



                ws_armas = wb["InfoArmas"]



                armas_list = [row[0] for row in ws_armas.iter_rows(min_row=2, values_only=True) if row and row[0]]



            if "InfoGrimorios" in wb.sheetnames:



                ws_grim = wb["InfoGrimorios"]



                grimorios_list = [row[0] for row in ws_grim.iter_rows(min_row=2, values_only=True) if row and row[0]]



            if "Propiedades" in wb.sheetnames:



                ws_props = wb["Propiedades"]



                for row in ws_props.iter_rows(min_row=2, values_only=True):



                    if row and row[0] and row[1] and row[2]:



                        propiedades_list.append({



                            "Propiedad": row[0],



                            "Rareza": str(row[1]).lower().split(","),



                            "Arma": [str(x).strip() for x in str(row[2]).split(",")],



                        })



            if "Bundles" in wb.sheetnames:



                ws_bun = wb["Bundles"]



                for row in ws_bun.iter_rows(min_row=2, values_only=True):



                    if not row: continue



                    nombre = row[0]; slots = row[1]



                    if not nombre: continue



                    try:



                        limit = int(slots) if slots is not None and str(slots).strip() != "" else None



                    except Exception:



                        limit = None



                    self._bundle_limits[str(nombre)] = limit



        except Exception:



            pass



                # Normalizar listas/tablas para comparaciones robustas



        try:



            self._bundle_limits = {str(k): (None if (v is None or str(v).strip() in ("", "0")) else int(v)) for k, v in (self._bundle_limits or {}).items()}



        except Exception:



            pass



        try:



            self._bundle_limits_norm = {self._normalize_text(k): v for k, v in (self._bundle_limits or {}).items()}



        except Exception:



            self._bundle_limits_norm = {}



        try:



            self._armas_norm = {self._normalize_text(x) for x in (armas_list or [])}



            self._grimorios_norm = {self._normalize_text(x) for x in (grimorios_list or [])}



        except Exception:



            self._armas_norm, self._grimorios_norm = set(), set()



        return armas_list, grimorios_list, propiedades_list



    def _infer_item_slot_excel(self, nombre):



        try:



            wb = load_workbook(os.path.join(CW_DATA_DIR, "Objetos.xlsx"), data_only=True)



            if "Equipables" not in wb.sheetnames:



                return None



            ws = wb["Equipables"]



            for row in ws.iter_rows(min_row=2, values_only=True):



                if not row:



                    continue



                nombre_excel, slot, _otorga_ac, _set_completo = row



                if nombre_excel and str(nombre_excel).strip().lower() == str(nombre).strip().lower():



                    return slot



        except Exception:



            return None



        return None







    def _inventory_set_slots_from_data(self, inv_slots):



        inv_list = list(self.character_data.get("inventory", []) or [])



        for obj in inv_list[:]:



            btn = inv_slots.first_empty_slot()



            if not btn:



                break



            btn.slot_data = obj



            qty = int(obj.get("cantidad", 1) or 1)



            btn.text = f"{obj.get('nombre','Objeto')} x{qty}"







    def _inventory_add_object_to_ui(self, inv_slots, objeto):



        btn = inv_slots.first_empty_slot()



        if not btn:



            self._show_simple_message("Inventario lleno", "No hay espacios visuales disponibles.")



            return False



        btn.slot_data = objeto



        qty = int(objeto.get("cantidad", 1) or 1)



        btn.text = f"{objeto.get('nombre','Objeto')} x{qty}"



        return True







    def _show_simple_message(self, title, message):



        ly = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))



        ly.add_widget(Label(text=message, font_name="MonSemiBold"))



        ok = GoldButton(text="Aceptar", size_hint_y=None, height=dp(36))



        ly.add_widget(ok)



        pop = StyledPopup(title=title, content=ly, size_hint=(None, None), size=(dp(380), dp(180)), auto_dismiss=False)



        ok.bind(on_release=pop.dismiss)



        pop.open()







    def _equip_from_inventory(self, slot_name, objeto):



        inv = self.character_data.setdefault("inventory", [])



        # Mueve el objeto desde el inventario al slot correspondiente



        try:



            _ = int(objeto.get("cantidad", 1) or 1)



        except Exception:



            pass



        eq = self.character_data.setdefault("equipment", {})



        previous = eq.get(slot_name)



        eq[slot_name] = objeto



        # Saca el objeto equipado del inventario visual y de datos



        try:



            inv.remove(objeto)



        except Exception:



            pass



        if previous:



            inv.append(previous)



        self._save_character_file()



        self._render_equipped_items_panel()



        self._refresh_grimorio_dropdown()



        ui = self._inventory_ui or {}



        slots = ui.get("slots")



        if slots and previous:



            self._inventory_add_object_to_ui(slots, previous)



        if slots:



            slots.remove_object(objeto)

    def open_inventory_window(self):



        win = self._open_mechanic_window(self._inventory_window_key, "[color=FFD700]Inventario[/color]")



        c = win["content"]



        try:

            win.get("panel").size = (dp(460), dp(510))

            self._ensure_panel_inside(win.get("panel"))

        except Exception:

            pass



        c.clear_widgets()



































        armas_list, grimorios_list, propiedades_list = self._load_inventory_reference_data()







        # Titulo



        title = InventoryTitle("Inventario")



        c.add_widget(title)







        # Fila Tier



        from kivy.uix.spinner import Spinner



        tier_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(38), spacing=dp(6))



        tier_row.add_widget(Label(text="Mochila", font_name="MonBold", size_hint_x=0.35))



        tier_spinner = Spinner(text="Tier 0", values=[f"Tier {i}" for i in range(6)], size_hint_x=0.65)



        tier_row.add_widget(tier_spinner)



        c.add_widget(tier_row)







        # Slots (altura fija dentro del scroll)



        slots = InventorySlots(parent_screen=self, tier=0, num_cols=2)



        slots.parent_screen = self



        slots.equip_callback = self._equip_from_inventory



        slots.size_hint_y = None



        slots.height = dp(220)



        c.add_widget(slots)







        # Input aÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â±adir



        inv_input = InventoryInputRow(



            inventory_slots=slots,



            armas_list=armas_list,



            grimorios_list=grimorios_list,



            propiedades_list=propiedades_list,



        )



        c.add_widget(inv_input)

                                # Botón Bundle (junto al input)
        from kivy.metrics import dp as _dp
        from kivy.uix.button import Button as KButton
        _h = _dp(36)
        self._bundle_icon_closed = os.path.join(ROOT_DIR, "assets", "images", "bundle.png")
        self._bundle_icon_open = os.path.join(ROOT_DIR, "assets", "images", "Bundleopen.png")
        icon_path = self._bundle_icon_closed
        if os.path.exists(icon_path):
            bundle_btn = KButton(text="", size_hint_x=None, width=_h, height=_h,
                                 background_normal=icon_path, background_down=icon_path,
                                 border=(0,0,0,0))
        else:
            bundle_btn = KButton(text="Bundle", size_hint_x=None, width=_h, height=_h)
        self._bundle_btn = bundle_btn
        bundle_btn.bind(on_release=lambda _x: self.open_bundle_slots_window())
        inv_input.add_widget(bundle_btn)







        # Info



        info = InfoBox(height=dp(160))



        info.parent_screen = self



        c.add_widget(info)







        self._inventory_ui = {"slots": slots, "input": inv_input, "tier": tier_spinner, "info": info}







        def on_add(_instance):



            name_input = inv_input.text_input



            if not (name_input.text or "").strip():



                return



            self._open_inventory_rareza_popup(slots, name_input)



        inv_input.on_add_callback = on_add







        def on_tier_change(_sp, text):



            try:



                tier = int(str(text).split(" ")[1])



            except Exception:



                tier = 0



            self.character_data["inventory_tier"] = tier



            slots.set_tier(tier)



            self._inventory_set_slots_from_data(slots)



        tier_spinner.bind(text=on_tier_change)







        init_tier = int(
            self.character_data.get(
                "inventory_tier",
                self.character_data.get("tier_mochila", 0),
            )
            or 0
        )

        def _apply_fantasy_skin(widget, fill=(0.17, 0.11, 0.10, 0.88), border=(0.92, 0.78, 0.64, 0.16), glow=(1.0, 0.92, 0.84, 0.05), radius=dp(10)):
            try:
                if hasattr(widget, "_rf_skin_applied"):
                    return
                widget._rf_skin_applied = True
                with widget.canvas.before:
                    widget._rf_shadow_color = Color(0, 0, 0, 0.24)
                    widget._rf_shadow = RoundedRectangle(radius=[radius])
                    widget._rf_fill_color = Color(*fill)
                    widget._rf_fill = RoundedRectangle(radius=[radius])
                    widget._rf_glow_color = Color(*glow)
                    widget._rf_glow = RoundedRectangle(radius=[max(dp(4), radius - dp(2))])
                with widget.canvas.after:
                    widget._rf_border_color = Color(*border)
                    widget._rf_border = Line(rounded_rectangle=(0, 0, 0, 0, radius), width=1.0)
                    widget._rf_inner_border_color = Color(0.44, 0.28, 0.22, 0.55)
                    widget._rf_inner_border = Line(rounded_rectangle=(0, 0, 0, 0, max(dp(6), radius - dp(2))), width=1.0)

                def _update_skin(*_args):
                    x, y = widget.pos
                    w, h = widget.size
                    widget._rf_shadow.pos = (x, y - dp(2))
                    widget._rf_shadow.size = (w, h + dp(2))
                    widget._rf_fill.pos = (x, y)
                    widget._rf_fill.size = (w, h)
                    widget._rf_glow.pos = (x + dp(4), y + h * 0.56)
                    widget._rf_glow.size = (max(0, w - dp(8)), max(0, h * 0.18))
                    widget._rf_border.rounded_rectangle = (x, y, w, h, radius)
                    widget._rf_inner_border.rounded_rectangle = (
                        x + dp(4),
                        y + dp(4),
                        max(0, w - dp(8)),
                        max(0, h - dp(8)),
                        max(dp(6), radius - dp(2)),
                    )

                widget.bind(pos=_update_skin, size=_update_skin)
                _update_skin()
            except Exception:
                pass



        tier_spinner.text = f"Tier {init_tier}"



        slots.set_tier(init_tier)



        self._inventory_set_slots_from_data(slots)







        # Permitir que slot popups usen este panel de info



        self.info_box = info







    def _has_unlocked_bundle(self):



        for it in self.character_data.get("inventory", []) or []:



            if isinstance(it, dict) and it.get("tipo") == "bundle" and not it.get("bundle_locked"):



                return True



        return False







    def _recompute_bundle_locks_in_inventory(self):



        bundles = [it for it in (self.character_data.get("inventory", []) or []) if isinstance(it, dict) and it.get("tipo") == "bundle"]



        if not bundles:



            return



        unlocked = [b for b in bundles if not b.get("bundle_locked")]



        if len(unlocked) == 0:



            bundles[0]["bundle_locked"] = False



        elif len(unlocked) > 1:



            keep = unlocked[0]



            for b in bundles:



                b["bundle_locked"] = (b is not keep)







    def _get_active_bundle(self):



        for it in self.character_data.get("inventory", []) or []:



            if isinstance(it, dict) and it.get("tipo") == "bundle" and not it.get("bundle_locked"):



                return it



        return None







    def open_bundle_window(self, bundle):



        key = f"bundle:{id(bundle)}"



        name = str(bundle.get("nombre", "Saco"))



        win = self._open_mechanic_window(key, f"[color=FFD700]{name}[/color]")



        c = win["content"]



        c.clear_widgets()



        limit = None



        if hasattr(self, "_bundle_limits"):



            limit = getattr(self, "_bundle_limits_norm", {}).get(self._normalize_text(name))



        cap = "sin lÃƒÂ­mite" if limit is None else str(limit)



        self._add_text_line(c, f"Capacidad: {cap}")



        self._render_bundle_window_content(bundle, c, limit)







    def _render_bundle_window_content(self, bundle, container, limit=None):



        items = bundle.setdefault("bundle_items", [])



        if not items:



            self._add_text_line(container, "Sin objetos en el saco.")



            return



        for it in items:



            try:



                nombre = str(it.get("nombre", "Objeto"))



                cant = int(it.get("cantidad", 1) or 1)



            except Exception:



                nombre, cant = str(it), 1



            self._add_text_line(container, f"- {nombre} x{cant}")







    def move_item_to_bundle(self, bundle, item, cantidad):



        bundle_items = bundle.setdefault("bundle_items", [])



        name = str(bundle.get("nombre", ""))



        limit = None



        if hasattr(self, "_bundle_limits"):



            limit = getattr(self, "_bundle_limits_norm", {}).get(self._normalize_text(name))



        existing_names = {str(x.get("nombre", "")) for x in bundle_items}



        is_new_type = str(item.get("nombre", "")) not in existing_names



        if limit is not None and is_new_type and len(existing_names) >= int(limit):



            self._show_simple_message("Saco lleno", "No hay espacio para un nuevo tipo de objeto.")



            return



        cantidad = max(1, int(cantidad or 1))



        moved = min(cantidad, int(item.get("cantidad", 1) or 1))



        if moved <= 0:



            return



        for it in bundle_items:



            if str(it.get("nombre", "")) == str(item.get("nombre", "")):



                it["cantidad"] = int(it.get("cantidad", 0) or 0) + moved



                break



        else:



            bundle_items.append({"nombre": item.get("nombre", "Objeto"), "cantidad": moved, "tipo": item.get("tipo", "comun")})



        item["cantidad"] = int(item.get("cantidad", 1) or 1) - moved



        if item["cantidad"] <= 0:



            try:



                self.character_data.setdefault("inventory", []).remove(item)



            except Exception:



                pass



        self._save_character_file()



        key = f"bundle:{id(bundle)}"



        if key in getattr(self, "_mechanic_windows", {}):



            win = self._mechanic_windows[key]



            c = win["content"]



            c.clear_widgets()



            self._render_bundle_window_content(bundle, c, limit)



    def _open_inventory_rareza_popup(self, slots, name_input):



        # Bypass para bundles: sin popup, sin rareza ni cantidad



        try:



            nombre = str(name_input.text or "").strip()



            # Asegurar tablas en memoria



            if not getattr(self, "_bundle_limits_norm", None):



                self._load_inventory_reference_data()



            is_bundle = False



            if nombre:



                nombre_norm = self._normalize_text(nombre)



                # 1) Tabla precargada



                if getattr(self, "_bundle_limits_norm", None) and nombre_norm in self._bundle_limits_norm:

                    is_bundle = True

                # 2) Fallback leyendo Excel directamente



                if not is_bundle:

                    try:

                        from openpyxl import load_workbook

                        wb = load_workbook(os.path.join(CW_DATA_DIR, "Objetos.xlsx"), data_only=True)

                        if "Bundles" in wb.sheetnames:

                            ws = wb["Bundles"]

                            names = {self._normalize_text(row[0]) for row in ws.iter_rows(min_row=2, values_only=True) if row and row[0]}

                            if nombre_norm in names:

                                is_bundle = True

                    except Exception:

                        pass

                if is_bundle:



                    inv = self.character_data.setdefault("inventory", [])



                    if any(isinstance(it, dict) and it.get("tipo") == "bundle" for it in inv):



                        self._show_simple_message("Sacos", "Solo puedes tener un saco.")



                        return



                    self._generar_objeto_con_rareza("Comun", 1, name_input, slots)



                    return



        except Exception:



            pass



        # Popup por defecto (no bundle)



        from kivy.uix.spinner import Spinner



        ly = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))



        rareza = Spinner(text="Comun", values=("Comun", "Raro", "Epico", "Legendario"), size_hint_y=None, height=dp(36))



        cantidad = TextInput(text="1", input_filter="int", size_hint_y=None, height=dp(36))



        ly.add_widget(rareza)



        ly.add_widget(cantidad)



        row = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(6))



        by = GoldButton(text="Confirmar")



        bn = GoldButton(text="Cancelar")



        row.add_widget(by)



        row.add_widget(bn)



        ly.add_widget(row)



        pop = StyledPopup(title="Seleccionar Rareza", content=ly, size_hint=(None, None), size=(dp(360), dp(200)), auto_dismiss=False)



        def confirm(_x):



            pop.dismiss()



            self._generar_objeto_con_rareza(rareza.text, cantidad.text, name_input, slots)



        by.bind(on_release=confirm)



        bn.bind(on_release=pop.dismiss)



        pop.open()







    def _enable_button_text_wrap(self, button):



        def _update(*_):



            button.text_size = (max(0, button.width - dp(14)), None)



            button.halign = "center"



            button.valign = "middle"







        button.bind(size=_update, text=_update)



        Clock.schedule_once(lambda *_: _update(), 0)







    def _build_stat_calculator(self, stat_name, is_hp):



        panel = RoundedBlock(



            bg_color=(34 / 255, 35 / 255, 45 / 255, 1),



            orientation="vertical",



            spacing=dp(6),



            padding=dp(6),



            size_hint_x=0.5,



        )



        panel.bind(on_touch_down=lambda i, t, hp=is_hp: self._on_calc_touch(i, t, hp))

        self._apply_combat_skin(panel, fill=(0.20, 0.13, 0.12, 0.92), border=(0.90, 0.76, 0.62, 0.15), glow=(1.0, 0.92, 0.84, 0.04), radius=dp(10))

        stat_title = RoundedTitle(



            text=stat_name, bg_color=(75 / 255, 85 / 255, 99 / 255, 1)



        )

        self._apply_combat_skin(stat_title, fill=((0.28, 0.24, 0.10, 0.92) if is_hp else (0.16, 0.28, 0.38, 0.92)), border=(0.95, 0.82, 0.70, 0.18), glow=(0.98, 0.92, 0.84, 0.05), radius=dp(10))

        stat_title.height = dp(34)



        panel.add_widget(stat_title)



        row = BoxLayout(



            orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(32)



        )



        total_box = RoundedBlock(



            bg_color=(



                (52 / 255, 72 / 255, 58 / 255, 1)



                if is_hp



                else (45 / 255, 66 / 255, 80 / 255, 1)



            ),



            orientation="vertical",



            size_hint_x=0.5,



        )

        self._apply_combat_skin(total_box, fill=((0.27, 0.35, 0.16, 0.95) if is_hp else (0.18, 0.27, 0.35, 0.95)), border=(0.95, 0.82, 0.70, 0.14), glow=(0.98, 0.92, 0.84, 0.04), radius=dp(10))

        current_box = RoundedBlock(



            bg_color=(



                (62 / 255, 102 / 255, 71 / 255, 1)



                if is_hp



                else (55 / 255, 86 / 255, 106 / 255, 1)



            ),



            orientation="vertical",



            size_hint_x=0.5,



        )

        self._apply_combat_skin(current_box, fill=((0.40, 0.60, 0.14, 0.96) if is_hp else (0.16, 0.46, 0.66, 0.96)), border=(0.98, 0.86, 0.76, 0.14), glow=(0.98, 0.92, 0.84, 0.05), radius=dp(10))

        total_label = Label(



            text="Total: 0",



            font_name="MonBold",



            color=(1, 1, 1, 1),



            halign="center",



            valign="middle",



        )



        total_label.bind(size=lambda i, _: setattr(i, "text_size", i.size))



        total_box.add_widget(total_label)



        current_label = Label(



            text="0",



            font_name="MonBold",



            color=(1, 1, 1, 1),



            halign="center",



            valign="middle",



        )



        current_label.bind(size=lambda i, _: setattr(i, "text_size", i.size))



        current_box.add_widget(current_label)



        row.add_widget(total_box)



        row.add_widget(current_box)



        panel.add_widget(row)



        buttons = GridLayout(cols=4, spacing=dp(4), size_hint_y=1)



        for key in (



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



        ):



            b = GoldButton(text=key, font_size=sp(14), size_hint_y=None, height=dp(36))

            self._apply_combat_skin(b, fill=((0.17, 0.36, 0.58, 0.96) if key in ("+", "=") else (0.40, 0.18, 0.18, 0.95) if key in ("-", "*", "/", "C") else (0.28, 0.18, 0.15, 0.95)), border=(0.95, 0.82, 0.72, 0.16), glow=(0.98, 0.90, 0.82, 0.05), radius=dp(10))



            b.bind(



                on_release=lambda _b, value=key, hp=is_hp: self.handle_calc_button(



                    hp, value



                )



            )



            buttons.add_widget(b)



        panel.add_widget(buttons)



        if is_hp:



            self.hp_total_label, self.hp_current_label, self.hp_operation_label = (



                total_label,



                current_label,



                current_label,



            )



        else:



            (



                self.alma_total_label,



                self.alma_current_label,



                self.alma_operation_label,



            ) = (total_label, current_label, current_label)



        return panel







    def _build_effects_block(self):



        block = RoundedBlock(



            bg_color=(33 / 255, 35 / 255, 45 / 255, 1),



            orientation="vertical",



            spacing=dp(6),



            padding=dp(6),



            size_hint_y=0.26,



        )



        self._apply_combat_skin(block, fill=(0.20, 0.13, 0.12, 0.90), border=(0.88, 0.74, 0.60, 0.15), glow=(1.0, 0.92, 0.84, 0.04), radius=dp(10))

        effects_title = RoundedTitle(
            text="Efectos de estado", bg_color=(75 / 255, 85 / 255, 99 / 255, 1)
        )
        self._apply_combat_skin(effects_title, fill=(0.28, 0.18, 0.16, 0.92), border=(0.92, 0.78, 0.64, 0.16), glow=(1.0, 0.92, 0.84, 0.05), radius=dp(10))
        block.add_widget(effects_title)



        row = BoxLayout(



            orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(34)



        )
        self._apply_combat_skin(row, fill=(0.24, 0.17, 0.16, 0.90), border=(0.88, 0.74, 0.60, 0.10), glow=(1.0, 0.92, 0.84, 0.03), radius=dp(10))



        self.effect_input = RoundedTextInput(hint_text="Efecto")



        self.effect_input.size_hint_x = 0.48



        self.effect_damage_input = RoundedTextInput(hint_text="Daño")



        self.effect_damage_input.size_hint_x = 0.16



        self.effect_turns_input = RoundedTextInput(hint_text="Turnos")



        self.effect_turns_input.size_hint_x = 0.16



        ba = GoldButton(text="Añadir", size_hint_x=0.20, font_size=sp(14))
        self._apply_combat_skin(ba, fill=(0.28, 0.17, 0.14, 0.94), border=(0.95, 0.80, 0.70, 0.16), glow=(0.98, 0.90, 0.82, 0.08), radius=dp(10))



        ba.bind(on_release=self.add_status_effect)



        row.add_widget(self.effect_input)



        row.add_widget(self.effect_damage_input)



        row.add_widget(self.effect_turns_input)



        row.add_widget(ba)



        block.add_widget(row)



        self.effects_scroll = ScrollRoundedBlock(

            bg_color=(27 / 255, 28 / 255, 36 / 255, 1), size_hint_y=1

        )

        self._apply_combat_skin(self.effects_scroll, fill=(0.15, 0.10, 0.09, 0.92), border=(0.88, 0.74, 0.60, 0.12), glow=(1.0, 0.92, 0.84, 0.03), radius=dp(10))



        block.add_widget(self.effects_scroll)



        return block







    def _normalize_text(self, text):



        raw = (



            str(text or "")



            .strip()



            .lower()



            .replace("ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ã‚¡", "ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ã‚¡")



            .replace("ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â©", "ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â©")



            .replace("ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â­", "ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â­")



            .replace("ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â³", "ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â³")



            .replace("ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Âº", "ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Âº")



            .replace("ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â‚¬Å¾Ã‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚¡ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â±", "ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â±")



        )



        return "".join(



            ch



            for ch in unicodedata.normalize("NFD", raw)



            if unicodedata.category(ch) != "Mn"



        )







    def _get_race_speed(self, race_name):



        if not race_name:



            return None



        try:



            wb = load_workbook(os.path.join(CW_DATA_DIR, "characters.xlsx"), data_only=True)



            ws = wb["Razas"]



            headers = [str(c.value or "").strip() for c in ws[1]]



            header_idx = {self._normalize_text(h): i for i, h in enumerate(headers)}



            race_idx = header_idx.get("raza", 0)



            speed_idx = None



            for key in ("velocidad", "vel", "velocidad_base", "speed"):



                if key in header_idx:



                    speed_idx = header_idx[key]



                    break



            # Fallback: si la velocidad estÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ã‚¡ en la 8va columna sin header.



            if speed_idx is None and ws.max_column >= 8:



                speed_idx = 7



            if speed_idx is None:



                return None



            race_norm = self._normalize_text(race_name)



            for row in ws.iter_rows(min_row=2, values_only=True):



                if not row or len(row) <= max(race_idx, speed_idx):



                    continue



                row_race = self._normalize_text(row[race_idx])



                if row_race == race_norm or race_norm in row_race or row_race in race_norm:



                    return row[speed_idx]



        except Exception:



            return None



        return None







    def _add_text_line(



        self, container, text, font_name="MonSemiBold", color=(1, 1, 1, 1)



    ):



        lbl = Label(



            text=str(text or ""),



            font_name=font_name,



            color=color,



            size_hint_y=None,



            halign="left",



            valign="top",



        )







        def _u(*_):



            lbl.text_size = (max(0, container.width - dp(12)), None)



            lbl.texture_update()



            lbl.height = max(dp(20), lbl.texture_size[1] + dp(2))







        container.bind(width=_u)



        lbl.bind(text=_u)



        Clock.schedule_once(lambda *_: _u(), 0)



        container.add_widget(lbl)







    def _add_mechanics_info(self, text, color=(1, 1, 1, 1)):



        row = RoundedBlock(



            bg_color=(79 / 255, 109 / 255, 122 / 255, 1),



            orientation="vertical",



            size_hint_y=None,



            height=dp(34),



            padding=dp(6),



        )
        self._apply_combat_skin(row, fill=(0.18, 0.12, 0.11, 0.92), border=(0.90, 0.76, 0.62, 0.12), glow=(1.0, 0.92, 0.84, 0.03), radius=dp(10))



        lbl = Label(



            text=text,



            font_name="MonSemiBold",



            markup=True,



            color=(0.96, 0.91, 0.84, 1),



            size_hint_y=None,



            halign="left",



            valign="top",



        )







        def _u(*_):



            lbl.text_size = (max(0, row.width - dp(12)), None)



            lbl.texture_update()



            lbl.height = max(dp(20), lbl.texture_size[1] + dp(2))



            row.height = max(dp(34), lbl.height + dp(10))







        row.bind(width=_u)



        lbl.bind(text=_u)



        Clock.schedule_once(lambda *_: _u(), 0)



        row.add_widget(lbl)



        self.active_mechanics_scroll.content.add_widget(row)

    def _open_entities_window(self, *_args):
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        scroll = ScrollRoundedBlock(bg_color=(27 / 255, 28 / 255, 36 / 255, 1), size_hint=(1, 1))
        self._apply_combat_skin(scroll, fill=(0.15, 0.10, 0.09, 0.92), border=(0.88, 0.74, 0.60, 0.12), glow=(1.0, 0.92, 0.84, 0.03), radius=dp(10))
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(6), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        scroll.content.add_widget(box)
        self._render_entity_skills(box)
        btn_close = GoldButton(text="Cerrar", size_hint_y=None, height=dp(40))
        self._apply_combat_skin(btn_close, fill=(0.30, 0.17, 0.14, 0.96), border=(0.95, 0.80, 0.70, 0.16), glow=(0.98, 0.90, 0.82, 0.08), radius=dp(10))
        content.add_widget(scroll)
        content.add_widget(btn_close)
        pop = StyledPopup(title="Entidades", content=content, size_hint=(None, None), size=(dp(520), dp(420)), auto_dismiss=False)
        btn_close.bind(on_release=pop.dismiss)
        pop.open()







    def _dict_get_normalized(self, data, *keys, default=""):



        if not isinstance(data, dict):



            return default



        wanted = {self._normalize_text(k) for k in keys}



        for k, v in data.items():



            if self._normalize_text(k) in wanted:



                return v



        return default







    def _load_property_desc(self):



        if self._property_desc_cache is not None:



            return self._property_desc_cache



        out = {}



        try:



            wb = load_workbook(os.path.join(CW_DATA_DIR, "Objetos.xlsx"), data_only=True)



            ws = wb["Propiedades"]



            for row in ws.iter_rows(min_row=2, values_only=True):



                if not row:



                    continue



                name = str(row[0] or "").strip()



                desc = str(row[3] or "").strip() if len(row) > 3 else ""



                if name:



                    out[self._normalize_text(name)] = desc



        except Exception:



            out = {}



        self._property_desc_cache = out



        return out







    def _load_weapon_info(self):



        if self._weapon_info_cache is not None:



            return self._weapon_info_cache



        out = {}



        try:



            wb = load_workbook(os.path.join(CW_DATA_DIR, "Objetos.xlsx"), data_only=True)



            ws = wb["InfoArmas"]



            headers = [str(c.value or "").strip() for c in ws[1]]



            idx = {self._normalize_text(h): i for i, h in enumerate(headers)}



            name_idx = idx.get("arma", idx.get("nombre", 0))



            dmg_idx = None



            for key in ("daÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â±o", "dano", "damage"):



                if key in idx:



                    dmg_idx = idx[key]



                    break



            desc_idx = None



            for key in ("descripci?n", "descripciÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â³n", "propiedades", "detalle"):



                if key in idx:



                    desc_idx = idx[key]



                    break



            for row in ws.iter_rows(min_row=2, values_only=True):



                if not row:



                    continue



                name = str(row[name_idx] or "").strip() if len(row) > name_idx else ""



                if not name:



                    continue



                dmg = str(row[dmg_idx] or "").strip() if dmg_idx is not None and len(row) > dmg_idx else ""



                desc = str(row[desc_idx] or "").strip() if desc_idx is not None and len(row) > desc_idx else ""



                out[self._normalize_text(name)] = {"damage": dmg, "description": desc}



        except Exception:



            out = {}



        self._weapon_info_cache = out



        return out







    def _resolve_weapon_damage_and_properties(self, weapon):



        damage = self._dict_get_normalized(weapon, "daÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â±o", "dano", "damage", default="")



        props = weapon.get("propiedades", []) or []



        if isinstance(props, str):



            props = [props] if props.strip() else []



        if not isinstance(props, list):



            props = []







        info = self._load_weapon_info().get(



            self._normalize_text(weapon.get("nombre", ""))



        )



        if (not damage or str(damage).strip().upper() == "N/A") and info:



            damage = info.get("damage", "")







        if not props:



            desc = self._dict_get_normalized(



                weapon, "descripci?n", "descripciÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â³n", "description", default=""



            )



            if not desc and info:



                desc = info.get("description", "")



            if desc:



                props = [desc]







        if not damage:



            damage = "N/A"



        return damage, props







    def _get_property_desc(self, prop_name):



        return self._load_property_desc().get(self._normalize_text(prop_name), "")







    def _label_wrap(self, text, font="MonSemiBold", color=(0.95, 0.96, 0.97, 1), markup=False):



        lbl = Label(



            text=text,



            size_hint_y=None,



            halign="left",



            valign="top",



            font_name=font,



            color=color,



            markup=markup,



        )



        lbl.bind(size=lambda i, v: setattr(i, "text_size", (max(0, v[0] - dp(4)), None)))



        lbl.bind(texture_size=lambda i, _v: setattr(i, "height", i.texture_size[1] + dp(4)))



        return lbl







    def _mechanic_card(self, text, font="MonSemiBold", color=(0.95, 0.96, 0.97, 1), markup=False):



        box = RoundedBlock(



            bg_color=(75 / 255, 85 / 255, 99 / 255, 1),



            orientation="vertical",



            size_hint_y=None,



            padding=dp(6),



        )



        lbl = self._label_wrap(text, font=font, color=color, markup=markup)



        lbl.bind(height=lambda _i, h: setattr(box, "height", h + dp(8)))



        box.height = lbl.height + dp(8)



        box.add_widget(lbl)



        return box







    def _is_fox_familiar(self, fam):



        n = self._normalize_text(fam.get("nombre", ""))



        return n in ("zorro", "zorro artico", "zorro ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ã‚¡rtico")







    def _is_fox_invocation(self, inv):



        n = self._normalize_text(inv.get("nombre", ""))



        return n in ("zorro", "zorro artico", "zorro ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ã‚¡rtico")







    def _open_mechanic_window(self, key, title_text):



        if key in self._mechanic_windows:
            win = self._mechanic_windows[key]
            # Bring existing panel to front
            if win["panel"] in self.mechanics_window_layer.children:
                self.mechanics_window_layer.remove_widget(win["panel"])
            self.mechanics_window_layer.add_widget(win["panel"])
            if str(key) == "bundle:slots":
                self._set_bundle_button_state(False)
            return win







        idx = len(self._mechanic_windows)



        panel = BoxLayout(



            orientation="vertical",



            spacing=dp(6),



            padding=dp(6),



            size_hint=(None, None),



            size=(dp(460), dp(340)),



            pos=(dp(18) + dp(24) * idx, max(dp(10), Window.height - dp(360) - dp(18) * idx)),



        )



        with panel.canvas.before:



            Color(20 / 255, 21 / 255, 28 / 255, 1)



            panel._bg = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[6])



        panel.bind(



            pos=lambda inst, _v: setattr(inst._bg, "pos", inst.pos),



            size=lambda inst, _v: setattr(inst._bg, "size", inst.size),



        )







        header = BoxLayout(size_hint_y=None, height=dp(32), spacing=dp(6))



        handle = BoxLayout()



        title = Label(text=title_text, font_name="MonBold", markup=True, halign="left", valign="middle")



        title.bind(size=lambda i, v: setattr(i, "text_size", v))



        handle.add_widget(title)



        btn_close = GoldButton(text="X", size_hint_x=None, width=dp(42))



        btn_close.bind(on_release=lambda _x, k=key: self._close_mechanic_window(k))



        header.add_widget(handle)



        header.add_widget(btn_close)



        panel.add_widget(header)







        content_wrap = BoxLayout(orientation="vertical", padding=dp(4))



        with content_wrap.canvas.before:



            Color(79 / 255, 109 / 255, 122 / 255, 1)



            content_wrap._bg = RoundedRectangle(pos=content_wrap.pos, size=content_wrap.size, radius=[6])



        content_wrap.bind(



            pos=lambda inst, _v: setattr(inst._bg, "pos", inst.pos),



            size=lambda inst, _v: setattr(inst._bg, "size", inst.size),



        )



        scroll = ScrollRoundedBlock(bg_color=(79 / 255, 109 / 255, 122 / 255, 1), size_hint=(1, 1))



        content_wrap.add_widget(scroll)



        panel.add_widget(content_wrap)



        self.mechanics_window_layer.add_widget(panel)







        self._mechanic_windows[key] = {"panel": panel, "content": scroll.content}



        self._attach_mechanic_drag(key, panel, handle)



        return self._mechanic_windows[key]
    def _close_mechanic_window(self, key):

        win = self._mechanic_windows.pop(key, None)

        if win and win["panel"] in self.mechanics_window_layer.children:

            self.mechanics_window_layer.remove_widget(win["panel"])

        if str(key) == "bundle:slots":
            self._set_bundle_button_state(False)







    def _close_all_mechanic_windows(self):

        for k in list(self._mechanic_windows.keys()):

            self._close_mechanic_window(k)


    def _attach_mechanic_drag(self, key, panel, handle):



        original_down = handle.on_touch_down



        original_move = handle.on_touch_move



        original_up = handle.on_touch_up







        def on_touch_down(touch, _w=handle):



            if _w.collide_point(*touch.pos):



                touch.grab(_w)



                self._mechanic_drag = {"key": key, "dx": touch.x - panel.x, "dy": touch.y - panel.y}



                if panel in self.mechanics_window_layer.children:



                    self.mechanics_window_layer.remove_widget(panel)



                    self.mechanics_window_layer.add_widget(panel)



                return True



            return original_down(touch)







        def on_touch_move(touch, _w=handle):



            if touch.grab_current is _w and self._mechanic_drag and self._mechanic_drag["key"] == key:



                panel.pos = (touch.x - self._mechanic_drag["dx"], touch.y - self._mechanic_drag["dy"])



                return True



            return original_move(touch)







        def on_touch_up(touch, _w=handle):



            if touch.grab_current is _w:



                touch.ungrab(_w)



                self._mechanic_drag = None



                return True



            return original_up(touch)







        handle.on_touch_down = on_touch_down



        handle.on_touch_move = on_touch_move



        handle.on_touch_up = on_touch_up







    def _build_shadow_window(self, shadow):



        name = shadow.get("nombre", "Sombra")



        key = f"shadow:{name}:{id(shadow)}"



        win = self._open_mechanic_window(key, f"[color=FFD700]{name}[/color]")



        c = win["content"]



        c.clear_widgets()







        attrs = {



            "Fue": int(self.character_data.get("Fue", 0) or 0) // 2,



            "Des": int(self.character_data.get("Des", 0) or 0) // 2,



            "Con": int(self.character_data.get("Con", 0) or 0) // 2,



            "Int": int(self.character_data.get("Int", 0) or 0) // 2,



            "Sab": int(self.character_data.get("Sab", 0) or 0) // 2,



            "Car": int(self.character_data.get("Car", 0) or 0) // 2,



        }







        c.add_widget(self._label_wrap(f"Clase: {shadow.get('clase', '')} / {shadow.get('subclase', '')}", "MonBold"))



        c.add_widget(self._label_wrap(f"Fue {attrs['Fue']}  |  Des {attrs['Des']}  |  Con {attrs['Con']}"))



        c.add_widget(self._label_wrap(f"Int {attrs['Int']}  |  Sab {attrs['Sab']}  |  Car {attrs['Car']}"))



        c.add_widget(self._label_wrap(""))







        item = shadow.get("arma") or shadow.get("grimorio")



        if not isinstance(item, dict):



            c.add_widget(self._label_wrap("No tiene arma/grimorio equipado."))



            return







        item_type = self._normalize_text(item.get("tipo", ""))



        item_name = str(item.get("nombre", "Objeto"))



        rarity = str(item.get("rareza", "N/A"))



        c.add_widget(self._label_wrap(f"[color=FFD700]{item_name}[/color] ({rarity})", "MonBold", markup=True))







        if item_type == "grimorio":



            rare_prop = self._get_grimorio_description(item)



            c.add_widget(



                self._label_wrap(



                    f"Propiedad por rareza: {rare_prop if rare_prop else 'Sin descripción para esta rareza.'}",



                    color=(0.93, 0.9, 0.84, 1),



                )



            )



            spells = (



                (item.get("hechizos_aprendidos", []) or [])



                + (item.get("hechizos_extra", []) or [])



                + (item.get("hechizos", []) or [])



            )



            if spells:



                c.add_widget(self._label_wrap("Hechizos aplicados:", "MonBold"))



                for h in spells:



                    n = h.get("nombre") if isinstance(h, dict) else str(h)



                    d = h.get("descripci?n", "") if isinstance(h, dict) else ""



                    c.add_widget(self._label_wrap(f"- {n}", color=(0.93, 0.9, 0.84, 1)))



                    if d:



                        c.add_widget(self._label_wrap(f"  {d}", color=(0.86, 0.86, 0.86, 1)))



            else:



                c.add_widget(self._label_wrap("Hechizos aplicados: Ninguno", color=(0.93, 0.9, 0.84, 1)))



            return







        dmg, props = self._resolve_weapon_damage_and_properties(item)



        c.add_widget(self._label_wrap(f"Daño: {dmg}", color=(0.93, 0.9, 0.84, 1)))



        if not props:



            c.add_widget(self._label_wrap("Propiedades: Ninguna", color=(0.93, 0.9, 0.84, 1)))



            return



        c.add_widget(self._label_wrap("Propiedades aplicadas:", "MonBold"))



        for p in props:



            pname = str(p)



            pdesc = self._get_property_desc(pname)



            c.add_widget(self._label_wrap(f"- {pname}", color=(0.93, 0.9, 0.84, 1)))



            if pdesc:



                c.add_widget(self._label_wrap(f"  {pdesc}", color=(0.86, 0.86, 0.86, 1)))







    def _build_invoc_window(self, inv):



        name = inv.get("nombre", "Invocacion")



        key = f"inv:{name}:{id(inv)}"



        win = self._open_mechanic_window(key, f"[color=FFD700]{name}[/color]")



        c = win["content"]



        c.clear_widgets()



        c.add_widget(self._mechanic_card(f"Elemento: {inv.get('elemento', '')}", "MonBold"))



        c.add_widget(



            self._mechanic_card(



                f"Daño: {self._dict_get_normalized(inv, 'daÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â±o', 'dano', 'damage', default='')}",



                font="MonBold",



                color=(0.93, 0.9, 0.84, 1),



            )



        )



        c.add_widget(self._mechanic_card(f"Velocidad: {inv.get('velocidad', '')}", color=(0.93, 0.9, 0.84, 1)))



        c.add_widget(self._mechanic_card(f"Habilidad principal: {inv.get('habilidad', '')}", color=(0.93, 0.9, 0.84, 1)))



        ritual = str(inv.get("ritual", "") or "").strip()



        if ritual:



            c.add_widget(self._mechanic_card("Ritual:", "MonBold"))



            c.add_widget(self._mechanic_card(ritual, color=(0.86, 0.86, 0.86, 1)))



        if self._is_fox_invocation(inv):



            arma = inv.get("arma_hocico")



            arma_text = arma.get("nombre", "Ninguna") if isinstance(arma, dict) else "Ninguna"



            c.add_widget(self._mechanic_card(f"Arma en hocico: {arma_text}", "MonBold", (1, 0.84, 0, 1)))



            if isinstance(arma, dict):



                dano, props = self._resolve_weapon_damage_and_properties(arma)



                c.add_widget(self._mechanic_card(f"Daño arma: {dano}", color=(0.93, 0.9, 0.84, 1)))



                if not props:



                    c.add_widget(self._mechanic_card("Propiedades arma: Ninguna", color=(0.93, 0.9, 0.84, 1)))



                else:



                    c.add_widget(self._mechanic_card("Propiedades arma:", "MonBold"))



                    for p in props:



                        c.add_widget(self._mechanic_card(f"- {p}", color=(0.93, 0.9, 0.84, 1)))



                        desc = self._get_property_desc(str(p))



                        if desc:



                            c.add_widget(self._mechanic_card(f"  {desc}", color=(0.86, 0.86, 0.86, 1)))







    def _build_familiar_window(self, fam):



        name = fam.get("nombre", "Familiar")



        key = f"fam:{name}:{id(fam)}"



        win = self._open_mechanic_window(key, f"[color=FFD700]{name}[/color]")



        c = win["content"]



        c.clear_widgets()



        attrs = {



            "Fue": int(self.character_data.get("Fue", 0) or 0) // 2,



            "Des": int(self.character_data.get("Des", 0) or 0) // 2,



            "Con": int(self.character_data.get("Con", 0) or 0) // 2,



            "Int": int(self.character_data.get("Int", 0) or 0) // 2,



            "Sab": int(self.character_data.get("Sab", 0) or 0) // 2,



            "Car": int(self.character_data.get("Car", 0) or 0) // 2,



        }



        c.add_widget(self._mechanic_card(f"AC: {fam.get('ac', '')}", "MonBold"))



        c.add_widget(self._mechanic_card(f"Fue {attrs['Fue']}  |  Des {attrs['Des']}  |  Con {attrs['Con']}"))



        c.add_widget(self._mechanic_card(f"Int {attrs['Int']}  |  Sab {attrs['Sab']}  |  Car {attrs['Car']}"))



        c.add_widget(self._mechanic_card(f"Habilidades: {fam.get('habilidades', '')}", color=(0.93, 0.9, 0.84, 1)))



        c.add_widget(self._mechanic_card(f"Habilidades de fusion: {fam.get('fusion_habilidades', '')}", color=(0.93, 0.9, 0.84, 1)))



        if self._is_fox_familiar(fam):



            arma = fam.get("arma_hocico")



            arma_text = arma.get("nombre", "Ninguna") if isinstance(arma, dict) else "Ninguna"



            c.add_widget(self._mechanic_card(f"Arma en hocico: {arma_text}", "MonBold", (1, 0.84, 0, 1)))



            if isinstance(arma, dict):



                dano, props = self._resolve_weapon_damage_and_properties(arma)



                c.add_widget(self._mechanic_card(f"Daño: {dano}", color=(0.93, 0.9, 0.84, 1)))



                if not props:



                    c.add_widget(self._mechanic_card("Propiedades: Ninguna", color=(0.93, 0.9, 0.84, 1)))



                else:



                    c.add_widget(self._mechanic_card("Propiedades:", "MonBold"))



                    for p in props:



                        c.add_widget(self._mechanic_card(f"- {p}", color=(0.93, 0.9, 0.84, 1)))



                        desc = self._get_property_desc(str(p))



                        if desc:



                            c.add_widget(self._mechanic_card(f"  {desc}", color=(0.86, 0.86, 0.86, 1)))







    def _render_active_mechanics(self):



        if not hasattr(self, "active_mechanics_scroll"):



            return



        self.active_mechanics_scroll.content.clear_widgets()



        class_name = self._normalize_text(self.character_data.get("clase", ""))



        mec = self.character_data.get("mecanicas_estado", {}) or {}



        if class_name == "senor obscuro":



            sombras = self.character_data.get("sombras", []) or mec.get("sombras", [])



            if not sombras:



                self._add_mechanics_info("No hay sombras registradas.")



                return



            for s in sombras:



                row = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(6))



                b = GoldButton(



                    text=f"{s.get('nombre', 'Sombra')} ({s.get('raza', '')})",



                    size_hint_y=None,



                    height=dp(36),



                )
                self._apply_combat_skin(b, fill=(0.28, 0.17, 0.14, 0.94), border=(0.95, 0.80, 0.70, 0.16), glow=(0.98, 0.90, 0.82, 0.08), radius=dp(10))



                b.bind(on_release=lambda _x, shadow=s: self._build_shadow_window(shadow))



                row.add_widget(b)



                self.active_mechanics_scroll.content.add_widget(row)



            return



        if class_name == "invocador":



            invs = mec.get("invocaciones_vinculadas", [])



            if not invs:



                self._add_mechanics_info("Aún no cuentas con invocaciones.")



                return



            for inv in invs:



                row = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(6))



                b = GoldButton(



                    text=f"{inv.get('nombre', 'Invocación')}",



                    size_hint_y=None,



                    height=dp(36),



                )
                self._apply_combat_skin(b, fill=(0.28, 0.17, 0.14, 0.94), border=(0.95, 0.80, 0.70, 0.16), glow=(0.98, 0.90, 0.82, 0.08), radius=dp(10))



                b.bind(on_release=lambda _x, i=inv: self._build_invoc_window(i))



                row.add_widget(b)



                self.active_mechanics_scroll.content.add_widget(row)



            return



        if class_name == "druida del pantano":



            fams = mec.get("familiares_vinculados", [])



            if not fams:



                self._add_mechanics_info("Aún no cuentas con familiares.")



                return



            for f in fams:



                row = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(6))



                b = GoldButton(



                    text=f"{f.get('nombre', 'Familiar')}",



                    size_hint_y=None,



                    height=dp(36),



                )
                self._apply_combat_skin(b, fill=(0.28, 0.17, 0.14, 0.94), border=(0.95, 0.80, 0.70, 0.16), glow=(0.98, 0.90, 0.82, 0.08), radius=dp(10))



                b.bind(on_release=lambda _x, fam=f: self._build_familiar_window(fam))



                row.add_widget(b)



                self.active_mechanics_scroll.content.add_widget(row)



            return



        if class_name == "hechicero elemental":

            row = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(6))

            b = GoldButton(text="Entidades", size_hint_y=None, height=dp(36))
            self._apply_combat_skin(b, fill=(0.28, 0.17, 0.14, 0.94), border=(0.95, 0.80, 0.70, 0.16), glow=(0.98, 0.90, 0.82, 0.08), radius=dp(10))
            b.bind(on_release=self._open_entities_window)
            row.add_widget(b)
            self.active_mechanics_scroll.content.add_widget(row)
            return

        self._add_mechanics_info("Esta clase no tiene mecánicas activas en combate.")







    def _extract_grimorios(self):



        grimorios = []



        inv = self.character_data.get("inventory", [])



        eq = self.character_data.get("equipment", {})



        if isinstance(inv, list):



            for item in inv:



                if (



                    isinstance(item, dict)



                    and self._normalize_text(item.get("tipo", "")) == "grimorio"



                ):



                    grimorios.append(item)



        elif isinstance(inv, dict):



            for item in inv.values():



                if (



                    isinstance(item, dict)



                    and self._normalize_text(item.get("tipo", "")) == "grimorio"



                ):



                    grimorios.append(item)



        if isinstance(eq, dict):



            for item in eq.values():



                if (



                    isinstance(item, dict)



                    and self._normalize_text(item.get("tipo", "")) == "grimorio"



                ):



                    grimorios.append(item)



        unique, seen = [], set()



        for g in grimorios:



            k = (g.get("nombre", ""), g.get("rareza", ""))



            if k in seen:



                continue



            seen.add(k)



            unique.append(g)



        return unique







    def _refresh_grimorio_dropdown(self):



        if not hasattr(self, "grimorio_dropdown"):



            return



        gs = self._extract_grimorios()



        self.grimorio_dropdown.clear_widgets()



        self._grimorios_available = gs



        if not gs:



            self.selected_grimorio = None



            self.grimorio_button.text = "Elige un grimorio"



            self._render_selected_grimorio_spells()



            return



        for g in gs:



            b = Button(



                text=str(g.get("nombre", "Grimorio")), size_hint_y=None, height=dp(36)



            )



            b.bind(



                on_release=lambda btn, dd=self.grimorio_dropdown: dd.select(btn.text)



            )



            self.grimorio_dropdown.add_widget(b)



        self.grimorio_dropdown.unbind(on_select=self._on_grimorio_selected)



        self.grimorio_dropdown.bind(on_select=self._on_grimorio_selected)



        if not self.selected_grimorio:



            self.grimorio_button.text = "Elige un grimorio"



            self._render_selected_grimorio_spells()







    def _on_grimorio_selected(self, _dd, selected_name):



        for g in self._grimorios_available:



            if str(g.get("nombre", "")) == selected_name:



                self.selected_grimorio = g



                break



        self.grimorio_button.text = selected_name



        self._render_selected_grimorio_spells()







    def _load_all_spells(self):



        if self._all_spells_cache is not None:



            return self._all_spells_cache



        spells = []



        try:



            wb = load_workbook(



                os.path.join(CW_DATA_DIR, "Objetos.xlsx"), data_only=True



            )



            ws = wb["Hechizos"]



            for row in ws.iter_rows(min_row=2, values_only=True):



                n, s, lvl, d = row



                if n:



                    spells.append(



                        {



                            "nombre": str(n).strip(),



                            "subelemento": str(s or "").strip(),



                            "nivel": int(lvl or 1),



                            "descripci?n": str(d or "").strip(),



                        }



                    )



        except Exception:



            spells = []



        self._all_spells_cache = spells



        return spells







    def _render_selected_grimorio_spells(self):



        if not hasattr(self, "grimorio_spells_scroll"):



            return



        c = self.grimorio_spells_scroll.content



        c.clear_widgets()



        g = self.selected_grimorio



        if not g:



            self._add_text_line(



                c, "No hay grimorio seleccionado.", "MonSemiBold", (0.92, 0.92, 0.92, 1)



            )



            return



        sel = set(



            (g.get("hechizos_aprendidos", []) or [])



            + (g.get("hechizos_extra", []) or [])



        )



        spells = [s for s in self._load_all_spells() if s["nombre"] in sel]



        spells.sort(key=lambda x: (int(x.get("nivel", 1)), x.get("nombre", "")))



        if not spells:



            self._add_text_line(



                c,



                "Este grimorio no tiene hechizos aprendidos.",



                "MonSemiBold",



                (0.92, 0.92, 0.92, 1),



            )



            return



        for s in spells:



            self._add_text_line(



                c,



                f"Nivel {s.get('nivel', 1)} - {s.get('nombre', '')}",



                "MonBold",



                (1, 0.84, 0, 1),



            )



            self._add_text_line(



                c, s.get("descripci?n", ""), "MonSemiBold", (0.93, 0.9, 0.84, 1)



            )







    def _load_grimorio_info(self):



        if self._grimorio_info_cache is not None:



            return self._grimorio_info_cache



        info = {}



        try:



            wb = load_workbook(



                os.path.join(CW_DATA_DIR, "Objetos.xlsx"), data_only=True



            )



            ws = wb["InfoGrimorios"]



            for row in ws.iter_rows(min_row=2, values_only=True):



                if not row:



                    continue



                nombre = str(row[0] or "").strip()



                if not nombre:



                    continue



                info[self._normalize_text(nombre)] = {



                    "comun": str(row[2] or "").strip() if len(row) > 2 else "",



                    "raro": str(row[3] or "").strip() if len(row) > 3 else "",



                    "epico": str(row[4] or "").strip() if len(row) > 4 else "",



                    "legendario": str(row[5] or "").strip() if len(row) > 5 else "",



                }



        except Exception:



            info = {}



        self._grimorio_info_cache = info



        return info







    def _get_grimorio_description(self, item):



        name_key = self._normalize_text(item.get("nombre", ""))



        rare = self._normalize_text(item.get("rareza", ""))



        rare_map = {



            "comun": "comun",



            "comÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Âºn": "comun",



            "raro": "raro",



            "epico": "epico",



            "ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â©pico": "epico",



            "legendario": "legendario",



            "legendaria": "legendario",



        }



        normalized_rare = rare_map.get(rare, "")



        row = self._load_grimorio_info().get(name_key, {})



        if not normalized_rare:



            return ""



        return str(row.get(normalized_rare, "") or "").strip()







    def _extract_equipped_items(self):



        eq = self.character_data.get("equipment", {})



        if not isinstance(eq, dict):



            return []



        items = []



        for item in eq.values():



            if not isinstance(item, dict):



                continue



            item_type = self._normalize_text(item.get("tipo", ""))



            if item_type in ("arma", "grimorio"):



                items.append(item)



        return items







    def _render_equipped_items_panel(self):



        if not hasattr(self, "equipped_items_scroll"):



            return



        c = self.equipped_items_scroll.content



        c.clear_widgets()



        items = self._extract_equipped_items()



        if not items:



            self._add_text_line(



                c,



                "No hay armas o grimorios equipados.",



                "MonSemiBold",



                (0.92, 0.92, 0.92, 1),



            )



            return



        for item in items:



            name = str(item.get("nombre", "Objeto"))



            rarity = str(item.get("rareza", "N/A"))



            item_type = self._normalize_text(item.get("tipo", ""))



            properties = item.get("propiedades", []) or []



            learned_spells = (item.get("hechizos_aprendidos", []) or []) + (item.get("hechizos_extra", []) or [])



            learned_text = []



            for h in learned_spells:



                if isinstance(h, dict):



                    learned_text.append(str(h.get("nombre", "")))



                else:



                    learned_text.append(str(h))



            learned_text = [x for x in learned_text if x]







            if item_type == "grimorio":



                self._add_text_line(



                    c,



                    f"{name}  |  Rareza: {rarity}",



                    "MonBold",



                    (1, 0.84, 0, 1),



                )



                grim_desc = self._get_grimorio_description(item)



                self._add_text_line(



                    c,



                    f"Propiedad por rareza: {grim_desc if grim_desc else 'Sin descripción para esta rareza.'}",



                    "MonSemiBold",



                    (0.93, 0.9, 0.84, 1),



                )



                self._add_text_line(



                    c,



                    f"Hechizos aplicados: {', '.join(learned_text) if learned_text else 'Ninguno'}",



                    "MonSemiBold",



                    (0.93, 0.9, 0.84, 1),



                )



            else:



                damage, properties = self._resolve_weapon_damage_and_properties(item)



                self._add_text_line(



                    c,



                    f"{name}  |  Rareza: {rarity}  |  Daño: {damage}",



                    "MonBold",



                    (1, 0.84, 0, 1),



                )



                prop_text = (



                    ", ".join(str(p) for p in properties) if properties else "Ninguna"



                )



                self._add_text_line(



                    c, f"Propiedades: {prop_text}", "MonSemiBold", (0.93, 0.9, 0.84, 1)



                )



                for p in properties:



                    desc = self._get_property_desc(str(p))



                    if desc:



                        self._add_text_line(



                            c, f"  - {p}: {desc}", "MonSemiBold", (0.86, 0.86, 0.86, 1)



                        )



            self._add_text_line(c, "", "MonSemiBold", (0.92, 0.92, 0.92, 1))







    def _toggle_skills_source(self, _instance):



        self._skills_source = "entity" if self._skills_source == "class" else "class"



        self.skills_toggle_btn.text = (



            "Entidad pactada"



            if self._skills_source == "entity"



            else "Habilidades de clase"



        )



        self._render_skills_panel()







    def _load_class_skills(self):



        if self._class_skills_cache is not None:



            return self._class_skills_cache



        skills = []



        try:



            wb = load_workbook(



                os.path.join(CW_DATA_DIR, "characters.xlsx"), data_only=True



            )



            ws = wb["Clases"]



            for row in ws.iter_rows(min_row=2, values_only=True):



                if not row or len(row) < 6:



                    continue



                cl, sub, lvl, _m, n, d = row



                if cl and n:



                    skills.append(



                        {



                            "Clase": str(cl).strip(),



                            "Subclase": str(sub or "").strip(),



                            "NivelRequerido": int(lvl or 1),



                            "Nombre": str(n).strip(),



                            "Descripcion": str(d or "").strip(),



                        }



                    )



        except Exception:



            skills = []



        self._class_skills_cache = skills



        return skills







    def _load_entidades(self):



        if self._entidades_cache is not None:



            return self._entidades_cache



        out = {}



        try:



            wb = load_workbook(



                os.path.join(CW_DATA_DIR, "Mecanicas_Clase.xlsx"), data_only=True



            )



            ws = wb["Entidades"]



            headers = [c.value for c in ws[1]]



            for row in ws.iter_rows(min_row=2, values_only=True):



                d = dict(zip(headers, row))



                name = str(d.get("Entidad") or "").strip()



                if not name:



                    continue



                out.setdefault(name, []).append(



                    {



                        "elemento": str(d.get("Elemento") or "").strip(),



                        "habilidad": str(d.get("Habilidad") or "").strip(),



                        "descripci?n": str(



                            d.get("Descripcion_Habilidad") or ""



                        ).strip(),



                        "nivel": int(d.get("Nivel") or 1),



                    }



                )



        except Exception:



            out = {}



        self._entidades_cache = out



        return out







    def _entity_color(self, elemento):



        return {



            "celestial": (0.96, 0.96, 0.86, 1),



            "vacio": (0.56, 0.32, 0.72, 1),



            "tierra": (0.76, 0.70, 0.50, 1),



            "aire": (0.50, 1.0, 0.95, 1),



            "fuego": (1.0, 0.37, 0.37, 1),



        }.get(self._normalize_text(elemento), (1, 1, 1, 1))







    def _render_skills_panel(self):



        if not hasattr(self, "skills_scroll"):



            return



        c = self.skills_scroll.content



        c.clear_widgets()



        if self._skills_source == "class":



            self._render_class_skills(c)



        else:



            self._render_entity_skills(c)







    def _render_class_skills(self, c):



        lvl = int(self.character_data.get("nivel", 1) or 1)



        cl = self._normalize_text(self.character_data.get("clase", ""))



        sub = self._normalize_text(self.character_data.get("subclase", ""))



        all_skills = list(self._load_class_skills())



        skills = [



            s



            for s in all_skills



            if self._normalize_text(s.get("Clase", "")) == cl



            and self._normalize_text(s.get("Subclase", "")) == sub



            and int(s.get("NivelRequerido", 1) or 1) <= lvl



        ]



        if not skills:



            skills = [



                s



                for s in all_skills



                if self._normalize_text(s.get("Clase", "")) == cl



                and not self._normalize_text(s.get("Subclase", ""))



                and int(s.get("NivelRequerido", 1) or 1) <= lvl



            ]



        if not skills:



            skills = [



                s



                for s in all_skills



                if self._normalize_text(s.get("Clase", "")) == cl



                and int(s.get("NivelRequerido", 1) or 1) <= lvl



            ]



        if not skills:



            self._add_text_line(



                c,



                "No hay habilidades disponibles para este nivel.",



                "MonSemiBold",



                (0.92, 0.92, 0.92, 1),



            )



            return



        for s in skills:



            self._add_text_line(c, s.get("Nombre", ""), "MonBold", (1, 0.84, 0, 1))



            self._add_text_line(



                c, s.get("Descripcion", ""), "MonSemiBold", (0.93, 0.9, 0.84, 1)



            )







    def _save_character_file(self):



        if not self.character_file_path:



            return



        try:



            data = dict(self.character_data)



            data["combat_hp"] = int(self.hp_current)



            data["combat_alma"] = int(self.alma_current)



            with open(self.character_file_path, "w", encoding="utf-8") as f:



                json.dump(data, f, ensure_ascii=False, indent=4)



            self.character_data = data



        except Exception:



            return







    def _confirm_entity_pact(self, entity_name):



        ly = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))



        ly.add_widget(



            Label(



                text="¿Pactar con esta entidad?", font_name="MonBold", font_size=sp(15)



            )



        )



        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))



        by = GoldButton(text="Pactar")



        bn = GoldButton(text="Cancelar")



        row.add_widget(by)



        row.add_widget(bn)



        ly.add_widget(row)



        pop = StyledPopup(



            title="Entidad pactada",



            content=ly,



            size_hint=(None, None),



            size=(dp(420), dp(200)),



            auto_dismiss=False,



        )



        by.bind(



            on_release=lambda _x: (pop.dismiss(), self._apply_entity_pact(entity_name))



        )



        bn.bind(on_release=pop.dismiss)



        pop.open()







    def _apply_entity_pact(self, entity_name):



        m = self.character_data.setdefault("mecanicas_estado", {})



        p = m.setdefault("entidades_pactadas", [])



        if entity_name not in p:



            p.append(entity_name)



        if len(p) >= 2:



            m["evento_segunda_entidad"] = True



        self._save_character_file()



        self._render_entity_skills(self.skills_scroll.content)







    def _render_entity_options(self, c, pactadas, title_text=None):



        if title_text:



            self._add_text_line(c, title_text, "MonSemiBold", (0.93, 0.9, 0.84, 1))



        has = False



        for name, records in self._load_entidades().items():



            if name in pactadas:



                continue



            has = True



            element = records[0].get("elemento", "") if records else ""



            b = GoldButton(



                text=f"{name} [{element}]",



                size_hint_y=None,



                height=dp(36),



                font_size=sp(12),



            )



            b.bind(on_release=lambda _x, en=name: self._confirm_entity_pact(en))



            c.add_widget(b)



        if not has:



            self._add_text_line(



                c,



                "No hay entidades disponibles para pactar.",



                "MonSemiBold",



                (0.92, 0.92, 0.92, 1),



            )







    def _render_entity_skills(self, c):



        if (



            self._normalize_text(self.character_data.get("clase", ""))



            != "hechicero elemental"



        ):



            self._add_text_line(



                c,



                "Solo Hechicero elemental usa entidad pactada.",



                "MonSemiBold",



                (0.92, 0.92, 0.92, 1),



            )



            return



        lvl = int(self.character_data.get("nivel", 1) or 1)



        m = self.character_data.get("mecanicas_estado", {}) or {}



        pactadas = list(m.get("entidades_pactadas", []) or [])



        if not pactadas:



            self._render_entity_options(c, pactadas, "Elige tu primera entidad:")



            return



        if lvl >= 6 and len(pactadas) == 1 and not m.get("evento_segunda_entidad"):



            self._render_entity_options(



                c, pactadas, "Nivel 6: puedes pactar una segunda entidad."



            )



            return



        showed = False



        for name in pactadas:



            for s in self._load_entidades().get(name, []):



                if int(s.get("nivel", 1) or 1) > lvl:



                    continue



                showed = True



                self._add_text_line(



                    c,



                    f"{s.get('elemento', '')} - Nivel {s.get('nivel', 1)} - {s.get('habilidad', '')}",



                    "MonBold",



                    self._entity_color(s.get("elemento", "")),



                )



                self._add_text_line(



                    c, s.get("descripci?n", ""), "MonSemiBold", (0.93, 0.9, 0.84, 1)



                )



        if not showed:



            self._add_text_line(



                c,



                "No hay habilidades desbloqueadas para las entidades pactadas.",



                "MonSemiBold",



                (0.92, 0.92, 0.92, 1),



            )







    def _on_system_selected(self, _dropdown, system_name):



        self.combat_system = system_name



        if hasattr(self, "system_title") and self.system_title:



            self.system_title.label.text = system_name







    def _on_calc_touch(self, instance, touch, is_hp):



        if instance.collide_point(*touch.pos):



            self.active_calc_is_hp = is_hp



            self.request_keyboard_again()



        return False







    def _keyboard_closed(self):



        if self._keyboard:



            self._keyboard.unbind(on_key_down=self._on_key_down)



            self._keyboard = None







    def request_keyboard_again(self):



        if self._keyboard is not None:



            self._keyboard.unbind(on_key_down=self._on_key_down)



            self._keyboard.release()



            self._keyboard = None



        self._keyboard = Window.request_keyboard(self._keyboard_closed, self)



        if self._keyboard:



            self._keyboard.bind(on_key_down=self._on_key_down)







    def _on_key_down(self, _keyboard, keycode, text, _modifiers):



        if self.active_calc_is_hp is None:



            return False



        key = keycode[1]



        if text and text in "0123456789+-*/.":



            self.handle_calc_button(self.active_calc_is_hp, text)



            return True



        value = (



            key.replace("numpad", "").lstrip("_")



            if key.startswith("numpad")



            else (key.replace("kp_", "") if key.startswith("kp_") else None)



        )



        if value is not None:



            if value.isdigit():



                self.handle_calc_button(self.active_calc_is_hp, value)



                return True



            if value in ("add", "plus"):



                self.handle_calc_button(self.active_calc_is_hp, "+")



                return True



            if value in ("subtract", "substract", "minus"):



                self.handle_calc_button(self.active_calc_is_hp, "-")



                return True



            if value in ("multiply", "asterisk", "star"):



                self.handle_calc_button(self.active_calc_is_hp, "*")



                return True



            if value in ("divide", "slash"):



                self.handle_calc_button(self.active_calc_is_hp, "/")



                return True



            if value == "decimal":



                self.handle_calc_button(self.active_calc_is_hp, ".")



                return True



        if key in ("enter", "numpadenter", "kp_enter"):



            self.handle_calc_button(self.active_calc_is_hp, "=")



            return True



        if key == "backspace":



            if self.active_calc_is_hp:



                self.hp_expression = self.hp_expression[:-1]



                self.hp_operation_label.text = self.hp_expression



            else:



                self.alma_expression = self.alma_expression[:-1]



                self.alma_operation_label.text = self.alma_expression



            return True



        if key == "escape":



            self.handle_calc_button(self.active_calc_is_hp, "C")



            return True



        return False







    def _eval_expression(self, expression):



        if not expression or any(c not in "0123456789+-*/(). " for c in expression):



            return None



        try:



            return int(eval(expression, {"__builtins__": {}}, {}))



        except Exception:



            return None







    def handle_calc_button(self, is_hp, value):



        self.active_calc_is_hp = is_hp



        exp = self.hp_expression if is_hp else self.alma_expression



        op = self.hp_operation_label if is_hp else self.alma_operation_label



        if value == "C":



            exp = ""



            op.text = ""



            if is_hp:



                self.hp_expression = exp



            else:



                self.alma_expression = exp



            return



        if value == "=":



            r = self._eval_expression(exp)



            if r is None:



                return



            r = max(0, r)



            if is_hp:



                self.hp_current = r



                self.hp_expression = str(r)



                self.hp_current_label.text = str(self.hp_current)



                self.hp_operation_label.text = self.hp_expression



            else:



                self.alma_current = r



                self.alma_expression = str(r)



                self.alma_current_label.text = str(self.alma_current)



                self.alma_operation_label.text = self.alma_expression



            return



        exp += value



        op.text = exp



        if is_hp:



            self.hp_expression = exp



        else:



            self.alma_expression = exp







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



        for display, color_value, dice_max in results:



            base_size = sp(24 if count <= 2 else 20 if count <= 4 else 17)



            lbl = Label(



                text=str(display),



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







    def roll_dice(self, sides):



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







    def add_status_effect(self, _instance):



        n = self.effect_input.text_input.text.strip()



        dmg = self.effect_damage_input.text_input.text.strip()



        t = self.effect_turns_input.text_input.text.strip()



        if not n:



            return



        try:



            turns = int(t)



        except Exception:



            turns = 0



        if turns <= 0:



            return



        row = BoxLayout(



            orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(40)



        )



        info_box = RoundedBlock(



            bg_color=(79 / 255, 109 / 255, 122 / 255, 1),



            orientation="vertical",



            size_hint_x=1,



            padding=dp(6),



        )



        lbl = Label(



            text="",



            font_name="MonSemiBold",



            color=(1, 1, 1, 1),



            halign="left",



            valign="middle",



        )



        lbl.bind(size=lambda i, _: setattr(i, "text_size", i.size))



        info_box.add_widget(lbl)



        row.add_widget(info_box)



        ba = GoldButton(text="Aplicar", size_hint_x=None, width=dp(84))



        row.add_widget(ba)



        st = {"effect": n, "damage": dmg, "turns": turns, "label": lbl, "button": ba}







        def remove():



            if row.parent:



                row.parent.remove_widget(row)







        def refresh():



            st["label"].text = (



                f"Efecto: {st['effect']}   Daño: {st['damage'] if st['damage'] else '-'}   Turnos: {st['turns']}"



            )



            st["button"].disabled = st["turns"] <= 0







        def apply_now(target=None):



            if st["turns"] <= 0:



                return



            dv = self._eval_expression(st["damage"] or "")



            if dv is not None and target in ("hp", "alma"):



                self._apply_damage_to_target(target, dv)



            st["turns"] = max(0, st["turns"] - 1)



            if st["turns"] <= 0:



                remove()



                return



            refresh()







        def on_apply(_btn):



            if self._eval_expression(st["damage"] or "") is None:



                apply_now(None)



                return



            self._open_effect_target_popup(lambda target: apply_now(target))







        ba.bind(on_release=on_apply)



        refresh()



        self.effects_scroll.content.add_widget(row)



        self.effect_input.text_input.text = ""



        self.effect_damage_input.text_input.text = ""



        self.effect_turns_input.text_input.text = ""







    def _open_effect_target_popup(self, on_target):



        layout = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))



        layout.add_widget(



            Label(text="¿Aplicar a HP o Alma?", font_name="MonBold", font_size=sp(16))



        )



        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))



        bh, ba, bc = (



            GoldButton(text="HP"),



            GoldButton(text="Alma"),



            GoldButton(text="Cancelar"),



        )



        row.add_widget(bh)



        row.add_widget(ba)



        row.add_widget(bc)



        layout.add_widget(row)



        pop = StyledPopup(



            title="Confirmar",



            content=layout,



            size_hint=(None, None),



            size=(dp(420), dp(200)),



            auto_dismiss=False,



        )



        bh.bind(on_release=lambda _x: (pop.dismiss(), on_target("hp")))



        ba.bind(on_release=lambda _x: (pop.dismiss(), on_target("alma")))



        bc.bind(on_release=pop.dismiss)



        pop.open()







    def _apply_damage_to_target(self, target, damage_value):



        if target == "hp":



            self.hp_current = max(0, int(self.hp_current - damage_value))



            self.hp_expression = str(self.hp_current)



            self.hp_current_label.text = str(self.hp_current)



            self.hp_operation_label.text = self.hp_expression



            return



        self.alma_current = max(0, int(self.alma_current - damage_value))



        self.alma_expression = str(self.alma_current)



        self.alma_current_label.text = str(self.alma_current)



        self.alma_operation_label.text = self.alma_expression







    def load_character_data(self, data, file_path):



        self._close_all_mechanic_windows()



        self.character_data = data or {}



        self.character_file_path = file_path



        self.selected_grimorio = None



        self.hp_total = int(self.character_data.get("hp", 0) or 0)



        self.alma_total = int(self.character_data.get("alma", 0) or 0)



        self.hp_current = int(self.character_data.get("combat_hp", self.hp_total) or 0)



        self.alma_current = int(



            self.character_data.get("combat_alma", self.alma_total) or 0



        )



        self.hp_current = max(0, min(self.hp_current, self.hp_total))



        self.alma_current = max(0, min(self.alma_current, self.alma_total))



        self.hp_expression = str(self.hp_current)



        self.alma_expression = str(self.alma_current)



        self.hp_total_label.text = f"Total: {self.hp_total}"



        self.hp_current_label.text = str(self.hp_current)



        self.alma_total_label.text = f"Total: {self.alma_total}"



        self.alma_current_label.text = str(self.alma_current)



        self.hp_operation_label.text = self.hp_expression



        self.alma_operation_label.text = self.alma_expression



        for attr in ("Fue", "Des", "Con", "Int", "Sab", "Car"):



            self.attr_value_labels[attr].text = (



                f"{int(self.character_data.get(attr, 0) or 0):+d}"



            )



        race_name = self.character_data.get("raza", self.character_data.get("Raza", ""))



        speed_value = self._get_race_speed(race_name)



        self.attr_value_labels["Vel"].text = str(speed_value if speed_value not in (None, "") else "-")



        ac_value = self.character_data.get("ac", self.character_data.get("AC", 0))



        self.attr_value_labels["AC"].text = str(int(ac_value or 0))



        class_name = str(self.character_data.get("clase", "") or "-")



        if hasattr(self, "class_title_label"):



            self.class_title_label.text = class_name



        self._render_active_mechanics()



        self._refresh_grimorio_dropdown()



        self._render_selected_grimorio_spells()



        self._skills_source = "class"



        self.skills_toggle_btn.text = "Habilidades de clase"



        self._render_skills_panel()



        self._render_equipped_items_panel()







    def ask_finish_combat(self, _instance):



        layout = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))



        layout.add_widget(



            Label(text="¿Terminar combate?", font_name="MonBold", font_size=sp(18))



        )



        buttons = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(10))



        by, bn = GoldButton(text="Si"), GoldButton(text="No")



        buttons.add_widget(by)



        buttons.add_widget(bn)



        layout.add_widget(buttons)



        pop = StyledPopup(



            title="Confirmar",



            content=layout,



            size_hint=(None, None),



            size=(dp(340), dp(190)),



            auto_dismiss=False,



        )



        by.bind(on_release=lambda _x: self.finish_combat(pop))



        bn.bind(on_release=pop.dismiss)



        pop.open()







    def finish_combat(self, popup):



        popup.dismiss()



        if self.character_file_path and os.path.exists(self.character_file_path):



            try:



                with open(self.character_file_path, "r", encoding="utf-8") as f:



                    sd = json.load(f)



                sd["combat_hp"] = int(self.hp_current)



                sd["combat_alma"] = int(self.alma_current)



                with open(self.character_file_path, "w", encoding="utf-8") as f:



                    json.dump(sd, f, ensure_ascii=False, indent=4)



            except Exception:



                StyledPopup(



                    title="Error",



                    content=Label(text="No se pudo guardar HP/Alma."),



                    size_hint=(None, None),



                    size=(dp(330), dp(160)),



                ).open()



                return



        if self.manager:



            target = self.return_screen_name if self.return_screen_name in self.manager.screen_names else None



            if target:



                try:



                    self.manager.get_screen(target).opacity = 1



                except Exception:



                    pass



                self.manager.current = target



            elif "menu" in self.manager.screen_names:



                try:



                    self.manager.get_screen("menu").opacity = 1



                except Exception:



                    pass



                self.manager.current = "menu"



            elif "character_workbench" in self.manager.screen_names:



                try:



                    self.manager.get_screen("character_workbench").opacity = 1



                except Exception:



                    pass



                self.manager.current = "character_workbench"



            elif "main" in self.manager.screen_names:



                try:



                    self.manager.get_screen("main").opacity = 1



                except Exception:



                    pass



                self.manager.current = "main"



            elif self.manager.screen_names:



                try:



                    self.manager.get_screen(self.manager.screen_names[0]).opacity = 1



                except Exception:



                    pass



                self.manager.current = self.manager.screen_names[0]



        else:



            app = App.get_running_app()



            sm = getattr(app, "sm", None)



            if sm and "menu" in sm.screen_names:



                sm.current = "menu"







    def open_from_menu(self):



        self.return_screen_name = "menu"



        if not self.character_data:



            self.load_default_character()







    def open_from_character_workbench(self):



        self.return_screen_name = "character_workbench"







    def load_default_character(self):



        default_data = {



            "hp": 0,



            "alma": 0,



            "combat_hp": 0,



            "combat_alma": 0,



            "Fue": 0,



            "Des": 0,



            "Con": 0,



            "Int": 0,



            "Sab": 0,



            "Car": 0,



            "raza": "",



            "ac": 0,



            "clase": "-",



        }



        self.load_character_data(default_data, None)







    def _list_character_saves(self):



        primary_saves = saves_path()



        saves_dirs = [primary_saves, os.path.join("characterworkbench", "saves"), "saves"]



        for path in saves_dirs:



            os.makedirs(path, exist_ok=True)







        by_slot = {}



        for saves_dir in saves_dirs:



            for filename in sorted(os.listdir(saves_dir)):



                if not filename.lower().endswith(".json") or filename.lower() in ("autosave.json", "ui_prefs.json"):



                    continue



                full_path = os.path.join(saves_dir, filename)



                if not os.path.isfile(full_path) or os.path.getsize(full_path) == 0:



                    continue



                try:



                    with open(full_path, "r", encoding="utf-8") as f:



                        data = json.load(f)



                except Exception:



                    continue



                if not isinstance(data, dict):



                    continue



                looks_like_character = any(

                    key in data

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



                raw_name = str(data.get("nombre", "")).strip()



                display_name = raw_name or os.path.splitext(filename)[0]



                slot_key = filename.lower()



                current = by_slot.get(slot_key)



                current_mtime = os.path.getmtime(current["path"]) if current else -1



                this_mtime = os.path.getmtime(full_path)



                if current is None or this_mtime >= current_mtime:



                    by_slot[slot_key] = {"name": display_name, "path": full_path, "data": data}



        return list(by_slot.values())







    def open_character_selector(self):



        saves = self._list_character_saves()



        if not saves:



            StyledPopup(



                title="Sin personajes",



                content=Label(text="No hay personajes guardados."),



                size_hint=(None, None),



                size=(dp(360), dp(180)),



            ).open()



            return







        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))



        content.add_widget(



            Label(text="Selecciona personaje", font_name="MonBold", size_hint_y=None, height=dp(30))



        )







        scroll = ScrollRoundedBlock(bg_color=(79 / 255, 109 / 255, 122 / 255, 1), size_hint=(1, 1))



        for entry in saves:



            btn = GoldButton(text=entry["name"], size_hint_y=None, height=dp(38), font_size=sp(13))



            self._enable_button_text_wrap(btn)



            btn.bind(on_release=lambda _b, e=entry: self._apply_selected_character(e, popup))



            scroll.content.add_widget(btn)



        content.add_widget(scroll)







        close_btn = GoldButton(text="Cerrar", size_hint_y=None, height=dp(40))



        content.add_widget(close_btn)



        popup = StyledPopup(



            title="Cargar personaje",



            content=content,



            size_hint=(None, None),



            size=(dp(460), dp(420)),



            auto_dismiss=False,



        )



        close_btn.bind(on_release=popup.dismiss)



        popup.open()







    def _apply_selected_character(self, entry, popup):



        popup.dismiss()



        self.load_character_data(entry.get("data", {}), entry.get("path"))







    def _update_bg(self, *_args):



        self.bg_rect.size = self.size

    def open_bundle_slots_window(self):

        key = "bundle:slots"

        win = self._open_mechanic_window(key, "[color=FFD700]Saco[/color]")

        try:

            win.get("panel").size = (dp(460), dp(510))

            self._ensure_panel_inside(win.get("panel"))

        except Exception:

            pass

        c = win["content"]

        c.clear_widgets()

        # Usar contenedor sin scroll para esta ventana

        try:

            target = c.parent.parent  # content_wrap

            if target:

                target.clear_widgets()

        except Exception:

            target = c

        # Bloques 20/80

        outer = BoxLayout(orientation="vertical", spacing=dp(6))

        target.add_widget(outer)

        top = BoxLayout(orientation="vertical", size_hint_y=0.20, spacing=dp(6))

        bottom = BoxLayout(orientation="vertical", size_hint_y=0.80)

        outer.add_widget(top)

        outer.add_widget(bottom)

        # Header + fila de entrada

        top.add_widget(RoundedTitle(text="Saco", bg_color=(75/255,85/255,99/255,1)))

        add_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(36), spacing=dp(6))

        self._bundle_name_input = RoundedTextInput(hint_text="Objeto", size_hint_y=None, height=dp(36))

        self._bundle_qty_input = RoundedTextInput(size_hint_x=None, width=dp(60), size_hint_y=None, height=dp(36))

        self._bundle_qty_input.text_input.text = "1"

        self._bundle_qty_input.text_input.input_filter = "int"

        add_btn = GoldButton(text="Añadir", size_hint_x=None, width=dp(80))

        add_btn.bind(on_release=lambda _x: self._bundle_add_item() )

        add_row.add_widget(self._bundle_name_input)

        add_row.add_widget(self._bundle_qty_input)

        add_row.add_widget(add_btn)

        top.add_widget(add_row)

        # Scroll + grid (1 columna) en bloque inferior

        self._bundle_scroll = ScrollRoundedBlock(bg_color=(27/255,28/255,36/255,1), size_hint_y=1)

        bottom.add_widget(self._bundle_scroll)

        from kivy.uix.gridlayout import GridLayout
        self._bundle_grid = GridLayout(cols=1, spacing=dp(6), padding=dp(6), size_hint_y=None)
        self._bundle_grid.bind(minimum_height=self._bundle_grid.setter("height"))
        self._bundle_scroll.content.add_widget(self._bundle_grid)

        self._bundle_scroll.scroll.do_scroll_x = False
        self._bundle_scroll.scroll.scroll_y = 1
        Clock.schedule_once(lambda _dt: setattr(self._bundle_scroll.scroll, "scroll_y", 1))

        self._render_bundle_slots_content()
        self._set_bundle_button_state(True)
    def _bundle_add_item(self):

        name = str(getattr(self, "_bundle_name_input", None).text_input.text or "").strip()

        try:

            qty = max(1, int(getattr(self, "_bundle_qty_input", None).text_input.text or "1"))

        except Exception:

            qty = 1

        if not name:

            return

        items = self.character_data.setdefault("bundle_slots", [])

        for it in items:

            if str(it.get("nombre","")) == name:

                it["cantidad"] = int(it.get("cantidad",0) or 0) + qty

                break

        else:

            items.append({"nombre": name, "cantidad": qty, "tipo": "comun"})

        self._save_character_file()

        self._render_bundle_slots_content()
        self._set_bundle_button_state(True)
        if hasattr(self, "_bundle_name_input"):
        
            self._bundle_name_input.text_input.text = ""
        
        if hasattr(self, "_bundle_qty_input"):
        
            self._bundle_qty_input.text_input.text = "1"
        
        
        
    def _bundle_remove_item(self, item, qty):

        try:

            qty = max(1, int(qty or 1))

        except Exception:

            qty = 1

        items = self.character_data.setdefault("bundle_slots", [])

        if item not in items:

            return

        item["cantidad"] = int(item.get("cantidad",1) or 1) - qty

        if item["cantidad"] <= 0:

            try:

                items.remove(item)

            except Exception:

                pass

        self._save_character_file()

        self._render_bundle_slots_content()
        self._set_bundle_button_state(True)
    def _render_bundle_slots_content(self):
        items = self.character_data.setdefault("bundle_slots", [])
        grid = getattr(self, "_bundle_grid", None)

        if not grid:
            return
        grid.clear_widgets()
        for it in items:
            name = str(it.get("nombre", "Objeto"))
            qty = int(it.get("cantidad", 1) or 1)
            btn = GoldButton(text=f"{name} x{qty}", size_hint_y=None, height=dp(44))
            btn.bind(on_release=lambda _x, itref=it: self._confirm_remove_bundle_item(itref))
            btn.size_hint_x = 1; grid.add_widget(btn)
        try:
            if hasattr(self, "_bundle_scroll"):
                self._bundle_scroll.scroll.scroll_y = 1
                Clock.schedule_once(lambda _dt: setattr(self._bundle_scroll.scroll, "scroll_y", 1))
        except Exception:
            pass
    def _confirm_remove_bundle_item(self, item):

        # Popup de confirmaciÃƒÂ³n para eliminar por completo el item del saco

        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))

        name = str(item.get("nombre", "Objeto"))

        qty = int(item.get("cantidad", 1) or 1)

        box.add_widget(Label(text=f"¿Eliminar {name} x{qty}?", font_name="MonSemiBold"))

        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(10))

        by = GoldButton(text="Eliminar")

        bn = GoldButton(text="Cancelar")

        row.add_widget(by); row.add_widget(bn)

        box.add_widget(row)

        pop = StyledPopup(title="Confirmar", content=box, size_hint=(None, None), size=(dp(360), dp(180)), auto_dismiss=False)

        def _confirm(_x):

            try:

                items = self.character_data.setdefault("bundle_slots", [])

                if item in items:

                    items.remove(item)

                self._save_character_file()

                self._render_bundle_slots_content()
                self._set_bundle_button_state(True)
            finally:
                pop.dismiss()

        by.bind(on_release=_confirm)

        bn.bind(on_release=pop.dismiss)

        pop.open()

    def _go_session(self, *_args):
        try:
            self.close_side_tab()
        except Exception:
            pass
        try:
            if self.manager and "map_session" in self.manager.screen_names:
                self.manager.current = "map_session"
        except Exception:
            pass



















