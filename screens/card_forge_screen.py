import os
import json
try:
    import tkinter as tk
    from tkinter import filedialog
except Exception:
    tk = None
    filedialog = None

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, RoundedRectangle, Line
from kivy.metrics import dp, sp
from kivy.resources import resource_find
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import SpinnerOption
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.togglebutton import ToggleButton
from kivy.uix.widget import Widget
from kivy.uix.colorpicker import ColorPicker

from characterworkbench.ui.utils import resource_path, saves_path
from systems.cards import (
    CARD_DECKS_DIR,
    CARD_TYPE_VALUES,
    TARGET_SCOPE_VALUES,
    TARGET_TYPE_VALUES,
    build_card_definition,
    load_card_definition,
    save_card_definition,
    validate_card_definition,
)

RECURRENCE_OPTIONS = {
    "none": "Sin condición",
    "same_weapon_last_turn": "Usa la misma arma del turno pasado",
    "attacked_x_times": "Atacó X veces",
    "critical_hit": "Logró golpe crítico",
}

ACTIVATOR_OPTIONS = (
    "Al inicio de turno",
    "Al golpear",
    "Al usar esta carta",
    "Al golpear con otra carta",
    "Al recibir daño",
    "Al ser seleccionado por el enemigo",
    "Al morir",
    "Al finalizar turno",
)

CONDITION_OPTIONS = (
    "Sin condición",
    "Cooldown (rondas)",
    "Requiere tirada",
    "Rango máximo (celdas)",
    "Necesita arma equipada",
    "Al ser impactado",
    "Si la vida llega a 0",
    "Si la vida <= X%",
    "Usaste la misma arma el turno pasado",
    "Atacó X veces",
    "Logró golpe crítico",
    "Ataque extra (condición)",
)

TARGET_OPTIONS = (
    "Enemigo",
    "Aliado",
    "A sí mismo",
    "Todos en área",
    "Todos en rango",
)

EFFECT_OPTIONS = (
    "Daño",
    "Curación",
    "Debuff AC",
    "Ventaja",
    "Desventaja",
    "Se mueve en linea recta",
    "Empuja a un objetivo",
    "Aturdido",
    "Daño por turno",
    "Resistencia a",
    "Ataque extra",
    "Otorga acciones extra",
    "Resistencia (muerte)",
    "Pasiva al golpear",
    "Se acumula (pasiva)",
)


class ForgePanel(BoxLayout):
    def __init__(self, radius=dp(18), fill=(0.18, 0.09, 0.17, 0.93), border=(0.95, 0.72, 0.52, 0.16), glow=(0.98, 0.72, 0.92, 0.05), **kwargs):
        self._radius = radius
        self._fill_rgba = fill
        self._border_rgba = border
        self._glow_rgba = glow
        super().__init__(**kwargs)
        with self.canvas.before:
            self._shadow_c = Color(0, 0, 0, 0.30)
            self._shadow = RoundedRectangle(radius=[radius])
            self._fill_c = Color(*fill)
            self._fill = RoundedRectangle(radius=[radius])
            self._glow_c = Color(*glow)
            self._glow = RoundedRectangle(radius=[max(dp(10), radius - dp(4))])
        with self.canvas.after:
            self._border_c = Color(*border)
            self._border = Line(width=1.15, rounded_rectangle=(0, 0, 0, 0, radius))
            self._inner_c = Color(0.50, 0.28, 0.26, 0.52)
            self._inner = Line(width=0.9, rounded_rectangle=(0, 0, 0, 0, max(dp(8), radius - dp(5))))
        self.bind(pos=self._sync_canvas, size=self._sync_canvas)
        self._sync_canvas()

    def _sync_canvas(self, *_args):
        self._shadow.pos = (self.x, self.y - dp(3))
        self._shadow.size = (self.width, self.height + dp(3))
        self._fill.pos = self.pos
        self._fill.size = self.size
        self._glow.pos = (self.x + dp(4), self.y + self.height * 0.58)
        self._glow.size = (max(0, self.width - dp(8)), max(0, self.height * 0.18))
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, self._radius)
        self._inner.rounded_rectangle = (
            self.x + dp(5),
            self.y + dp(5),
            max(0, self.width - dp(10)),
            max(0, self.height - dp(10)),
            max(dp(8), self._radius - dp(5)),
        )


class ForgeButton(Button):
    def __init__(self, variant="purple", **kwargs):
        self.variant = variant
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.color = (0.98, 0.93, 0.86, 1)
        self.font_name = "MonBold"
        self.font_size = kwargs.get("font_size", sp(16))
        palette = {
            "purple": (0.34, 0.17, 0.31, 0.96),
            "active": (0.46, 0.22, 0.18, 0.98),
            "teal": (0.16, 0.34, 0.34, 0.98),
            "danger": (0.42, 0.15, 0.19, 0.98),
        }
        fill = palette.get(variant, palette["purple"])
        with self.canvas.before:
            self._shadow_c = Color(0, 0, 0, 0.26)
            self._shadow = RoundedRectangle(radius=[dp(14)])
            self._fill_c = Color(*fill)
            self._fill = RoundedRectangle(radius=[dp(14)])
        with self.canvas.after:
            self._border_c = Color(0.95, 0.76, 0.60, 0.18)
            self._border = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(14)))
        self.bind(pos=self._sync_canvas, size=self._sync_canvas, state=self._sync_canvas)
        self._sync_canvas()

    def _sync_canvas(self, *_args):
        pressed = self.state == "down"
        self._shadow.pos = (self.x, self.y - dp(2))
        self._shadow.size = (self.width, self.height + dp(2))
        self._fill.pos = (self.x, self.y - (dp(1) if pressed else 0))
        self._fill.size = self.size
        self._border.rounded_rectangle = (self.x, self.y - (dp(1) if pressed else 0), self.width, self.height, dp(14))

    def on_release(self):
        app = App.get_running_app()
        if app and getattr(app, "btn_sound", None):
            try:
                app.btn_sound.stop()
                app.btn_sound.play()
            except Exception:
                pass
        return super().on_release()


class ForgeSpinnerOption(SpinnerOption):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.color = (0.98, 0.93, 0.86, 1)
        self.font_name = "MonSemiBold"
        self.font_size = sp(15)
        with self.canvas.before:
            self._fill_c = Color(0.22, 0.10, 0.18, 0.98)
            self._fill = RoundedRectangle(radius=[dp(10)])
        with self.canvas.after:
            self._border_c = Color(0.95, 0.76, 0.60, 0.18)
            self._border = Line(width=0.9, rounded_rectangle=(0, 0, 0, 0, dp(10)))
        self.bind(pos=self._sync_canvas, size=self._sync_canvas, state=self._sync_canvas)
        self._sync_canvas()

    def _sync_canvas(self, *_args):
        pressed = self.state == "down"
        self._fill_c.rgba = (0.34, 0.16, 0.18, 0.98) if pressed else (0.22, 0.10, 0.18, 0.98)
        self._fill.pos = self.pos
        self._fill.size = self.size
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(10))


class ForgeToggleButton(ToggleButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.color = (0.98, 0.93, 0.86, 1)
        self.font_name = "MonBold"
        self.font_size = kwargs.get("font_size", sp(15))
        with self.canvas.before:
            self._shadow_c = Color(0, 0, 0, 0.26)
            self._shadow = RoundedRectangle(radius=[dp(12)])
            self._fill_c = Color(0.34, 0.17, 0.31, 0.96)
            self._fill = RoundedRectangle(radius=[dp(12)])
        with self.canvas.after:
            self._border_c = Color(0.95, 0.76, 0.60, 0.18)
            self._border = Line(width=0.9, rounded_rectangle=(0, 0, 0, 0, dp(12)))
        self.bind(pos=self._sync_canvas, size=self._sync_canvas, state=self._sync_canvas)
        self._sync_canvas()

    def _sync_canvas(self, *_args):
        active = self.state == "down"
        self._shadow.pos = (self.x, self.y - dp(2))
        self._shadow.size = (self.width, self.height + dp(2))
        self._fill_c.rgba = (0.46, 0.22, 0.18, 0.98) if active else (0.34, 0.17, 0.31, 0.96)
        self._fill.pos = self.pos
        self._fill.size = self.size
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(12))

class PreviewBlock(FloatLayout):
    def __init__(self, screen, key, text="", font_name="MonBold", font_size=sp(18), text_color=(1, 1, 1, 1), **kwargs):
        super().__init__(**kwargs)
        self.screen = screen
        self.block_key = key
        self.size_hint = (None, None)
        self.drag_enabled = True
        self._indent_px = 0
        self._dragging = False
        self._drag_offset = (0, 0)
        self.bg = Image(allow_stretch=True, keep_ratio=True, opacity=1)
        self.add_widget(self.bg)
        self.label = Label(
            text=text,
            font_name=font_name,
            font_size=font_size,
            color=text_color,
            halign="center",
            valign="middle",
            size_hint=(1, 1),
        )
        self.label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        self.add_widget(self.label)
        self.bind(pos=self._sync_layout, size=self._sync_layout)
        self._sync_layout()

    def _sync_layout(self, *_args):
        if self.bg.source and getattr(self.bg, "texture", None):
            tex = self.bg.texture
            if tex and tex.height:
                ratio = float(tex.width) / float(tex.height)
                height = self.height
                width = height * ratio
                if width > self.width and ratio > 0:
                    width = self.width
                    height = width / ratio
                self.bg.size = (width, height)
                self.bg.pos = (self.x + (self.width - width) / 2.0, self.y + (self.height - height) / 2.0)
            else:
                self.bg.pos = self.pos
                self.bg.size = self.size
        else:
            self.bg.pos = self.pos
            self.bg.size = self.size
        indent = self._indent_px
        target_pos = self.bg.pos if self.bg else self.pos
        target_size = self.bg.size if self.bg else self.size
        if indent:
            self.label.pos = (target_pos[0] + indent, target_pos[1])
            self.label.size = (max(0, target_size[0] - indent * 2), target_size[1])
        else:
            self.label.pos = target_pos
            self.label.size = target_size

    def on_touch_down(self, touch):
        if not self.drag_enabled or not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)
        self._dragging = True
        self._drag_offset = (touch.x - self.x, touch.y - self.y)
        return True

    def on_touch_move(self, touch):
        if not self._dragging:
            return super().on_touch_move(touch)
        parent = self.parent
        if parent is None:
            return True
        new_x = max(parent.x, min(parent.right - self.width, touch.x - self._drag_offset[0]))
        new_y = max(parent.y, min(parent.top - self.height, touch.y - self._drag_offset[1]))
        self.pos = (new_x, new_y)
        if self.screen is not None:
            self.screen._remember_preview_layout(self.block_key, pos=self.pos, size=self.size)
            self.screen._sync_preview_card()
        return True

    def on_touch_up(self, touch):
        if self._dragging:
            self._dragging = False
            return True
        return super().on_touch_up(touch)


class PreviewImageBlock(FloatLayout):
    def __init__(self, screen, key, **kwargs):
        super().__init__(**kwargs)
        self.screen = screen
        self.block_key = key
        self.size_hint = (None, None)
        self.drag_enabled = True
        self._dragging = False
        self._drag_offset = (0, 0)
        self.image = Image(allow_stretch=True, keep_ratio=True, opacity=1)
        self.add_widget(self.image)
        self.bind(pos=self._sync_layout, size=self._sync_layout)
        self._sync_layout()

    def _sync_layout(self, *_args):
        if self.image.source and getattr(self.image, "texture", None):
            tex = self.image.texture
            if tex and tex.height:
                ratio = float(tex.width) / float(tex.height)
                height = self.height
                width = height * ratio
                if width > self.width and ratio > 0:
                    width = self.width
                    height = width / ratio
                self.image.size = (width, height)
                self.image.pos = (self.x + (self.width - width) / 2.0, self.y + (self.height - height) / 2.0)
                return
        self.image.pos = self.pos
        self.image.size = self.size

    def on_touch_down(self, touch):
        if not self.drag_enabled or not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)
        self._dragging = True
        self._drag_offset = (touch.x - self.x, touch.y - self.y)
        return True

    def on_touch_move(self, touch):
        if not self._dragging:
            return super().on_touch_move(touch)
        parent = self.parent
        if parent is None:
            return True
        new_x = max(parent.x, min(parent.right - self.width, touch.x - self._drag_offset[0]))
        new_y = max(parent.y, min(parent.top - self.height, touch.y - self._drag_offset[1]))
        self.pos = (new_x, new_y)
        if self.screen is not None:
            self.screen._remember_preview_layout(self.block_key, pos=self.pos, size=self.size)
            self.screen._sync_preview_card()
        return True

    def on_touch_up(self, touch):
        if self._dragging:
            self._dragging = False
            return True
        return super().on_touch_up(touch)




class CardForgeScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._active_tab = "logic"
        self._field_inputs = {}
        self._field_state = {}
        self._linked_elements = {"icon": True}
        self._loaded_card_path = None
        self._effect_lines_count = 1
        self._card_pixel_size = self._read_png_size(os.path.join("assets", "cards", "background", "guerrero1.png")) or (2976, 4158)
        self._preview_layout = {
            "title": {"pos": (0.08, 0.835), "size": (0.62, 0.095)},
            "description": {"pos": (0.08, 0.10), "size": (0.78, 0.19)},
            "type_badge": {"pos": (0.73, 0.84), "size": (0.18, 0.085)},
            "icon_bg": {"pos": (0.80, 0.79), "size": (0.16, 0.16)},
            "icon_border": {"pos": (0.80, 0.79), "size": (0.16, 0.16)},
            "banner": {"pos": (0.0, 0.0), "size": (1.0, 1.0)},
            "dice_info": {"pos": (0.08, 0.03), "size": (0.32, 0.08)},
            "attributes": {"pos": (0.52, 0.08), "size": (0.42, 0.30)},
        }
        self._card_assets = self._scan_card_assets()

        root = BoxLayout(orientation="vertical", spacing=dp(10), padding=(dp(18), dp(14), dp(18), dp(18)))
        self.root_layout = root
        bg_path = resource_path(os.path.join("assets", "images", "background_dm.png"))
        with root.canvas.before:
            self._bg_c = Color(1, 1, 1, 1)
            self._bg = Rectangle(source=bg_path if os.path.exists(bg_path) else "", pos=root.pos, size=root.size)
            self._shade_c = Color(0.10, 0.05, 0.09, 0.82)
            self._shade = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda *_: self._sync_bg(root), size=lambda *_: self._sync_bg(root))

        header = ForgePanel(orientation="horizontal", size_hint_y=None, height=dp(62), spacing=dp(10), padding=(dp(16), 0, dp(16), 0))
        title_wrap = BoxLayout(orientation="horizontal", spacing=dp(12))
        icon = Image(
            source=self._resolve_asset("cardskill.png"),
            size_hint=(None, None),
            size=(dp(28), dp(28)),
            allow_stretch=True,
            keep_ratio=True,
            pos_hint={"center_y": 0.56},
        )
        title = Label(
            text="Forjador de Cartas",
            font_name="MonExtraBold",
            font_size=sp(26),
            color=(0.98, 0.93, 0.86, 1),
            halign="left",
            valign="middle",
        )
        title.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        title_wrap.add_widget(icon)
        title_wrap.add_widget(title)
        header.add_widget(title_wrap)
        self.status_label = Label(
            text="Deck = clase | Subdeck = subclase",
            font_name="MonSemiBold",
            font_size=sp(15),
            color=(0.88, 0.82, 0.92, 1),
            halign="right",
            valign="middle",
        )
        self.status_label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        header.add_widget(self.status_label)
        root.add_widget(header)

        body = BoxLayout(orientation="horizontal", spacing=dp(12))

        self.left_panel = ForgePanel(
            orientation="vertical",
            size_hint=(0.48, 1),
            spacing=dp(10),
            padding=dp(10),
        )
        left_title = self._make_section_title("Configuración")
        self.left_panel.add_widget(left_title)

        self.tabs_bar = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(8))
        self.tab_buttons = {}
        for key, text in (("logic", "Lógica"), ("visual", "Visual"), ("text", "Textos")):
            btn = ForgeButton(text=text, variant="active" if key == self._active_tab else "purple")
            btn.bind(on_release=lambda _btn, tab=key: self._set_tab(tab))
            self.tab_buttons[key] = btn
            self.tabs_bar.add_widget(btn)
        self.left_panel.add_widget(self.tabs_bar)

        self.left_scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False, do_scroll_y=True, bar_width=dp(4))
        self.left_content = BoxLayout(orientation="vertical", spacing=dp(10), size_hint_y=None, padding=(dp(4), dp(6), dp(4), dp(8)))
        self.left_content.bind(minimum_height=self.left_content.setter("height"))
        self.left_scroll.add_widget(self.left_content)
        self.left_panel.add_widget(self.left_scroll)

        save_row = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
        self.btn_save = ForgeButton(text="Guardar carta", variant="teal", font_size=sp(18))
        self.btn_load = ForgeButton(text="Cargar carta", variant="purple")
        self.btn_back = ForgeButton(text="Menú", variant="purple")
        self.btn_save.bind(on_press=lambda *_: self._save_current_card())
        self.btn_load.bind(on_release=lambda *_: self._open_load_card_popup())
        self.btn_back.bind(on_release=lambda *_: self.go_to_menu())
        save_row.add_widget(self.btn_save)
        save_row.add_widget(self.btn_load)
        save_row.add_widget(self.btn_back)
        self.left_panel.add_widget(save_row)

        body.add_widget(self.left_panel)

        self.right_panel = ForgePanel(
            orientation="vertical",
            size_hint=(0.52, 1),
            spacing=dp(10),
            padding=dp(10),
        )
        self.right_panel.add_widget(self._make_section_title("Preview de carta"))

        preview_frame = ForgePanel(
            orientation="horizontal",
            size_hint=(1, 1),
            spacing=dp(10),
            padding=dp(12),
            fill=(0.16, 0.08, 0.10, 0.94),
            border=(0.95, 0.72, 0.52, 0.18),
        )
        self.preview_card_box = FloatLayout(size_hint=(1, 1))
        self.preview_card_surface = FloatLayout(size_hint=(None, None))
        self.preview_card_box.add_widget(self.preview_card_surface)
        with self.preview_card_surface.canvas.before:
            self._preview_card_bg_c = Color(1, 1, 1, 1)
            self._preview_card_bg = RoundedRectangle(radius=[dp(22)])
            self._preview_art_c = Color(1, 1, 1, 0)
            self._preview_art = RoundedRectangle(radius=[dp(18)])
            self._preview_inner_c = Color(0.98, 0.70, 0.30, 0.0)
            self._preview_inner = RoundedRectangle(radius=[dp(18)])
            self._preview_title_area_c = Color(1, 1, 1, 1)
            self._preview_title_area = Rectangle()
            self._preview_desc_area_c = Color(1, 1, 1, 1)
            self._preview_desc_area = Rectangle()
            self._preview_type_area_c = Color(1, 1, 1, 1)
            self._preview_type_area = Rectangle()
            self._preview_icon_bg_c = Color(1, 1, 1, 0)
            self._preview_icon_bg = Rectangle()
            self._preview_icon_border_c = Color(1, 1, 1, 0)
            self._preview_icon_border = Rectangle()
            self._preview_banner_c = Color(1, 1, 1, 0)
            self._preview_banner = Rectangle()
        with self.preview_card_surface.canvas.after:
            self._preview_border_c = Color(0.98, 0.72, 0.30, 0.88)
            self._preview_border = Line(width=1.4, rounded_rectangle=(0, 0, 0, 0, dp(22)))
            self._preview_inner_border_c = Color(0.98, 0.72, 0.30, 0.46)
            self._preview_inner_border = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(18)))
        self.preview_card_box.bind(pos=lambda *_: self._sync_preview_card(), size=lambda *_: self._sync_preview_card())

        self.preview_title_block = PreviewBlock(self, "title", text="Nuevo nombre", font_name="MonExtraBold", font_size=sp(24), text_color=(0.98, 0.93, 0.86, 1))
        self.preview_desc_block = PreviewBlock(self, "description", text="Nueva descripción", font_name="MonBold", font_size=sp(17), text_color=(0.95, 0.88, 0.82, 1))
        self.preview_type_block = PreviewBlock(self, "type_badge", text="attack", font_name="MonBold", font_size=sp(13), text_color=(1, 1, 1, 1))
        self.preview_icon_bg_block = PreviewImageBlock(self, "icon_bg")
        self.preview_icon_border_block = PreviewImageBlock(self, "icon_border")
        self.preview_icon_bg_secondary = PreviewImageBlock(self, "icon_bg_secondary")
        self.preview_icon_border_secondary = PreviewImageBlock(self, "icon_border_secondary")
        self.preview_icon_bg_block.image.keep_ratio = True
        self.preview_icon_bg_block.image.allow_stretch = True
        self.preview_icon_border_block.image.keep_ratio = True
        self.preview_icon_border_block.image.allow_stretch = True
        self.preview_icon_bg_secondary.image.keep_ratio = True
        self.preview_icon_bg_secondary.image.allow_stretch = True
        self.preview_icon_border_secondary.image.keep_ratio = True
        self.preview_icon_border_secondary.image.allow_stretch = True
        self.preview_banner_block = PreviewImageBlock(self, "banner")
        self.preview_banner_block.image.keep_ratio = True
        self.preview_banner_block.image.allow_stretch = True
        self.preview_banner_block.drag_enabled = False
        self.preview_dice_block = PreviewBlock(self, "dice_info", text="1d4 + Fue", font_name="MonBold", font_size=sp(18), text_color=(0.98, 0.93, 0.86, 1))
        self.preview_attributes_block = PreviewBlock(self, "attributes", text="Atributos\nFue 0  Des 0\nCon 0  Int 0\nSab 0  Car 0", font_name="MonBold", font_size=sp(16), text_color=(0.98, 0.93, 0.86, 1))
        self.preview_card_surface.add_widget(self.preview_banner_block)
        self.preview_card_surface.add_widget(self.preview_icon_bg_block)
        self.preview_card_surface.add_widget(self.preview_icon_border_block)
        self.preview_card_surface.add_widget(self.preview_icon_bg_secondary)
        self.preview_card_surface.add_widget(self.preview_icon_border_secondary)
        self.preview_card_surface.add_widget(self.preview_title_block)
        self.preview_card_surface.add_widget(self.preview_desc_block)
        self.preview_card_surface.add_widget(self.preview_type_block)
        self.preview_card_surface.add_widget(self.preview_dice_block)
        self.preview_card_surface.add_widget(self.preview_attributes_block)
        preview_frame.add_widget(self.preview_card_box)

        self.right_toolbar = BoxLayout(orientation="vertical", size_hint=(None, 1), width=dp(68), spacing=dp(10))
        self.btn_clear = ForgeButton(text="Limpiar", variant="purple", size_hint_y=None, height=dp(64), font_size=sp(18))
        self.btn_clear.bind(on_release=lambda *_: self._reset_form())
        self.right_toolbar.add_widget(self.btn_clear)
        self.right_toolbar.add_widget(Widget())
        preview_frame.add_widget(self.right_toolbar)

        self.right_panel.add_widget(preview_frame)
        body.add_widget(self.right_panel)

        root.add_widget(body)
        self.add_widget(root)
        self._active_color_field = None
        self._build_color_overlay()

        self._build_tab_content()
        Clock.schedule_once(lambda *_: self._sync_preview_card(), 0)

    def _resolve_asset(self, name):
        found = resource_find(name)
        return found or resource_path(os.path.join("assets", "images", name))

    def _sync_bg(self, root):
        self._bg.pos = root.pos
        self._bg.size = root.size
        self._shade.pos = root.pos
        self._shade.size = root.size

    def _make_section_title(self, text):
        row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(44), spacing=dp(8))
        label = Label(
            text=text,
            font_name="MonExtraBold",
            font_size=sp(20),
            color=(0.98, 0.93, 0.86, 1),
            halign="left",
            valign="middle",
        )
        label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        row.add_widget(label)
        return row

    def _set_tab(self, tab_name):
        self._active_tab = tab_name
        for key, btn in self.tab_buttons.items():
            btn.variant = "active" if key == tab_name else "purple"
            btn._fill_c.rgba = (0.46, 0.22, 0.18, 0.98) if key == tab_name else (0.34, 0.17, 0.31, 0.96)
        self._build_tab_content()

    def _build_tab_content(self):
        self.left_content.clear_widgets()
        if self._active_tab == "logic":
            self._build_logic_tab()
        elif self._active_tab == "visual":
            self._build_visual_tab()
        else:
            self._build_text_tab()

    def _make_label(self, text):
        lbl = Label(
            text=text,
            font_name="MonBold",
            font_size=sp(16),
            color=(0.98, 0.93, 0.86, 1),
            size_hint_y=None,
            height=dp(28),
            halign="left",
            valign="middle",
        )
        lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        return lbl

    def _make_input(self, key, hint="", text="", multiline=False, height=dp(40), input_filter=None):
        initial = self._field_state.get(key, text)
        ti = TextInput(
            text=initial,
            hint_text=hint,
            multiline=multiline,
            input_filter=input_filter,
            size_hint_y=None,
            height=height,
            background_normal="",
            background_active="",
            background_color=(0.18, 0.08, 0.14, 0.94),
            foreground_color=(0.98, 0.93, 0.86, 1),
            hint_text_color=(0.74, 0.66, 0.74, 0.92),
            cursor_color=(0.98, 0.84, 0.52, 1),
            font_name="MonSemiBold",
            padding=(dp(12), dp(10), dp(12), dp(10)),
        )
        self._field_inputs[key] = ti
        self._field_state[key] = initial
        ti.bind(text=lambda inst, val: self._on_field_change(key, val))
        return ti

    def _make_spinner(self, key, values, text):
        initial = self._field_state.get(key, text)
        spn = Spinner(
            text=initial,
            values=tuple(values),
            size_hint_y=None,
            height=dp(40),
            background_normal="",
            background_color=(0.18, 0.08, 0.14, 0.94),
            color=(0.98, 0.93, 0.86, 1),
            font_name="MonSemiBold",
            option_cls=ForgeSpinnerOption,
            sync_height=True,
        )
        self._field_inputs[key] = spn
        self._field_state[key] = initial
        spn.bind(text=lambda inst, val: self._on_field_change(key, val))
        return spn

    def _make_color_button(self, key, default_hex):
        initial = self._field_state.get(key, default_hex)
        btn = ForgeButton(text=initial, variant="purple", font_size=sp(14), size_hint_y=None, height=dp(38))
        btn.color_value = initial
        btn.bind(on_release=lambda *_: self._open_color_picker(key))
        self._field_inputs[key] = btn
        self._field_state[key] = initial
        return btn

    def _make_toggle(self, key, text, default=True):
        btn = ForgeToggleButton(
            text=text,
            size_hint_y=None,
            height=dp(38),
            font_size=sp(14),
        )
        initial = self._field_state.get(key, default)
        btn.state = "down" if initial else "normal"
        self._field_inputs[key] = btn
        self._field_state[key] = bool(initial)
        btn.bind(state=lambda inst, val: self._on_field_change(key, val == "down"))
        return btn

    def _make_asset_buttons(self, folder_key):
        row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(8))
        btn_open = ForgeButton(text="Abrir carpeta", variant="purple", font_size=sp(13))
        btn_reload = ForgeButton(text="Recargar", variant="teal", font_size=sp(13))
        btn_open.bind(on_release=lambda *_: self._open_asset_folder(folder_key))
        btn_reload.bind(on_release=lambda *_: self._reload_card_assets())
        row.add_widget(btn_open)
        row.add_widget(btn_reload)
        return row

    def _get_layout_size_px(self, key):
        layout = self._preview_layout.get(key) or {}
        size_px = layout.get("size_px")
        if size_px:
            try:
                return (int(size_px[0]), int(size_px[1]))
            except Exception:
                pass
        size = layout.get("size")
        if not size:
            return None
        try:
            if max(size) <= 1.001:
                return (
                    int(self._card_pixel_size[0] * float(size[0])),
                    int(self._card_pixel_size[1] * float(size[1])),
                )
            return (int(size[0]), int(size[1]))
        except Exception:
            return None

    def _make_size_inputs(self, key):
        layout_size = self._get_layout_size_px(key) or (0, 0)
        w_key = f"{key}_w"
        h_key = f"{key}_h"
        row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(6))
        lbl_w = Label(text="Ancho:", font_name="MonBold", font_size=sp(13), color=(0.92, 0.86, 0.78, 1), size_hint_x=None, width=dp(60), halign="right", valign="middle")
        lbl_w.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        inp_w = self._make_input(w_key, hint=str(layout_size[0] or 0), text=str(layout_size[0] or 0), input_filter="int", height=dp(34))
        inp_w.size_hint_x = None
        inp_w.width = dp(70)
        lbl_px1 = Label(text="px", font_name="MonBold", font_size=sp(13), color=(0.78, 0.72, 0.66, 1), size_hint_x=None, width=dp(26), halign="left", valign="middle")
        lbl_px1.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        lbl_h = Label(text="Alto:", font_name="MonBold", font_size=sp(13), color=(0.92, 0.86, 0.78, 1), size_hint_x=None, width=dp(48), halign="right", valign="middle")
        lbl_h.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        inp_h = self._make_input(h_key, hint=str(layout_size[1] or 0), text=str(layout_size[1] or 0), input_filter="int", height=dp(34))
        inp_h.size_hint_x = None
        inp_h.width = dp(70)
        lbl_px2 = Label(text="px", font_name="MonBold", font_size=sp(13), color=(0.78, 0.72, 0.66, 1), size_hint_x=None, width=dp(26), halign="left", valign="middle")
        lbl_px2.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        row.add_widget(lbl_w)
        row.add_widget(inp_w)
        row.add_widget(lbl_px1)
        row.add_widget(lbl_h)
        row.add_widget(inp_h)
        row.add_widget(lbl_px2)
        return row

    def _make_character_selector(self):
        system_name = self._get_field_value("source_system", "").strip()
        self._character_save_map = self._list_character_saves(system_name=system_name)
        values = tuple(self._character_save_map.keys()) if self._character_save_map else ("Sin personajes",)
        spn = Spinner(
            text=self._field_state.get("linked_character_name", values[0] if values else "Sin personajes"),
            values=values,
            size_hint_y=None,
            height=dp(40),
            background_normal="",
            background_color=(0.18, 0.08, 0.14, 0.94),
            color=(0.98, 0.93, 0.86, 1),
            font_name="MonSemiBold",
            option_cls=ForgeSpinnerOption,
            sync_height=True,
        )
        self._field_inputs["linked_character_name"] = spn
        self._field_state["linked_character_name"] = spn.text
        spn.bind(text=lambda inst, val: self._on_field_change("linked_character_name", val))
        return spn

    def _list_character_saves(self, system_name: str = ""):
        items = {}
        bases = [saves_path(), saves_path("rollforge_main")]
        seen_paths = set()
        for base in bases:
            if not os.path.isdir(base):
                continue
            for filename in sorted(os.listdir(base), key=lambda item: item.lower()):
                if not filename.lower().endswith(".json") or filename.lower() in ("autosave.json", "ui_prefs.json"):
                    continue
                path = os.path.join(base, filename)
                if path in seen_paths:
                    continue
                seen_paths.add(path)
                try:
                    with open(path, "r", encoding="utf-8") as fh:
                        data = json.load(fh)
                except Exception:
                    continue
                if not isinstance(data, dict):
                    continue
                if system_name:
                    system_value = (
                        data.get("custom_system_name")
                        or data.get("system_name")
                        or data.get("sistema")
                        or data.get("system")
                        or ""
                    )
                    if isinstance(system_value, list):
                        if not any(str(item).strip().lower() == system_name.lower() for item in system_value):
                            continue
                    else:
                        system_label = str(system_value or "").strip()
                        if system_label and system_label.lower() != system_name.lower():
                            continue
                name = str(data.get("nombre", "") or "").strip()
                if not name:
                    continue
                if name not in items:
                    items[name] = {"path": path, "payload": data}
        return items

    def _open_character_selector_popup(self):
        system_name = self._get_field_value("source_system", "").strip()
        self._character_save_map = self._list_character_saves(system_name=system_name)
        if not self._character_save_map:
            self._show_info("Personajes", "No hay personajes para este sistema.")
            return
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        scroll = ScrollView(do_scroll_x=False, do_scroll_y=True, bar_width=dp(4))
        list_box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        list_box.bind(minimum_height=list_box.setter("height"))
        popup_holder = {}
        for name, info in sorted(self._character_save_map.items(), key=lambda item: item[0].lower()):
            btn = ForgeButton(text=name, variant="purple", size_hint_y=None, height=dp(40), font_size=sp(14))
            def _select(_btn, n=name, data=info):
                self._field_state["linked_character_name"] = n
                self._field_state["linked_character_path"] = data.get("path", "")
                if "linked_character_name" in self._field_inputs:
                    self._field_inputs["linked_character_name"].text = n
                self._refresh_preview()
                popup_holder["popup"].dismiss()
            btn.bind(on_release=_select)
            list_box.add_widget(btn)
        scroll.add_widget(list_box)
        content.add_widget(scroll)
        btn_close = ForgeButton(text="Cerrar", variant="teal", size_hint_y=None, height=dp(40))
        content.add_widget(btn_close)
        popup = Popup(title="Pertenece a (personaje)", content=content, size_hint=(None, None), size=(dp(420), dp(420)))
        popup_holder["popup"] = popup
        btn_close.bind(on_release=popup.dismiss)
        popup.open()

    def _apply_character_sheet(self):
        if not self._get_toggle_value("calc_from_sheet", False):
            return
        selected_name = str(self._get_field_value("linked_character_name", "") or "").strip()
        info = (self._character_save_map or {}).get(selected_name)
        if not info:
            self._show_info("Personaje", "No se encontró el personaje seleccionado.")
            return
        payload = dict(info.get("payload") or {})
        name = str(payload.get("nombre") or selected_name or "")
        clase = str(payload.get("clase", payload.get("custom_system_name", "")) or "")
        raza = str(payload.get("raza", payload.get("race", "")) or "")
        def _stat(keys, default="0"):
            for key in keys:
                if key in payload and str(payload.get(key)).strip() != "":
                    return str(payload.get(key))
            return default
        self._field_state.update(
            {
                "name": name or self._field_state.get("name", "Nueva carta"),
                "character_name": name or self._field_state.get("character_name", ""),
                "character_role": clase or self._field_state.get("character_role", ""),
                "description": self._field_state.get("description") or raza,
                "linked_character_name": selected_name,
                "linked_character_path": info.get("path", ""),
                "attr_fue": _stat(["Fue", "fue", "FUE"]),
                "attr_des": _stat(["Des", "des", "DES"]),
                "attr_con": _stat(["Con", "con", "CON"]),
                "attr_int": _stat(["Int", "int", "INT"]),
                "attr_sab": _stat(["Sab", "sab", "SAB"]),
                "attr_car": _stat(["Car", "car", "CAR"]),
            }
        )
        self._sync_inputs_from_state()
        self._refresh_preview()

    def _build_text_tab(self):
        card_kind = self._get_field_value("card_kind", "skill")
        is_character = card_kind == "character"
        is_token = card_kind == "token"
        self.left_content.add_widget(self._make_label("Nombre"))
        self.left_content.add_widget(self._make_input("name", hint="Nuevo nombre", text="Nueva carta"))
        self.left_content.add_widget(self._make_label("Alineación título"))
        self.left_content.add_widget(self._make_spinner("title_align", ("left", "center", "right"), "left"))
        self.left_content.add_widget(self._make_label("Color título (hex)"))
        self.left_content.add_widget(self._make_color_button("title_color", "#F5EEDC"))
        self.left_content.add_widget(self._make_label("Tamaño título"))
        self.left_content.add_widget(self._make_input("title_font_size", hint="24", text="24", input_filter="int"))
        self.left_content.add_widget(self._make_label("Descripción"))
        self.left_content.add_widget(self._make_input("description", hint="Nueva descripción", text="Nueva descripción", multiline=True, height=dp(140)))
        self.left_content.add_widget(self._make_label("Alineación descripción"))
        self.left_content.add_widget(self._make_spinner("desc_align", ("left", "center", "right"), "left"))
        self.left_content.add_widget(self._make_label("Color descripción (hex)"))
        self.left_content.add_widget(self._make_color_button("desc_color", "#F0E4D1"))
        self.left_content.add_widget(self._make_label("Tamaño descripción"))
        self.left_content.add_widget(self._make_input("desc_font_size", hint="17", text="17", input_filter="int"))
        if is_character:
            self.left_content.add_widget(self._make_label("Pertenece a"))
            btn_pick = ForgeButton(text="Pertenece a", variant="purple", font_size=sp(14), size_hint_y=None, height=dp(38))
            btn_pick.bind(on_release=lambda *_: self._open_character_selector_popup())
            self.left_content.add_widget(btn_pick)
            self.left_content.add_widget(self._make_character_selector())
            self.left_content.add_widget(self._make_label("Calcular desde hoja"))
            self.left_content.add_widget(self._make_toggle("calc_from_sheet", "Usar datos del personaje", default=False))
            self.left_content.add_widget(self._make_label("Sube de nivel cada ronda"))
            self.left_content.add_widget(self._make_toggle("level_up_each_round", "Incrementa +1 por ronda", default=False))
            btn_apply = ForgeButton(text="Aplicar desde hoja", variant="teal", font_size=sp(14), size_hint_y=None, height=dp(38))
            btn_apply.bind(on_release=lambda *_: self._apply_character_sheet())
            self.left_content.add_widget(btn_apply)
            self.left_content.add_widget(self._make_label("Nombre personaje"))
            self.left_content.add_widget(self._make_input("character_name", hint="Ej. Guerrero de Diamante"))
            self.left_content.add_widget(self._make_label("Clase / Rol"))
            self.left_content.add_widget(self._make_input("character_role", hint="Ej. Combatiente"))
            self.left_content.add_widget(self._make_label("Color rol (hex)"))
            self.left_content.add_widget(self._make_color_button("role_color", "#F5EEDC"))
            self.left_content.add_widget(self._make_label("Tamaño rol"))
            self.left_content.add_widget(self._make_input("role_font_size", hint="13", text="13", input_filter="int"))
            self.left_content.add_widget(self._make_label("Descripción secundaria"))
            self.left_content.add_widget(self._make_input("character_desc2", hint="Texto adicional", multiline=True, height=dp(100)))
            self.left_content.add_widget(self._make_label("Atributos (Fue, Des, Con, Int, Sab, Car)"))
            attrs = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
            for key, hint in (("attr_fue", "Fue"), ("attr_des", "Des"), ("attr_con", "Con"), ("attr_int", "Int"), ("attr_sab", "Sab"), ("attr_car", "Car")):
                attrs.add_widget(self._make_input(key, hint=hint, text="0", input_filter="int", height=dp(40)))
            self.left_content.add_widget(attrs)
            self.left_content.add_widget(self._make_label("Color atributos (hex)"))
            self.left_content.add_widget(self._make_color_button("attr_color", "#F5EEDC"))
            self.left_content.add_widget(self._make_label("Alineación atributos (horizontal)"))
            self.left_content.add_widget(self._make_spinner("attr_align", ("left", "center", "right"), "left"))
            self.left_content.add_widget(self._make_label("Alineación atributos (vertical)"))
            self.left_content.add_widget(self._make_spinner("attr_valign", ("top", "middle", "bottom"), "middle"))
            self.left_content.add_widget(self._make_label("Tamaño atributos"))
            self.left_content.add_widget(self._make_input("attr_font_size", hint="16", text="16", input_filter="int"))
        if is_token:
            dice_values = tuple(self._card_assets.get("elements_diceinfo", []) or ["DiceInfo.png"])
            self.left_content.add_widget(self._make_label("Clase (texto)"))
            self.left_content.add_widget(self._make_input("token_class_text", hint="Ej. Guerrero"))
            self.left_content.add_widget(self._make_label("Subclase (texto)"))
            self.left_content.add_widget(self._make_input("token_subclass_text", hint="Ej. Mutante mágico"))
            self.left_content.add_widget(self._make_label("Clase (icono)"))
            self.left_content.add_widget(self._make_spinner("token_class_icon", dice_values, dice_values[0]))
            self.left_content.add_widget(self._make_label("Atributos (Fue, Des, Con, Int, Sab, Car)"))
            attrs = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
            for key, hint in (("token_attr_fue", "Fue"), ("token_attr_des", "Des"), ("token_attr_con", "Con"), ("token_attr_int", "Int"), ("token_attr_sab", "Sab"), ("token_attr_car", "Car")):
                attrs.add_widget(self._make_input(key, hint=hint, text="0", input_filter="int", height=dp(40)))
            self.left_content.add_widget(attrs)
            self.left_content.add_widget(self._make_label("HP / AC / Ini / Vel"))
            stat_box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
            stat_box.bind(minimum_height=stat_box.setter("height"))
            for key, hint in (("token_hp", "HP"), ("token_ac", "AC"), ("token_ini", "Ini"), ("token_vel", "Vel")):
                stat_box.add_widget(self._make_input(key, hint=hint, text="0", input_filter="int", height=dp(40)))
            self.left_content.add_widget(stat_box)
        self.left_content.add_widget(self._make_label("Color info de dados (hex)"))
        self.left_content.add_widget(self._make_color_button("dice_color", "#F5EEDC"))
        self.left_content.add_widget(self._make_label("Alineación dados (horizontal)"))
        self.left_content.add_widget(self._make_spinner("dice_align", ("left", "center", "right"), "left"))
        self.left_content.add_widget(self._make_label("Alineación dados (vertical)"))
        self.left_content.add_widget(self._make_spinner("dice_valign", ("top", "middle", "bottom"), "middle"))
        self.left_content.add_widget(self._make_label("Tamaño info de dados"))
        self.left_content.add_widget(self._make_input("dice_font_size", hint="18", text="18", input_filter="int"))
        self.left_content.add_widget(self._make_label("Tags"))
        self.left_content.add_widget(self._make_input("tags", hint="Ej. fuego, area, hechizo"))
        self.left_content.add_widget(Widget(size_hint_y=None, height=dp(12)))

    def _build_visual_tab(self):
        card_kind = self._get_field_value("card_kind", "skill")
        is_character = card_kind == "character"
        bg_values = tuple(self._card_assets.get("background", []) or ["guerrero1.png"])
        banner_values = tuple(self._card_assets.get("banner", []) or ["banner1.png"])
        title_values = tuple(self._card_assets.get("elements_title", []) or ["tittle1.png"])
        desc_values = tuple(self._card_assets.get("elements_desc", []) or ["descriptionbg1.png"])
        iconborder_values = tuple(self._card_assets.get("elements_iconborder", []) or ["iconborder1.png"])
        dice_values = tuple(self._card_assets.get("elements_diceinfo", []) or ["DiceInfo.png"])
        attr_values = tuple(self._card_assets.get("elements_type", []) or ["attributes1.png"])
        type_icon_packages = tuple(self._card_assets.get("type_icon_packages", []) or ["default"])
        bg_size = self._recommended_size_text(os.path.join("assets", "cards", "background", bg_values[0]), "background")
        self.left_content.add_widget(self._make_label(f"Fondo de carta {bg_size}".strip()))
        self.left_content.add_widget(self._make_spinner("card_background", bg_values, bg_values[0]))
        self.left_content.add_widget(self._make_asset_buttons("background"))
        banner_size = self._recommended_size_text(self._resolve_card_asset("banner", banner_values[0]), "banner")
        self.left_content.add_widget(self._make_label(f"Banner principal {banner_size}".strip()))
        self.left_content.add_widget(self._make_spinner("banner_asset", banner_values, banner_values[0]))
        self.left_content.add_widget(self._make_asset_buttons("banner"))
        title_size = self._recommended_size_text(self._resolve_card_asset("elements_title", title_values[0]), "title")
        self.left_content.add_widget(self._make_label(f"Área de título {title_size}".strip()))
        title_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(38), spacing=dp(8))
        title_spinner = self._make_spinner("title_area_asset", title_values, title_values[0])
        title_spinner.size_hint_x = 0.55
        title_sizes = self._make_size_inputs("title")
        title_sizes.size_hint_x = 0.45
        title_row.add_widget(title_spinner)
        title_row.add_widget(title_sizes)
        self.left_content.add_widget(title_row)
        self.left_content.add_widget(self._make_asset_buttons("elements_title"))
        desc_size = self._recommended_size_text(self._resolve_card_asset("elements_desc", desc_values[0]), "description")
        self.left_content.add_widget(self._make_label(f"Área de descripción {desc_size}".strip()))
        desc_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(38), spacing=dp(8))
        desc_spinner = self._make_spinner("description_area_asset", desc_values, desc_values[0])
        desc_spinner.size_hint_x = 0.55
        desc_sizes = self._make_size_inputs("description")
        desc_sizes.size_hint_x = 0.45
        desc_row.add_widget(desc_spinner)
        desc_row.add_widget(desc_sizes)
        self.left_content.add_widget(desc_row)
        self.left_content.add_widget(self._make_asset_buttons("elements_desc"))
        icon_border_size = self._recommended_size_text(self._resolve_card_asset("elements_iconborder", iconborder_values[0]), "icon_border")
        self.left_content.add_widget(self._make_label(f"Borde icono {icon_border_size}".strip()))
        icon_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(38), spacing=dp(8))
        icon_spinner = self._make_spinner("icon_border_asset", iconborder_values, iconborder_values[0])
        icon_spinner.size_hint_x = 0.55
        icon_sizes = self._make_size_inputs("icon_border")
        icon_sizes.size_hint_x = 0.45
        icon_row.add_widget(icon_spinner)
        icon_row.add_widget(icon_sizes)
        self.left_content.add_widget(icon_row)
        self.left_content.add_widget(self._make_asset_buttons("elements_iconborder"))
        dice_size = self._recommended_size_text(self._resolve_card_asset("elements_diceinfo", dice_values[0]), "dice_info")
        self.left_content.add_widget(self._make_label(f"Info de dados {dice_size}".strip()))
        dice_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(38), spacing=dp(8))
        dice_spinner = self._make_spinner("dice_info_asset", dice_values, dice_values[0])
        dice_spinner.size_hint_x = 0.55
        dice_sizes = self._make_size_inputs("dice_info")
        dice_sizes.size_hint_x = 0.45
        dice_row.add_widget(dice_spinner)
        dice_row.add_widget(dice_sizes)
        self.left_content.add_widget(dice_row)
        self.left_content.add_widget(self._make_asset_buttons("elements_diceinfo"))
        if is_character:
            attr_size = self._recommended_size_text(self._resolve_card_asset("elements_type", attr_values[0]), "attributes")
            self.left_content.add_widget(self._make_label(f"Área de atributos {attr_size}".strip()))
            attr_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(38), spacing=dp(8))
            attr_spinner = self._make_spinner("attributes_area_asset", attr_values, attr_values[0])
            attr_spinner.size_hint_x = 0.55
            attr_sizes = self._make_size_inputs("attributes")
            attr_sizes.size_hint_x = 0.45
            attr_row.add_widget(attr_spinner)
            attr_row.add_widget(attr_sizes)
            self.left_content.add_widget(attr_row)
            self.left_content.add_widget(self._make_asset_buttons("elements_type"))
        self.left_content.add_widget(self._make_label("Paquete de iconos"))
        self.left_content.add_widget(self._make_spinner("type_icon_package", type_icon_packages, type_icon_packages[0]))
        self.left_content.add_widget(self._make_asset_buttons("type_icons"))
        self.left_content.add_widget(self._make_label("Visibilidad de capas"))
        for key, label, default in (
            ("show_title_area", "Mostrar area titulo", False),
            ("show_desc_area", "Mostrar area descripcion", False),
            ("show_icon_bg", "Mostrar icono de tipo", False),
            ("show_icon_border", "Mostrar borde icono", False),
            ("show_banner", "Mostrar banner", False),
            ("show_dice_info", "Mostrar info de dados", False),
            ("show_attributes", "Mostrar atributos", False),
            ("show_inner_glow", "Mostrar brillo interno", False),
        ):
            if key == "show_attributes" and not is_character:
                continue
            self.left_content.add_widget(self._make_toggle(key, label, default=default))
        self.left_content.add_widget(self._make_label("Ligar elementos"))
        self.left_content.add_widget(self._make_toggle("link_icon", "Ligar icono fondo/borde", default=True))
        self.left_content.add_widget(self._make_label("Rareza"))
        self.left_content.add_widget(self._make_spinner("rarity", ("common", "rare", "epic", "legendary"), "common"))
        self.left_content.add_widget(self._make_label("Estado visual inicial"))
        self.left_content.add_widget(self._make_spinner("card_state", ("ready", "active", "inactive", "buff", "cooldown"), "ready"))
        self.left_content.add_widget(Widget(size_hint_y=None, height=dp(12)))

    def _build_effect_lines_section(self):
        self.left_content.add_widget(self._make_section_title("Líneas de efecto"))
        count = max(1, int(self._effect_lines_count or 1))
        for idx in range(count):
            self.left_content.add_widget(self._make_label(f"Línea {idx + 1}"))
            self.left_content.add_widget(self._make_label("Activador"))
            self.left_content.add_widget(self._make_spinner(f"line{idx}_activator", ACTIVATOR_OPTIONS, ACTIVATOR_OPTIONS[0]))
            self.left_content.add_widget(self._make_label("Condición 1"))
            cond1_spinner = self._make_spinner(f"line{idx}_condition1", CONDITION_OPTIONS, CONDITION_OPTIONS[0])
            self.left_content.add_widget(cond1_spinner)
            cond1_value = self._make_input(f"line{idx}_condition1_value", hint="Valor condición 1", text="")
            cond1_value.height = dp(34)
            cond1_value.opacity = 0
            cond1_value.disabled = True
            self.left_content.add_widget(cond1_value)
            self.left_content.add_widget(self._make_label("Condición 2"))
            cond2_spinner = self._make_spinner(f"line{idx}_condition2", CONDITION_OPTIONS, CONDITION_OPTIONS[0])
            self.left_content.add_widget(cond2_spinner)
            cond2_value = self._make_input(f"line{idx}_condition2_value", hint="Valor condición 2", text="")
            cond2_value.height = dp(34)
            cond2_value.opacity = 0
            cond2_value.disabled = True
            self.left_content.add_widget(cond2_value)
            self.left_content.add_widget(self._make_label("Condición 3"))
            cond3_spinner = self._make_spinner(f"line{idx}_condition3", CONDITION_OPTIONS, CONDITION_OPTIONS[0])
            self.left_content.add_widget(cond3_spinner)
            cond3_value = self._make_input(f"line{idx}_condition3_value", hint="Valor condición 3", text="")
            cond3_value.height = dp(34)
            cond3_value.opacity = 0
            cond3_value.disabled = True
            self.left_content.add_widget(cond3_value)
            self.left_content.add_widget(self._make_label("Objetivo"))
            self.left_content.add_widget(self._make_spinner(f"line{idx}_target", TARGET_OPTIONS, TARGET_OPTIONS[0]))
            self.left_content.add_widget(self._make_label("Efecto"))
            effect_spinner = self._make_spinner(f"line{idx}_effect", EFFECT_OPTIONS, EFFECT_OPTIONS[0])
            self.left_content.add_widget(effect_spinner)
            self.left_content.add_widget(self._make_label("Valor (ej. 1d4 + Fue, -2, 10)"))
            value_input = self._make_input(f"line{idx}_value", hint="", text="")
            self.left_content.add_widget(value_input)
            duration_input = self._make_input(f"line{idx}_duration_value", hint="Duración (turnos, ej. 2 o 1d4)", text="")
            duration_input.height = dp(34)
            duration_input.opacity = 0
            duration_input.disabled = True
            self.left_content.add_widget(duration_input)
            use_weapon_toggle = self._make_toggle(f"line{idx}_use_weapon", "Usa daño de arma equipada", default=False)
            use_weapon_toggle.opacity = 0
            use_weapon_toggle.disabled = True
            self.left_content.add_widget(use_weapon_toggle)
            damage_type_input = self._make_input(f"line{idx}_damage_type", hint="Tipo de daño (ej. fuego)", text="")
            damage_type_input.height = dp(34)
            damage_type_input.opacity = 0
            damage_type_input.disabled = True
            self.left_content.add_widget(damage_type_input)
            resist_types_input = self._make_input(f"line{idx}_resist_types", hint="Resistencia a (ej. fuego, hielo)", text="")
            resist_types_input.height = dp(34)
            resist_types_input.opacity = 0
            resist_types_input.disabled = True
            self.left_content.add_widget(resist_types_input)
            stop_on_hit_toggle = self._make_toggle(
                f"line{idx}_stop_on_hit",
                "Se detiene al impactar objetivo",
                default=True,
            )
            stop_on_hit_toggle.opacity = 0
            stop_on_hit_toggle.disabled = True
            self.left_content.add_widget(stop_on_hit_toggle)
            self.left_content.add_widget(self._make_label("Costo (acciones, 0 = no consume)"))
            self.left_content.add_widget(self._make_input(f"line{idx}_cost", hint="0", text="0", input_filter="int"))
            self.left_content.add_widget(Widget(size_hint_y=None, height=dp(6)))

            def _update_condition_fields(spinner, value_input):
                cond = str(spinner.text or "")
                needs_value = cond in {
                    "Cooldown (rondas)",
                    "Si la vida <= X%",
                    "Atacó X veces",
                    "Rango máximo (celdas)",
                    "Ataque extra (condición)",
                }
                value_input.opacity = 1 if needs_value else 0
                value_input.disabled = not needs_value

            def _update_effect_fields(spinner, weapon_toggle, stop_toggle, dmg_input, resist_input, dur_input):
                effect_name = str(spinner.text or "")
                show_weapon = effect_name == "Daño"
                show_stop = effect_name == "Se mueve en linea recta"
                show_damage_type = effect_name == "Daño por turno"
                show_resist = effect_name == "Resistencia a"
                show_duration = effect_name in {"Aturdido", "Daño por turno"}
                weapon_toggle.opacity = 1 if show_weapon else 0
                weapon_toggle.disabled = not show_weapon
                if not show_weapon:
                    weapon_toggle.state = "normal"
                stop_toggle.opacity = 1 if show_stop else 0
                stop_toggle.disabled = not show_stop
                if not show_stop:
                    stop_toggle.state = "normal"
                dmg_input.opacity = 1 if show_damage_type else 0
                dmg_input.disabled = not show_damage_type
                if not show_damage_type:
                    dmg_input.text = ""
                resist_input.opacity = 1 if show_resist else 0
                resist_input.disabled = not show_resist
                if not show_resist:
                    resist_input.text = ""
                dur_input.opacity = 1 if show_duration else 0
                dur_input.disabled = not show_duration
                if not show_duration:
                    dur_input.text = ""

            cond1_spinner.bind(text=lambda *_: _update_condition_fields(cond1_spinner, cond1_value))
            cond2_spinner.bind(text=lambda *_: _update_condition_fields(cond2_spinner, cond2_value))
            cond3_spinner.bind(text=lambda *_: _update_condition_fields(cond3_spinner, cond3_value))
            effect_spinner.bind(text=lambda *_: _update_effect_fields(effect_spinner, use_weapon_toggle, stop_on_hit_toggle, damage_type_input, resist_types_input, duration_input))
            _update_condition_fields(cond1_spinner, cond1_value)
            _update_condition_fields(cond2_spinner, cond2_value)
            _update_condition_fields(cond3_spinner, cond3_value)
            _update_effect_fields(effect_spinner, use_weapon_toggle, stop_on_hit_toggle, damage_type_input, resist_types_input, duration_input)

        buttons = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        btn_add = ForgeButton(text="Agregar línea", variant="teal")
        btn_remove = ForgeButton(text="Quitar línea", variant="danger")
        buttons.add_widget(btn_add)
        buttons.add_widget(btn_remove)
        self.left_content.add_widget(buttons)

        def _add_line(*_args):
            self._effect_lines_count = max(1, int(self._effect_lines_count or 1) + 1)
            self._build_tab_content()

        def _remove_line(*_args):
            self._effect_lines_count = max(1, int(self._effect_lines_count or 1) - 1)
            self._build_tab_content()

        btn_add.bind(on_release=_add_line)
        btn_remove.bind(on_release=_remove_line)

    def _build_logic_tab(self):
        card_kind = self._get_field_value("card_kind", "skill")
        is_character = card_kind == "character"
        is_token = card_kind == "token"
        if not is_character:
            self.left_content.add_widget(self._make_label("Tipo de carta"))
            self.left_content.add_widget(self._make_spinner("card_type", CARD_TYPE_VALUES, "attack"))
            self.left_content.add_widget(self._make_label("Tipo de carta secundario"))
            self.left_content.add_widget(self._make_spinner("card_type_secondary", ("none",) + CARD_TYPE_VALUES, "none"))
        if not is_character:
            pass
        for text, key, hint, values, default, filt in (
            ("Sistema", "source_system", "DungeonCraft", None, "DungeonCraft", None),
            ("Deck / Clase", "deck", "Bruto", None, "General", None),
            ("Subdeck / Subclase", "subdeck", "Mutante mágico", None, "", None),
        ):
            self.left_content.add_widget(self._make_label(text))
            self.left_content.add_widget(self._make_input(key, hint=hint, text=default))
        if not is_character:
            self.left_content.add_widget(self._make_label("Nivel mínimo"))
            self.left_content.add_widget(self._make_input("level_min", hint="1", text="1", input_filter="int"))
        self._build_effect_lines_section()
        self.left_content.add_widget(self._make_label("Tipo de carta visual"))
        self.left_content.add_widget(self._make_spinner("card_kind", ("skill", "character", "token"), "skill"))
        if is_token:
            return
        if not is_character:
            # Pasivas, debuffs, armas, target, nivel mínimo y otros ahora se configuran en la mecánica por líneas.
            # El cooldown se maneja en las condiciones de las líneas de efecto.
            # Condiciones de vida y persistencia ahora van dentro de la mecánica por línea.
            self.left_content.add_widget(self._make_label("Cantidad de golpes"))
            self.left_content.add_widget(self._make_input("hit_count_formula", hint="Ej. 1d6", text="1"))
            # El costo se maneja en las líneas de efecto.
            # Otorga acciones extra ahora va por línea de efecto.
            # La condición de ataques extra se maneja en las líneas de efecto.
            self.left_content.add_widget(self._make_label("¿Requiere tirada?"))
            self.left_content.add_widget(self._make_spinner("requires_roll", ("False", "True"), "False"))
            self.left_content.add_widget(self._make_label("Dados de la tirada"))
            dice_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(38), spacing=dp(8))
            dice_count = self._make_input("roll_dice_count", hint="1", text="1", input_filter="int")
            dice_count.size_hint_x = 0.45
            dice_type = self._make_spinner("roll_dice_type", ("d4", "d6", "d8", "d10", "d12", "d20"), "d20")
            dice_type.size_hint_x = 0.55
            dice_row.add_widget(dice_count)
            dice_row.add_widget(dice_type)
            self.left_content.add_widget(dice_row)
            # Ventaja/desventaja, resistencia, reactive, overrides y fórmulas ahora van por línea de efecto.
        self.left_content.add_widget(Widget(size_hint_y=None, height=dp(12)))

    def _sync_preview_card(self):
        frame_name = self._get_field_value("card_background", "guerrero1.png")
        frame_path = self._resolve_card_asset("background", frame_name)
        self._preview_card_bg.source = frame_path if frame_path and os.path.exists(frame_path) else ""
        self._preview_art.source = ""
        self._preview_art_c.rgba = (1, 1, 1, 0)
        pad = dp(18)
        box_w = max(0, self.preview_card_box.width - pad * 2)
        box_h = max(0, self.preview_card_box.height - pad * 2)
        src_w, src_h = self._card_pixel_size
        ratio = (float(src_w) / float(src_h)) if src_h else 0.7155
        card_w = min(box_w, box_h * ratio)
        card_h = card_w / ratio if ratio else box_h
        if card_h > box_h:
            card_h = box_h
            card_w = card_h * ratio
        card_x = self.preview_card_box.x + (self.preview_card_box.width - card_w) / 2
        card_y = self.preview_card_box.y + (self.preview_card_box.height - card_h) / 2
        self.preview_card_surface.pos = (card_x, card_y)
        self.preview_card_surface.size = (card_w, card_h)
        card_top = card_y + card_h
        card_right = card_x + card_w
        self._preview_card_bg.pos = (card_x, card_y)
        self._preview_card_bg.size = (card_w, card_h)
        art_h = card_h * 0.46
        art_x = card_x + dp(22)
        art_y = card_y + card_h * 0.34
        art_w = max(0, card_w - dp(44))
        self._preview_art.pos = (art_x, art_y)
        self._preview_art.size = (art_w, max(0, art_h))
        self._preview_inner.pos = self._preview_art.pos
        self._preview_inner.size = self._preview_art.size
        show_title = self._get_toggle_value("show_title_area", False)
        show_desc = self._get_toggle_value("show_desc_area", False)
        title_area_path = self._resolve_card_asset("elements_title", self._get_field_value("title_area_asset", "tittle1.png"))
        self._preview_title_area.source = title_area_path if title_area_path and os.path.exists(title_area_path) and show_title else ""
        self._preview_title_area_c.rgba = (1, 1, 1, 1) if show_title else (1, 1, 1, 0)
        desc_area_path = self._resolve_card_asset("elements_desc", self._get_field_value("description_area_asset", "descriptionbg1.png"))
        self._preview_desc_area.source = desc_area_path if desc_area_path and os.path.exists(desc_area_path) and show_desc else ""
        self._preview_desc_area_c.rgba = (1, 1, 1, 1) if show_desc else (1, 1, 1, 0)
        card_kind = self._get_field_value("card_kind", "skill")
        self._preview_type_area.source = ""
        self._preview_type_area_c.rgba = (1, 1, 1, 0)
        banner_path = self._resolve_card_asset("banner", self._get_field_value("banner_asset", "banner1.png"))
        show_banner = self._get_toggle_value("show_banner", False)
        if banner_path and os.path.exists(banner_path) and show_banner:
            self.preview_banner_block.image.source = banner_path
            self.preview_banner_block.image.opacity = 1
            self.preview_banner_block.opacity = 1
        else:
            self.preview_banner_block.image.opacity = 0
            self.preview_banner_block.opacity = 0
        card_type = self._get_field_value("card_type", "attack")
        secondary_type = self._get_field_value("card_type_secondary", "none")
        type_pkg = self._get_field_value("type_icon_package", "default")
        icon_bg_path = os.path.join("assets", "cards", "TypeIcons", type_pkg, f"{card_type}.png")
        if not os.path.exists(icon_bg_path):
            icon_bg_path = os.path.join("assets", "cards", "TypeIcons", "default", f"{card_type}.png")
        if not os.path.exists(icon_bg_path):
            icon_bg_path = ""
        show_icon_bg = self._get_toggle_value("show_icon_bg", False)
        if icon_bg_path and show_icon_bg:
            self.preview_icon_bg_block.image.source = icon_bg_path
            self.preview_icon_bg_block.image.opacity = 1
            self.preview_icon_bg_block.opacity = 1
        else:
            self.preview_icon_bg_block.image.opacity = 0
            self.preview_icon_bg_block.opacity = 0
        icon_border_path = self._resolve_card_asset("elements_iconborder", self._get_field_value("icon_border_asset", "iconborder1.png"))
        show_icon_border = self._get_toggle_value("show_icon_border", False)
        if icon_border_path and os.path.exists(icon_border_path) and show_icon_border:
            self.preview_icon_border_block.image.source = icon_border_path
            self.preview_icon_border_block.image.opacity = 1
            self.preview_icon_border_block.opacity = 1
        else:
            self.preview_icon_border_block.image.opacity = 0
            self.preview_icon_border_block.opacity = 0
        if show_icon_bg and secondary_type and secondary_type != "none":
            secondary_icon = os.path.join("assets", "cards", "TypeIcons", type_pkg, f"{secondary_type}.png")
            if not os.path.exists(secondary_icon):
                secondary_icon = os.path.join("assets", "cards", "TypeIcons", "default", f"{secondary_type}.png")
            if not os.path.exists(secondary_icon):
                secondary_icon = ""
            if secondary_icon:
                self.preview_icon_bg_secondary.image.source = secondary_icon
                self.preview_icon_bg_secondary.image.opacity = 1
                self.preview_icon_bg_secondary.opacity = 1
            else:
                self.preview_icon_bg_secondary.image.opacity = 0
                self.preview_icon_bg_secondary.opacity = 0
        else:
            self.preview_icon_bg_secondary.image.opacity = 0
            self.preview_icon_bg_secondary.opacity = 0
        if show_icon_border and secondary_type and secondary_type != "none":
            if icon_border_path and os.path.exists(icon_border_path):
                self.preview_icon_border_secondary.image.source = icon_border_path
                self.preview_icon_border_secondary.image.opacity = 1
                self.preview_icon_border_secondary.opacity = 1
            else:
                self.preview_icon_border_secondary.image.opacity = 0
                self.preview_icon_border_secondary.opacity = 0
        else:
            self.preview_icon_border_secondary.image.opacity = 0
            self.preview_icon_border_secondary.opacity = 0
        self._preview_border.rounded_rectangle = (card_x, card_y, card_w, card_h, dp(22))
        self._preview_inner_border.rounded_rectangle = (art_x, art_y, art_w, max(0, art_h), dp(18))
        self._sync_preview_block(self.preview_title_block, "title")
        self._sync_preview_block(self.preview_desc_block, "description")
        self._sync_preview_block(self.preview_type_block, "type_badge")
        self._sync_preview_block(self.preview_attributes_block, "attributes")
        self._sync_preview_block(self.preview_icon_bg_block, "icon_bg")
        self._sync_preview_block(self.preview_icon_border_block, "icon_border")
        self._sync_preview_block(self.preview_banner_block, "banner")
        self._sync_preview_block(self.preview_dice_block, "dice_info")
        if self.preview_icon_bg_secondary.opacity > 0 or self.preview_icon_border_secondary.opacity > 0:
            gap = dp(1)
            self.preview_icon_bg_secondary.size = self.preview_icon_bg_block.size
            self.preview_icon_border_secondary.size = self.preview_icon_border_block.size
            self.preview_icon_bg_secondary.pos = (
                self.preview_icon_bg_block.x,
                self.preview_icon_bg_block.y - self.preview_icon_bg_block.height - gap,
            )
            self.preview_icon_border_secondary.pos = (
                self.preview_icon_border_block.x,
                self.preview_icon_border_block.y - self.preview_icon_border_block.height - gap,
            )
        dice_bg_path = self._resolve_card_asset("elements_diceinfo", self._get_field_value("dice_info_asset", "DiceInfo.png"))
        show_dice = self._get_toggle_value("show_dice_info", False)
        if os.path.exists(dice_bg_path) and show_dice:
            self.preview_dice_block.bg.source = dice_bg_path
            self.preview_dice_block.bg.opacity = 1
        else:
            self.preview_dice_block.bg.source = ""
            self.preview_dice_block.bg.opacity = 0
        self._adjust_dice_info_block()
        attr_bg_path = self._resolve_card_asset("elements_type", self._get_field_value("attributes_area_asset", "attributes1.png"))
        show_attr = self._get_toggle_value("show_attributes", False)
        if os.path.exists(attr_bg_path) and show_attr:
            self.preview_attributes_block.bg.source = attr_bg_path
            self.preview_attributes_block.bg.opacity = 1
        else:
            self.preview_attributes_block.bg.source = ""
            self.preview_attributes_block.bg.opacity = 0
        # type icon is masked by icon bg shape (circle mask)
        title_size = self._fit_rect_by_height(self._preview_title_area, self.preview_title_block.size)
        self._preview_title_area.size = title_size
        self._preview_title_area.pos = (
            self.preview_title_block.x + (self.preview_title_block.width - title_size[0]) / 2.0,
            self.preview_title_block.y,
        )
        desc_size = self._fit_rect_by_height(self._preview_desc_area, self.preview_desc_block.size)
        self._preview_desc_area.size = desc_size
        self._preview_desc_area.pos = (
            self.preview_desc_block.x + (self.preview_desc_block.width - desc_size[0]) / 2.0,
            self.preview_desc_block.y,
        )
        self._preview_type_area.size = (0, 0)
        if card_kind != "character" and show_icon_bg and icon_bg_path:
            self.preview_type_block.opacity = 0
        else:
            self.preview_type_block.opacity = 1

    def _fit_rect_by_height(self, rect, target_size):
        try:
            if rect is None or not getattr(rect, "source", ""):
                return target_size
            src = rect.source
            if not src or not os.path.exists(src):
                return target_size
            img = CoreImage(src)
            tex = img.texture
            if not tex or tex.height == 0:
                return target_size
            ratio = float(tex.width) / float(tex.height)
            height = target_size[1]
            width = height * ratio
            if width > target_size[0] and ratio > 0:
                width = target_size[0]
                height = width / ratio
            return (width, height)
        except Exception:
            return target_size

    def _recommended_size_text(self, path, key=None):
        try:
            rec = self._recommended_block_size(key)
            if rec:
                return f"(Tamaño recomendado: {rec[0]}x{rec[1]} px)"
            if not path or not os.path.exists(path):
                return ""
            size = self._read_png_size(path)
            if not size:
                return ""
            return f"(Tamaño recomendado: {size[0]}x{size[1]} px)"
        except Exception:
            return ""

    def _recommended_block_size(self, key):
        if not key:
            return None
        if key in {"background", "banner"}:
            return self._card_pixel_size
        layout = self._preview_layout.get(key)
        if not layout:
            return None
        size = layout.get("size")
        if not size:
            return None
        try:
            if max(size) <= 1.001:
                rec_w = int(self._card_pixel_size[0] * float(size[0]))
                rec_h = int(self._card_pixel_size[1] * float(size[1]))
                if key == "attributes":
                    rec_w = int(rec_w * 0.5)
                    rec_h = int(rec_h * 0.5)
                return (rec_w, rec_h)
            return (int(size[0]), int(size[1]))
        except Exception:
            return None

    def _refresh_preview(self, *_args):
        self.preview_title_block.label.text = self._get_field_value("name", "Nuevo nombre")
        self.preview_desc_block.label.text = self._get_field_value("description", "Nueva descripción")
        self.preview_desc_block._indent_px = dp(7)
        self._apply_text_style(
            self.preview_title_block.label,
            self._get_field_value("title_align", "left"),
            self._get_field_value("title_color", "#F5EEDC"),
            "middle",
        )
        self._apply_text_style(
            self.preview_desc_block.label,
            self._get_field_value("desc_align", "left"),
            self._get_field_value("desc_color", "#F0E4D1"),
            "top",
        )
        self.preview_type_block.label.text = ""
        card_kind = self._get_field_value("card_kind", "skill")
        if card_kind == "character":
            name = self._get_field_value("character_name", self._get_field_value("name", ""))
            role = self._get_field_value("character_role", "")
            desc2 = self._get_field_value("character_desc2", "")
            fue = self._get_field_value("attr_fue", "0")
            des = self._get_field_value("attr_des", "0")
            con = self._get_field_value("attr_con", "0")
            intv = self._get_field_value("attr_int", "0")
            sab = self._get_field_value("attr_sab", "0")
            car = self._get_field_value("attr_car", "0")
            self.preview_title_block.label.text = name or self.preview_title_block.label.text
            if role:
                self.preview_type_block.label.text = role
            if desc2:
                self.preview_desc_block.label.text = f"{self.preview_desc_block.label.text}\n\n{desc2}"
            self.preview_attributes_block.opacity = 1
            self.preview_attributes_block.label.text = (
                "Atributos\n"
                f"Fue {fue}   Des {des}\n"
                f"Con {con}   Int {intv}\n"
                f"Sab {sab}   Car {car}"
            )
        else:
            self.preview_attributes_block.opacity = 0
            self.preview_type_block.label.text = ""
        if not self._get_toggle_value("show_attributes", False):
            self.preview_attributes_block.opacity = 0
        dice_text = self._get_field_value("damage_formula", "") or self._get_field_value("heal_formula", "")
        if not dice_text:
            dice_text = self._get_field_value("card_type", "")
        self.preview_dice_block.label.text = dice_text
        self.preview_dice_block.opacity = 1 if self._get_toggle_value("show_dice_info", False) else 0
        self._apply_text_style(
            self.preview_type_block.label,
            "left",
            self._get_field_value("role_color", "#F5EEDC"),
            "middle",
        )
        self._apply_text_style(
            self.preview_attributes_block.label,
            self._get_field_value("attr_align", "left"),
            self._get_field_value("attr_color", "#F5EEDC"),
            self._get_field_value("attr_valign", "middle"),
        )
        self._apply_text_style(
            self.preview_dice_block.label,
            self._get_field_value("dice_align", "left"),
            self._get_field_value("dice_color", "#F5EEDC"),
            self._get_field_value("dice_valign", "middle"),
        )
        try:
            self.preview_title_block.label.font_size = sp(int(self._get_field_value("title_font_size", "24") or 24))
        except Exception:
            pass
        try:
            self.preview_desc_block.label.font_size = sp(int(self._get_field_value("desc_font_size", "17") or 17))
        except Exception:
            pass
        try:
            self.preview_type_block.label.font_size = sp(int(self._get_field_value("role_font_size", "13") or 13))
        except Exception:
            pass
        try:
            self.preview_attributes_block.label.font_size = sp(int(self._get_field_value("attr_font_size", "16") or 16))
        except Exception:
            pass
        try:
            self.preview_dice_block.label.font_size = sp(int(self._get_field_value("dice_font_size", "18") or 18))
        except Exception:
            pass
        card_type = self._get_field_value("card_type", "attack")
        palette = {
            "passive": (0.96, 0.80, 0.24, 0.18),
            "attack": (0.92, 0.38, 0.28, 0.18),
            "support": (0.24, 0.74, 0.72, 0.18),
            "buff": (0.36, 0.82, 0.42, 0.18),
            "reactive": (0.36, 0.56, 1.0, 0.18),
        }
        if self._get_toggle_value("show_inner_glow", False):
            glow = palette.get(card_type, (0.98, 0.72, 0.30, 0.12))
            self._preview_inner_c.rgba = glow
        else:
            self._preview_inner_c.rgba = (0, 0, 0, 0)
        Clock.schedule_once(lambda *_: self._sync_preview_card(), 0)

    def _on_field_change(self, key, value):
        self._field_state[key] = value
        if key.endswith("_w") or key.endswith("_h"):
            size_map = {
                "title": "title",
                "description": "description",
                "icon_border": "icon_border",
                "dice_info": "dice_info",
                "attributes": "attributes",
            }
            for prefix, layout_key in size_map.items():
                if key.startswith(prefix):
                    w_val = self._field_state.get(f"{prefix}_w", "")
                    h_val = self._field_state.get(f"{prefix}_h", "")
                    try:
                        w = int(w_val or 0)
                        h = int(h_val or 0)
                        if w > 0 and h > 0:
                            self._preview_layout.setdefault(layout_key, {})["size_px"] = (w, h)
                    except Exception:
                        pass
                    break
        if key in ("card_kind", "source_system"):
            self._build_tab_content()
        self._refresh_preview()

    def _get_field_value(self, key, default=""):
        widget = self._field_inputs.get(key)
        if widget is None:
            return str(self._field_state.get(key, default) or default)
        return str(getattr(widget, "text", self._field_state.get(key, default)) or self._field_state.get(key, default) or default)

    def _get_toggle_value(self, key, default=False):
        widget = self._field_inputs.get(key)
        if widget is None:
            return bool(self._field_state.get(key, default))
        if hasattr(widget, "state"):
            return widget.state == "down"
        return bool(widget)

    def _map_recurrence_value(self, display_value):
        raw = str(display_value or "").strip()
        if raw in RECURRENCE_OPTIONS:
            return raw
        for key, label in RECURRENCE_OPTIONS.items():
            if label == raw:
                return key
        return "none"

    def _map_recurrence_label(self, value):
        raw = str(value or "").strip()
        if raw in RECURRENCE_OPTIONS:
            return RECURRENCE_OPTIONS[raw]
        for key, label in RECURRENCE_OPTIONS.items():
            if label == raw:
                return label
        return RECURRENCE_OPTIONS["none"]

    def _apply_text_style(self, label, align_value, color_value, valign_value="middle"):
        align = align_value if align_value in ("left", "center", "right") else "left"
        valign = valign_value if valign_value in ("top", "middle", "bottom") else "middle"
        label.halign = align
        label.valign = valign
        indent = dp(3) if align in ("left", "right") else 0
        if getattr(label, "parent", None) is not None and hasattr(label.parent, "_indent_px"):
            label.parent._indent_px = indent
        label.text_size = (max(0, label.width - indent * 2), label.height)
        label.color = self._parse_hex_color(color_value, label.color)

    def _sync_inputs_from_state(self):
        for key, widget in self._field_inputs.items():
            if hasattr(widget, "state"):
                widget.state = "down" if bool(self._field_state.get(key, False)) else "normal"
                continue
            value = self._field_state.get(key)
            if value is None:
                continue
            if hasattr(widget, "color_value"):
                widget.text = str(value)
                widget.color_value = str(value)
                continue
            if hasattr(widget, "text"):
                widget.text = str(value)
        mode = str(self._field_state.get("debuff_duration_mode", "turn") or "turn")
        btn_turn = self._field_inputs.get("debuff_duration_mode_turn")
        btn_round = self._field_inputs.get("debuff_duration_mode_round")
        if btn_turn is not None and btn_round is not None:
            if mode == "round":
                btn_round.state = "down"
                btn_turn.state = "normal"
            else:
                btn_turn.state = "down"
                btn_round.state = "normal"

    def _build_color_overlay(self):
        self.color_overlay = FloatLayout(size_hint=(None, None), size=(0, 0), opacity=0, disabled=True)
        panel = ForgePanel(
            orientation="vertical",
            size_hint=(None, None),
            size=(dp(520), dp(420)),
            pos_hint={"center_x": 0.5, "center_y": 0.5},
            spacing=dp(8),
            padding=dp(10),
        )
        title = Label(
            text="Selector de color",
            font_name="MonExtraBold",
            font_size=sp(18),
            color=(0.98, 0.93, 0.86, 1),
            size_hint_y=None,
            height=dp(30),
        )
        panel.add_widget(title)
        self.color_picker = ColorPicker()
        panel.add_widget(self.color_picker)
        row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        btn_apply = ForgeButton(text="Aplicar", variant="teal", font_size=sp(15))
        btn_cancel = ForgeButton(text="Cerrar", variant="purple", font_size=sp(15))
        btn_apply.bind(on_release=lambda *_: self._apply_color_picker())
        btn_cancel.bind(on_release=lambda *_: self._close_color_picker())
        row.add_widget(btn_apply)
        row.add_widget(btn_cancel)
        panel.add_widget(row)
        self.color_overlay.add_widget(panel)
        self.add_widget(self.color_overlay)
        self._close_color_picker()

    def _open_color_picker(self, key):
        self._active_color_field = key
        current = self._get_field_value(key, "#FFFFFF")
        rgba = self._parse_hex_color(current, (1, 1, 1, 1))
        self.color_picker.color = rgba
        self.color_overlay.size_hint = (None, None)
        self.color_overlay.size = Window.size
        self.color_overlay.pos = (0, 0)
        self.color_overlay.opacity = 1
        self.color_overlay.disabled = False

    def _apply_color_picker(self):
        if not self._active_color_field:
            self._close_color_picker()
            return
        rgba = self.color_picker.color
        hex_color = "#{:02X}{:02X}{:02X}".format(int(rgba[0] * 255), int(rgba[1] * 255), int(rgba[2] * 255))
        widget = self._field_inputs.get(self._active_color_field)
        if widget is not None:
            widget.text = hex_color
            widget.color_value = hex_color
        self._field_state[self._active_color_field] = hex_color
        self._close_color_picker()
        self._refresh_preview()

    def _close_color_picker(self):
        self.color_overlay.opacity = 0
        self.color_overlay.disabled = True
        self.color_overlay.size_hint = (None, None)
        self.color_overlay.size = (0, 0)
        self.color_overlay.pos = (-10000, -10000)

    def _parse_hex_color(self, text, fallback):
        if not text:
            return fallback
        raw = text.strip().lstrip("#")
        if len(raw) not in (6, 8):
            return fallback
        try:
            r = int(raw[0:2], 16) / 255.0
            g = int(raw[2:4], 16) / 255.0
            b = int(raw[4:6], 16) / 255.0
            a = int(raw[6:8], 16) / 255.0 if len(raw) == 8 else 1.0
            return (r, g, b, a)
        except Exception:
            return fallback

    def _resolve_card_asset(self, category, filename):
        if not filename:
            return ""
        if category == "elements_title":
            return os.path.join("assets", "cards", "elements", "TittleBG", filename)
        if category == "elements_desc":
            return os.path.join("assets", "cards", "elements", "DescriptionBG", filename)
        if category == "elements_iconbg":
            return os.path.join("assets", "cards", "elements", "IconBG", filename)
        if category == "elements_iconborder":
            return os.path.join("assets", "cards", "elements", "IconBorder", filename)
        if category == "elements_type":
            return os.path.join("assets", "cards", "elements", "Attributes", filename)
        if category == "elements_diceinfo":
            return os.path.join("assets", "cards", "elements", "DiceInfo", filename)
        return os.path.join("assets", "cards", category, filename)

    def _resolve_path(self, value):
        if not value:
            return ""
        if os.path.isabs(value) and os.path.exists(value):
            return value
        if os.path.exists(value):
            return value
        candidate = resource_path(value)
        return candidate if candidate and os.path.exists(candidate) else value

    def _open_asset_folder(self, folder_key):
        folder = os.path.join("assets", "cards", folder_key)
        if folder_key in ("elements_title", "elements_desc", "elements_iconbg", "elements_iconborder", "elements_type", "elements_diceinfo"):
            submap = {
                "elements_title": "TittleBG",
                "elements_desc": "DescriptionBG",
                "elements_iconbg": "IconBG",
                "elements_iconborder": "IconBorder",
                "elements_type": "Attributes",
                "elements_diceinfo": "DiceInfo",
            }
            folder = os.path.join("assets", "cards", "elements", submap[folder_key])
        if folder_key == "type_icons":
            msg = (
                "Debes crear la carpeta para tus iconos.\n"
                "Cada carpeta es un paquete.\n"
                "Nombralos correctamente (attack.png, support.png, buff.png, reactive.png, passive.png).\n"
                "Revisa la carpeta default como ejemplo."
            )
            self._show_info("Paquetes de iconos", msg)
            folder = os.path.join("assets", "cards", "TypeIcons")
        if not os.path.isdir(folder):
            try:
                os.makedirs(folder, exist_ok=True)
            except Exception:
                self._show_info("Carpeta no encontrada", folder)
                return
        try:
            os.startfile(folder)
        except Exception as exc:
            self._show_info("No se pudo abrir", str(exc))

    def _reload_card_assets(self):
        self._card_assets = self._scan_card_assets()
        mapping = {
            "card_background": ("background", ["guerrero1.png"]),
            "banner_asset": ("banner", ["banner1.png"]),
            "title_area_asset": ("elements_title", ["tittle1.png"]),
            "description_area_asset": ("elements_desc", ["descriptionbg1.png"]),
            "icon_bg_asset": ("elements_iconbg", ["iconbg1.png"]),
            "icon_border_asset": ("elements_iconborder", ["iconborder1.png"]),
            "type_area_asset": ("elements_type", ["attributes1.png"]),
            "dice_info_asset": ("elements_diceinfo", ["DiceInfo.png"]),
            "attributes_area_asset": ("elements_type", ["attributes1.png"]),
            "type_icon_package": ("type_icon_packages", ["default"]),
        }
        for key, (group, fallback) in mapping.items():
            widget = self._field_inputs.get(key)
            if widget is None or not hasattr(widget, "values"):
                continue
            values = tuple(self._card_assets.get(group, []) or fallback)
            widget.values = values
            if widget.text not in values:
                widget.text = values[0]
        self._refresh_preview()

    def _scan_card_assets(self):
        base = os.path.join("assets", "cards")
        result = {
            "background": [],
            "banner": [],
            "elements_title": [],
            "elements_desc": [],
            "elements_iconbg": [],
            "elements_iconborder": [],
            "elements_type": [],
            "elements_diceinfo": [],
            "type_icon_packages": [],
        }
        folders = {
            "background": os.path.join(base, "background"),
            "banner": os.path.join(base, "banner"),
            "elements_root": os.path.join(base, "elements"),
            "elements_title": os.path.join(base, "elements", "TittleBG"),
            "elements_desc": os.path.join(base, "elements", "DescriptionBG"),
            "elements_iconbg": os.path.join(base, "elements", "IconBG"),
            "elements_iconborder": os.path.join(base, "elements", "IconBorder"),
            "elements_type": os.path.join(base, "elements", "Attributes"),
            "elements_diceinfo": os.path.join(base, "elements", "DiceInfo"),
            "type_icons": os.path.join(base, "TypeIcons"),
        }
        for key in ("background", "banner"):
            path = folders[key]
            if os.path.isdir(path):
                result[key] = sorted([name for name in os.listdir(path) if os.path.isfile(os.path.join(path, name))])
        for group in ("elements_title", "elements_desc", "elements_iconbg", "elements_iconborder", "elements_type", "elements_diceinfo"):
            path = folders[group]
            if os.path.isdir(path):
                result[group] = sorted([name for name in os.listdir(path) if os.path.isfile(os.path.join(path, name))])
        icons_root = folders["type_icons"]
        if os.path.isdir(icons_root):
            for name in sorted(os.listdir(icons_root)):
                if os.path.isdir(os.path.join(icons_root, name)):
                    result["type_icon_packages"].append(name)
        return result

    def _remember_preview_layout(self, key, pos=None, size=None):
        state = self._preview_layout.setdefault(key, {})
        surface = getattr(self, "preview_card_surface", None)
        if pos is not None:
            if surface is not None and surface.width > 0 and surface.height > 0:
                state["pos"] = (
                    (float(pos[0]) - float(surface.x)) / float(surface.width),
                    (float(pos[1]) - float(surface.y)) / float(surface.height),
                )
            else:
                state["pos"] = tuple(pos)
            if key == "icon_bg" and self._get_toggle_value("link_icon", True):
                self._preview_layout.setdefault("icon_border", {})["pos"] = state["pos"]
            if key == "icon_border" and self._get_toggle_value("link_icon", True):
                self._preview_layout.setdefault("icon_bg", {})["pos"] = state["pos"]
        if size is not None:
            if surface is not None and surface.width > 0 and surface.height > 0:
                state["size"] = (
                    float(size[0]) / float(surface.width),
                    float(size[1]) / float(surface.height),
                )
            else:
                state["size"] = tuple(size)
            if key == "icon_bg" and self._get_toggle_value("link_icon", True):
                self._preview_layout.setdefault("icon_border", {})["size"] = state["size"]
            if key == "icon_border" and self._get_toggle_value("link_icon", True):
                self._preview_layout.setdefault("icon_bg", {})["size"] = state["size"]

    def _sync_preview_block(self, block, key):
        state = self._preview_layout.get(key, {})
        surface = getattr(self, "preview_card_surface", None)
        if surface is None or surface.width <= 0 or surface.height <= 0:
            return
        size = state.get("size", (0.4, 0.1))
        pos = state.get("pos", (0.1, 0.1))
        size_px = state.get("size_px")
        if size_px:
            try:
                scale_x = surface.width / float(self._card_pixel_size[0]) if self._card_pixel_size[0] else 1.0
                scale_y = surface.height / float(self._card_pixel_size[1]) if self._card_pixel_size[1] else 1.0
                block.size = (float(size_px[0]) * scale_x, float(size_px[1]) * scale_y)
                rel_pos = max(pos) <= 1.001
                if rel_pos:
                    block.pos = (surface.x + surface.width * float(pos[0]), surface.y + surface.height * float(pos[1]))
                else:
                    block.pos = tuple(pos)
                if hasattr(block, "bg"):
                    block.bg.opacity = 0
                if hasattr(block, "image"):
                    block.image.opacity = 1
                return
            except Exception:
                pass
        rel_pos = max(pos) <= 1.001
        rel_size = max(size) <= 1.001
        if rel_size:
            block.size = (surface.width * float(size[0]), surface.height * float(size[1]))
        else:
            block.size = tuple(size)
        if rel_pos:
            block.pos = (surface.x + surface.width * float(pos[0]), surface.y + surface.height * float(pos[1]))
        else:
            block.pos = tuple(pos)
        if hasattr(block, "bg"):
            block.bg.opacity = 0
        if hasattr(block, "image"):
            block.image.opacity = 1

    def _adjust_dice_info_block(self):
        block = getattr(self, "preview_dice_block", None)
        if block is None:
            return
        if not self._get_toggle_value("show_dice_info", False):
            return
        texture = getattr(getattr(block, "bg", None), "texture", None)
        if texture is None or not texture.height:
            return
        ratio = float(texture.width) / float(texture.height)
        target_h = float(block.height)
        if target_h <= 0:
            return
        target_w = target_h * ratio
        surface = getattr(self, "preview_card_surface", None)
        if surface is not None and surface.width > 0:
            target_w = min(target_w, surface.width)
        block.size = (target_w, target_h)
        block.pos = (block.x, block.y)

    def _pick_image_for_field(self, field_key):
        if tk is None or filedialog is None:
            self._show_info(
                "Selector de imagen",
                "Tkinter no está disponible en este entorno.\n"
                "Puedes escribir o pegar la ruta de imagen en el campo.",
            )
            return
        try:
            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            selected = filedialog.askopenfilename(
                title="Seleccionar imagen",
                filetypes=[
                    ("Imágenes", "*.png;*.jpg;*.jpeg;*.webp;*.bmp"),
                    ("PNG", "*.png"),
                    ("Todos", "*.*"),
                ],
            )
            root.destroy()
        except Exception as exc:
            self._show_info("Selector de imagen", f"No se pudo abrir el selector nativo.\n{exc}")
            return
        if selected and field_key in self._field_inputs:
            self._field_inputs[field_key].text = selected
            self._refresh_preview()
            Clock.schedule_once(lambda *_: self._sync_preview_card(), 0)

    def _collect_card_payload(self):
        deck_value = self._get_field_value("deck", "General")
        subdeck_value = self._get_field_value("subdeck", "")
        card_kind = self._get_field_value("card_kind", "skill")
        if card_kind == "character":
            deck_value = "characters"
        if card_kind == "token":
            token_class = str(self._get_field_value("token_class_text", "") or "").strip()
            token_subclass = str(self._get_field_value("token_subclass_text", "") or "").strip()
            if token_class:
                deck_value = token_class
            if token_subclass:
                subdeck_value = token_subclass
        tags = [item.strip() for item in self._get_field_value("tags", "").split(",") if item.strip()]
        effect_lines = []
        count = max(1, int(self._effect_lines_count or 1))
        for idx in range(count):
            cond1 = self._get_field_value(f"line{idx}_condition1", CONDITION_OPTIONS[0])
            cond2 = self._get_field_value(f"line{idx}_condition2", CONDITION_OPTIONS[0])
            cond3 = self._get_field_value(f"line{idx}_condition3", CONDITION_OPTIONS[0])
            cond1_value = self._get_field_value(f"line{idx}_condition1_value", "")
            cond2_value = self._get_field_value(f"line{idx}_condition2_value", "")
            cond3_value = self._get_field_value(f"line{idx}_condition3_value", "")
            effect_lines.append(
                {
                    "activator": self._get_field_value(f"line{idx}_activator", ACTIVATOR_OPTIONS[0]),
                    "condition": cond1,
                    "condition_1": cond1,
                    "condition_2": cond2,
                    "condition_3": cond3,
                    "condition_1_value": cond1_value,
                    "condition_2_value": cond2_value,
                    "condition_3_value": cond3_value,
                    "target": self._get_field_value(f"line{idx}_target", TARGET_OPTIONS[0]),
                    "effect": self._get_field_value(f"line{idx}_effect", EFFECT_OPTIONS[0]),
                    "value": self._get_field_value(f"line{idx}_value", ""),
                    "use_weapon_damage": self._get_toggle_value(f"line{idx}_use_weapon", False),
                    "damage_type": self._get_field_value(f"line{idx}_damage_type", ""),
                    "resist_types": self._get_field_value(f"line{idx}_resist_types", ""),
                    "duration_value": self._get_field_value(f"line{idx}_duration_value", ""),
                    "stop_on_hit": self._get_toggle_value(f"line{idx}_stop_on_hit", True),
                    "cost": self._get_field_value(f"line{idx}_cost", "0"),
                }
            )
        mapped_damage = self._get_field_value("damage_formula", "")
        mapped_heal = self._get_field_value("heal_formula", "")
        mapped_debuff = self._get_field_value("debuff_ac", "0")
        mapped_adv = self._get_toggle_value("roll_advantage", False)
        mapped_dis = self._get_toggle_value("roll_disadvantage", False)
        mapped_passive_on_hit = self._get_toggle_value("passive_on_hit", False)
        mapped_recurrence = self._map_recurrence_value(self._get_field_value("recurrence_condition", ""))
        mapped_recurrence_count = int(self._get_field_value("recurrence_count", "0") or 0)
        mapped_hp_condition_enabled = self._get_toggle_value("hp_condition_enabled", False)
        mapped_hp_condition_value = int(self._get_field_value("hp_condition_value", "25") or 25)
        mapped_hp_condition_op = self._get_field_value("hp_condition_op", "<=")
        mapped_cost = 0
        mapped_cooldown = int(self._get_field_value("cooldown_rounds", "0") or 0)
        mapped_extra_attacks = int(self._get_field_value("extra_attacks", "0") or 0)
        mapped_extra_attack_condition = self._get_field_value("extra_attack_condition", "")
        mapped_range = int(self._get_field_value("range_cells", "0") or 0)
        mapped_requires_roll = self._get_field_value("requires_roll", "False") == "True"
        mapped_requires_weapon = self._get_toggle_value("requires_weapon", False)
        mapped_resistance_enabled = self._get_toggle_value("resistance_enabled", False)
        mapped_resistance_mode = self._get_field_value("resistance_mode", "stay_alive")
        mapped_resistance_value = int(self._get_field_value("resistance_value", "1") or 1)
        mapped_resistance_value_type = self._get_field_value("resistance_value_type", "flat")
        mapped_resistance_once = self._get_toggle_value("resistance_once", True)
        mapped_use_weapon = False
        mapped_damage_type = ""
        if effect_lines:
            for line in effect_lines:
                effect = line.get("effect", "")
                value = str(line.get("value", "") or "").strip()
                activator = line.get("activator", "")
                conditions = [
                    line.get("condition_1", line.get("condition", "")),
                    line.get("condition_2", ""),
                    line.get("condition_3", ""),
                ]
                condition_values = {
                    "condition_1": line.get("condition_1_value", ""),
                    "condition_2": line.get("condition_2_value", ""),
                    "condition_3": line.get("condition_3_value", ""),
                }
                try:
                    mapped_cost = max(mapped_cost, int(line.get("cost", "0") or 0))
                except Exception:
                    pass
                if effect == "Daño" and value:
                    mapped_damage = value
                if effect == "Curación" and value:
                    mapped_heal = value
                if effect == "Debuff AC" and value:
                    mapped_debuff = value
                    if activator == "Al golpear":
                        mapped_passive_on_hit = True
                if effect == "Ventaja":
                    mapped_adv = True
                if effect == "Desventaja":
                    mapped_dis = True
                if effect == "Ataque extra":
                    try:
                        mapped_extra_attacks = max(mapped_extra_attacks, int(value or 0))
                    except Exception:
                        mapped_extra_attacks = max(mapped_extra_attacks, 0)
                if effect == "Resistencia (muerte)":
                    mapped_resistance_enabled = True
                    try:
                        mapped_resistance_value = max(1, int(value or 1))
                    except Exception:
                        mapped_resistance_value = max(1, mapped_resistance_value)
                if effect == "Pasiva al golpear":
                    mapped_passive_on_hit = True
                if effect == "Se acumula (pasiva)":
                    self._field_state["stackable"] = True
                if effect == "Daño" and str(line.get("use_weapon_damage", "")).lower() in ("true", "1", "yes", "si"):
                    mapped_use_weapon = True
                if effect == "Daño" and line.get("damage_type"):
                    mapped_damage_type = str(line.get("damage_type") or "").strip()
                for idx_key, condition in zip(("condition_1", "condition_2", "condition_3"), conditions):
                    cond_value = str(condition_values.get(idx_key, "") or "").strip()
                    if condition == "Usaste la misma arma el turno pasado":
                        mapped_recurrence = "same_weapon_last_turn"
                    if condition == "Atacó X veces":
                        mapped_recurrence = "attacked_x_times"
                        try:
                            mapped_recurrence_count = int(cond_value or value or 0)
                        except Exception:
                            mapped_recurrence_count = 0
                    if condition == "Logró golpe crítico":
                        mapped_recurrence = "critical_hit"
                    if condition == "Si la vida llega a 0":
                        mapped_hp_condition_enabled = True
                        mapped_hp_condition_value = 0
                        mapped_hp_condition_op = "<="
                    if condition == "Si la vida <= X%":
                        mapped_hp_condition_enabled = True
                        try:
                            mapped_hp_condition_value = int(cond_value or value or 0)
                        except Exception:
                            mapped_hp_condition_value = 25
                        mapped_hp_condition_op = "<="
                    if condition == "Cooldown (rondas)":
                        try:
                            mapped_cooldown = max(mapped_cooldown, int(cond_value or value or 0))
                        except Exception:
                            mapped_cooldown = max(mapped_cooldown, 0)
                    if condition == "Rango máximo (celdas)":
                        try:
                            mapped_range = max(mapped_range, int(cond_value or value or 0))
                        except Exception:
                            mapped_range = max(mapped_range, 0)
                    if condition == "Requiere tirada":
                        mapped_requires_roll = True
                    if condition == "Necesita arma equipada":
                        mapped_requires_weapon = True
                    if condition == "Ataque extra (condición)":
                        mapped_extra_attack_condition = cond_value or value
        mapped_grants_actions = 0
        for line in effect_lines:
            if not line:
                continue
            effect = str(line.get("effect", "") or "")
            value = str(line.get("value", "") or "").strip()
            activator = str(line.get("activator", "") or "")
            if effect == "Daño" and value and not mapped_damage:
                mapped_damage = value
            if effect == "Curación" and value and not mapped_heal:
                mapped_heal = value
            if effect == "Debuff AC" and value and not mapped_debuff:
                mapped_debuff = value
                if activator == "Al golpear":
                    mapped_passive_on_hit = True
            if effect == "Otorga acciones extra" and value and not mapped_grants_actions:
                try:
                    mapped_grants_actions = int(float(value))
                except Exception:
                    mapped_grants_actions = 0
            if bool(line.get("use_weapon_damage", False)) and effect == "Daño":
                mapped_use_weapon = True
        metadata = dict(self._get_field_value("metadata", "") or {})
        if card_kind == "token":
            metadata = {
                "token_class_text": self._get_field_value("token_class_text", ""),
                "token_subclass_text": self._get_field_value("token_subclass_text", ""),
                "token_class_icon": self._get_field_value("token_class_icon", ""),
                "token_attrs": {
                    "Fue": int(self._get_field_value("token_attr_fue", "0") or 0),
                    "Des": int(self._get_field_value("token_attr_des", "0") or 0),
                    "Con": int(self._get_field_value("token_attr_con", "0") or 0),
                    "Int": int(self._get_field_value("token_attr_int", "0") or 0),
                    "Sab": int(self._get_field_value("token_attr_sab", "0") or 0),
                    "Car": int(self._get_field_value("token_attr_car", "0") or 0),
                },
                "token_stats": {
                    "HP": int(self._get_field_value("token_hp", "0") or 0),
                    "AC": int(self._get_field_value("token_ac", "0") or 0),
                    "Ini": int(self._get_field_value("token_ini", "0") or 0),
                    "Vel": int(self._get_field_value("token_vel", "0") or 0),
                },
            }
        return {
            "id": self._get_field_value("name", "nueva_carta"),
            "name": self._get_field_value("name", "Nueva carta"),
            "description": self._get_field_value("description", ""),
            "image": self._get_field_value("card_background", "guerrero1.png"),
            "card_kind": self._get_field_value("card_kind", "skill"),
            "card_type": self._get_field_value("card_type", "attack"),
            "card_type_secondary": self._get_field_value("card_type_secondary", "none"),
            "use_weapon_damage": bool(mapped_use_weapon),
            "requires_weapon": self._get_toggle_value("requires_weapon", False),
            "card_state": self._get_field_value("card_state", "ready"),
            "rarity": self._get_field_value("rarity", "common"),
            "deck": deck_value,
            "subdeck": subdeck_value,
            "source_system": self._get_field_value("source_system", "DungeonCraft"),
            "tags": tags,
            "class_filters": [deck_value] if deck_value else [],
            "subclass_filters": [subdeck_value] if subdeck_value else [],
            "level_min": int(self._get_field_value("level_min", "1") or 1),
            "requires_roll": bool(mapped_requires_roll),
            "roll_advantage": mapped_adv,
            "roll_disadvantage": mapped_dis,
            "recurrence_condition": mapped_recurrence,
            "recurrence_count": int(mapped_recurrence_count or 0),
            "resistance_enabled": bool(mapped_resistance_enabled),
            "resistance_mode": mapped_resistance_mode,
            "resistance_value": int(mapped_resistance_value or 1),
            "resistance_value_type": mapped_resistance_value_type,
            "resistance_once": bool(mapped_resistance_once),
            "target_type": self._get_field_value("target_type", "enemy"),
            "target_scope": self._get_field_value("target_scope", "single"),
            "combat_attr_override": self._get_field_value("combat_attr_override", ""),
            "damage_formula": mapped_damage,
            "damage_type": mapped_damage_type,
            "heal_formula": mapped_heal,
            "cooldown_rounds": int(mapped_cooldown or 0),
            "passive_on_hit": mapped_passive_on_hit,
            "debuff_ac": int(self._get_field_value("debuff_ac", mapped_debuff) or 0),
            "debuff_duration": self._get_field_value("debuff_duration", "1"),
            "debuff_duration_mode": self._field_state.get("debuff_duration_mode", "turn"),
            "stackable": self._get_toggle_value("stackable", False),
            "calc_from_sheet": self._get_toggle_value("calc_from_sheet", False),
            "level_up_each_round": self._get_toggle_value("level_up_each_round", False),
            "linked_character_name": self._get_field_value("linked_character_name", ""),
            "linked_character_path": self._get_field_value("linked_character_path", ""),
            "hp_condition_enabled": mapped_hp_condition_enabled,
            "hp_condition_value": int(mapped_hp_condition_value or 25),
            "hp_condition_op": mapped_hp_condition_op,
            "hit_count_formula": self._get_field_value("hit_count_formula", "1"),
            "range_cells": int(mapped_range or 0),
            "consume_action": bool(int(mapped_cost or 0) > 0),
            "action_cost": int(mapped_cost or 0),
            "grants_actions": int(mapped_grants_actions or 0),
            "extra_attacks": int(mapped_extra_attacks or 0),
            "extra_attack_condition": mapped_extra_attack_condition,
            "reactive_trigger": self._get_field_value("reactive_trigger", ""),
            "roll_dice_count": int(self._get_field_value("roll_dice_count", "1") or 1),
            "roll_dice_type": self._get_field_value("roll_dice_type", "d20"),
            "effect_lines": effect_lines,
            "metadata": metadata,
            "ui": {
                "card_background": self._get_field_value("card_background", "guerrero1.png"),
                "banner_asset": self._get_field_value("banner_asset", "banner1.png"),
                "title_area_asset": self._get_field_value("title_area_asset", "tittle1.png"),
                "description_area_asset": self._get_field_value("description_area_asset", "descriptionbg1.png"),
                "icon_border_asset": self._get_field_value("icon_border_asset", "iconborder1.png"),
                "dice_info_asset": self._get_field_value("dice_info_asset", "DiceInfo.png"),
                "attributes_area_asset": self._get_field_value("attributes_area_asset", "attributes1.png"),
                "type_icon_package": self._get_field_value("type_icon_package", "default"),
                "title_align": self._get_field_value("title_align", "left"),
                "desc_align": self._get_field_value("desc_align", "left"),
                "title_color": self._get_field_value("title_color", "#F5EEDC"),
                "desc_color": self._get_field_value("desc_color", "#F0E4D1"),
                "role_color": self._get_field_value("role_color", "#F5EEDC"),
                "visibility": {
                    "show_title_area": self._get_toggle_value("show_title_area", False),
                    "show_desc_area": self._get_toggle_value("show_desc_area", False),
                    "show_icon_bg": self._get_toggle_value("show_icon_bg", False),
                    "show_icon_border": self._get_toggle_value("show_icon_border", False),
                    "show_banner": self._get_toggle_value("show_banner", False),
                    "show_dice_info": self._get_toggle_value("show_dice_info", False),
                    "show_attributes": self._get_toggle_value("show_attributes", False),
                    "show_inner_glow": self._get_toggle_value("show_inner_glow", False),
                },
                "layout": dict(self._preview_layout),
                "character_role": self._get_field_value("character_role", ""),
                "character_name": self._get_field_value("character_name", ""),
                "character_desc2": self._get_field_value("character_desc2", ""),
                "attributes": {
                    "Fue": int(self._get_field_value("attr_fue", "0") or 0),
                    "Des": int(self._get_field_value("attr_des", "0") or 0),
                    "Con": int(self._get_field_value("attr_con", "0") or 0),
                    "Int": int(self._get_field_value("attr_int", "0") or 0),
                    "Sab": int(self._get_field_value("attr_sab", "0") or 0),
                    "Car": int(self._get_field_value("attr_car", "0") or 0),
                },
            },
            "effects": [],
            "conditions": [],
        }

    def _save_current_card(self):
        self.status_label.text = "Guardando carta..."
        payload = self._collect_card_payload()
        try:
            path = self._loaded_card_path
            card = build_card_definition(payload)
            valid, errors = validate_card_definition(card)
            if not valid:
                raise ValueError("; ".join(errors))
            if path:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump(card.to_dict(), fh, ensure_ascii=False, indent=2)
            else:
                path = save_card_definition(card)
            self._loaded_card_path = path
            image_path = os.path.splitext(path)[0] + ".png"
            try:
                Clock.tick()
                self.preview_card_surface.export_to_png(image_path)
            except Exception:
                image_path = ""
            card.image = image_path
            card.ui = dict(card.ui or {})
            if image_path:
                card.ui["preview_image"] = image_path
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(card.to_dict(), fh, ensure_ascii=False, indent=2)
            self.status_label.text = f"Carta guardada en {os.path.basename(os.path.dirname(path))}"
            preview_msg = f"\nPreview: {image_path}" if image_path else "\nPreview: no disponible"
            self._show_info("Carta guardada", f"Se guardó correctamente.\n{path}{preview_msg}")
        except Exception as exc:
            self.status_label.text = "Error al guardar la carta"
            self._show_info("No se pudo guardar", str(exc))

    def _open_load_card_popup(self):
        self._close_color_picker()
        root = CARD_DECKS_DIR
        if not os.path.isdir(root):
            self._show_info("Sin cartas", "No se encontraron cartas guardadas.")
            return
        entries = []
        for base, _dirs, files in os.walk(root):
            for filename in files:
                if filename.lower().endswith(".json"):
                    path = os.path.join(base, filename)
                    card = load_card_definition(path)
                    if card is None:
                        continue
                    entries.append((card, path))
        if not entries:
            self._show_info("Sin cartas", "No se encontraron cartas guardadas.")
            return
        decks = {}
        for card, path in entries:
            deck_name = str(card.deck or "General")
            subdeck_name = str(card.subdeck or "base")
            decks.setdefault(deck_name, {}).setdefault(subdeck_name, []).append((card, path))

        def _open_cards_popup(deck_name, subdeck_name, parent_popup=None):
            content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
            scroll = ScrollView(do_scroll_x=False, do_scroll_y=True, bar_width=dp(4))
            list_box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
            list_box.bind(minimum_height=list_box.setter("height"))
            for card, path in sorted(decks.get(deck_name, {}).get(subdeck_name, []), key=lambda item: str(item[0].name).lower()):
                label = f"{card.name}"
                btn = ForgeButton(text=label, variant="purple", size_hint_y=None, height=dp(36), font_size=sp(13))
                btn.bind(on_release=lambda _btn, p=path: (self._load_card_from_path(p), popup.dismiss()))
                list_box.add_widget(btn)
            scroll.add_widget(list_box)
            content.add_widget(scroll)
            btn_close = ForgeButton(text="Cerrar", variant="teal", size_hint_y=None, height=dp(42))
            content.add_widget(btn_close)
            popup = Popup(title=f"Cartas: {deck_name}/{subdeck_name}", content=content, size_hint=(None, None), size=(dp(520), dp(420)))
            btn_close.bind(on_release=popup.dismiss)
            popup.open()
            if parent_popup is not None:
                parent_popup.dismiss()

        def _open_subdeck_popup(deck_name, parent_popup=None):
            content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
            scroll = ScrollView(do_scroll_x=False, do_scroll_y=True, bar_width=dp(4))
            list_box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
            list_box.bind(minimum_height=list_box.setter("height"))
            for subdeck_name in sorted(decks.get(deck_name, {}).keys(), key=lambda x: str(x).lower()):
                btn = ForgeButton(text=f"Subdeck: {subdeck_name}", variant="purple", size_hint_y=None, height=dp(38), font_size=sp(13))
                btn.bind(on_release=lambda _btn, d=deck_name, s=subdeck_name: _open_cards_popup(d, s, popup))
                list_box.add_widget(btn)
            scroll.add_widget(list_box)
            content.add_widget(scroll)
            btn_close = ForgeButton(text="Cerrar", variant="teal", size_hint_y=None, height=dp(42))
            content.add_widget(btn_close)
            popup = Popup(title=f"Subdecks: {deck_name}", content=content, size_hint=(None, None), size=(dp(480), dp(420)))
            btn_close.bind(on_release=popup.dismiss)
            popup.open()
            if parent_popup is not None:
                parent_popup.dismiss()

        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        scroll = ScrollView(do_scroll_x=False, do_scroll_y=True, bar_width=dp(4))
        list_box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        list_box.bind(minimum_height=list_box.setter("height"))
        for deck_name in sorted(decks.keys(), key=lambda x: str(x).lower()):
            deck_btn = ForgeButton(text=f"Deck: {deck_name}", variant="teal", size_hint_y=None, height=dp(40), font_size=sp(14))
            deck_btn.bind(on_release=lambda _btn, d=deck_name: _open_subdeck_popup(d, popup))
            list_box.add_widget(deck_btn)
        scroll.add_widget(list_box)
        content.add_widget(scroll)
        close_btn = ForgeButton(text="Cerrar", variant="teal", size_hint_y=None, height=dp(42))
        content.add_widget(close_btn)
        popup = Popup(title="Cargar carta", content=content, size_hint=(None, None), size=(dp(520), dp(420)))
        close_btn.bind(on_release=popup.dismiss)
        popup.open()

    def _load_card_from_path(self, path):
        card = load_card_definition(path)
        if card is None:
            self._show_info("Error", "No se pudo cargar la carta.")
            return
        payload = card.to_dict()
        self._loaded_card_path = path
        self.status_label.text = f"Editando: {card.name}"
        self._apply_card_payload(payload)

    def _apply_card_payload(self, payload):
        ui = dict(payload.get("ui") or {})
        metadata = dict(payload.get("metadata") or {})
        visibility = dict(ui.get("visibility") or {})
        effect_lines = list(payload.get("effect_lines") or [])
        legacy_keys = (
            "damage_formula",
            "heal_formula",
            "debuff_ac",
            "cooldown_rounds",
            "passive_on_hit",
            "stackable",
            "use_weapon_damage",
            "requires_weapon",
            "target_type",
            "target_scope",
            "roll_advantage",
            "roll_disadvantage",
            "recurrence_condition",
            "resistance_enabled",
        )
        self._legacy_loaded = False
        if not effect_lines and any(payload.get(k) not in (None, "", 0, False) for k in legacy_keys):
            self._legacy_loaded = True
        if not effect_lines:
            self._field_state.update(
                {
                    "passive_on_hit": False,
                    "debuff_ac": "0",
                    "debuff_duration": "1",
                    "debuff_duration_mode": "turn",
                    "stackable": False,
                    "use_weapon_damage": False,
                    "requires_weapon": False,
                    "target_type": "enemy",
                    "target_scope": "single",
                    "level_min": "1",
                    "cooldown_rounds": "0",
                    "hp_condition_enabled": False,
                    "hp_condition_value": "25",
                    "hp_condition_op": "<=",
                    "recurrence_condition": RECURRENCE_OPTIONS["none"],
                    "recurrence_count": "0",
                    "roll_advantage": False,
                    "roll_disadvantage": False,
                    "resistance_enabled": False,
                    "resistance_mode": "stay_alive",
                    "resistance_value": "1",
                    "resistance_value_type": "flat",
                    "resistance_once": True,
                    "combat_attr_override": "",
                    "damage_formula": "",
                    "heal_formula": "",
                    "reactive_trigger": "",
                    "extra_attacks": "0",
                    "extra_attack_condition": "",
                    "range_cells": "0",
                }
            )
        if effect_lines:
            self._effect_lines_count = max(1, len(effect_lines))
        else:
            self._effect_lines_count = max(1, int(self._effect_lines_count or 1))
        self._field_state.update(
            {
                "name": payload.get("name", "Nueva carta"),
                "description": payload.get("description", ""),
                "card_kind": payload.get("card_kind", "skill"),
                "card_type": payload.get("card_type", "attack"),
                "card_type_secondary": payload.get("card_type_secondary", "none"),
                "deck": payload.get("deck", "General"),
                "subdeck": payload.get("subdeck", ""),
                "source_system": payload.get("source_system", "DungeonCraft"),
                "tags": ", ".join(payload.get("tags", []) or []),
                "level_min": str(payload.get("level_min", 1)),
                "cooldown_rounds": str(payload.get("cooldown_rounds", 0)),
                "passive_on_hit": bool(payload.get("passive_on_hit", False)),
                "debuff_ac": str(payload.get("debuff_ac", 0)),
                "debuff_duration": str(payload.get("debuff_duration", "1")),
                "debuff_duration_mode": payload.get("debuff_duration_mode", "turn"),
                "stackable": bool(payload.get("stackable", False)),
                "calc_from_sheet": bool(payload.get("calc_from_sheet", False)),
                "level_up_each_round": bool(payload.get("level_up_each_round", False)),
                "linked_character_name": payload.get("linked_character_name", ""),
                "linked_character_path": payload.get("linked_character_path", ""),
                "hp_condition_enabled": bool(payload.get("hp_condition_enabled", False)),
                "hp_condition_value": str(payload.get("hp_condition_value", 25)),
                "hp_condition_op": payload.get("hp_condition_op", "<="),
                "resistance_enabled": bool(payload.get("resistance_enabled", False)),
                "resistance_mode": payload.get("resistance_mode", "stay_alive"),
                "resistance_value": str(payload.get("resistance_value", 1)),
                "resistance_value_type": payload.get("resistance_value_type", "flat"),
                "resistance_once": bool(payload.get("resistance_once", True)),
                "hit_count_formula": payload.get("hit_count_formula", "1"),
                "range_cells": str(payload.get("range_cells", 0)),
                "consume_action": bool(payload.get("consume_action", False)),
                "action_cost": str(payload.get("action_cost", 1)),
                "grants_actions": str(payload.get("grants_actions", 0)),
                "extra_attacks": str(payload.get("extra_attacks", 0)),
                "extra_attack_condition": payload.get("extra_attack_condition", ""),
                "requires_roll": str(bool(payload.get("requires_roll", False))),
                "roll_dice_count": str(payload.get("roll_dice_count", 1)),
                "roll_dice_type": payload.get("roll_dice_type", "d20"),
                "roll_advantage": bool(payload.get("roll_advantage", False)),
                "roll_disadvantage": bool(payload.get("roll_disadvantage", False)),
                "recurrence_condition": self._map_recurrence_label(payload.get("recurrence_condition", "")),
                "recurrence_count": str(payload.get("recurrence_count", 0)),
                "resistance_enabled": bool(payload.get("resistance_enabled", False)),
                "resistance_mode": payload.get("resistance_mode", "stay_alive"),
                "resistance_value": str(payload.get("resistance_value", 1)),
                "resistance_value_type": payload.get("resistance_value_type", "flat"),
                "resistance_once": bool(payload.get("resistance_once", True)),
                "calc_from_sheet": bool(payload.get("calc_from_sheet", False)),
                "linked_character_name": payload.get("linked_character_name", ""),
                "linked_character_path": payload.get("linked_character_path", ""),
                "hp_condition_enabled": bool(payload.get("hp_condition_enabled", False)),
                "hp_condition_value": str(payload.get("hp_condition_value", 25)),
                "hp_condition_op": payload.get("hp_condition_op", "<="),
                "hit_count_formula": payload.get("hit_count_formula", "1"),
                "range_cells": str(payload.get("range_cells", 0)),
                "target_type": payload.get("target_type", "enemy"),
                "target_scope": payload.get("target_scope", "single"),
                "combat_attr_override": payload.get("combat_attr_override", ""),
                "damage_formula": payload.get("damage_formula", ""),
                "damage_type": payload.get("damage_type", ""),
                "heal_formula": payload.get("heal_formula", ""),
                "use_weapon_damage": bool(payload.get("use_weapon_damage", False)),
                "requires_weapon": bool(payload.get("requires_weapon", False)),
                "card_state": payload.get("card_state", "ready"),
                "rarity": payload.get("rarity", "common"),
                "card_background": ui.get("card_background", "guerrero1.png"),
                "banner_asset": ui.get("banner_asset", "banner1.png"),
                "title_area_asset": ui.get("title_area_asset", "tittle1.png"),
                "description_area_asset": ui.get("description_area_asset", "descriptionbg1.png"),
                "icon_border_asset": ui.get("icon_border_asset", "iconborder1.png"),
                "dice_info_asset": ui.get("dice_info_asset", "DiceInfo.png"),
                "attributes_area_asset": ui.get("attributes_area_asset", "attributes1.png"),
                "type_icon_package": ui.get("type_icon_package", "default"),
                "title_align": ui.get("title_align", "left"),
                "desc_align": ui.get("desc_align", "left"),
                "title_color": ui.get("title_color", "#F5EEDC"),
                "desc_color": ui.get("desc_color", "#F0E4D1"),
                "role_color": ui.get("role_color", "#F5EEDC"),
                "show_title_area": visibility.get("show_title_area", False),
                "show_desc_area": visibility.get("show_desc_area", False),
                "show_icon_bg": visibility.get("show_icon_bg", False),
                "show_icon_border": visibility.get("show_icon_border", False),
                "show_banner": visibility.get("show_banner", False),
                "show_dice_info": visibility.get("show_dice_info", False),
                "show_attributes": visibility.get("show_attributes", False),
                "show_inner_glow": visibility.get("show_inner_glow", False),
                "character_role": ui.get("character_role", ""),
                "character_name": ui.get("character_name", ""),
                "character_desc2": ui.get("character_desc2", ""),
                "attributes_area_asset": ui.get("attributes_area_asset", "attributes1.png"),
                "attr_fue": str(ui.get("attributes", {}).get("Fue", 0)),
                "attr_des": str(ui.get("attributes", {}).get("Des", 0)),
                "attr_con": str(ui.get("attributes", {}).get("Con", 0)),
                "attr_int": str(ui.get("attributes", {}).get("Int", 0)),
                "attr_sab": str(ui.get("attributes", {}).get("Sab", 0)),
                "attr_car": str(ui.get("attributes", {}).get("Car", 0)),
                "token_class_icon": metadata.get("token_class_icon", ""),
                "token_class_text": metadata.get("token_class_text", ""),
                "token_subclass_text": metadata.get("token_subclass_text", ""),
                "token_attr_fue": str((metadata.get("token_attrs") or {}).get("Fue", 0)),
                "token_attr_des": str((metadata.get("token_attrs") or {}).get("Des", 0)),
                "token_attr_con": str((metadata.get("token_attrs") or {}).get("Con", 0)),
                "token_attr_int": str((metadata.get("token_attrs") or {}).get("Int", 0)),
                "token_attr_sab": str((metadata.get("token_attrs") or {}).get("Sab", 0)),
                "token_attr_car": str((metadata.get("token_attrs") or {}).get("Car", 0)),
                "token_hp": str((metadata.get("token_stats") or {}).get("HP", 0)),
                "token_ac": str((metadata.get("token_stats") or {}).get("AC", 0)),
                "token_ini": str((metadata.get("token_stats") or {}).get("Ini", 0)),
                "token_vel": str((metadata.get("token_stats") or {}).get("Vel", 0)),
            }
        )
        if self._legacy_loaded:
            for key in (
                "damage_formula",
                "heal_formula",
                "debuff_ac",
                "cooldown_rounds",
                "passive_on_hit",
                "stackable",
                "use_weapon_damage",
                "requires_weapon",
                "target_type",
                "target_scope",
                "roll_advantage",
                "roll_disadvantage",
                "recurrence_condition",
                "recurrence_count",
                "resistance_enabled",
                "resistance_mode",
                "resistance_value",
                "resistance_value_type",
                "resistance_once",
                "range_cells",
                "hit_count_formula",
            ):
                if isinstance(self._field_state.get(key, None), bool):
                    self._field_state[key] = False
                elif isinstance(self._field_state.get(key, None), (int, float)):
                    self._field_state[key] = 0
                else:
                    self._field_state[key] = ""
        self._field_state["card_background"] = self._normalize_asset_value(
            "background", self._field_state.get("card_background", "guerrero1.png"), "guerrero1.png"
        )
        self._field_state["banner_asset"] = self._normalize_asset_value(
            "banner", self._field_state.get("banner_asset", "banner1.png"), "banner1.png"
        )
        self._field_state["title_area_asset"] = self._normalize_asset_value(
            "elements_title", self._field_state.get("title_area_asset", "tittle1.png"), "tittle1.png"
        )
        self._field_state["description_area_asset"] = self._normalize_asset_value(
            "elements_desc", self._field_state.get("description_area_asset", "descriptionbg1.png"), "descriptionbg1.png"
        )
        self._field_state["icon_border_asset"] = self._normalize_asset_value(
            "elements_iconborder", self._field_state.get("icon_border_asset", "iconborder1.png"), "iconborder1.png"
        )
        self._field_state["dice_info_asset"] = self._normalize_asset_value(
            "elements_diceinfo", self._field_state.get("dice_info_asset", "DiceInfo.png"), "DiceInfo.png"
        )
        self._field_state["attributes_area_asset"] = self._normalize_asset_value(
            "elements_type", self._field_state.get("attributes_area_asset", "attributes1.png"), "attributes1.png"
        )
        self._field_state["type_icon_package"] = self._normalize_asset_value(
            "type_icon_packages", self._field_state.get("type_icon_package", "default"), "default"
        )
        if effect_lines:
            for idx, line in enumerate(effect_lines):
                activator_value = line.get("activator", ACTIVATOR_OPTIONS[0])
                if str(activator_value or "").strip() == "Al usar una carta":
                    activator_value = "Al usar esta carta"
                self._field_state[f"line{idx}_activator"] = activator_value
                cond1 = line.get("condition_1", line.get("condition", CONDITION_OPTIONS[0]))
                self._field_state[f"line{idx}_condition1"] = cond1 or CONDITION_OPTIONS[0]
                self._field_state[f"line{idx}_condition2"] = line.get("condition_2", CONDITION_OPTIONS[0]) or CONDITION_OPTIONS[0]
                self._field_state[f"line{idx}_condition3"] = line.get("condition_3", CONDITION_OPTIONS[0]) or CONDITION_OPTIONS[0]
                self._field_state[f"line{idx}_condition1_value"] = line.get("condition_1_value", "")
                self._field_state[f"line{idx}_condition2_value"] = line.get("condition_2_value", "")
                self._field_state[f"line{idx}_condition3_value"] = line.get("condition_3_value", "")
                self._field_state[f"line{idx}_target"] = line.get("target", TARGET_OPTIONS[0])
                effect_value = line.get("effect", EFFECT_OPTIONS[0])
                if str(effect_value or "").strip() == "Al usar una carta":
                    effect_value = "Al usar esta carta"
                self._field_state[f"line{idx}_effect"] = effect_value
                self._field_state[f"line{idx}_value"] = line.get("value", "")
                self._field_state[f"line{idx}_use_weapon"] = bool(line.get("use_weapon_damage", payload.get("use_weapon_damage", False)))
                self._field_state[f"line{idx}_damage_type"] = line.get("damage_type", "")
                self._field_state[f"line{idx}_resist_types"] = line.get("resist_types", "")
                self._field_state[f"line{idx}_duration_value"] = line.get("duration_value", "")
                self._field_state[f"line{idx}_stop_on_hit"] = bool(line.get("stop_on_hit", True))
                cost_value = line.get("cost", None)
                if cost_value is None:
                    cost_value = payload.get("action_cost", 0)
                self._field_state[f"line{idx}_cost"] = str(cost_value or 0)
        if isinstance(ui.get("layout"), dict):
            self._preview_layout = dict(ui["layout"])
        self._build_tab_content()
        self._sync_inputs_from_state()
        self._refresh_preview()

    def _normalize_asset_value(self, group, value, fallback):
        values = tuple(self._card_assets.get(group, []) or [fallback])
        if value in values:
            return value
        return values[0]

    def _reset_form(self):
        self._field_inputs.clear()
        self._field_state.clear()
        self._loaded_card_path = None
        self._build_tab_content()
        self._refresh_preview()

    def _show_info(self, title, message):
        content = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))
        label = Label(text=message, font_name="MonSemiBold", halign="center", valign="middle")
        label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(label)
        btn = ForgeButton(text="Cerrar", variant="teal", size_hint_y=None, height=dp(42))
        content.add_widget(btn)
        popup = Popup(title=title, content=content, size_hint=(None, None), size=(dp(440), dp(220)))
        btn.bind(on_release=popup.dismiss)
        popup.open()

    def go_to_menu(self, *_args):
        if self.manager:
            self.manager.current = "menu"

    def on_pre_enter(self, *_args):
        self._refresh_preview()
        Clock.schedule_once(lambda *_: self._sync_preview_card(), 0)

    def on_enter(self, *_args):
        Window.bind(on_key_down=self._on_key_down)

    def on_leave(self, *_args):
        Window.unbind(on_key_down=self._on_key_down)

    def _read_png_size(self, path):
        try:
            with open(path, "rb") as fh:
                if fh.read(8) != b"\x89PNG\r\n\x1a\n":
                    return None
                _chunk_size = int.from_bytes(fh.read(4), "big")
                if fh.read(4) != b"IHDR":
                    return None
                width = int.from_bytes(fh.read(4), "big")
                height = int.from_bytes(fh.read(4), "big")
                return width, height
        except Exception:
            return None

    def _on_key_down(self, _window, key, _scancode, _codepoint, _modifiers):
        if key == 27:
            self.go_to_menu()
            return True
        return False


