import os
import json
import zipfile
import ctypes
import math
import time
from PIL import Image as PILImage
from PIL import ImageDraw

from kivy.core.image import Image as CoreImage
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.dropdown import DropDown
from kivy.uix.image import Image
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.uix.popup import Popup
from kivy.graphics import Color, Rectangle, RoundedRectangle, Line
from kivy.metrics import dp, sp
from kivy.core.window import Window
from kivy.clock import Clock
from kivy.uix.button import Button as KivyButton
from widgets.visual_widgets import GoldButton, RoundedBlock


class EditorScrollView(ScrollView):
    def __init__(self, screen, **kwargs):
        super().__init__(**kwargs)
        self.screen = screen

    def _scroll_enabled(self, touch=None):
        if touch is not None and getattr(touch, "is_mouse_scrolling", False):
            return False
        return bool(getattr(self.screen, "_space_down", False))

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        if not self._scroll_enabled(touch):
            return False
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if not self._scroll_enabled(touch):
            return False
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if not self._scroll_enabled(touch):
            return False
        return super().on_touch_up(touch)


class TexturePreview(Widget):
    def __init__(self, texture=None, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            Color(34 / 255, 35 / 255, 45 / 255, 1)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[6])
            Color(1, 1, 1, 1)
            self._rect = Rectangle(pos=self.pos, size=self.size, texture=texture)
        self.bind(pos=self._update_canvas, size=self._update_canvas)
        self.set_texture(texture)

    def _update_canvas(self, *_args):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._rect.pos = self.pos
        self._rect.size = self.size

    def set_texture(self, texture):
        self._rect.texture = texture
        if texture is not None:
            self._rect.tex_coords = texture.tex_coords[:]
        self.canvas.ask_update()


class MapCell(Widget):
    def __init__(self, screen, row, col, **kwargs):
        super().__init__(**kwargs)
        self.screen = screen
        self.row = row
        self.col = col
        with self.canvas.before:
            Color(52 / 255, 56 / 255, 68 / 255, 1)
            self._bg = Rectangle(pos=self.pos, size=self.size)
            self._base_color = Color(1, 1, 1, 0)
            self._base_rect = Rectangle(pos=self.pos, size=self.size, texture=None)
            self._overlay_color = Color(1, 1, 1, 0)
            self._overlay_rect = Rectangle(pos=self.pos, size=self.size, texture=None)
        self._base_texture = None
        self._overlay_texture = None
        self._base_rotation = 0
        self._overlay_rotation = 0
        self.bind(pos=self._update_canvas, size=self._update_canvas)

    def _update_canvas(self, *_args):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._update_rect_layout(self._base_rect, self._base_texture, self._base_rotation)
        self._update_rect_layout(self._overlay_rect, self._overlay_texture, self._overlay_rotation)

    def _get_rotated_tex_coords(self, texture, rotation_steps):
        coords = list(texture.tex_coords[:])
        pairs = [(coords[i], coords[i + 1]) for i in range(0, 8, 2)]
        steps = int(rotation_steps or 0) % 4
        if steps == 0:
            rotated = pairs
        elif steps == 1:
            rotated = [pairs[1], pairs[2], pairs[3], pairs[0]]
        elif steps == 2:
            rotated = [pairs[2], pairs[3], pairs[0], pairs[1]]
        else:
            rotated = [pairs[3], pairs[0], pairs[1], pairs[2]]
        flat = []
        for u, v in rotated:
            flat.extend([u, v])
        return flat

    def _set_rect_texture(self, rect, color, texture, rotation_steps=0):
        rect.texture = texture
        if texture is not None:
            color.rgba = (1, 1, 1, 1)
            rect.tex_coords = self._get_rotated_tex_coords(texture, rotation_steps)
        else:
            color.rgba = (1, 1, 1, 0)

    def _contained_rect(self, texture, rotation_steps=0):
        if texture is None:
            return self.pos, self.size
        tw = max(1, float(getattr(texture, "width", 0) or 0))
        th = max(1, float(getattr(texture, "height", 0) or 0))
        if int(rotation_steps or 0) % 2 == 1:
            tw, th = th, tw
        scale = min(self.width / tw, self.height / th) if tw and th else 1.0
        width = max(1, tw * scale)
        height = max(1, th * scale)
        x = self.x + (self.width - width) / 2.0
        y = self.y + (self.height - height) / 2.0
        return (x, y), (width, height)

    def _update_rect_layout(self, rect, texture, rotation_steps=0):
        pos, size = self._contained_rect(texture, rotation_steps)
        rect.pos = pos
        rect.size = size

    def set_textures(self, base_texture=None, overlay_texture=None, base_rotation=0, overlay_rotation=0):
        self._base_texture = base_texture
        self._overlay_texture = overlay_texture
        self._base_rotation = base_rotation
        self._overlay_rotation = overlay_rotation
        self._set_rect_texture(self._base_rect, self._base_color, base_texture, base_rotation)
        self._set_rect_texture(self._overlay_rect, self._overlay_color, overlay_texture, overlay_rotation)
        self._update_rect_layout(self._base_rect, base_texture, base_rotation)
        self._update_rect_layout(self._overlay_rect, overlay_texture, overlay_rotation)
        self.canvas.ask_update()


class GridCalibratorWidget(Widget):
    def __init__(self, image_path, **kwargs):
        super().__init__(**kwargs)
        self.image_path = image_path
        self.texture = None
        self._img_pos = (0, 0)
        self._img_size = (1, 1)
        self._drag_mode = ""
        self._drag_offset = (0, 0)
        self._square_x = 0
        self._square_y = 0
        self._square_size = 64
        self._zoom = 1.0
        with self.canvas:
            Color(0.08, 0.08, 0.10, 1)
            self._bg = Rectangle(pos=self.pos, size=self.size)
            Color(1, 1, 1, 1)
            self._img_rect = Rectangle(pos=self.pos, size=self.size, texture=None)
            self._grid_color = Color(1.0, 0.82, 0.32, 0.75)
            self._grid_rect = Line(rectangle=(0, 0, 10, 10), width=1.2)
            self._handle_color = Color(1.0, 0.62, 0.25, 0.95)
            self._handle = Rectangle(pos=(0, 0), size=(dp(12), dp(12)))
        self.bind(pos=self._refresh_canvas, size=self._refresh_canvas)
        self._load_texture()
        self._reset_square()

    def _load_texture(self):
        try:
            self.texture = CoreImage(self.image_path).texture
            self._img_rect.texture = self.texture
        except Exception:
            self.texture = None

    def _fit_image_rect(self):
        if self.texture is None:
            return self.pos, self.size
        tw = max(1.0, float(getattr(self.texture, "width", 1)))
        th = max(1.0, float(getattr(self.texture, "height", 1)))
        base_scale = min(self.width / tw, self.height / th) if tw and th else 1.0
        scale = base_scale * max(0.2, float(self._zoom or 1.0))
        w = max(1.0, tw * scale)
        h = max(1.0, th * scale)
        x = self.x + (self.width - w) / 2.0
        y = self.y + (self.height - h) / 2.0
        return (x, y), (w, h)

    def set_zoom(self, value):
        try:
            self._zoom = max(0.25, min(8.0, float(value)))
        except Exception:
            self._zoom = 1.0
        self._refresh_canvas()

    def change_zoom(self, delta):
        step = 0.15
        self.set_zoom((self._zoom or 1.0) + (step * float(delta or 0)))

    def _reset_square(self):
        (ix, iy), (iw, ih) = self._fit_image_rect()
        side = max(dp(20), min(iw, ih) * 0.12)
        self._square_size = side
        self._square_x = ix + max(0, (iw - side) * 0.5)
        self._square_y = iy + max(0, (ih - side) * 0.5)
        self._refresh_canvas()

    def _clamp_square(self):
        ix, iy = self._img_pos
        iw, ih = self._img_size
        max_size = max(dp(12), min(iw, ih))
        self._square_size = max(dp(12), min(self._square_size, max_size))
        self._square_x = min(max(self._square_x, ix), ix + iw - self._square_size)
        self._square_y = min(max(self._square_y, iy), iy + ih - self._square_size)

    def _refresh_canvas(self, *_args):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._img_pos, self._img_size = self._fit_image_rect()
        self._img_rect.pos = self._img_pos
        self._img_rect.size = self._img_size
        self._clamp_square()
        self._grid_rect.rectangle = (self._square_x, self._square_y, self._square_size, self._square_size)
        hs = dp(12)
        self._handle.pos = (self._square_x + self._square_size - hs / 2.0, self._square_y + self._square_size - hs / 2.0)
        self._handle.size = (hs, hs)

    def get_cell_px(self):
        if self.texture is None:
            return 32
        disp_w = max(1.0, float(self._img_size[0]))
        tex_w = max(1.0, float(getattr(self.texture, "width", 1)))
        ratio = tex_w / disp_w
        return max(4, int(round(self._square_size * ratio)))

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        if getattr(touch, "is_mouse_scrolling", False):
            if touch.button == "scrolldown":
                self.change_zoom(-1)
                return True
            if touch.button == "scrollup":
                self.change_zoom(1)
                return True
        hs = dp(12)
        hx, hy = self._handle.pos
        if hx <= touch.x <= hx + hs and hy <= touch.y <= hy + hs:
            self._drag_mode = "resize"
            return True
        if self._square_x <= touch.x <= self._square_x + self._square_size and self._square_y <= touch.y <= self._square_y + self._square_size:
            self._drag_mode = "move"
            self._drag_offset = (touch.x - self._square_x, touch.y - self._square_y)
            return True
        return False

    def on_touch_move(self, touch):
        if not self._drag_mode:
            return False
        if self._drag_mode == "move":
            ox, oy = self._drag_offset
            self._square_x = touch.x - ox
            self._square_y = touch.y - oy
        elif self._drag_mode == "resize":
            new_size = max(touch.x - self._square_x, touch.y - self._square_y)
            self._square_size = max(dp(12), new_size)
        self._refresh_canvas()
        return True

    def on_touch_up(self, touch):
        if self._drag_mode:
            self._drag_mode = ""
            return True
        return False


class MapMakerScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self._side_tab_open = False
        self._top_tabs_open = False
        self._side_tab_rail_w = dp(42)
        self._side_tab_panel_w = dp(220)
        self._active_tab = "texturas"
        self._active_texture = ""
        self._texture_meta = {}
        self._loaded_textures = []
        self._texture_page = 0
        self._textures_per_page = 48
        self._texture_search = ""
        self._thumb_texture_cache = {}
        self._source_texture_cache = {}
        self._current_texturepack = ""
        self._loaded_map_filename = ""
        self._active_tool = "brush"
        self._history_action_open = False
        self._space_down = False
        self._ctrl_down = False
        self._paint_touch_uid = None
        self._wall_drag_mode = None
        self._wall_start_node = None
        self._hover_wall_node = None
        self._selection_start = None
        self._selection_rect = None
        self._active_overlay_anchor = None
        self._overlay_clipboard = None
        self._last_mouse_pos = None
        self._transform_overlay_anchor = None
        self._transform_handle = None
        self._transform_origin_bounds = None
        self._move_overlay_anchor = None
        self._map_ui_initialized = False
        self._texturepacks_dir = os.path.join("assets", "texturepacks")
        self._custom_textures_dir = os.path.join(self._texturepacks_dir, "custom")
        self._texturepacks_cache_dir = os.path.join("assets", "texturepacks_cache")
        self._maps_dir = os.path.join("saves", "maps")
        self._maps_export_dir = os.path.join("saves", "maps_exports")
        self._maps_autosave_dir = os.path.join("saves", "maps_autosave")
        self._prefs_path = os.path.join("saves", "ui_prefs.json")
        self._tool_buttons = {}
        self._tutorial_overlay = None
        self._tutorial_prompt_shown = False
        self._tutorial_running = False
        self._tutorial_index = 0
        self._tutorial_steps = []
        self._tutorial_pulse_event = None
        self._tutorial_pulse_phase = 0.0
        self._autosave_prompt_shown = False
        self._view_zoom = 1.0
        self.map_config = {
            "name": "Mapa nuevo",
            "cols": 32,
            "rows": 24,
            "cell_px": 32,
            "show_grid": True,
            "wall_mode": False,
            "fog_enabled": False,
            "texture_filter": "smooth",
        }
        self.map_tiles = []
        self.map_tile_rotations = []
        self.map_overlay_tiles = []
        self.map_overlay_rotations = []
        self.map_overlay_widths = []
        self.map_overlay_heights = []
        self.map_cell_widgets = []
        self.map_walls = set()
        self._undo_stack = []
        self._redo_stack = []
        self._dirty = False
        os.makedirs(self._texturepacks_dir, exist_ok=True)
        os.makedirs(self._custom_textures_dir, exist_ok=True)
        os.makedirs(self._texturepacks_cache_dir, exist_ok=True)
        os.makedirs(self._maps_dir, exist_ok=True)
        os.makedirs(self._maps_export_dir, exist_ok=True)
        os.makedirs(self._maps_autosave_dir, exist_ok=True)
        self.ui_prefs = self._load_ui_prefs()
        self.map_config["texture_filter"] = str(self.ui_prefs.get("map_texture_filter", self.map_config.get("texture_filter", "smooth")) or "smooth").strip().lower()
        self._recent_maps = list(self.ui_prefs.get("recent_maps", []))
        self._recent_textures = list(self.ui_prefs.get("recent_textures", []))
        self.export_config = dict(self.ui_prefs.get("map_export", {}))
        self.export_config.setdefault("with_grid", False)
        self.export_config.setdefault("width_px", 0)
        self.export_config.setdefault("height_px", 0)
        self._autosave_trigger = Clock.create_trigger(self._autosave_now, 2.0)
        self._bg_image_path = os.path.abspath(os.path.join("assets", "images", "mapmakerbg.png")).replace("\\", "/")
        self._overlay_image_path = os.path.abspath(os.path.join("assets", "images", "mapmakeroverlay.png")).replace("\\", "/")

        root = BoxLayout(
            orientation="vertical",
            spacing=dp(6),
            padding=(dp(52), dp(10), dp(10), dp(10)),
        )
        with root.canvas.before:
            Color(1, 1, 1, 1)
            self.bg = Rectangle(
                pos=root.pos,
                size=root.size,
                source=self._bg_image_path if os.path.exists(self._bg_image_path) else "",
            )
            Color(0, 0, 0, 0.18)
            self._bg_tint = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=self._update_root_bg, size=self._update_root_bg)
        self._main_root = root


        self.editor_row = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint=(1, 1))

        self.tools_panel = RoundedBlock(
            bg_color=(27 / 255, 28 / 255, 36 / 255, 1),
            orientation="vertical",
            size_hint=(None, 1),
            width=dp(56),
            spacing=dp(6),
            padding=dp(6),
        )
        with self.tools_panel.canvas.before:
            self.tools_panel._rf_shadow_color = Color(0, 0, 0, 0.18)
            self.tools_panel._rf_shadow = RoundedRectangle(pos=self.tools_panel.pos, size=self.tools_panel.size, radius=[14])
            self.tools_panel._rf_fill_color = Color(0.18, 0.10, 0.09, 0.96)
            self.tools_panel._rf_fill = RoundedRectangle(pos=self.tools_panel.pos, size=self.tools_panel.size, radius=[14])
        with self.tools_panel.canvas.after:
            self.tools_panel._rf_border_color = Color(0.90, 0.76, 0.62, 0.18)
            self.tools_panel._rf_border = Line(rounded_rectangle=(self.tools_panel.x, self.tools_panel.y, self.tools_panel.width, self.tools_panel.height, 14), width=1.1)
            self.tools_panel._rf_inner_color = Color(0.44, 0.30, 0.24, 0.24)
            self.tools_panel._rf_inner = Line(rounded_rectangle=(self.tools_panel.x + dp(4), self.tools_panel.y + dp(4), self.tools_panel.width - dp(8), self.tools_panel.height - dp(8), 12), width=0.9)
        self.tools_panel.bind(
            pos=lambda inst, _v: (
                setattr(inst._rf_shadow, "pos", (inst.x, inst.y - dp(2))),
                setattr(inst._rf_fill, "pos", inst.pos),
                setattr(inst._rf_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 14)),
                setattr(inst._rf_inner, "rounded_rectangle", (inst.x + dp(4), inst.y + dp(4), max(0, inst.width - dp(8)), max(0, inst.height - dp(8)), 12)),
            ),
            size=lambda inst, _v: (
                setattr(inst._rf_shadow, "size", (inst.width, inst.height + dp(2))),
                setattr(inst._rf_fill, "size", inst.size),
                setattr(inst._rf_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 14)),
                setattr(inst._rf_inner, "rounded_rectangle", (inst.x + dp(4), inst.y + dp(4), max(0, inst.width - dp(8)), max(0, inst.height - dp(8)), 12)),
            ),
        )
        self.btn_tool_brush = GoldButton(text="B", size_hint=(1, None), height=dp(42))
        self.btn_tool_eraser = GoldButton(text="E", size_hint=(1, None), height=dp(42))
        self.btn_tool_picker = GoldButton(text="I", size_hint=(1, None), height=dp(42))
        self.btn_tool_bucket = GoldButton(text="G", size_hint=(1, None), height=dp(42))
        self.btn_tool_select = GoldButton(text="S", size_hint=(1, None), height=dp(42))
        self.btn_clear_selection = GoldButton(text="Limpiar", size_hint=(1, None), height=dp(42))
        self.btn_tool_overlay_brush = GoldButton(text="O", size_hint=(1, None), height=dp(42))
        self.btn_copy_overlay = GoldButton(text="C", size_hint=(1, None), height=dp(42))
        self.btn_paste_overlay = GoldButton(text="V", size_hint=(1, None), height=dp(42))
        self.btn_tool_move = GoldButton(text="M", size_hint=(1, None), height=dp(42))
        self.btn_tool_transform = GoldButton(text="T", size_hint=(1, None), height=dp(42))
        self.btn_tool_rotate = GoldButton(text="R", size_hint=(1, None), height=dp(42))
        self.btn_tool_wall = GoldButton(text="W", size_hint=(1, None), height=dp(42))
        self.btn_tool_node_eraser = GoldButton(text="N", size_hint=(1, None), height=dp(42))
        self.btn_tool_brush.bind(on_release=lambda _x: self._set_tool("brush"))
        self.btn_tool_eraser.bind(on_release=lambda _x: self._set_tool("eraser"))
        self.btn_tool_picker.bind(on_release=lambda _x: self._set_tool("picker"))
        self.btn_tool_bucket.bind(on_release=lambda _x: self._set_tool("bucket"))
        self.btn_tool_select.bind(on_release=lambda _x: self._set_tool("select"))
        self.btn_clear_selection.bind(on_release=lambda _x: self._clear_selection())
        self.btn_tool_overlay_brush.bind(on_release=lambda _x: self._set_tool("overlay_brush"))
        self.btn_copy_overlay.bind(on_release=lambda _x: self._copy_active_overlay())
        self.btn_paste_overlay.bind(on_release=lambda _x: self._paste_overlay())
        self.btn_tool_move.bind(on_release=lambda _x: self._set_tool("move"))
        self.btn_tool_transform.bind(on_release=lambda _x: self._set_tool("transform"))
        self.btn_tool_rotate.bind(on_release=lambda _x: self._set_tool("rotate"))
        self.btn_tool_wall.bind(on_release=lambda _x: self._set_tool("walls"))
        self.btn_tool_node_eraser.bind(on_release=lambda _x: self._set_tool("node_eraser"))
        self._apply_tool_icon(self.btn_tool_brush, "brush.png", "B")
        self._apply_tool_icon(self.btn_tool_eraser, "eraser.png", "E")
        self._apply_tool_icon(self.btn_tool_picker, "lifter.png", "I")
        self._apply_tool_icon(self.btn_tool_bucket, "bucket.png", "G")
        self._apply_tool_icon(self.btn_tool_select, "lazo.png", "S")
        self._apply_tool_icon(self.btn_clear_selection, "lazoeraser.png", "Esc")
        self._apply_tool_icon(self.btn_copy_overlay, "copy.png", "C")
        self._apply_tool_icon(self.btn_paste_overlay, "paste.png", "V")
        self._set_tooltip_for_button(self.btn_tool_brush, "Pincel", "B", "Pinta las celdas con la textura cargada.")
        self._set_tooltip_for_button(self.btn_tool_eraser, "Borrador", "E", "Borra la textura base o la capa superior de la celda.")
        self._set_tooltip_for_button(self.btn_tool_picker, "Gotero", "I", "Copia la textura de una celda y la carga en el pincel.")
        self._set_tooltip_for_button(self.btn_tool_bucket, "Cubeta", "G", "Rellena una zona conectada de celdas iguales con la textura cargada.")
        self._set_tooltip_for_button(self.btn_tool_select, "Selección", "S", "Selecciona un área rectangular para limitar la edición.")
        self._set_tooltip_for_button(self.btn_tool_overlay_brush, "Pincel Overlay", "O", "Pinta una textura encima de la base para objetos o muebles.")
        self._set_tooltip_for_button(self.btn_copy_overlay, "Copiar mueble", "Ctrl+C", "Copia el mueble overlay seleccionado.")
        self._set_tooltip_for_button(self.btn_paste_overlay, "Pegar mueble", "Ctrl+V", "Pega el mueble copiado en otra zona del mapa.")
        self._set_tooltip_for_button(self.btn_tool_rotate, "Rotar", "R", "Rota 90° a la derecha la textura visible de la celda.")
        self._set_tooltip_for_button(self.btn_tool_wall, "Walls", "W", "Crea paredes entre nodos para bloquear visión y niebla.")
        self._set_tooltip_for_button(self.btn_tool_node_eraser, "Wall Eraser", "N", "Elimina una pared haciendo clic sobre su línea.")
        self._apply_tool_icon(self.btn_tool_overlay_brush, "brush2.png", "O")
        self._apply_tool_icon(self.btn_tool_rotate, "rotate.png", "R")
        self._apply_tool_icon(self.btn_tool_wall, "walls.png", "W")
        self._apply_tool_icon(self.btn_tool_node_eraser, "walleraser.png", "N")
        self.tools_panel.add_widget(self.btn_tool_brush)
        self.tools_panel.add_widget(self.btn_tool_eraser)
        self.tools_panel.add_widget(self.btn_tool_picker)
        self.tools_panel.add_widget(self.btn_tool_bucket)
        self.tools_panel.add_widget(self.btn_tool_select)
        self.tools_panel.add_widget(self.btn_clear_selection)
        self.tools_panel.add_widget(self.btn_tool_overlay_brush)
        self.tools_panel.add_widget(self.btn_copy_overlay)
        self.tools_panel.add_widget(self.btn_paste_overlay)
        self.tools_panel.add_widget(self.btn_tool_move)
        self.tools_panel.add_widget(self.btn_tool_transform)
        self.tools_panel.add_widget(self.btn_tool_rotate)
        self.tools_panel.add_widget(self.btn_tool_wall)
        self.tools_panel.add_widget(self.btn_tool_node_eraser)
        self.zoom_out_btn = GoldButton(text="-", size_hint=(1, None), height=dp(34))
        self.zoom_reset_btn = GoldButton(text="100%", size_hint=(1, None), height=dp(34))
        self.zoom_in_btn = GoldButton(text="+", size_hint=(1, None), height=dp(34))
        self.zoom_out_btn.bind(on_release=lambda _x: self._change_view_zoom(-0.1))
        self.zoom_reset_btn.bind(on_release=lambda _x: self._set_view_zoom(1.0))
        self.zoom_in_btn.bind(on_release=lambda _x: self._change_view_zoom(0.1))
        self.tools_panel.add_widget(self.zoom_out_btn)
        self.tools_panel.add_widget(self.zoom_reset_btn)
        self.tools_panel.add_widget(self.zoom_in_btn)
        self.layer_indicator = Label(
            text="Capa: Base",
            font_name="MonSemiBold",
            size_hint_y=None,
            height=dp(28),
            font_size=sp(11),
            color=(1, 1, 1, 0.88),
        )
        self.tools_panel.add_widget(self.layer_indicator)
        self.tools_panel.add_widget(Label(text=""))
        self.editor_row.add_widget(self.tools_panel)
        self._init_tool_button_visual(self.btn_tool_brush)
        self._init_tool_button_visual(self.btn_tool_eraser)
        self._init_tool_button_visual(self.btn_tool_picker)
        self._init_tool_button_visual(self.btn_tool_bucket)
        self._init_tool_button_visual(self.btn_tool_select)
        self._init_tool_button_visual(self.btn_clear_selection)
        self._style_aux_button(self.btn_clear_selection)
        self._init_tool_button_visual(self.btn_tool_overlay_brush)
        self._style_aux_button(self.btn_copy_overlay)
        self._style_aux_button(self.btn_paste_overlay)
        self._init_tool_button_visual(self.btn_tool_move)
        self._init_tool_button_visual(self.btn_tool_transform)
        self._init_tool_button_visual(self.btn_tool_rotate)
        self._init_tool_button_visual(self.btn_tool_wall)
        self._init_tool_button_visual(self.btn_tool_node_eraser)
        self._set_tooltip_for_button(self.zoom_out_btn, "Alejar", "Ctrl -", "Reduce el zoom de vista del lienzo sin cambiar el tamaño real del mapa.")
        self._set_tooltip_for_button(self.zoom_reset_btn, "Zoom 100%", "Ctrl 0", "Vuelve el lienzo al zoom normal.")
        self._set_tooltip_for_button(self.zoom_in_btn, "Acercar", "Ctrl +", "Aumenta el zoom de vista del lienzo sin cambiar el tamaño real del mapa.")
        self._update_zoom_label()

        self.map_panel = RoundedBlock(
            bg_color=(27 / 255, 28 / 255, 36 / 255, 1),
            orientation="vertical",
            size_hint=(1, 1),
            spacing=dp(6),
            padding=dp(4),
        )
        with self.map_panel.canvas.before:
            self.map_panel._rf_shadow_color = Color(0, 0, 0, 0.20)
            self.map_panel._rf_shadow = RoundedRectangle(pos=self.map_panel.pos, size=self.map_panel.size, radius=[18])
            self.map_panel._rf_fill_color = Color(0.12, 0.10, 0.11, 0.78)
            self.map_panel._rf_fill = RoundedRectangle(pos=self.map_panel.pos, size=self.map_panel.size, radius=[18])
        with self.map_panel.canvas.after:
            self.map_panel._rf_border_color = Color(0.90, 0.76, 0.62, 0.16)
            self.map_panel._rf_border = Line(rounded_rectangle=(self.map_panel.x, self.map_panel.y, self.map_panel.width, self.map_panel.height, 18), width=1.2)
            self.map_panel._rf_inner_color = Color(0.44, 0.30, 0.24, 0.26)
            self.map_panel._rf_inner = Line(rounded_rectangle=(self.map_panel.x + dp(4), self.map_panel.y + dp(4), self.map_panel.width - dp(8), self.map_panel.height - dp(8), 16), width=0.9)
        self.map_panel.bind(
            pos=lambda inst, _v: (
                setattr(inst._rf_shadow, "pos", (inst.x, inst.y - dp(2))),
                setattr(inst._rf_fill, "pos", inst.pos),
                setattr(inst._rf_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 18)),
                setattr(inst._rf_inner, "rounded_rectangle", (inst.x + dp(4), inst.y + dp(4), max(0, inst.width - dp(8)), max(0, inst.height - dp(8)), 16)),
            ),
            size=lambda inst, _v: (
                setattr(inst._rf_shadow, "size", (inst.width, inst.height + dp(2))),
                setattr(inst._rf_fill, "size", inst.size),
                setattr(inst._rf_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 18)),
                setattr(inst._rf_inner, "rounded_rectangle", (inst.x + dp(4), inst.y + dp(4), max(0, inst.width - dp(8)), max(0, inst.height - dp(8)), 16)),
            ),
        )
        self.map_scroll = EditorScrollView(self, size_hint=(1, 1), do_scroll_x=False, do_scroll_y=False)
        self.map_canvas = FloatLayout(size_hint=(None, None))
        self.map_scroll.add_widget(self.map_canvas)
        self.map_panel.add_widget(self.map_scroll)
        self.editor_row.add_widget(self.map_panel)
        root.add_widget(self.editor_row)

        self._main_stack = FloatLayout()
        self._main_stack.add_widget(root)
        self.add_widget(self._main_stack)
        self._build_tooltip()
        self._build_tutorial_overlay()
        self._build_top_tabs()
        self._build_side_tab()
        Window.bind(on_key_down=self._on_key_down, on_key_up=self._on_key_up, mouse_pos=self._on_mouse_pos)
        self._set_tool("brush")
        self._apply_map_config()

    def on_enter(self, *_args):
        if not self._map_ui_initialized:
            self._map_ui_initialized = True
            self._set_tab(self._active_tab)
        if not self.ui_prefs.get("map_maker_tutorial_prompted") and not self._tutorial_prompt_shown:
            self._tutorial_prompt_shown = True
            Clock.schedule_once(lambda *_: self._show_tutorial_prompt(), 0.2)
        if not self._autosave_prompt_shown:
            self._autosave_prompt_shown = True
            Clock.schedule_once(lambda *_: self._maybe_prompt_autosave_recovery(), 0.25)

    def _update_root_bg(self, *_args):
        self.bg.pos = self._main_root.pos
        self.bg.size = self._main_root.size
        self._bg_tint.pos = self._main_root.pos
        self._bg_tint.size = self._main_root.size

    def _build_top_tabs(self):
        self.tabs_bar = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(38),
            spacing=dp(6),
        )
        self.btn_tab_textures = GoldButton(text="Texturas", size_hint_x=None, width=dp(150), height=dp(36))
        self.btn_tab_config = GoldButton(text="Configuración", size_hint_x=None, width=dp(170), height=dp(36))
        self.btn_tab_textures.bind(on_release=lambda _x: self._set_tab("texturas"))
        self.btn_tab_config.bind(on_release=lambda _x: self._set_tab("configuracion"))
        self._style_panel_button(self.btn_tab_textures, fill=(0.30, 0.17, 0.14, 0.96), radius=dp(11))
        self._style_panel_button(self.btn_tab_config, fill=(0.30, 0.17, 0.14, 0.96), radius=dp(11))
        self.tabs_bar.add_widget(self.btn_tab_textures)
        self.tabs_bar.add_widget(self.btn_tab_config)
        self.tabs_bar.add_widget(Label(text=""))

        self._top_tabs_scrim = KivyButton(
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
        self._top_tabs_scrim.bind(on_release=lambda _x: self.close_top_tabs())
        self._main_stack.add_widget(self._top_tabs_scrim)

        self._top_tabs_panel = RoundedBlock(
            bg_color=(27 / 255, 28 / 255, 36 / 255, 0.98),
            orientation="vertical",
            spacing=dp(6),
            padding=dp(6),
            size_hint=(None, None),
            width=min(max(dp(380), self.width * 0.34), dp(520)),
            height=max(dp(360), self.height - dp(24)),
        )
        with self._top_tabs_panel.canvas.before:
            self._top_tabs_panel._rf_shadow_color = Color(0, 0, 0, 0.18)
            self._top_tabs_panel._rf_shadow = RoundedRectangle(pos=self._top_tabs_panel.pos, size=self._top_tabs_panel.size, radius=[14])
            self._top_tabs_panel._rf_fill_color = Color(0.16, 0.10, 0.09, 0.97)
            self._top_tabs_panel._rf_fill = RoundedRectangle(pos=self._top_tabs_panel.pos, size=self._top_tabs_panel.size, radius=[14])
        with self._top_tabs_panel.canvas.after:
            self._top_tabs_panel._rf_border_color = Color(0.90, 0.76, 0.62, 0.18)
            self._top_tabs_panel._rf_border = Line(rounded_rectangle=(self._top_tabs_panel.x, self._top_tabs_panel.y, self._top_tabs_panel.width, self._top_tabs_panel.height, 14), width=1.1)
        self._top_tabs_panel.bind(
            pos=lambda inst, _v: (
                setattr(inst._rf_shadow, "pos", (inst.x, inst.y - dp(2))),
                setattr(inst._rf_fill, "pos", inst.pos),
                setattr(inst._rf_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 14)),
            ),
            size=lambda inst, _v: (
                setattr(inst._rf_shadow, "size", (inst.width, inst.height + dp(2))),
                setattr(inst._rf_fill, "size", inst.size),
                setattr(inst._rf_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 14)),
            ),
        )
        self._top_tabs_panel.add_widget(self.tabs_bar)
        self.tab_content = BoxLayout(orientation="vertical", spacing=dp(6))
        self._top_tabs_panel.add_widget(self.tab_content)
        self._main_stack.add_widget(self._top_tabs_panel)

        self._top_tabs_handle = GoldButton(
            text="",
            size_hint=(None, None),
            size=(dp(46), dp(46)),
            font_size=sp(14),
        )
        self._apply_tool_icon(self._top_tabs_handle, "options.png", "Opciones")
        self._style_panel_button(self._top_tabs_handle, fill=(0.36, 0.18, 0.18, 0.96))
        self._top_tabs_handle.bind(on_release=lambda _x: self.toggle_top_tabs())
        self._main_stack.add_widget(self._top_tabs_handle)
        self.bind(size=lambda *_: self._update_top_tabs_geometry(), pos=lambda *_: self._update_top_tabs_geometry())
        self._update_top_tabs_geometry()

    def _tool_icon_path(self, filename):
        return os.path.abspath(os.path.join("assets", "images", filename)).replace("\\", "/")

    def _apply_tool_icon(self, button, filename, fallback_text):
        icon_path = self._tool_icon_path(filename)
        button.background_normal = ""
        button.background_down = ""
        button.background_disabled_normal = ""
        button.background_disabled_down = ""
        button.background_color = (1, 1, 1, 0)
        button.border = (0, 0, 0, 0)
        if os.path.exists(icon_path):
            button.text = ""
            if getattr(button, "_tool_icon_widget", None) is None:
                button._tool_icon_widget = Image(
                    source=icon_path,
                    allow_stretch=True,
                    keep_ratio=True,
                    size_hint=(None, None),
                    opacity=0.95,
                )
                button.add_widget(button._tool_icon_widget)
                button.bind(
                    pos=lambda inst, _v: self._update_tool_button_icon(inst),
                    size=lambda inst, _v: self._update_tool_button_icon(inst),
                )
            else:
                button._tool_icon_widget.source = icon_path
            self._update_tool_button_icon(button)
        else:
            button.text = fallback_text
            if getattr(button, "_tool_icon_widget", None) is not None:
                button.remove_widget(button._tool_icon_widget)
                button._tool_icon_widget = None
        button._fallback_text = fallback_text

    def _update_tool_button_icon(self, button):
        icon = getattr(button, "_tool_icon_widget", None)
        if not icon:
            return
        icon_size = min(button.width, button.height) * 0.58
        icon.size = (icon_size, icon_size)
        icon.pos = (
            button.x + (button.width - icon_size) / 2.0,
            button.y + (button.height - icon_size) / 2.0,
        )

    def _update_top_tabs_geometry(self):
        handle_x = self.width - self._top_tabs_handle.width - dp(10)
        handle_y = max(dp(60), self.height - self._top_tabs_handle.height - dp(10))
        self._top_tabs_handle.pos = (handle_x, handle_y)
        self._top_tabs_panel.width = min(max(dp(380), self.width * 0.34), dp(520))
        self._top_tabs_panel.height = max(dp(360), self.height - dp(80))
        open_x = self.width - self._top_tabs_panel.width - dp(10)
        closed_x = self.width + dp(8)
        panel_y = max(dp(10), handle_y - self._top_tabs_panel.height - dp(8))
        self._top_tabs_panel.pos = (open_x if self._top_tabs_open else closed_x, panel_y)
        if self._top_tabs_open:
            self._top_tabs_scrim.size = self.size
            self._top_tabs_scrim.pos = self.pos
            self._top_tabs_scrim.disabled = False
            self._top_tabs_scrim.opacity = 1
        else:
            self._top_tabs_scrim.size = (0, 0)
            self._top_tabs_scrim.pos = (-10000, -10000)
            self._top_tabs_scrim.disabled = True
            self._top_tabs_scrim.opacity = 0

    def _build_tooltip(self):
        self._tool_tooltip = Label(
            text="",
            font_name="MonSemiBold",
            font_size=sp(11),
            color=(1, 1, 1, 1),
            size_hint=(None, None),
            size=(0, 0),
            opacity=0,
            halign="left",
            valign="middle",
            text_size=(dp(220), None),
        )
        with self._tool_tooltip.canvas.before:
            Color(20 / 255, 21 / 255, 28 / 255, 0.96)
            self._tool_tooltip_rect = RoundedRectangle(
                pos=self._tool_tooltip.pos,
                size=self._tool_tooltip.size,
                radius=[8],
            )
        self._tool_tooltip.bind(pos=lambda inst, _: setattr(self._tool_tooltip_rect, "pos", inst.pos))
        self._tool_tooltip.bind(size=lambda inst, _: setattr(self._tool_tooltip_rect, "size", inst.size))
        self._main_stack.add_widget(self._tool_tooltip)

    def _set_tooltip_for_button(self, button, title, shortcut, description):
        button._tooltip_title = title
        button._tooltip_shortcut = shortcut
        button._tooltip_description = description
        self._tool_buttons[button] = True

    def _show_tooltip_for_button(self, button, pos):
        tooltip = getattr(self, "_tool_tooltip", None)
        if not tooltip:
            return
        title = getattr(button, "_tooltip_title", "") or "Herramienta"
        shortcut = getattr(button, "_tooltip_shortcut", "")
        description = getattr(button, "_tooltip_description", "")
        tooltip.text = f"{title} <{shortcut}>\n{description}"
        tooltip.text_size = (dp(220), None)
        tooltip.texture_update()
        tooltip.size = (
            min(max(tooltip.texture_size[0] + dp(18), dp(160)), dp(250)),
            tooltip.texture_size[1] + dp(14),
        )
        px, py = pos
        tooltip.pos = (
            min(px + dp(14), Window.width - tooltip.width - dp(8)),
            min(py + dp(14), Window.height - tooltip.height - dp(8)),
        )
        tooltip.opacity = 1

    def _hide_tooltip(self):
        tooltip = getattr(self, "_tool_tooltip", None)
        if tooltip:
            tooltip.opacity = 0

    def _load_ui_prefs(self):
        try:
            if os.path.isfile(self._prefs_path):
                with open(self._prefs_path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                    if isinstance(data, dict):
                        return data
        except Exception:
            pass
        return {}

    def _save_ui_prefs(self):
        try:
            with open(self._prefs_path, "w", encoding="utf-8") as fh:
                json.dump(self.ui_prefs, fh, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _mark_dirty(self):
        self._dirty = True
        if self._autosave_trigger is not None:
            self._autosave_trigger.cancel()
            self._autosave_trigger()

    def _autosave_target(self):
        base = os.path.splitext(self._loaded_map_filename)[0] if self._loaded_map_filename else self._get_map_base_name()
        return os.path.join(self._maps_autosave_dir, f"{self._sanitize_filename(base)}_autosave.json")

    def _autosave_now(self, *_args):
        if not self._dirty:
            return
        try:
            with open(self._autosave_target(), "w", encoding="utf-8") as fh:
                json.dump(self._serialize_map_state(), fh, ensure_ascii=False, indent=2)
            self._dirty = False
        except Exception:
            pass

    def _maybe_prompt_autosave_recovery(self):
        autosave_path = self._autosave_target()
        if not os.path.isfile(autosave_path):
            return
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        content.add_widget(Label(text="Se encontró un autosave. ¿Quieres recuperarlo?", font_name="MonSemiBold"))
        buttons = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        btn_yes = GoldButton(text="Sí")
        btn_no = GoldButton(text="No")
        buttons.add_widget(btn_yes)
        buttons.add_widget(btn_no)
        content.add_widget(buttons)
        popup = Popup(title="Recuperar autosave", content=content, size_hint=(None, None), size=(dp(360), dp(170)))

        def _load(*_args):
            try:
                with open(autosave_path, "r", encoding="utf-8") as fh:
                    payload = json.load(fh)
                self._apply_loaded_map(payload)
                self._loaded_map_filename = ""
            except Exception as exc:
                self._show_info_popup("Error", f"No se pudo recuperar el autosave.\n{exc}")
            popup.dismiss()

        def _dismiss(*_args):
            popup.dismiss()

        btn_yes.bind(on_release=_load)
        btn_no.bind(on_release=_dismiss)
        popup.open()

    def _push_recent_item(self, key, value, limit=10):
        if not value:
            return
        items = [item for item in self.ui_prefs.get(key, []) if item != value]
        items.insert(0, value)
        self.ui_prefs[key] = items[:limit]
        self._save_ui_prefs()

    def _record_recent_map(self, filename):
        if not filename:
            return
        self._push_recent_item("recent_maps", filename, limit=8)
        self._recent_maps = list(self.ui_prefs.get("recent_maps", []))
        self._refresh_recent_maps_ui()

    def _record_recent_texture(self, texture_path):
        if not texture_path:
            return
        self._push_recent_item("recent_textures", texture_path, limit=12)
        self._recent_textures = list(self.ui_prefs.get("recent_textures", []))
        if self._active_tab == "texturas" and hasattr(self, "recent_texture_strip"):
            self._render_recent_textures()

    def _cell_in_selection(self, row, col):
        if not self._selection_rect:
            return True
        r1, c1, r2, c2 = self._selection_rect
        return r1 <= row <= r2 and c1 <= col <= c2

    def _clear_selection(self):
        self._selection_start = None
        self._selection_rect = None
        self._refresh_wall_overlay()

    def _build_tutorial_overlay(self):
        self._tutorial_overlay = FloatLayout(size_hint=(1, 1), opacity=0, disabled=True)
        with self._tutorial_overlay.canvas.before:
            Color(0, 0, 0, 0.55)
            self._tutorial_dim = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=lambda *_: self._refresh_tutorial_overlay(), size=lambda *_: self._refresh_tutorial_overlay())
        self._tutorial_overlay.bind(pos=lambda *_: self._refresh_tutorial_overlay(), size=lambda *_: self._refresh_tutorial_overlay())

        self._tutorial_card = BoxLayout(
            orientation="vertical",
            spacing=dp(8),
            padding=dp(10),
            size_hint=(None, None),
            size=(dp(320), dp(170)),
        )
        with self._tutorial_card.canvas.before:
            Color(20 / 255, 21 / 255, 28 / 255, 0.98)
            self._tutorial_card_bg = RoundedRectangle(pos=self._tutorial_card.pos, size=self._tutorial_card.size, radius=[10])
        self._tutorial_card.bind(pos=lambda inst, _: setattr(self._tutorial_card_bg, "pos", inst.pos))
        self._tutorial_card.bind(size=lambda inst, _: setattr(self._tutorial_card_bg, "size", inst.size))

        self._tutorial_title = Label(
            text="Tutorial",
            font_name="MonBold",
            font_size=sp(16),
            size_hint_y=None,
            height=dp(24),
            color=(1, 1, 1, 1),
        )
        self._tutorial_text = Label(
            text="",
            font_name="MonSemiBold",
            font_size=sp(12),
            color=(1, 1, 1, 0.92),
            halign="left",
            valign="top",
        )
        self._tutorial_text.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        btn_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        self._tutorial_prev = GoldButton(text="Anterior")
        self._tutorial_next = GoldButton(text="Siguiente")
        self._tutorial_skip = GoldButton(text="Omitir")
        self._tutorial_prev.bind(on_release=lambda *_: self._step_tutorial(-1))
        self._tutorial_next.bind(on_release=lambda *_: self._step_tutorial(1))
        self._tutorial_skip.bind(on_release=lambda *_: self._close_tutorial())
        btn_row.add_widget(self._tutorial_prev)
        btn_row.add_widget(self._tutorial_next)
        btn_row.add_widget(self._tutorial_skip)
        self._tutorial_card.add_widget(self._tutorial_title)
        self._tutorial_card.add_widget(self._tutorial_text)
        self._tutorial_card.add_widget(btn_row)
        self._tutorial_overlay.add_widget(self._tutorial_card)

        self._tutorial_highlight = Widget()
        with self._tutorial_highlight.canvas:
            self._tutorial_highlight_fill_color = Color(1, 1, 1, 0.10)
            self._tutorial_highlight_fill = RoundedRectangle(pos=(0, 0), size=(0, 0), radius=[10])
            self._tutorial_highlight_color = Color(0.95, 0.78, 0.22, 1)
            self._tutorial_highlight_line = Line(rectangle=(0, 0, 0, 0), width=dp(2.2), rounded_rectangle=(0, 0, 0, 0, 10))
        self._tutorial_overlay.add_widget(self._tutorial_highlight)

        self._tutorial_steps = [
            {
                "title": "Texturas",
                "message": "Primero carga o selecciona tus texturas.",
                "prepare": lambda: (self.close_side_tab(), self.open_top_tabs(), self._set_tab("texturas")),
                "target": lambda: self.btn_tab_textures,
            },
            {
                "title": "Configuración",
                "message": "Después define el tamaño del mapa en celdas y pulsa Aplicar.",
                "prepare": lambda: (self.close_side_tab(), self.open_top_tabs(), self._set_tab("configuracion")),
                "target": lambda: self.btn_tab_config,
            },
            {
                "title": "Herramientas",
                "message": "Aquí eliges cómo editar: pincel, borrador, cubeta, walls y más.",
                "prepare": lambda: (self.close_side_tab(), self.close_top_tabs()),
                "target": lambda: self.tools_panel,
                "card_side": "right",
            },
            {
                "title": "Lienzo",
                "message": "Este es el mapa. Aquí pintas, rellenas y colocas paredes sobre la cuadrícula.",
                "prepare": lambda: (self.close_side_tab(), self.close_top_tabs()),
                "target": lambda: self.map_panel,
            },
            {
                "title": "Guardar y Exportar",
                "message": "Cuando termines, guarda el proyecto para seguir editándolo o exporta PNG para usarlo en partida.",
                "prepare": lambda: (self.open_side_tab(),),
                "target": lambda: self.btn_save,
            },
        ]

    def _show_tutorial_prompt(self):
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        content.add_widget(Label(text="¿Ver tutorial?", font_name="MonBold"))
        buttons = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        btn_yes = GoldButton(text="Sí")
        btn_no = GoldButton(text="No")
        buttons.add_widget(btn_yes)
        buttons.add_widget(btn_no)
        content.add_widget(buttons)
        popup = Popup(title="Map Maker", content=content, size_hint=(None, None), size=(dp(300), dp(160)))

        def _accept(*_args):
            self.ui_prefs["map_maker_tutorial_prompted"] = True
            self._save_ui_prefs()
            popup.dismiss()
            Clock.schedule_once(lambda *_: self.start_tutorial(), 0.05)

        def _decline(*_args):
            self.ui_prefs["map_maker_tutorial_prompted"] = True
            self._save_ui_prefs()
            popup.dismiss()

        btn_yes.bind(on_release=_accept)
        btn_no.bind(on_release=_decline)
        popup.open()

    def _bring_tutorial_to_front(self):
        if not getattr(self, "_tutorial_overlay", None):
            return
        if self._tutorial_overlay.parent is self._main_stack:
            self._main_stack.remove_widget(self._tutorial_overlay)
        self._main_stack.add_widget(self._tutorial_overlay)

    def start_tutorial(self):
        self._tutorial_running = True
        self._tutorial_index = 0
        self._bring_tutorial_to_front()
        self._tutorial_overlay.disabled = False
        self._tutorial_overlay.opacity = 1
        self._start_tutorial_pulse()
        self._show_tutorial_step()

    def _close_tutorial(self):
        self._tutorial_running = False
        self._tutorial_overlay.disabled = True
        self._tutorial_overlay.opacity = 0
        self._tutorial_highlight_fill.pos = (-10000, -10000)
        self._tutorial_highlight_fill.size = (0, 0)
        self._tutorial_highlight_line.rounded_rectangle = (0, 0, 0, 0, 10)
        if self._tutorial_overlay.parent is self._main_stack:
            self._main_stack.remove_widget(self._tutorial_overlay)
        self._stop_tutorial_pulse()
        self.close_top_tabs()
        self.close_side_tab()

    def _step_tutorial(self, delta):
        if not self._tutorial_running:
            return
        self._tutorial_index += delta
        if self._tutorial_index < 0:
            self._tutorial_index = 0
        if self._tutorial_index >= len(self._tutorial_steps):
            self._close_tutorial()
            return
        self._show_tutorial_step()

    def _show_tutorial_step(self):
        if not self._tutorial_steps:
            return
        self._bring_tutorial_to_front()
        step = self._tutorial_steps[self._tutorial_index]
        prepare = step.get("prepare")
        if callable(prepare):
            prepare()
        self._tutorial_title.text = step.get("title", "Tutorial")
        self._tutorial_text.text = step.get("message", "")
        self._tutorial_prev.disabled = self._tutorial_index == 0
        self._tutorial_next.text = "Finalizar" if self._tutorial_index == len(self._tutorial_steps) - 1 else "Siguiente"
        Clock.schedule_once(lambda *_: self._refresh_tutorial_overlay(), 0)

    def _refresh_tutorial_overlay(self, *_args):
        if not getattr(self, "_tutorial_overlay", None):
            return
        self._tutorial_dim.pos = self.pos
        self._tutorial_dim.size = self.size
        if not self._tutorial_running:
            return
        step = self._tutorial_steps[self._tutorial_index]
        target_fn = step.get("target")
        target = target_fn() if callable(target_fn) else None
        if not target or not target.get_root_window():
            return
        wx, wy = target.to_window(*target.pos)
        local_x, local_y = self._main_stack.to_widget(wx, wy, relative=True)
        pad = dp(6)
        rect_x = local_x - pad
        rect_y = local_y - pad
        rect_w = target.width + pad * 2
        rect_h = target.height + pad * 2
        self._tutorial_highlight_fill.pos = (rect_x, rect_y)
        self._tutorial_highlight_fill.size = (rect_w, rect_h)
        self._tutorial_highlight_line.rounded_rectangle = (rect_x, rect_y, rect_w, rect_h, dp(10))

        card_w, card_h = self._tutorial_card.size
        card_side = step.get("card_side", "")
        if card_side == "right":
            card_x = min(rect_x + rect_w + dp(16), self.width - card_w - dp(10))
        else:
            card_x = min(max(rect_x, dp(70)), self.width - card_w - dp(10))
        if rect_y > self.height * 0.45 and card_side != "right":
            card_y = max(dp(12), rect_y - card_h - dp(10))
        else:
            card_y = min(self.height - card_h - dp(10), rect_y + rect_h + dp(10))
        self._tutorial_card.pos = (card_x, card_y)

    def _start_tutorial_pulse(self):
        self._stop_tutorial_pulse()
        self._tutorial_pulse_phase = 0.0
        self._tutorial_pulse_event = Clock.schedule_interval(self._tick_tutorial_pulse, 1 / 30.0)

    def _stop_tutorial_pulse(self):
        if self._tutorial_pulse_event is not None:
            self._tutorial_pulse_event.cancel()
            self._tutorial_pulse_event = None
        if hasattr(self, "_tutorial_highlight_color"):
            self._tutorial_highlight_color.rgba = (0.95, 0.78, 0.22, 1)
        if hasattr(self, "_tutorial_highlight_fill_color"):
            self._tutorial_highlight_fill_color.rgba = (1, 1, 1, 0.10)
        if hasattr(self, "_tutorial_highlight_line"):
            self._tutorial_highlight_line.width = dp(2.2)

    def _tick_tutorial_pulse(self, dt):
        if not self._tutorial_running:
            return False
        self._tutorial_pulse_phase += dt * 4.2
        pulse = (math.sin(self._tutorial_pulse_phase) + 1.0) * 0.5
        alpha = 0.78 + pulse * 0.22
        width = dp(2.2 + pulse * 1.8)
        fill_alpha = 0.10 + pulse * 0.08
        self._tutorial_highlight_color.rgba = (0.95, 0.78, 0.22, alpha)
        self._tutorial_highlight_fill_color.rgba = (1, 1, 1, fill_alpha)
        self._tutorial_highlight_line.width = width
        return True

    def toggle_top_tabs(self):
        if self._top_tabs_open:
            self.close_top_tabs()
        else:
            self.open_top_tabs()

    def open_top_tabs(self):
        self._top_tabs_open = True
        self._update_top_tabs_geometry()

    def close_top_tabs(self):
        self._top_tabs_open = False
        self._update_top_tabs_geometry()

    def _set_tab(self, name):
        self._active_tab = name
        self.btn_tab_textures.text = "Texturas ▼" if name == "texturas" else "Texturas"
        self.btn_tab_config.text = "Configuración ▼" if name == "configuracion" else "Configuración"
        self.btn_tab_textures._panel_selected = name == "texturas"
        self.btn_tab_config._panel_selected = name == "configuracion"
        self._refresh_panel_button_visual(self.btn_tab_textures)
        self._refresh_panel_button_visual(self.btn_tab_config)
        self._render_active_tab()


    def _set_tool(self, tool_name):
        if tool_name == "select" and self._active_tool == "select" and self._selection_rect is not None:
            self._clear_selection()
        self._active_tool = tool_name
        self.btn_tool_brush.text = ""
        self.btn_tool_eraser.text = ""
        self.btn_tool_picker.text = ""
        self.btn_tool_bucket.text = ""
        self.btn_tool_select.text = ""
        self.btn_tool_overlay_brush.text = ""
        self.btn_tool_move.text = "M"
        self.btn_tool_transform.text = "T"
        self.btn_tool_rotate.text = ""
        self.btn_tool_wall.text = ""
        self.btn_tool_node_eraser.text = ""
        self._set_tool_button_state(self.btn_tool_brush, tool_name == "brush")
        self._set_tool_button_state(self.btn_tool_eraser, tool_name == "eraser")
        self._set_tool_button_state(self.btn_tool_picker, tool_name == "picker")
        self._set_tool_button_state(self.btn_tool_bucket, tool_name == "bucket")
        self._set_tool_button_state(self.btn_tool_select, tool_name == "select")
        self._set_tool_button_state(self.btn_tool_overlay_brush, tool_name == "overlay_brush")
        self._set_tool_button_state(self.btn_tool_move, tool_name == "move")
        self._set_tool_button_state(self.btn_tool_transform, tool_name == "transform")
        self._set_tool_button_state(self.btn_tool_rotate, tool_name == "rotate")
        self._set_tool_button_state(self.btn_tool_wall, tool_name == "walls")
        self._set_tool_button_state(self.btn_tool_node_eraser, tool_name == "node_eraser")
        self._wall_start_node = None
        self._hover_wall_node = None
        self._transform_handle = None
        self._transform_origin_bounds = None
        if hasattr(self, "layer_indicator"):
            if tool_name in ("overlay_brush", "move"):
                self.layer_indicator.text = "Capa: Overlay"
            elif tool_name in ("brush", "picker", "eraser", "rotate", "bucket", "select", "transform"):
                self.layer_indicator.text = "Capa: Base/Auto"
            else:
                self.layer_indicator.text = "Capa: N/A"
        self._move_overlay_anchor = None
        self._refresh_wall_overlay()

    def _init_tool_button_visual(self, button):
        with button.canvas.before:
            button._tool_shadow_color = Color(0, 0, 0, 0.18)
            button._tool_shadow = RoundedRectangle(pos=button.pos, size=button.size, radius=[12])
            button._tool_fill_color = Color(0.36, 0.15, 0.16, 0.96)
            button._tool_fill = RoundedRectangle(pos=button.pos, size=button.size, radius=[12])
            button._tool_inner_color = Color(0.60, 0.26, 0.20, 0.20)
            button._tool_inner = RoundedRectangle(
                pos=(button.x + dp(2), button.y + dp(2)),
                size=(max(0, button.width - dp(4)), max(0, button.height - dp(4))),
                radius=[10],
            )
        with button.canvas.after:
            button._tool_border_color = Color(0.95, 0.80, 0.70, 0.22)
            button._tool_border = Line(rounded_rectangle=(button.x, button.y, button.width, button.height, 12), width=1.0)
            button._tool_inner_border_color = Color(0.58, 0.32, 0.24, 0.35)
            button._tool_inner_border = Line(rounded_rectangle=(button.x + dp(2), button.y + dp(2), button.width - dp(4), button.height - dp(4), 10), width=0.9)
            button._tool_top_color = Color(0.98, 0.92, 0.84, 0.08)
            button._tool_top = Line(points=[button.x + dp(6), button.y + button.height - dp(6), button.x + button.width - dp(6), button.y + button.height - dp(6)], width=1.0)
            button._tool_bottom_color = Color(0, 0, 0, 0.12)
            button._tool_bottom = Line(points=[button.x + dp(7), button.y + dp(5), button.x + button.width - dp(7), button.y + dp(5)], width=1.0)
            button._active_color = Color(0.95, 0.78, 0.22, 0)
            button._active_rect = RoundedRectangle(pos=button.pos, size=button.size, radius=[12])
        button.bind(
            pos=lambda inst, _v: (
                setattr(inst._tool_shadow, "pos", (inst.x, inst.y - dp(2))),
                setattr(inst._tool_fill, "pos", inst.pos),
                setattr(inst._tool_inner, "pos", (inst.x + dp(2), inst.y + dp(2))),
                setattr(inst._tool_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 12)),
                setattr(inst._tool_inner_border, "rounded_rectangle", (inst.x + dp(2), inst.y + dp(2), max(0, inst.width - dp(4)), max(0, inst.height - dp(4)), 10)),
                setattr(inst._tool_top, "points", [inst.x + dp(6), inst.y + inst.height - dp(6), inst.x + inst.width - dp(6), inst.y + inst.height - dp(6)]),
                setattr(inst._tool_bottom, "points", [inst.x + dp(7), inst.y + dp(5), inst.x + inst.width - dp(7), inst.y + dp(5)]),
                setattr(inst._active_rect, "pos", inst.pos),
                self._update_tool_button_icon(inst),
            ),
            size=lambda inst, _v: (
                setattr(inst._tool_shadow, "size", (inst.width, inst.height + dp(2))),
                setattr(inst._tool_fill, "size", inst.size),
                setattr(inst._tool_inner, "size", (max(0, inst.width - dp(4)), max(0, inst.height - dp(4)))),
                setattr(inst._tool_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 12)),
                setattr(inst._tool_inner_border, "rounded_rectangle", (inst.x + dp(2), inst.y + dp(2), max(0, inst.width - dp(4)), max(0, inst.height - dp(4)), 10)),
                setattr(inst._tool_top, "points", [inst.x + dp(6), inst.y + inst.height - dp(6), inst.x + inst.width - dp(6), inst.y + inst.height - dp(6)]),
                setattr(inst._tool_bottom, "points", [inst.x + dp(7), inst.y + dp(5), inst.x + inst.width - dp(7), inst.y + dp(5)]),
                setattr(inst._active_rect, "size", inst.size),
                self._update_tool_button_icon(inst),
            ),
        )
        button.bind(state=lambda inst, _v: self._refresh_tool_button_visual(inst))
        button._is_selected_tool = False
        self._refresh_tool_button_visual(button)

    def _set_tool_button_state(self, button, is_active):
        button._is_selected_tool = bool(is_active)
        self._refresh_tool_button_visual(button)

    def _refresh_tool_button_visual(self, button):
        is_active = bool(getattr(button, "_is_selected_tool", False))
        is_pressed = getattr(button, "state", "normal") == "down"
        if hasattr(button, "_active_color"):
            button._active_color.rgba = (1.0, 0.82, 0.26, 0.24 if is_active else 0)
        if hasattr(button, "_tool_fill_color"):
            if is_pressed:
                button._tool_fill_color.rgba = (0.28, 0.12, 0.13, 0.98)
            elif is_active:
                button._tool_fill_color.rgba = (0.49, 0.21, 0.18, 0.98)
            else:
                button._tool_fill_color.rgba = (0.36, 0.15, 0.16, 0.96)
        if hasattr(button, "_tool_inner_color"):
            button._tool_inner_color.rgba = (0.86, 0.42, 0.26, 0.18 if is_active else 0.12)
        if hasattr(button, "_tool_shadow_color"):
            button._tool_shadow_color.rgba = (0, 0, 0, 0.10 if is_pressed else 0.18)
        if hasattr(button, "_tool_shadow"):
            button._tool_shadow.pos = (button.x, button.y - (dp(1) if is_pressed else dp(2)))
        if hasattr(button, "_tool_top_color"):
            button._tool_top_color.rgba = (0.98, 0.92, 0.84, 0.03 if is_pressed else 0.08)
        if hasattr(button, "_tool_bottom_color"):
            button._tool_bottom_color.rgba = (0, 0, 0, 0.08 if is_pressed else 0.12)
        button.color = (1, 0.98, 0.92, 1) if (is_active or is_pressed) else (0.92, 0.88, 0.82, 1)
        icon = getattr(button, "_tool_icon_widget", None)
        if icon is not None:
            icon.opacity = 1.0 if (is_active or is_pressed) else 0.92

    def _style_aux_button(self, button):
        with button.canvas.before:
            button._aux_bg_color = Color(0.36, 0.14, 0.14, 0.94)
            button._aux_bg_rect = RoundedRectangle(pos=button.pos, size=button.size, radius=[12])
        with button.canvas.after:
            button._aux_border_color = Color(0.98, 0.72, 0.70, 0.9)
            button._aux_border_rect = Line(rounded_rectangle=(button.x, button.y, button.width, button.height, 12), width=dp(1.5))
        button.bind(
            pos=lambda inst, _v: (setattr(inst._aux_bg_rect, "pos", inst.pos), setattr(inst._aux_border_rect, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 12))),
            size=lambda inst, _v: (setattr(inst._aux_bg_rect, "size", inst.size), setattr(inst._aux_border_rect, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 12))),
        )

    def _style_panel_button(self, button, fill=(0.28, 0.17, 0.14, 0.94), radius=dp(12)):
        with button.canvas.before:
            button._panel_shadow_color = Color(0, 0, 0, 0.18)
            button._panel_shadow = RoundedRectangle(pos=button.pos, size=button.size, radius=[radius])
            button._panel_fill_color = Color(*fill)
            button._panel_fill = RoundedRectangle(pos=button.pos, size=button.size, radius=[radius])
        with button.canvas.after:
            button._panel_border_color = Color(0.95, 0.80, 0.70, 0.16)
            button._panel_border = Line(rounded_rectangle=(button.x, button.y, button.width, button.height, radius), width=1.0)
            button._panel_top_color = Color(0.98, 0.92, 0.84, 0.05)
            button._panel_top = Line(points=[button.x + dp(8), button.y + button.height - dp(6), button.x + button.width - dp(8), button.y + button.height - dp(6)], width=1.0)
        button.color = (0.98, 0.93, 0.86, 1)
        button.bind(
            pos=lambda inst, _v: (
                setattr(inst._panel_shadow, "pos", (inst.x, inst.y - dp(2))),
                setattr(inst._panel_fill, "pos", inst.pos),
                setattr(inst._panel_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, radius)),
                setattr(inst._panel_top, "points", [inst.x + dp(8), inst.y + inst.height - dp(6), inst.x + inst.width - dp(8), inst.y + inst.height - dp(6)]),
            ),
            size=lambda inst, _v: (
                setattr(inst._panel_shadow, "size", (inst.width, inst.height + dp(2))),
                setattr(inst._panel_fill, "size", inst.size),
                setattr(inst._panel_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, radius)),
                setattr(inst._panel_top, "points", [inst.x + dp(8), inst.y + inst.height - dp(6), inst.x + inst.width - dp(8), inst.y + inst.height - dp(6)]),
            ),
        )
        button._panel_base_fill = fill
        button.bind(state=lambda inst, _v: self._refresh_panel_button_visual(inst))
        self._refresh_panel_button_visual(button)

    def _refresh_panel_button_visual(self, button):
        fill = getattr(button, "_panel_base_fill", (0.28, 0.17, 0.14, 0.94))
        is_pressed = getattr(button, "state", "normal") == "down"
        is_active = bool(getattr(button, "_panel_selected", False))
        if hasattr(button, "_panel_fill_color"):
            if is_pressed:
                button._panel_fill_color.rgba = (
                    max(0, fill[0] - 0.05),
                    max(0, fill[1] - 0.04),
                    max(0, fill[2] - 0.04),
                    min(1, fill[3] if len(fill) > 3 else 0.98),
                )
            elif is_active:
                button._panel_fill_color.rgba = (0.48, 0.25, 0.18, 0.98)
            else:
                button._panel_fill_color.rgba = fill
        if hasattr(button, "_panel_shadow_color"):
            button._panel_shadow_color.rgba = (0, 0, 0, 0.10 if is_pressed else 0.18)
        if hasattr(button, "_panel_shadow"):
            button._panel_shadow.pos = (button.x, button.y - (dp(1) if is_pressed else dp(2)))
        if hasattr(button, "_panel_top_color"):
            button._panel_top_color.rgba = (0.98, 0.92, 0.84, 0.03 if is_pressed else 0.05)
        button.color = (1, 0.97, 0.92, 1) if (is_active or is_pressed) else (0.98, 0.93, 0.86, 1)

    def _style_form_input(self, text_input, radius=dp(10)):
        text_input.background_normal = ""
        text_input.background_active = ""
        text_input.background_color = (0.22, 0.15, 0.13, 0.96)
        text_input.foreground_color = (1, 0.98, 0.94, 1)
        text_input.cursor_color = (1, 0.94, 0.82, 1)
        text_input.hint_text_color = (0.84, 0.76, 0.70, 0.90)
        text_input.padding = [dp(10), dp(10), dp(10), dp(10)]
        text_input.border = (12, 12, 12, 12)
        text_input.bind(focus=lambda inst, value: self._set_form_input_focus(inst, value))

    def _set_form_input_focus(self, text_input, focused):
        text_input.background_color = (0.26, 0.17, 0.14, 0.98) if focused else (0.22, 0.15, 0.13, 0.96)

    def _render_active_tab(self):
        self.tab_content.clear_widgets()
        if self._active_tab == "texturas":
            self._render_textures_tab()
        elif self._active_tab == "configuracion":
            self._render_config_tab()

    def _update_map_preview_text(self):
        pass

    def _is_space_pressed(self):
        try:
            return bool(ctypes.windll.user32.GetAsyncKeyState(0x20) & 0x8000)
        except Exception:
            return bool(self._space_down)

    def _sync_scroll_lock(self):
        self._space_down = self._is_space_pressed()
        enabled = bool(self._space_down)
        self.map_scroll.do_scroll_x = enabled
        self.map_scroll.do_scroll_y = enabled

    def _snapshot_map_state(self):
        self._sanitize_wall_segments()
        return {
            "config": dict(self.map_config),
            "tiles": [list(row) for row in self.map_tiles],
            "tile_rotations": [list(row) for row in self.map_tile_rotations],
            "overlay_tiles": [list(row) for row in self.map_overlay_tiles],
            "overlay_rotations": [list(row) for row in self.map_overlay_rotations],
            "overlay_widths": [list(row) for row in self.map_overlay_widths],
            "overlay_heights": [list(row) for row in self.map_overlay_heights],
            "walls": [[list(seg[0]), list(seg[1])] for seg in sorted(self.map_walls)],
            "texturepack": self._current_texturepack,
            "active_texture": self._active_texture,
            "loaded_map_filename": self._loaded_map_filename,
        }

    def _restore_snapshot(self, snapshot):
        if not snapshot:
            return
        self.map_config.update(dict(snapshot.get("config") or {}))
        if hasattr(self, "map_name_input"):
            self.map_name_input.text = str(self.map_config.get("name", ""))
        if hasattr(self, "cols_input"):
            self.cols_input.text = str(self.map_config.get("cols", 1))
        if hasattr(self, "rows_input"):
            self.rows_input.text = str(self.map_config.get("rows", 1))
        if hasattr(self, "cell_input"):
            self.cell_input.text = str(self.map_config.get("cell_px", 32))
        pack_name = snapshot.get("texturepack", "") or ""
        if pack_name != self._current_texturepack:
            self._set_current_texturepack(pack_name)
        self._apply_map_config()
        tiles = snapshot.get("tiles") or []
        tile_rotations = snapshot.get("tile_rotations") or []
        overlays = snapshot.get("overlay_tiles") or []
        overlay_rotations = snapshot.get("overlay_rotations") or []
        overlay_widths = snapshot.get("overlay_widths") or []
        overlay_heights = snapshot.get("overlay_heights") or []
        for r in range(min(len(tiles), len(self.map_tiles))):
            for c in range(min(len(tiles[r]), len(self.map_tiles[r]))):
                self.map_tiles[r][c] = tiles[r][c]
        for r in range(min(len(tile_rotations), len(self.map_tile_rotations))):
            for c in range(min(len(tile_rotations[r]), len(self.map_tile_rotations[r]))):
                self.map_tile_rotations[r][c] = int(tile_rotations[r][c] or 0) % 4
        for r in range(min(len(overlays), len(self.map_overlay_tiles))):
            for c in range(min(len(overlays[r]), len(self.map_overlay_tiles[r]))):
                self.map_overlay_tiles[r][c] = overlays[r][c]
        for r in range(min(len(overlay_rotations), len(self.map_overlay_rotations))):
            for c in range(min(len(overlay_rotations[r]), len(self.map_overlay_rotations[r]))):
                self.map_overlay_rotations[r][c] = int(overlay_rotations[r][c] or 0) % 4
        for r in range(min(len(overlay_widths), len(self.map_overlay_widths))):
            for c in range(min(len(overlay_widths[r]), len(self.map_overlay_widths[r]))):
                self.map_overlay_widths[r][c] = max(1, int(overlay_widths[r][c] or 1))
        for r in range(min(len(overlay_heights), len(self.map_overlay_heights))):
            for c in range(min(len(overlay_heights[r]), len(self.map_overlay_heights[r]))):
                self.map_overlay_heights[r][c] = max(1, int(overlay_heights[r][c] or 1))
        self.map_walls = set()
        for seg in snapshot.get("walls") or []:
            if isinstance(seg, (list, tuple)) and len(seg) == 2:
                norm = self._normalize_wall_segment(seg[0], seg[1])
                if norm is not None:
                    self.map_walls.add(norm)
        self._sanitize_wall_segments()
        self._active_texture = snapshot.get("active_texture", "") or self._active_texture
        self._loaded_map_filename = snapshot.get("loaded_map_filename", "") or self._loaded_map_filename
        if hasattr(self, "texture_status"):
            if self._active_texture:
                meta = self._texture_meta.get(self._active_texture, {})
                name = meta.get("name") or os.path.splitext(os.path.basename(self._active_texture))[0]
                self.texture_status.text = f"Pincel: {name}"
            else:
                self.texture_status.text = "Pincel: ninguno"
        self._refresh_map_cells()
        self._refresh_wall_overlay()

    def _begin_history_action(self):
        if self._history_action_open:
            return
        self._undo_stack.append(self._snapshot_map_state())
        if len(self._undo_stack) > 100:
            self._undo_stack = self._undo_stack[-100:]
        self._redo_stack.clear()
        self._history_action_open = True

    def _end_history_action(self):
        self._history_action_open = False

    def _undo(self):
        if not self._undo_stack:
            return
        self._redo_stack.append(self._snapshot_map_state())
        snapshot = self._undo_stack.pop()
        self._history_action_open = False
        self._restore_snapshot(snapshot)

    def _redo(self):
        if not self._redo_stack:
            return
        self._undo_stack.append(self._snapshot_map_state())
        snapshot = self._redo_stack.pop()
        self._history_action_open = False
        self._restore_snapshot(snapshot)

    def _map_pos_to_cell(self, pos):
        local_x, local_y = self.map_canvas.to_widget(*pos, relative=True)
        if local_x < 0 or local_y < 0 or local_x > self.map_canvas.width or local_y > self.map_canvas.height:
            return None
        rows = int(self.map_config.get("rows", 0))
        cols = int(self.map_config.get("cols", 0))
        cell_px = self._display_cell_px()
        spacing = dp(1) if self.map_config.get("show_grid", True) else 0
        padding = dp(1) if self.map_config.get("show_grid", True) else 0
        step = cell_px + spacing
        if local_x < padding or local_y < padding:
            return None
        col = int((local_x - padding) // step)
        row_from_top = int((self.map_canvas.height - padding - local_y) // step)
        if not (0 <= row_from_top < rows and 0 <= col < cols):
            return None
        within_x = (local_x - padding) % step
        within_y = (self.map_canvas.height - padding - local_y) % step
        if within_x >= cell_px or within_y >= cell_px:
            return None
        return row_from_top, col

    def _normalize_wall_segment(self, node_a, node_b):
        if not node_a or not node_b or node_a == node_b:
            return None
        return tuple(sorted((tuple(node_a), tuple(node_b))))

    def _sanitize_wall_segments(self):
        rows = int(self.map_config.get("rows", 0))
        cols = int(self.map_config.get("cols", 0))
        normalized = set()
        for seg in list(self.map_walls):
            converted = None
            if isinstance(seg, (list, tuple)) and len(seg) == 2:
                a, b = seg
                if (
                    isinstance(a, (list, tuple)) and len(a) == 2 and
                    isinstance(b, (list, tuple)) and len(b) == 2
                ):
                    converted = self._normalize_wall_segment((int(a[0]), int(a[1])), (int(b[0]), int(b[1])))
            elif isinstance(seg, (list, tuple)) and len(seg) == 3:
                seg_type, row, col = seg
                row = int(row)
                col = int(col)
                if seg_type == "v":
                    converted = self._normalize_wall_segment((row, col), (row + 1, col))
                elif seg_type == "h":
                    converted = self._normalize_wall_segment((row, col), (row, col + 1))
            if converted is None:
                continue
            (r1, c1), (r2, c2) = converted
            if 0 <= r1 <= rows and 0 <= c1 <= cols and 0 <= r2 <= rows and 0 <= c2 <= cols:
                normalized.add(converted)
        self.map_walls = normalized

    def _point_segment_distance(self, px, py, x1, y1, x2, y2):
        dx = x2 - x1
        dy = y2 - y1
        if dx == 0 and dy == 0:
            return ((px - x1) ** 2 + (py - y1) ** 2) ** 0.5
        t = ((px - x1) * dx + (py - y1) * dy) / float(dx * dx + dy * dy)
        t = max(0.0, min(1.0, t))
        proj_x = x1 + t * dx
        proj_y = y1 + t * dy
        return ((px - proj_x) ** 2 + (py - proj_y) ** 2) ** 0.5

    def _node_to_canvas_pos(self, node):
        row, col = node
        cell_px = self._display_cell_px()
        spacing = dp(1) if self.map_config.get("show_grid", True) else 0
        padding = dp(1) if self.map_config.get("show_grid", True) else 0
        step = cell_px + spacing
        x = padding + col * step
        y = self.map_canvas.height - padding - row * step
        return x, y

    def _map_pos_to_wall_node(self, pos):
        local_x, local_y = self.map_canvas.to_widget(*pos, relative=True)
        if local_x < 0 or local_y < 0 or local_x > self.map_canvas.width or local_y > self.map_canvas.height:
            return None
        rows = int(self.map_config.get("rows", 0))
        cols = int(self.map_config.get("cols", 0))
        cell_px = self._display_cell_px()
        spacing = dp(1) if self.map_config.get("show_grid", True) else 0
        padding = dp(1) if self.map_config.get("show_grid", True) else 0
        step = cell_px + spacing
        map_y = self.map_canvas.height - padding - local_y
        map_x = local_x - padding
        if map_x < 0 or map_y < 0:
            return None
        threshold = max(dp(6), cell_px * 0.25)
        col = round(map_x / step)
        row = round(map_y / step)
        if abs(map_x - col * step) > threshold or abs(map_y - row * step) > threshold:
            return None
        if 0 <= row <= rows and 0 <= col <= cols:
            return (row, col)
        return None

    def _map_pos_to_existing_wall(self, pos):
        local_x, local_y = self.map_canvas.to_widget(*pos, relative=True)
        if local_x < 0 or local_y < 0 or local_x > self.map_canvas.width or local_y > self.map_canvas.height:
            return None
        threshold = max(dp(8), self._display_cell_px() * 0.18)
        best = None
        best_dist = None
        for segment in self.map_walls:
            node_a, node_b = segment
            x1, y1 = self._node_to_canvas_pos(node_a)
            x2, y2 = self._node_to_canvas_pos(node_b)
            dist = self._point_segment_distance(local_x, local_y, x1, y1, x2, y2)
            if dist <= threshold and (best_dist is None or dist < best_dist):
                best = segment
                best_dist = dist
        return best

    def _to_fs_path(self, path):
        if not path:
            return ""
        return os.path.abspath(os.path.normpath(path))

    def _to_kivy_path(self, path):
        fs_path = self._to_fs_path(path)
        return fs_path.replace("\\", "/")

    def _display_cell_px(self):
        base = max(8, int(self.map_config.get("cell_px", 8)))
        return max(8, int(round(base * self._view_zoom)))

    def _update_zoom_label(self):
        if hasattr(self, "zoom_reset_btn"):
            self.zoom_reset_btn.text = f"{int(round(self._view_zoom * 100))}%"

    def _set_view_zoom(self, zoom_value):
        self._view_zoom = max(0.25, min(4.0, float(zoom_value)))
        self._update_zoom_label()
        self._apply_map_config()

    def _change_view_zoom(self, delta):
        self._set_view_zoom(self._view_zoom + delta)

    def _get_thumb_texture(self, path):
        fs_path = self._to_fs_path(path)
        if not fs_path or not os.path.isfile(fs_path):
            return None
        cached = self._thumb_texture_cache.get(fs_path)
        if cached is not None:
            return cached
        try:
            texture = CoreImage(fs_path).texture
        except Exception:
            texture = None
        self._thumb_texture_cache[fs_path] = texture
        return texture

    def _get_source_texture(self, path):
        fs_path = self._to_fs_path(path)
        if not fs_path or not os.path.isfile(fs_path):
            return None
        cached = self._source_texture_cache.get(fs_path)
        if cached is not None:
            self._apply_texture_filter_to_texture(cached)
            return cached
        try:
            texture = CoreImage(fs_path).texture
            if texture is not None:
                self._apply_texture_filter_to_texture(texture)
        except Exception:
            texture = None
        self._source_texture_cache[fs_path] = texture
        return texture

    def _apply_texture_filter_to_texture(self, texture):
        if texture is None:
            return
        mode = str(self.map_config.get("texture_filter", "smooth") or "smooth").strip().lower()
        try:
            if mode == "pixel":
                texture.mag_filter = "nearest"
                texture.min_filter = "nearest"
            else:
                texture.mag_filter = "linear"
                texture.min_filter = "linear"
        except Exception:
            pass

    def _get_texture_meta_for_path(self, texture_path):
        fs_path = self._to_fs_path(texture_path)
        if not fs_path:
            return {}
        meta = self._texture_meta.get(fs_path)
        if meta:
            return meta
        if not os.path.isfile(fs_path):
            return {}
        thumb = self._ensure_texture_thumbnail("mixed", fs_path)
        meta = {
            "name": os.path.splitext(os.path.basename(fs_path))[0],
            "source": fs_path,
            "thumb": self._to_fs_path(thumb) if thumb else "",
        }
        self._texture_meta[fs_path] = meta
        return meta

    def _resolve_texture_source_path(self, texture_path):
        if not texture_path:
            return ""
        meta = self._get_texture_meta_for_path(texture_path)
        source_path = meta.get("source") or self._to_fs_path(texture_path) or texture_path
        source_path = self._to_fs_path(source_path)
        if source_path and os.path.isfile(source_path):
            return source_path
        return ""

    def _apply_map_config(self):
        cols = max(1, int(self.map_config.get("cols", 1)))
        rows = max(1, int(self.map_config.get("rows", 1)))
        cell_px = self._display_cell_px()
        spacing = dp(1) if self.map_config.get("show_grid", True) else 0
        padding = dp(1) if self.map_config.get("show_grid", True) else 0
        self._space_down = False
        self._sync_scroll_lock()
        self._paint_touch_uid = None
        self._wall_start_node = None
        self._hover_wall_node = None
        old_tiles = self.map_tiles
        old_tile_rotations = self.map_tile_rotations
        old_overlay_tiles = self.map_overlay_tiles
        old_overlay_rotations = self.map_overlay_rotations
        old_overlay_widths = self.map_overlay_widths
        old_overlay_heights = self.map_overlay_heights
        self.map_tiles = [["" for _ in range(cols)] for _ in range(rows)]
        self.map_tile_rotations = [[0 for _ in range(cols)] for _ in range(rows)]
        self.map_overlay_tiles = [["" for _ in range(cols)] for _ in range(rows)]
        self.map_overlay_rotations = [[0 for _ in range(cols)] for _ in range(rows)]
        self.map_overlay_widths = [[1 for _ in range(cols)] for _ in range(rows)]
        self.map_overlay_heights = [[1 for _ in range(cols)] for _ in range(rows)]
        for r in range(min(rows, len(old_tiles))):
            for c in range(min(cols, len(old_tiles[r]))):
                self.map_tiles[r][c] = old_tiles[r][c]
        for r in range(min(rows, len(old_tile_rotations))):
            for c in range(min(cols, len(old_tile_rotations[r]))):
                self.map_tile_rotations[r][c] = int(old_tile_rotations[r][c] or 0) % 4
        for r in range(min(rows, len(old_overlay_tiles))):
            for c in range(min(cols, len(old_overlay_tiles[r]))):
                self.map_overlay_tiles[r][c] = old_overlay_tiles[r][c]
        for r in range(min(rows, len(old_overlay_rotations))):
            for c in range(min(cols, len(old_overlay_rotations[r]))):
                self.map_overlay_rotations[r][c] = int(old_overlay_rotations[r][c] or 0) % 4
        for r in range(min(rows, len(old_overlay_widths))):
            for c in range(min(cols, len(old_overlay_widths[r]))):
                self.map_overlay_widths[r][c] = max(1, int(old_overlay_widths[r][c] or 1))
        for r in range(min(rows, len(old_overlay_heights))):
            for c in range(min(cols, len(old_overlay_heights[r]))):
                self.map_overlay_heights[r][c] = max(1, int(old_overlay_heights[r][c] or 1))
        self._sanitize_wall_segments()
        if self._selection_rect is not None:
            r1, c1, r2, c2 = self._selection_rect
            if rows <= 0 or cols <= 0:
                self._selection_rect = None
            else:
                self._selection_rect = (
                    max(0, min(r1, rows - 1)),
                    max(0, min(c1, cols - 1)),
                    max(0, min(r2, rows - 1)),
                    max(0, min(c2, cols - 1)),
                )

        self.map_canvas.clear_widgets()
        self.map_canvas.width = cols * cell_px + max(0, cols - 1) * spacing + 2 * padding
        self.map_canvas.height = rows * cell_px + max(0, rows - 1) * spacing + 2 * padding
        self.map_cell_widgets = []
        for r in range(rows):
            row_widgets = []
            for c in range(cols):
                x = padding + c * (cell_px + spacing)
                y = padding + (rows - 1 - r) * (cell_px + spacing)
                cell = MapCell(self, r, c, size_hint=(None, None), size=(cell_px, cell_px), pos=(x, y))
                row_widgets.append(cell)
                self.map_canvas.add_widget(cell)
            self.map_cell_widgets.append(row_widgets)
        self._refresh_map_cells()
        self._refresh_wall_overlay()

    def _apply_map_config_from_ui(self, *_args):
        self._apply_map_config()
        self._mark_dirty()
        self.close_top_tabs()

    def _refresh_map_cells(self):
        rows = len(self.map_tiles)
        cols = len(self.map_tiles[0]) if rows else 0
        for r in range(rows):
            for c in range(cols):
                cell = self.map_cell_widgets[r][c]
                base_texture = self.map_tiles[r][c]
                base_rotation = self.map_tile_rotations[r][c] if r < len(self.map_tile_rotations) and c < len(self.map_tile_rotations[r]) else 0
                cell.set_textures(
                    self._get_source_texture(base_texture) if base_texture else None,
                    None,
                    base_rotation,
                    0,
                )
        self._refresh_wall_overlay()

    def _overlay_span_for_anchor(self, row, col):
        rows = len(self.map_overlay_tiles)
        cols = len(self.map_overlay_tiles[0]) if rows else 0
        if not (0 <= row < rows and 0 <= col < cols):
            return 1, 1
        width = max(1, int(self.map_overlay_widths[row][col] if row < len(self.map_overlay_widths) and col < len(self.map_overlay_widths[row]) else 1))
        height = max(1, int(self.map_overlay_heights[row][col] if row < len(self.map_overlay_heights) and col < len(self.map_overlay_heights[row]) else 1))
        width = min(width, cols - col)
        height = min(height, rows - row)
        return width, height

    def _overlay_bounds(self, anchor):
        if not anchor:
            return None
        row, col = anchor
        width, height = self._overlay_span_for_anchor(row, col)
        return row, col, row + height - 1, col + width - 1

    def _overlay_visual_bounds(self, anchor):
        bounds = self._overlay_bounds(anchor)
        if not bounds:
            return None
        rows = int(self.map_config.get("rows", 0))
        cell_px = self._display_cell_px()
        spacing = dp(1) if self.map_config.get("show_grid", True) else 0
        padding = dp(1) if self.map_config.get("show_grid", True) else 0
        step = cell_px + spacing
        top, left, bottom, right = bounds
        span_w = right - left + 1
        span_h = bottom - top + 1
        area_x = padding + left * step
        area_y = padding + (rows - 1 - bottom) * step
        area_w = span_w * cell_px + max(0, span_w - 1) * spacing
        area_h = span_h * cell_px + max(0, span_h - 1) * spacing
        return area_x, area_y, area_w, area_h

    def _overlay_anchor_at(self, row, col):
        rows = len(self.map_overlay_tiles)
        cols = len(self.map_overlay_tiles[0]) if rows else 0
        if not (0 <= row < rows and 0 <= col < cols):
            return None
        for r in range(rows):
            for c in range(cols):
                if not self.map_overlay_tiles[r][c]:
                    continue
                width, height = self._overlay_span_for_anchor(r, c)
                if r <= row < r + height and c <= col < c + width:
                    return r, c
        return None

    def _transform_handle_at(self, anchor, row, col):
        bounds = self._overlay_bounds(anchor)
        if not bounds:
            return None
        top, left, bottom, right = bounds
        if not (top <= row <= bottom and left <= col <= right):
            return None
        top_hit = row == top
        bottom_hit = row == bottom
        left_hit = col == left
        right_hit = col == right
        if top_hit and left_hit:
            return "nw"
        if top_hit and right_hit:
            return "ne"
        if bottom_hit and left_hit:
            return "sw"
        if bottom_hit and right_hit:
            return "se"
        if top_hit:
            return "n"
        if bottom_hit:
            return "s"
        if left_hit:
            return "w"
        if right_hit:
            return "e"
        return None

    def _transform_handle_at_pos(self, anchor, pos):
        visual = self._overlay_visual_bounds(anchor)
        if not visual:
            return None
        local_x, local_y = self.map_canvas.to_widget(*pos, relative=True)
        area_x, area_y, area_w, area_h = visual
        margin = max(dp(10), self._display_cell_px() * 0.22)
        if not (
            area_x - margin <= local_x <= area_x + area_w + margin
            and area_y - margin <= local_y <= area_y + area_h + margin
        ):
            return None
        points = {
            "sw": (area_x, area_y),
            "s": (area_x + area_w / 2.0, area_y),
            "se": (area_x + area_w, area_y),
            "w": (area_x, area_y + area_h / 2.0),
            "e": (area_x + area_w, area_y + area_h / 2.0),
            "nw": (area_x, area_y + area_h),
            "n": (area_x + area_w / 2.0, area_y + area_h),
            "ne": (area_x + area_w, area_y + area_h),
        }
        best = None
        best_dist = None
        for handle, (hx, hy) in points.items():
            dist = ((local_x - hx) ** 2 + (local_y - hy) ** 2) ** 0.5
            if dist <= margin and (best_dist is None or dist < best_dist):
                best = handle
                best_dist = dist
        if best is not None:
            return best
        edge_hits = []
        if abs(local_y - (area_y + area_h)) <= margin and area_x - margin <= local_x <= area_x + area_w + margin:
            edge_hits.append("n")
        if abs(local_y - area_y) <= margin and area_x - margin <= local_x <= area_x + area_w + margin:
            edge_hits.append("s")
        if abs(local_x - area_x) <= margin and area_y - margin <= local_y <= area_y + area_h + margin:
            edge_hits.append("w")
        if abs(local_x - (area_x + area_w)) <= margin and area_y - margin <= local_y <= area_y + area_h + margin:
            edge_hits.append("e")
        if not edge_hits:
            return None
        ordered = ["n", "s", "w", "e"]
        edge_hits = [h for h in ordered if h in edge_hits]
        return "".join(edge_hits) if len(edge_hits) > 1 else edge_hits[0]

    def _overlay_area_conflicts(self, target_row, target_col, width, height, ignore_anchor=None):
        rows = len(self.map_overlay_tiles)
        cols = len(self.map_overlay_tiles[0]) if rows else 0
        if target_row < 0 or target_col < 0 or target_row + height > rows or target_col + width > cols:
            return True
        for r in range(rows):
            for c in range(cols):
                if not self.map_overlay_tiles[r][c]:
                    continue
                if ignore_anchor == (r, c):
                    continue
                span_w, span_h = self._overlay_span_for_anchor(r, c)
                if not (
                    target_col + width <= c
                    or c + span_w <= target_col
                    or target_row + height <= r
                    or r + span_h <= target_row
                ):
                    return True
        return False

    def _move_overlay_object(self, source_anchor, target_anchor):
        if not source_anchor or not target_anchor or source_anchor == target_anchor:
            return False
        sr, sc = source_anchor
        tr, tc = target_anchor
        if not self.map_overlay_tiles[sr][sc]:
            return False
        width, height = self._overlay_span_for_anchor(sr, sc)
        tr = max(0, min(tr, len(self.map_overlay_tiles) - height))
        tc = max(0, min(tc, len(self.map_overlay_tiles[0]) - width))
        if self._overlay_area_conflicts(tr, tc, width, height, ignore_anchor=source_anchor):
            return False
        tile = self.map_overlay_tiles[sr][sc]
        rotation = self.map_overlay_rotations[sr][sc]
        self.map_overlay_tiles[sr][sc] = ""
        self.map_overlay_rotations[sr][sc] = 0
        self.map_overlay_widths[sr][sc] = 1
        self.map_overlay_heights[sr][sc] = 1
        self.map_overlay_tiles[tr][tc] = tile
        self.map_overlay_rotations[tr][tc] = rotation
        self.map_overlay_widths[tr][tc] = width
        self.map_overlay_heights[tr][tc] = height
        self._active_overlay_anchor = (tr, tc)
        self._move_overlay_anchor = (tr, tc)
        return True

    def _set_overlay_object_bounds(self, source_anchor, top, left, width, height):
        if not source_anchor:
            return False
        sr, sc = source_anchor
        if not self.map_overlay_tiles[sr][sc]:
            return False
        top = max(0, top)
        left = max(0, left)
        width = max(1, width)
        height = max(1, height)
        if self._overlay_area_conflicts(top, left, width, height, ignore_anchor=source_anchor):
            return False
        tile = self.map_overlay_tiles[sr][sc]
        rotation = self.map_overlay_rotations[sr][sc]
        self.map_overlay_tiles[sr][sc] = ""
        self.map_overlay_rotations[sr][sc] = 0
        self.map_overlay_widths[sr][sc] = 1
        self.map_overlay_heights[sr][sc] = 1
        self.map_overlay_tiles[top][left] = tile
        self.map_overlay_rotations[top][left] = rotation
        self.map_overlay_widths[top][left] = width
        self.map_overlay_heights[top][left] = height
        self._active_overlay_anchor = (top, left)
        self._transform_overlay_anchor = (top, left)
        return True

    def _refresh_wall_overlay(self):
        self._sanitize_wall_segments()
        self.map_canvas.canvas.after.remove_group("overlay_objects")
        self.map_canvas.canvas.after.remove_group("overlay_selected")
        self.map_canvas.canvas.after.remove_group("walls")
        self.map_canvas.canvas.after.remove_group("wall_nodes")
        self.map_canvas.canvas.after.remove_group("wall_preview")
        self.map_canvas.canvas.after.remove_group("selection")
        rows = int(self.map_config.get("rows", 0))
        cols = int(self.map_config.get("cols", 0))
        cell_px = self._display_cell_px()
        spacing = dp(1) if self.map_config.get("show_grid", True) else 0
        padding = dp(1) if self.map_config.get("show_grid", True) else 0
        step = cell_px + spacing
        with self.map_canvas.canvas.after:
            overlay_rows = len(self.map_overlay_tiles)
            overlay_cols = len(self.map_overlay_tiles[0]) if overlay_rows else 0
            for r in range(min(rows, overlay_rows)):
                for c in range(min(cols, overlay_cols)):
                    overlay_texture_path = self.map_overlay_tiles[r][c]
                    if not overlay_texture_path:
                        continue
                    texture = self._get_source_texture(overlay_texture_path)
                    if texture is None:
                        continue
                    span_w, span_h = self._overlay_span_for_anchor(r, c)
                    visual = self._overlay_visual_bounds((r, c))
                    if visual is None:
                        continue
                    area_x, area_y, area_w, area_h = visual
                    tw = max(1.0, float(getattr(texture, "width", 0) or 0))
                    th = max(1.0, float(getattr(texture, "height", 0) or 0))
                    rotation = self.map_overlay_rotations[r][c] if r < len(self.map_overlay_rotations) and c < len(self.map_overlay_rotations[r]) else 0
                    if rotation % 2 == 1:
                        tw, th = th, tw
                    scale = min(area_w / tw, area_h / th) if tw and th else 1.0
                    draw_w = max(1.0, tw * scale)
                    draw_h = max(1.0, th * scale)
                    draw_x = area_x + (area_w - draw_w) / 2.0
                    draw_y = area_y + (area_h - draw_h) / 2.0
                    Color(1, 1, 1, 1, group="overlay_objects")
                    rect = Rectangle(pos=(draw_x, draw_y), size=(draw_w, draw_h), texture=texture, group="overlay_objects")
                    rect.tex_coords = MapCell._get_rotated_tex_coords(self.map_cell_widgets[0][0], texture, rotation) if self.map_cell_widgets else texture.tex_coords[:]
                    if self._active_overlay_anchor == (r, c):
                        Color(0.95, 0.78, 0.22, 0.95, group="overlay_selected")
                        Line(rectangle=(area_x, area_y, area_w, area_h), width=dp(2), group="overlay_selected")
                        if self._active_tool == "transform":
                            handle_size = max(dp(6), cell_px * 0.18)
                            handle_points = [
                                (area_x, area_y),
                                (area_x + area_w / 2.0, area_y),
                                (area_x + area_w, area_y),
                                (area_x, area_y + area_h / 2.0),
                                (area_x + area_w, area_y + area_h / 2.0),
                                (area_x, area_y + area_h),
                                (area_x + area_w / 2.0, area_y + area_h),
                                (area_x + area_w, area_y + area_h),
                            ]
                            Color(1.0, 0.92, 0.35, 0.98, group="overlay_selected")
                            for hx, hy in handle_points:
                                Rectangle(
                                    pos=(hx - handle_size / 2.0, hy - handle_size / 2.0),
                                    size=(handle_size, handle_size),
                                    group="overlay_selected",
                                )
            if self._selection_rect is not None:
                r1, c1, r2, c2 = self._selection_rect
                sel_x = padding + c1 * step
                sel_y = padding + (rows - 1 - r2) * step
                sel_w = (c2 - c1 + 1) * cell_px + max(0, c2 - c1) * spacing
                sel_h = (r2 - r1 + 1) * cell_px + max(0, r2 - r1) * spacing
                Color(0.95, 0.78, 0.22, 0.10, group="selection")
                Rectangle(pos=(sel_x, sel_y), size=(sel_w, sel_h), group="selection")
                Color(0.95, 0.78, 0.22, 0.95, group="selection")
                Line(rectangle=(sel_x, sel_y, sel_w, sel_h), width=dp(2), group="selection")
            if self._active_tool in ("walls", "node_eraser"):
                Color(0.08, 0.95, 0.90, 0.98, group="walls")
                for node_a, node_b in sorted(self.map_walls):
                    x1, y1 = self._node_to_canvas_pos(node_a)
                    x2, y2 = self._node_to_canvas_pos(node_b)
                    Line(points=[x1, y1, x2, y2], width=dp(2.1), cap="round", group="walls")
                Color(1.0, 0.9, 0.15, 0.9, group="wall_nodes")
                node_size = max(dp(4), cell_px * 0.10)
                for row in range(rows + 1):
                    y = self.map_canvas.height - padding - row * step
                    for col in range(cols + 1):
                        x = padding + col * step
                        Rectangle(
                            pos=(x - node_size / 2, y - node_size / 2),
                            size=(node_size, node_size),
                            group="wall_nodes",
                        )
                if self._active_tool == "node_eraser" and self._hover_wall_node is not None:
                    Color(1.0, 1.0, 1.0, 0.95, group="wall_preview")
                    node_a, node_b = self._hover_wall_node
                    x1, y1 = self._node_to_canvas_pos(node_a)
                    x2, y2 = self._node_to_canvas_pos(node_b)
                    Line(points=[x1, y1, x2, y2], width=dp(3.2), cap="round", group="wall_preview")
                elif self._wall_start_node is not None and self._hover_wall_node is not None and self._wall_start_node != self._hover_wall_node:
                    Color(1.0, 1.0, 1.0, 0.95, group="wall_preview")
                    x1, y1 = self._node_to_canvas_pos(self._wall_start_node)
                    x2, y2 = self._node_to_canvas_pos(self._hover_wall_node)
                    Line(points=[x1, y1, x2, y2], width=dp(3.2), cap="round", group="wall_preview")

    def on_touch_down(self, touch):
        self._sync_scroll_lock()
        if super().on_touch_down(touch):
            return True
        if self._space_down or touch.is_mouse_scrolling:
            return False
        self._paint_touch_uid = touch.uid
        if self._active_tool == "node_eraser":
            segment = self._map_pos_to_existing_wall(touch.pos)
            if segment is not None:
                self._begin_history_action()
                self.map_walls.discard(segment)
                self._hover_wall_node = segment
                self._refresh_wall_overlay()
                self._mark_dirty()
                self._paint_touch_uid = None
                self._end_history_action()
                return True
        elif self._active_tool == "walls":
            node = self._map_pos_to_wall_node(touch.pos)
            if node is not None:
                self._wall_start_node = node
                self._hover_wall_node = node
                self._refresh_wall_overlay()
                return True
        elif self._active_tool == "select":
            cell = self._map_pos_to_cell(touch.pos)
            if cell is not None:
                self._selection_start = cell
                self._selection_rect = (cell[0], cell[1], cell[0], cell[1])
                self._refresh_wall_overlay()
                return True
        elif self._active_tool == "transform":
            cell = self._map_pos_to_cell(touch.pos)
            if cell is not None:
                anchor = self._overlay_anchor_at(*cell)
                self._active_overlay_anchor = anchor
                if anchor is not None:
                    handle = self._transform_handle_at_pos(anchor, touch.pos)
                    self._begin_history_action()
                    if handle is not None:
                        self._transform_overlay_anchor = anchor
                        self._transform_handle = handle
                        self._transform_origin_bounds = self._overlay_bounds(anchor)
                    else:
                        self._move_overlay_anchor = anchor
                self._refresh_wall_overlay()
                return True
        elif self._active_tool == "move":
            cell = self._map_pos_to_cell(touch.pos)
            if cell is not None:
                anchor = self._overlay_anchor_at(*cell)
                self._active_overlay_anchor = anchor
                if anchor is not None:
                    self._move_overlay_anchor = anchor
                    self._begin_history_action()
                self._refresh_wall_overlay()
                return True
        else:
            cell = self._map_pos_to_cell(touch.pos)
            if cell is not None:
                self._paint_cell(*cell)
                return True
        return False

    def on_touch_move(self, touch):
        self._sync_scroll_lock()
        if super().on_touch_move(touch):
            return True
        if self._space_down:
            return False
        if self._paint_touch_uid == touch.uid:
            if self._active_tool == "walls":
                node = self._map_pos_to_wall_node(touch.pos)
                if node != self._hover_wall_node:
                    self._hover_wall_node = node
                    self._refresh_wall_overlay()
                    return True
            elif self._active_tool == "select":
                cell = self._map_pos_to_cell(touch.pos)
                if cell is not None and self._selection_start is not None:
                    r1, c1 = self._selection_start
                    r2, c2 = cell
                    self._selection_rect = (min(r1, r2), min(c1, c2), max(r1, r2), max(c1, c2))
                    self._refresh_wall_overlay()
                    return True
            elif self._active_tool == "transform":
                cell = self._map_pos_to_cell(touch.pos)
                if cell is not None and self._transform_overlay_anchor is not None and self._transform_handle and self._transform_origin_bounds:
                    top, left, bottom, right = self._transform_origin_bounds
                    row, col = cell
                    handle = self._transform_handle
                    new_top, new_left, new_bottom, new_right = top, left, bottom, right
                    if "n" in handle:
                        new_top = min(max(0, row), bottom)
                    if "s" in handle:
                        new_bottom = max(min(int(self.map_config.get("rows", 1)) - 1, row), top)
                    if "w" in handle:
                        new_left = min(max(0, col), right)
                    if "e" in handle:
                        new_right = max(min(int(self.map_config.get("cols", 1)) - 1, col), left)
                    new_width = new_right - new_left + 1
                    new_height = new_bottom - new_top + 1
                    if self._set_overlay_object_bounds(self._transform_overlay_anchor, new_top, new_left, new_width, new_height):
                        self._refresh_wall_overlay()
                        return True
                elif cell is not None and self._move_overlay_anchor is not None:
                    if self._move_overlay_object(self._move_overlay_anchor, cell):
                        self._refresh_wall_overlay()
                        return True
            elif self._active_tool == "move":
                cell = self._map_pos_to_cell(touch.pos)
                if cell is not None and self._move_overlay_anchor is not None:
                    if self._move_overlay_object(self._move_overlay_anchor, cell):
                        self._refresh_wall_overlay()
                        return True
            else:
                cell = self._map_pos_to_cell(touch.pos)
                if cell is not None:
                    self._paint_cell(*cell)
                    return True
        return False

    def on_touch_up(self, touch):
        self._sync_scroll_lock()
        if super().on_touch_up(touch):
            return True
        if self._paint_touch_uid == touch.uid:
            if self._active_tool == "walls" and self._wall_start_node and self._hover_wall_node:
                segment = self._normalize_wall_segment(self._wall_start_node, self._hover_wall_node)
                if segment is not None:
                    self._begin_history_action()
                    if segment in self.map_walls:
                        self.map_walls.remove(segment)
                    else:
                        self.map_walls.add(segment)
                    self._refresh_wall_overlay()
                    self._mark_dirty()
            elif self._active_tool == "transform" and (self._transform_overlay_anchor is not None or self._move_overlay_anchor is not None):
                self._mark_dirty()
                self._refresh_wall_overlay()
            elif self._active_tool == "move" and self._move_overlay_anchor is not None:
                self._mark_dirty()
                self._refresh_wall_overlay()
            self._paint_touch_uid = None
            self._wall_drag_mode = None
            self._wall_start_node = None
            self._hover_wall_node = None
            self._selection_start = None
            self._transform_overlay_anchor = None
            self._transform_handle = None
            self._transform_origin_bounds = None
            self._move_overlay_anchor = None
            self._end_history_action()
            return True
        return False

    def _on_mouse_pos(self, _window, pos):
        self._last_mouse_pos = pos
        hovered_button = None
        for button in self._tool_buttons:
            if button.get_root_window() and button.collide_point(*button.to_widget(*pos)):
                hovered_button = button
                break
        if hovered_button is not None:
            self._show_tooltip_for_button(hovered_button, pos)
        else:
            self._hide_tooltip()
        if self._active_tool not in ("walls", "node_eraser"):
            return
        if not self.get_root_window():
            return
        local_x, local_y = self.map_canvas.to_widget(*pos, relative=True)
        if local_x < 0 or local_y < 0 or local_x > self.map_canvas.width or local_y > self.map_canvas.height:
            if self._hover_wall_node is not None and self._paint_touch_uid is None:
                self._hover_wall_node = None
                self._refresh_wall_overlay()
            return
        if self._active_tool == "node_eraser":
            segment = self._map_pos_to_existing_wall(pos)
            if segment != self._hover_wall_node:
                self._hover_wall_node = segment
                self._refresh_wall_overlay()
        else:
            node = self._map_pos_to_wall_node(pos)
            if self._paint_touch_uid is None:
                if node != self._hover_wall_node:
                    self._hover_wall_node = node
                    self._refresh_wall_overlay()
            elif node != self._hover_wall_node:
                self._hover_wall_node = node
                self._refresh_wall_overlay()

    def _paint_cell(self, row, col):
        if not self._cell_in_selection(row, col):
            return
        current = self.map_tiles[row][col]
        overlay_anchor = self._overlay_anchor_at(row, col)
        current_overlay = self.map_overlay_tiles[overlay_anchor[0]][overlay_anchor[1]] if overlay_anchor else ""
        if self._active_tool == "picker":
            picked = current_overlay or current
            if picked:
                self._active_texture = picked
                meta = self._get_texture_meta_for_path(picked)
                if hasattr(self, "texture_status"):
                    name = meta.get("name") or os.path.splitext(os.path.basename(picked))[0]
                    self.texture_status.text = f"Pincel: {name}"
                self._set_tool("brush")
            return
        if self._active_tool == "bucket":
            self._bucket_fill(row, col)
            return
        if self._active_tool == "rotate":
            if current_overlay:
                self._begin_history_action()
                ar, ac = overlay_anchor
                self.map_overlay_rotations[ar][ac] = (self.map_overlay_rotations[ar][ac] + 1) % 4
                self._refresh_map_cells()
                self._mark_dirty()
            elif current:
                self._begin_history_action()
                self.map_tile_rotations[row][col] = (self.map_tile_rotations[row][col] + 1) % 4
                self._refresh_map_cells()
                self._mark_dirty()
            return
        if self._active_tool == "eraser":
            if current_overlay:
                self._begin_history_action()
                ar, ac = overlay_anchor
                self.map_overlay_tiles[ar][ac] = ""
                self.map_overlay_rotations[ar][ac] = 0
                self.map_overlay_widths[ar][ac] = 1
                self.map_overlay_heights[ar][ac] = 1
                if self._active_overlay_anchor == (ar, ac):
                    self._active_overlay_anchor = None
                self._refresh_map_cells()
                self._mark_dirty()
            elif current:
                self._begin_history_action()
                self.map_tiles[row][col] = ""
                self.map_tile_rotations[row][col] = 0
                self._refresh_map_cells()
                self._mark_dirty()
            return
        if not self._active_texture:
            return
        self._begin_history_action()
        if self._active_tool == "overlay_brush":
            self.map_overlay_tiles[row][col] = self._active_texture
            self.map_overlay_rotations[row][col] = 0
            self.map_overlay_widths[row][col] = 1
            self.map_overlay_heights[row][col] = 1
            self._active_overlay_anchor = (row, col)
        else:
            self.map_tiles[row][col] = self._active_texture
            self.map_tile_rotations[row][col] = 0
        self._refresh_map_cells()
        self._record_recent_texture(self._active_texture)
        self._mark_dirty()

    def _bucket_fill(self, start_row, start_col):
        if not self._active_texture:
            return
        rows = len(self.map_tiles)
        cols = len(self.map_tiles[0]) if rows else 0
        if not (0 <= start_row < rows and 0 <= start_col < cols):
            return
        target_texture = self.map_tiles[start_row][start_col]
        if target_texture == self._active_texture:
            return
        queue = [(start_row, start_col)]
        visited = set()
        changed = False
        self._begin_history_action()
        while queue:
            row, col = queue.pop()
            if (row, col) in visited:
                continue
            visited.add((row, col))
            if not self._cell_in_selection(row, col):
                continue
            if self.map_tiles[row][col] != target_texture:
                continue
            self.map_tiles[row][col] = self._active_texture
            self.map_tile_rotations[row][col] = 0
            changed = True
            if row > 0:
                queue.append((row - 1, col))
            if row + 1 < rows:
                queue.append((row + 1, col))
            if col > 0:
                queue.append((row, col - 1))
            if col + 1 < cols:
                queue.append((row, col + 1))
        if changed:
            self._refresh_map_cells()
            self._record_recent_texture(self._active_texture)
            self._mark_dirty()

    def _delete_active_overlay(self):
        anchor = self._active_overlay_anchor
        if not anchor:
            return False
        ar, ac = anchor
        if not (0 <= ar < len(self.map_overlay_tiles) and 0 <= ac < len(self.map_overlay_tiles[ar])):
            self._active_overlay_anchor = None
            return False
        if not self.map_overlay_tiles[ar][ac]:
            self._active_overlay_anchor = None
            return False
        self._begin_history_action()
        self.map_overlay_tiles[ar][ac] = ""
        self.map_overlay_rotations[ar][ac] = 0
        self.map_overlay_widths[ar][ac] = 1
        self.map_overlay_heights[ar][ac] = 1
        self._active_overlay_anchor = None
        self._transform_overlay_anchor = None
        self._transform_handle = None
        self._transform_origin_bounds = None
        self._move_overlay_anchor = None
        self._refresh_map_cells()
        self._mark_dirty()
        self._end_history_action()
        return True

    def _copy_active_overlay(self):
        anchor = self._active_overlay_anchor
        if not anchor:
            return False
        ar, ac = anchor
        if not (0 <= ar < len(self.map_overlay_tiles) and 0 <= ac < len(self.map_overlay_tiles[ar])):
            return False
        texture_path = self.map_overlay_tiles[ar][ac]
        if not texture_path:
            return False
        self._overlay_clipboard = {
            "texture": texture_path,
            "rotation": int(self.map_overlay_rotations[ar][ac] or 0) % 4,
            "width": max(1, int(self.map_overlay_widths[ar][ac] or 1)),
            "height": max(1, int(self.map_overlay_heights[ar][ac] or 1)),
        }
        return True

    def _paste_overlay(self, target_anchor=None):
        clip = getattr(self, "_overlay_clipboard", None)
        if not isinstance(clip, dict) or not clip.get("texture"):
            return False
        width = max(1, int(clip.get("width", 1) or 1))
        height = max(1, int(clip.get("height", 1) or 1))
        rows = len(self.map_overlay_tiles)
        cols = len(self.map_overlay_tiles[0]) if rows else 0
        if rows <= 0 or cols <= 0:
            return False
        candidates = []
        if target_anchor is not None:
            candidates.append(target_anchor)
        if getattr(self, "_last_mouse_pos", None):
            cell = self._map_pos_to_cell(self._last_mouse_pos)
            if cell is not None:
                candidates.append(cell)
        if self._active_overlay_anchor is not None:
            ar, ac = self._active_overlay_anchor
            candidates.extend([(ar, ac + 1), (ar + 1, ac), (ar, ac)])
        if self._selection_rect is not None:
            r1, c1, _r2, _c2 = self._selection_rect
            candidates.append((r1, c1))
        candidates.append((0, 0))
        placed = None
        for row, col in candidates:
            row = max(0, min(int(row), rows - height))
            col = max(0, min(int(col), cols - width))
            if self._selection_rect is not None:
                r1, c1, r2, c2 = self._selection_rect
                if row < r1 or col < c1 or (row + height - 1) > r2 or (col + width - 1) > c2:
                    continue
            if self._overlay_area_conflicts(row, col, width, height):
                continue
            placed = (row, col)
            break
        if placed is None:
            return False
        row, col = placed
        self._begin_history_action()
        self.map_overlay_tiles[row][col] = clip["texture"]
        self.map_overlay_rotations[row][col] = int(clip.get("rotation", 0) or 0) % 4
        self.map_overlay_widths[row][col] = width
        self.map_overlay_heights[row][col] = height
        self._active_overlay_anchor = (row, col)
        self._refresh_map_cells()
        self._mark_dirty()
        self._end_history_action()
        return True

    def _on_key_down(self, _window, key, _scancode, _codepoint, modifiers):
        keychar = (_codepoint or (chr(key) if 32 <= key <= 126 else "")).lower()
        modifiers = modifiers or []
        self._ctrl_down = "ctrl" in modifiers
        if key == 32:
            self._space_down = True
            self._sync_scroll_lock()
            return True
        if key == 27:
            if self._selection_rect is not None:
                self._clear_selection()
                return True
        if key in (8, 127, 301):
            if self._delete_active_overlay():
                return True
        if self._ctrl_down and keychar == "z":
            self._undo()
            return True
        if self._ctrl_down and keychar == "y":
            self._redo()
            return True
        if self._ctrl_down and keychar == "c":
            return self._copy_active_overlay()
        if self._ctrl_down and keychar == "v":
            return self._paste_overlay()
        if self._ctrl_down and (keychar in ("+", "=") or key in (43, 61, 107, 270, 271)):
            self._change_view_zoom(0.1)
            return True
        if self._ctrl_down and (keychar == "-" or key in (45, 95, 269)):
            self._change_view_zoom(-0.1)
            return True
        if self._ctrl_down and (keychar == "0" or key == 48):
            self._set_view_zoom(1.0)
            return True
        if keychar == "b":
            self._set_tool("brush")
            return True
        if keychar == "e":
            self._set_tool("eraser")
            return True
        if keychar == "i":
            self._set_tool("picker")
            return True
        if keychar == "g":
            self._set_tool("bucket")
            return True
        if keychar == "s":
            self._set_tool("select")
            return True
        if keychar == "o":
            self._set_tool("overlay_brush")
            return True
        if keychar == "m":
            self._set_tool("move")
            return True
        if keychar == "t":
            self._set_tool("transform")
            return True
        if keychar == "r":
            self._set_tool("rotate")
            return True
        if keychar == "w":
            self._set_tool("walls")
            return True
        if keychar == "n":
            self._set_tool("node_eraser")
            return True
        return False

    def _on_key_up(self, _window, key, _scancode):
        if key == 32:
            self._space_down = False
            self._sync_scroll_lock()
            return True
        self._ctrl_down = False
        return False

    def _sanitize_filename(self, value):
        safe = "".join(ch if ch.isalnum() or ch in (" ", "-", "_") else "_" for ch in (value or "").strip())
        safe = safe.strip().replace(" ", "_")
        return safe or "mapa"

    def _resize_image_contain(self, pil_image, target_w, target_h):
        if target_w <= 0 or target_h <= 0:
            return pil_image
        source = pil_image.convert("RGBA")
        sw, sh = source.size
        resample = self._get_pil_resampling_mode()
        if sw <= 0 or sh <= 0:
            return source.resize((target_w, target_h), resample)
        scale = min(target_w / sw, target_h / sh)
        new_size = (max(1, int(round(sw * scale))), max(1, int(round(sh * scale))))
        resized = source.resize(new_size, resample)
        canvas = PILImage.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
        offset = ((target_w - new_size[0]) // 2, (target_h - new_size[1]) // 2)
        canvas.alpha_composite(resized, offset)
        return canvas

    def _get_pil_resampling_mode(self):
        mode = str(self.map_config.get("texture_filter", "smooth") or "smooth").strip().lower()
        return PILImage.Resampling.NEAREST if mode == "pixel" else PILImage.Resampling.LANCZOS

    def _get_map_base_name(self):
        return self._sanitize_filename(self.map_config.get("name", "Mapa nuevo"))

    def _serialize_map_state(self):
        return {
            "name": self.map_config.get("name", "Mapa nuevo"),
            "config": dict(self.map_config),
            "tiles": [list(row) for row in self.map_tiles],
            "tile_rotations": [list(row) for row in self.map_tile_rotations],
            "overlay_tiles": [list(row) for row in self.map_overlay_tiles],
            "overlay_rotations": [list(row) for row in self.map_overlay_rotations],
            "overlay_widths": [list(row) for row in self.map_overlay_widths],
            "overlay_heights": [list(row) for row in self.map_overlay_heights],
            "walls": [[list(seg[0]), list(seg[1])] for seg in sorted(self.map_walls)],
            "texturepack": self._current_texturepack,
            "export": dict(self.export_config),
        }

    def _show_info_popup(self, title, message):
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        lbl = Label(text=message, font_name="MonSemiBold")
        btn = GoldButton(text="Cerrar", size_hint_y=None, height=dp(40))
        content.add_widget(lbl)
        content.add_widget(btn)
        popup = Popup(title=title, content=content, size_hint=(None, None), size=(dp(420), dp(180)))
        btn.bind(on_release=popup.dismiss)
        popup.open()

    def _save_map_file(self, *_args):
        self._sanitize_wall_segments()
        target = os.path.join(self._maps_dir, self._loaded_map_filename) if self._loaded_map_filename else ""
        if not target:
            base = self._get_map_base_name()
            target = os.path.join(self._maps_dir, f"{base}.json")
        try:
            with open(target, "w", encoding="utf-8") as fh:
                json.dump(self._serialize_map_state(), fh, ensure_ascii=False, indent=2)
            self._loaded_map_filename = os.path.basename(target)
            self._record_recent_map(self._loaded_map_filename)
            self._dirty = False
            self._show_info_popup("Mapa guardado", f"Se guardó en:\n{target}")
        except Exception as exc:
            self._show_info_popup("Error", f"No se pudo guardar el mapa.\n{exc}")

    def _list_saved_maps(self):
        if not os.path.isdir(self._maps_dir):
            return []
        maps = sorted([name for name in os.listdir(self._maps_dir) if name.lower().endswith(".json")])
        recents = [name for name in self._recent_maps if name in maps]
        others = [name for name in maps if name not in recents]
        return recents + others

    def _open_recent_map(self, filename):
        path = os.path.join(self._maps_dir, filename)
        if not os.path.isfile(path):
            return
        try:
            with open(path, "r", encoding="utf-8") as fh:
                payload = json.load(fh)
            self._apply_loaded_map(payload)
            self._loaded_map_filename = filename
            self._record_recent_map(filename)
        except Exception as exc:
            self._show_info_popup("Error", f"No se pudo cargar el mapa.\n{exc}")

    def _refresh_recent_maps_ui(self):
        if not hasattr(self, "recent_maps_box"):
            return
        self.recent_maps_box.clear_widgets()
        shown = 0
        for filename in self._recent_maps:
            if not os.path.isfile(os.path.join(self._maps_dir, filename)):
                continue
            btn = GoldButton(text=filename, size_hint_y=None, height=dp(34))
            self._style_panel_button(btn, fill=(0.29, 0.17, 0.14, 0.96), radius=dp(10))
            btn.bind(on_release=lambda _x, fn=filename: self._open_recent_map(fn))
            self.recent_maps_box.add_widget(btn)
            shown += 1
            if shown >= 3:
                break
        if shown == 0:
            self.recent_maps_box.add_widget(
                Label(text="Sin recientes", font_name="MonSemiBold", size_hint_y=None, height=dp(28), color=(1, 1, 1, 0.7))
            )

    def _rename_saved_map(self, filename, refresh_cb):
        old_path = os.path.join(self._maps_dir, filename)
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        name_input = TextInput(
            text=os.path.splitext(filename)[0],
            multiline=False,
            font_name="MonSemiBold",
            background_normal="",
            background_active="",
            background_color=(34 / 255, 35 / 255, 45 / 255, 1),
            foreground_color=(1, 1, 1, 1),
            cursor_color=(1, 1, 1, 1),
            padding=[dp(8), dp(8), dp(8), dp(8)],
        )
        self._style_form_input(name_input)
        buttons = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        btn_ok = GoldButton(text="Guardar")
        btn_cancel = GoldButton(text="Cancelar")
        self._style_panel_button(btn_ok, fill=(0.40, 0.20, 0.16, 0.98))
        self._style_panel_button(btn_cancel, fill=(0.30, 0.17, 0.14, 0.96))
        buttons.add_widget(btn_ok)
        buttons.add_widget(btn_cancel)
        content.add_widget(Label(text="Nuevo nombre", font_name="MonBold", size_hint_y=None, height=dp(24)))
        content.add_widget(name_input)
        content.add_widget(buttons)
        popup = Popup(title="Renombrar mapa", content=content, size_hint=(None, None), size=(dp(420), dp(180)))

        def _do_rename(*_args):
            new_base = self._sanitize_filename(name_input.text)
            new_path = os.path.join(self._maps_dir, f"{new_base}.json")
            try:
                if os.path.abspath(new_path) != os.path.abspath(old_path) and os.path.exists(new_path):
                    self._show_info_popup("Error", "Ya existe un mapa con ese nombre.")
                    return
                os.replace(old_path, new_path)
                popup.dismiss()
                refresh_cb()
            except Exception as exc:
                self._show_info_popup("Error", f"No se pudo renombrar el mapa.\n{exc}")

        btn_ok.bind(on_release=_do_rename)
        btn_cancel.bind(on_release=popup.dismiss)
        popup.open()

    def _delete_saved_map(self, filename, refresh_cb):
        path = os.path.join(self._maps_dir, filename)
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        content.add_widget(Label(text=f"Eliminar {filename}?", font_name="MonSemiBold"))
        buttons = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        btn_yes = GoldButton(text="Eliminar")
        btn_no = GoldButton(text="Cancelar")
        buttons.add_widget(btn_yes)
        buttons.add_widget(btn_no)
        content.add_widget(buttons)
        popup = Popup(title="Eliminar mapa", content=content, size_hint=(None, None), size=(dp(420), dp(170)))

        def _do_delete(*_args):
            try:
                if os.path.isfile(path):
                    os.remove(path)
                popup.dismiss()
                refresh_cb()
            except Exception as exc:
                self._show_info_popup("Error", f"No se pudo eliminar el mapa.\n{exc}")

        btn_yes.bind(on_release=_do_delete)
        btn_no.bind(on_release=popup.dismiss)
        popup.open()

    def _set_current_texturepack(self, zip_name):
        self._current_texturepack = zip_name or ""
        textures = []
        if zip_name:
            textures = self._extract_texturepack_blocks(zip_name)
        for item in textures:
            source = item.get("source", "")
            if source:
                self._texture_meta[source] = item
        self._loaded_textures = textures
        self._texture_page = 0
        if hasattr(self, "texturepack_button"):
            self.texturepack_button.text = zip_name or "Seleccionar zip"
        if hasattr(self, "texture_search_input"):
            self.texture_search_input.text = self._texture_search
        if hasattr(self, "texture_status") and not self._active_texture:
            self.texture_status.text = "Pincel: ninguno"
        if hasattr(self, "texture_grid") and self._active_tab == "texturas":
            if textures:
                self._render_texture_page()
            else:
                self.texture_grid.clear_widgets()
                self.texture_grid.add_widget(
                    Label(
                        text="No se encontraron texturas de bloque en este zip.",
                        font_name="MonSemiBold",
                        size_hint_y=None,
                        height=dp(30),
                        color=(1, 1, 1, 0.8),
                    )
                )

    def _apply_loaded_map(self, payload):
        config = dict(payload.get("config") or {})
        if payload.get("name"):
            config["name"] = payload.get("name")
        self.map_config.update(config)
        if hasattr(self, "map_name_input"):
            self.map_name_input.text = str(self.map_config.get("name", ""))
        if hasattr(self, "cols_input"):
            self.cols_input.text = str(self.map_config.get("cols", 1))
        if hasattr(self, "rows_input"):
            self.rows_input.text = str(self.map_config.get("rows", 1))
        if hasattr(self, "cell_input"):
            self.cell_input.text = str(self.map_config.get("cell_px", 32))
        pack_name = payload.get("texturepack", "") or ""
        if pack_name:
            self._set_current_texturepack(pack_name)
        else:
            self._current_texturepack = ""
        self.export_config.update(dict(payload.get("export") or {}))
        self.export_config.setdefault("with_grid", False)
        self.export_config.setdefault("scale", 1)
        self._apply_map_config()
        tiles = payload.get("tiles") or []
        tile_rotations = payload.get("tile_rotations") or []
        overlay_tiles = payload.get("overlay_tiles") or []
        overlay_rotations = payload.get("overlay_rotations") or []
        overlay_widths = payload.get("overlay_widths") or []
        overlay_heights = payload.get("overlay_heights") or []
        rows = min(len(tiles), len(self.map_tiles))
        for r in range(rows):
            cols = min(len(tiles[r]), len(self.map_tiles[r]))
            for c in range(cols):
                self.map_tiles[r][c] = tiles[r][c]
        for r in range(min(len(tile_rotations), len(self.map_tile_rotations))):
            for c in range(min(len(tile_rotations[r]), len(self.map_tile_rotations[r]))):
                self.map_tile_rotations[r][c] = int(tile_rotations[r][c] or 0) % 4
        rows_overlay = min(len(overlay_tiles), len(self.map_overlay_tiles))
        for r in range(rows_overlay):
            cols_overlay = min(len(overlay_tiles[r]), len(self.map_overlay_tiles[r]))
            for c in range(cols_overlay):
                self.map_overlay_tiles[r][c] = overlay_tiles[r][c]
        for r in range(min(len(overlay_rotations), len(self.map_overlay_rotations))):
            for c in range(min(len(overlay_rotations[r]), len(self.map_overlay_rotations[r]))):
                self.map_overlay_rotations[r][c] = int(overlay_rotations[r][c] or 0) % 4
        for r in range(min(len(overlay_widths), len(self.map_overlay_widths))):
            for c in range(min(len(overlay_widths[r]), len(self.map_overlay_widths[r]))):
                self.map_overlay_widths[r][c] = max(1, int(overlay_widths[r][c] or 1))
        for r in range(min(len(overlay_heights), len(self.map_overlay_heights))):
            for c in range(min(len(overlay_heights[r]), len(self.map_overlay_heights[r]))):
                self.map_overlay_heights[r][c] = max(1, int(overlay_heights[r][c] or 1))
        walls = payload.get("walls") or []
        self.map_walls = set()
        for seg in walls:
            if isinstance(seg, (list, tuple)) and len(seg) == 2:
                norm = self._normalize_wall_segment(seg[0], seg[1])
                if norm is not None:
                    self.map_walls.add(norm)
        self._sanitize_wall_segments()
        self._refresh_map_cells()
        self._refresh_wall_overlay()
        self._dirty = False

    def _load_map_file(self, *_args):
        maps = self._list_saved_maps()
        if not maps:
            self._show_info_popup("Sin mapas", "No hay mapas guardados en saves/maps.")
            return
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        scroll = ScrollView(size_hint=(1, 1))
        lst = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        lst.bind(minimum_height=lst.setter("height"))
        popup = Popup(title="Cargar mapa", content=content, size_hint=(None, None), size=(dp(460), dp(420)))

        def _refresh_list():
            lst.clear_widgets()
            current_maps = self._list_saved_maps()
            for filename in current_maps:
                row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
                btn_load = GoldButton(text=filename)
                btn_rename = GoldButton(text="Renombrar", size_hint_x=None, width=dp(110))
                btn_delete = GoldButton(text="Eliminar", size_hint_x=None, width=dp(100))
                btn_load.bind(on_release=lambda _x, fn=filename: _do_load(fn))
                btn_rename.bind(on_release=lambda _x, fn=filename: self._rename_saved_map(fn, _refresh_list))
                btn_delete.bind(on_release=lambda _x, fn=filename: self._delete_saved_map(fn, _refresh_list))
                row.add_widget(btn_load)
                row.add_widget(btn_rename)
                row.add_widget(btn_delete)
                lst.add_widget(row)

        def _do_load(filename):
            path = os.path.join(self._maps_dir, filename)
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    payload = json.load(fh)
                self._apply_loaded_map(payload)
                self._loaded_map_filename = filename
                self._record_recent_map(filename)
                popup.dismiss()
                self.close_top_tabs()
            except Exception as exc:
                self._show_info_popup("Error", f"No se pudo cargar el mapa.\n{exc}")

        _refresh_list()
        scroll.add_widget(lst)
        btn_close = GoldButton(text="Cerrar", size_hint_y=None, height=dp(40))
        btn_close.bind(on_release=popup.dismiss)
        content.add_widget(scroll)
        content.add_widget(btn_close)
        popup.open()

    def _build_export_image(self):
        self._sanitize_wall_segments()
        cols = int(self.map_config.get("cols", 1))
        rows = int(self.map_config.get("rows", 1))
        resample = self._get_pil_resampling_mode()
        base_cell_px = int(self.map_config.get("cell_px", 32))
        export_width = max(0, int(self.export_config.get("width_px", 0) or 0))
        export_height = max(0, int(self.export_config.get("height_px", 0) or 0))
        native_width = cols * base_cell_px
        native_height = rows * base_cell_px
        if export_width and export_height:
            cell_px = max(1, min(export_width // max(1, cols), export_height // max(1, rows)))
        elif export_width:
            cell_px = max(1, export_width // max(1, cols))
        elif export_height:
            cell_px = max(1, export_height // max(1, rows))
        else:
            cell_px = base_cell_px
        width = cols * cell_px
        height = rows * cell_px
        image = PILImage.new("RGBA", (width, height), (52, 56, 68, 255))
        for r in range(rows):
            for c in range(cols):
                texture_path = self.map_tiles[r][c]
                if texture_path:
                    source_path = self._resolve_texture_source_path(texture_path)
                    if source_path:
                        try:
                            with PILImage.open(source_path) as tile_img:
                                rotation = self.map_tile_rotations[r][c] if r < len(self.map_tile_rotations) and c < len(self.map_tile_rotations[r]) else 0
                                tile = tile_img.convert("RGBA")
                                if rotation:
                                    tile = tile.rotate(-90 * rotation, expand=False, resample=resample)
                                tile = self._resize_image_contain(tile, cell_px, cell_px)
                                image.alpha_composite(tile, (c * cell_px, r * cell_px))
                        except Exception:
                            pass
                overlay_texture_path = self.map_overlay_tiles[r][c]
                if overlay_texture_path:
                    overlay_source_path = self._resolve_texture_source_path(overlay_texture_path)
                    if overlay_source_path:
                        try:
                            span_w, span_h = self._overlay_span_for_anchor(r, c)
                            area_w = span_w * cell_px
                            area_h = span_h * cell_px
                            with PILImage.open(overlay_source_path) as overlay_img:
                                rotation = self.map_overlay_rotations[r][c] if r < len(self.map_overlay_rotations) and c < len(self.map_overlay_rotations[r]) else 0
                                overlay = overlay_img.convert("RGBA")
                                if rotation:
                                    overlay = overlay.rotate(-90 * rotation, expand=False, resample=resample)
                                overlay = self._resize_image_contain(overlay, area_w, area_h)
                                image.alpha_composite(overlay, (c * cell_px, r * cell_px))
                        except Exception:
                            pass
        if self.export_config.get("with_grid"):
            draw = ImageDraw.Draw(image)
            line_w = max(1, cell_px // max(1, base_cell_px))
            for c in range(cols + 1):
                x = c * cell_px
                draw.line((x, 0, x, height), fill=(255, 255, 255, 70), width=line_w)
            for r in range(rows + 1):
                y = r * cell_px
                draw.line((0, y, width, y), fill=(255, 255, 255, 70), width=line_w)
        return image

    def _export_map_image(self, *_args):
        image = self._build_export_image()
        base = self._get_map_base_name()
        target = os.path.join(self._maps_export_dir, f"{base}.png")
        try:
            image.save(target, format="PNG")
            self._show_info_popup("Imagen exportada", f"Se exportó en:\n{target}")
        except Exception as exc:
            self._show_info_popup("Error", f"No se pudo exportar la imagen.\n{exc}")

    def _show_export_preview(self, *_args):
        try:
            image = self._build_export_image()
            preview_path = os.path.join(self._maps_export_dir, "_preview.png")
            image.save(preview_path, format="PNG")
        except Exception as exc:
            self._show_info_popup("Error", f"No se pudo generar la vista previa.\n{exc}")
            return
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        content.add_widget(Image(source=self._to_kivy_path(preview_path), allow_stretch=True, keep_ratio=True))
        btn_close = GoldButton(text="Cerrar", size_hint_y=None, height=dp(40))
        content.add_widget(btn_close)
        popup = Popup(title="Preview exportación", content=content, size_hint=(0.82, 0.82))
        btn_close.bind(on_release=popup.dismiss)
        popup.open()

    def _show_export_dialog(self, *_args):
        native_w = int(self.map_config.get("cols", 1)) * int(self.map_config.get("cell_px", 32))
        native_h = int(self.map_config.get("rows", 1)) * int(self.map_config.get("cell_px", 32))
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        dims_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        self._export_width_input = TextInput(
            text=str(self.export_config.get("width_px") or native_w),
            multiline=False,
            input_filter="int",
            font_name="MonSemiBold",
            background_normal="",
            background_active="",
            background_color=(34 / 255, 35 / 255, 45 / 255, 1),
            foreground_color=(1, 1, 1, 1),
            cursor_color=(1, 1, 1, 1),
            padding=[dp(8), dp(8), dp(8), dp(8)],
        )
        self._style_form_input(self._export_width_input)
        self._export_height_input = TextInput(
            text=str(self.export_config.get("height_px") or native_h),
            multiline=False,
            input_filter="int",
            font_name="MonSemiBold",
            background_normal="",
            background_active="",
            background_color=(34 / 255, 35 / 255, 45 / 255, 1),
            foreground_color=(1, 1, 1, 1),
            cursor_color=(1, 1, 1, 1),
            padding=[dp(8), dp(8), dp(8), dp(8)],
        )
        self._style_form_input(self._export_height_input)
        dims_row.add_widget(Label(text="Ancho px", font_name="MonBold", size_hint_x=None, width=dp(90)))
        dims_row.add_widget(self._export_width_input)
        dims_row.add_widget(Label(text="Alto px", font_name="MonBold", size_hint_x=None, width=dp(70)))
        dims_row.add_widget(self._export_height_input)
        content.add_widget(dims_row)

        self._export_grid_toggle = GoldButton(text="Grid: Sí" if self.export_config.get("with_grid") else "Grid: No", size_hint_y=None, height=dp(40))
        self._style_panel_button(self._export_grid_toggle, fill=(0.31, 0.18, 0.14, 0.96))
        self._export_grid_toggle.bind(on_release=lambda _x: self._toggle_export_flag("with_grid"))
        content.add_widget(self._export_grid_toggle)

        buttons = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        btn_preview = GoldButton(text="Preview")
        btn_export = GoldButton(text="Exportar")
        btn_cancel = GoldButton(text="Cancelar")
        self._style_panel_button(btn_preview, fill=(0.30, 0.17, 0.14, 0.96))
        self._style_panel_button(btn_export, fill=(0.42, 0.20, 0.16, 0.98))
        self._style_panel_button(btn_cancel, fill=(0.30, 0.17, 0.14, 0.96))
        buttons.add_widget(btn_preview)
        buttons.add_widget(btn_export)
        buttons.add_widget(btn_cancel)
        content.add_widget(buttons)
        popup = Popup(title="Exportar PNG", content=content, size_hint=(None, None), size=(dp(520), dp(200)))

        def _sync_export_values():
            self._set_export_dimensions(self._export_width_input.text, self._export_height_input.text)

        btn_preview.bind(on_release=lambda *_: (_sync_export_values(), self._show_export_preview()))
        btn_export.bind(on_release=lambda *_: (_sync_export_values(), self._export_map_image(), popup.dismiss()))
        btn_cancel.bind(on_release=popup.dismiss)
        popup.open()

    def _list_texturepack_zips(self):
        if not os.path.isdir(self._texturepacks_dir):
            return []
        packs = sorted(
            [
                name
                for name in os.listdir(self._texturepacks_dir)
                if name.lower().endswith(".zip")
            ]
        )
        custom_files = []
        if os.path.isdir(self._custom_textures_dir):
            custom_files = [
                name for name in os.listdir(self._custom_textures_dir)
                if os.path.isfile(os.path.join(self._custom_textures_dir, name))
                and name.lower().endswith((".png", ".jpg", ".jpeg"))
            ]
        if custom_files:
            packs = ["Custom"] + packs
        return packs

    def _texturepack_manifest_path(self, pack_name):
        return os.path.join(self._texturepacks_cache_dir, pack_name, "index.json")

    def _extract_custom_textures(self):
        pack_name = "Custom"
        manifest_path = self._texturepack_manifest_path(pack_name)
        textures = []
        if not os.path.isdir(self._custom_textures_dir):
            return textures
        for filename in sorted(os.listdir(self._custom_textures_dir)):
            source_path = self._to_fs_path(os.path.join(self._custom_textures_dir, filename))
            if not os.path.isfile(source_path):
                continue
            if not filename.lower().endswith((".png", ".jpg", ".jpeg")):
                continue
            textures.append(
                {
                    "name": os.path.splitext(filename)[0],
                    "source": source_path,
                    "thumb": self._ensure_texture_thumbnail(pack_name, source_path),
                }
            )
        textures = self._normalize_texture_entries(pack_name, textures)
        try:
            os.makedirs(os.path.dirname(manifest_path), exist_ok=True)
            with open(manifest_path, "w", encoding="utf-8") as fh:
                json.dump({"textures": textures}, fh, ensure_ascii=False, indent=2)
        except Exception:
            pass
        return textures

    def _normalize_texture_entries(self, pack_name, entries):
        normalized = []
        for item in entries or []:
            if not isinstance(item, dict):
                continue
            source = self._to_fs_path(item.get("source", ""))
            if not source or not os.path.isfile(source):
                continue
            thumb = self._to_fs_path(item.get("thumb", ""))
            if not thumb or not os.path.isfile(thumb):
                thumb = self._ensure_texture_thumbnail(pack_name, source)
            if not thumb or not os.path.isfile(thumb):
                continue
            normalized.append(
                {
                    "name": item.get("name") or os.path.splitext(os.path.basename(source))[0],
                    "source": source,
                    "thumb": thumb,
                }
            )
        return sorted(normalized, key=lambda entry: entry.get("name", ""))

    def _texturepack_thumb_path(self, pack_name, texture_path):
        thumbs_dir = os.path.join(self._texturepacks_cache_dir, pack_name, "_thumbs")
        os.makedirs(thumbs_dir, exist_ok=True)
        base = os.path.splitext(os.path.basename(texture_path))[0] + ".png"
        return self._to_fs_path(os.path.join(thumbs_dir, base))

    def _ensure_texture_thumbnail(self, pack_name, texture_path, size=(64, 64)):
        thumb_path = self._texturepack_thumb_path(pack_name, texture_path)
        if os.path.isfile(thumb_path):
            return thumb_path
        try:
            with PILImage.open(texture_path) as img:
                img = img.convert("RGBA")
                img.thumbnail(size, PILImage.Resampling.NEAREST)
                img.save(thumb_path, format="PNG")
            return thumb_path
        except Exception:
            return texture_path

    def _extract_texturepack_blocks(self, zip_name):
        if (zip_name or "").lower() == "custom":
            return self._extract_custom_textures()
        zip_path = os.path.join(self._texturepacks_dir, zip_name)
        pack_name = os.path.splitext(zip_name)[0]
        extract_root = os.path.join(self._texturepacks_cache_dir, pack_name)
        manifest_path = self._texturepack_manifest_path(pack_name)

        if os.path.isfile(manifest_path):
            try:
                with open(manifest_path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                cached = self._normalize_texture_entries(pack_name, data.get("textures", []))
                if cached:
                    return cached
            except Exception:
                pass

        if not os.path.isdir(extract_root):
            os.makedirs(extract_root, exist_ok=True)
        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                for member in zf.namelist():
                    norm = member.replace("\\", "/").lower()
                    if "assets/minecraft/textures/block/" not in norm:
                        continue
                    if not norm.endswith(".png"):
                        continue
                    target = os.path.join(extract_root, member)
                    if not os.path.isfile(target):
                        zf.extract(member, extract_root)
        except Exception:
            return []

        textures = []
        for root, _dirs, files in os.walk(extract_root):
            norm_root = root.replace("\\", "/").lower()
            if "/assets/minecraft/textures/block" not in norm_root:
                continue
            for filename in files:
                if not filename.lower().endswith(".png"):
                    continue
                source_path = self._to_fs_path(os.path.join(root, filename))
                textures.append(
                    {
                        "name": os.path.splitext(filename)[0],
                        "source": source_path,
                        "thumb": self._ensure_texture_thumbnail(pack_name, source_path),
                    }
                )
        textures = self._normalize_texture_entries(pack_name, textures)
        try:
            with open(manifest_path, "w", encoding="utf-8") as fh:
                json.dump({"textures": textures}, fh, ensure_ascii=False, indent=2)
        except Exception:
            pass
        return textures

    def _render_textures_tab(self):
        top_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(40), spacing=dp(6))
        top_row.add_widget(Label(text="Texture pack", font_name="MonBold", size_hint_x=None, width=dp(120)))
        self.texturepack_dropdown = DropDown()
        self.texturepack_button = GoldButton(text="Seleccionar zip", size_hint_x=None, width=dp(220), height=dp(38))
        self.texturepack_reload_button = GoldButton(text="Recargar", size_hint_x=None, width=dp(110), height=dp(38))
        self._style_panel_button(self.texturepack_button, fill=(0.32, 0.18, 0.14, 0.96))
        self._style_panel_button(self.texturepack_reload_button, fill=(0.38, 0.19, 0.15, 0.96))
        self.texturepack_reload_button.bind(on_release=lambda _x: self._reload_texturepack_sources())
        packs = self._list_texturepack_zips()
        for pack in packs:
            btn = GoldButton(text=pack, size_hint_y=None, height=dp(34))
            self._style_panel_button(btn, fill=(0.28, 0.17, 0.14, 0.96), radius=dp(10))
            btn.bind(on_release=lambda btn: self.texturepack_dropdown.select(btn.text))
            self.texturepack_dropdown.add_widget(btn)
        self.texturepack_dropdown.bind(on_select=lambda _d, value: self._load_texturepack(value))
        self.texturepack_button.bind(on_release=self.texturepack_dropdown.open)
        top_row.add_widget(self.texturepack_button)
        top_row.add_widget(self.texturepack_reload_button)
        self.texture_status = Label(
            text="Pincel: ninguno",
            font_name="MonSemiBold",
            halign="left",
            valign="middle",
            color=(1, 1, 1, 0.85),
        )
        self.texture_status.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        top_row.add_widget(self.texture_status)
        self.tab_content.add_widget(top_row)

        recent_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(50), spacing=dp(6))
        recent_row.add_widget(Label(text="Recientes", font_name="MonBold", size_hint_x=None, width=dp(120)))
        recent_scroll = ScrollView(size_hint=(1, 1), do_scroll_y=False, bar_width=dp(6))
        self.recent_texture_strip = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint_x=None)
        self.recent_texture_strip.bind(minimum_width=self.recent_texture_strip.setter("width"))
        recent_scroll.add_widget(self.recent_texture_strip)
        recent_row.add_widget(recent_scroll)
        self.tab_content.add_widget(recent_row)
        self._render_recent_textures()

        search_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(40), spacing=dp(6))
        search_row.add_widget(Label(text="Buscar", font_name="MonBold", size_hint_x=None, width=dp(120)))
        self.texture_search_input = TextInput(
            text=self._texture_search,
            multiline=False,
            font_name="MonSemiBold",
            background_normal="",
            background_active="",
            background_color=(34 / 255, 35 / 255, 45 / 255, 1),
            foreground_color=(1, 1, 1, 1),
            cursor_color=(1, 1, 1, 1),
            padding=[dp(8), dp(8), dp(8), dp(8)],
        )
        self._style_form_input(self.texture_search_input)
        self.texture_search_input.bind(text=self._on_texture_search)
        search_row.add_widget(self.texture_search_input)
        self.tab_content.add_widget(search_row)

        self.texture_pager = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(36), spacing=dp(6))
        self.texture_prev_btn = GoldButton(text="Anterior", size_hint_x=None, width=dp(120), height=dp(34))
        self.texture_next_btn = GoldButton(text="Siguiente", size_hint_x=None, width=dp(120), height=dp(34))
        self.texture_page_label = Label(text="Página 1", font_name="MonSemiBold", color=(1, 1, 1, 0.85))
        self.texture_prev_btn.bind(on_release=lambda _x: self._change_texture_page(-1))
        self.texture_next_btn.bind(on_release=lambda _x: self._change_texture_page(1))
        self._style_panel_button(self.texture_prev_btn, fill=(0.31, 0.18, 0.14, 0.96), radius=dp(10))
        self._style_panel_button(self.texture_next_btn, fill=(0.31, 0.18, 0.14, 0.96), radius=dp(10))
        self.texture_pager.add_widget(self.texture_prev_btn)
        self.texture_pager.add_widget(self.texture_page_label)
        self.texture_pager.add_widget(self.texture_next_btn)
        self.texture_pager.add_widget(Label(text=""))
        self.tab_content.add_widget(self.texture_pager)

        self.texture_scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        self.texture_grid = GridLayout(cols=1, spacing=dp(6), padding=dp(2), size_hint=(1, None))
        self.texture_grid.bind(minimum_height=self.texture_grid.setter("height"))
        self.texture_grid.bind(width=self._update_texture_grid_cols)
        self.texture_scroll.add_widget(self.texture_grid)
        self.tab_content.add_widget(self.texture_scroll)

        if not packs:
            self.texture_grid.clear_widgets()
            self.texture_grid.add_widget(
                Label(
                    text="No hay zips en assets/texturepacks",
                    font_name="MonSemiBold",
                    size_hint_y=None,
                    height=dp(30),
                    color=(1, 1, 1, 0.8),
                )
            )
        else:
            self.texture_grid.clear_widgets()
            self.texture_grid.add_widget(
                Label(
                    text="Selecciona un texture pack para cargar sus texturas.",
                    font_name="MonSemiBold",
                    size_hint_y=None,
                    height=dp(30),
                    color=(1, 1, 1, 0.8),
                )
            )

    def _reload_texturepack_sources(self):
        current_pack = self._current_texturepack
        if self._active_tab == "texturas":
            self._render_active_tab()
        available = self._list_texturepack_zips()
        if current_pack and current_pack in available:
            self._load_texturepack(current_pack)
        elif hasattr(self, "texture_grid") and not available:
            self.texture_grid.clear_widgets()
            self.texture_grid.add_widget(
                Label(
                    text="No hay zips ni texturas custom disponibles.",
                    font_name="MonSemiBold",
                    size_hint_y=None,
                    height=dp(30),
                    color=(1, 1, 1, 0.8),
                )
            )

    def _update_texture_grid_cols(self, *_args):
        if not hasattr(self, "texture_grid"):
            return
        usable = max(1, self.texture_scroll.width - dp(12))
        self.texture_grid.cols = max(1, int(usable // dp(100)))

    def _on_texture_search(self, _instance, value):
        self._texture_search = (value or "").strip().lower()
        self._texture_page = 0
        if hasattr(self, "texture_scroll"):
            self.texture_scroll.scroll_y = 1
        self._render_texture_page()

    def _load_texturepack(self, zip_name):
        self._set_current_texturepack(zip_name)
        textures = self._loaded_textures
        if hasattr(self, "texture_status"):
            self.texture_status.text = "Pincel: ninguno"
        self._active_texture = ""
        if not textures:
            self.texture_grid.clear_widgets()
            self.texture_grid.add_widget(
                Label(
                    text="No se encontraron texturas de bloque en este zip.",
                    font_name="MonSemiBold",
                    size_hint_y=None,
                    height=dp(30),
                    color=(1, 1, 1, 0.8),
                )
            )
            return
        if hasattr(self, "texture_scroll"):
            self.texture_scroll.scroll_y = 1
        self._render_texture_page()

    def _render_texture_page(self):
        self.texture_grid.clear_widgets()
        textures = self._loaded_textures
        if self._texture_search:
            textures = [item for item in textures if self._texture_search in (item.get("name", "").lower())]
        if not textures:
            self.texture_grid.add_widget(
                Label(
                    text="No hay texturas que coincidan con la búsqueda.",
                    font_name="MonSemiBold",
                    size_hint_y=None,
                    height=dp(30),
                    color=(1, 1, 1, 0.8),
                )
            )
            if hasattr(self, "texture_page_label"):
                self.texture_page_label.text = "Página 1 / 1"
            if hasattr(self, "texture_prev_btn"):
                self.texture_prev_btn.disabled = True
            if hasattr(self, "texture_next_btn"):
                self.texture_next_btn.disabled = True
            return
        start = self._texture_page * self._textures_per_page
        end = start + self._textures_per_page
        page_items = textures[start:end]
        total_pages = max(1, (len(textures) + self._textures_per_page - 1) // self._textures_per_page)
        if hasattr(self, "texture_page_label"):
            self.texture_page_label.text = f"Página {self._texture_page + 1} / {total_pages}"
        if hasattr(self, "texture_prev_btn"):
            self.texture_prev_btn.disabled = self._texture_page <= 0
        if hasattr(self, "texture_next_btn"):
            self.texture_next_btn.disabled = self._texture_page >= total_pages - 1

        for texture in page_items:
            card = BoxLayout(
                orientation="vertical",
                size_hint_y=None,
                size_hint_x=None,
                width=dp(92),
                height=dp(92),
                spacing=dp(4),
            )
            shell = RoundedBlock(
                bg_color=(34 / 255, 35 / 255, 45 / 255, 1),
                orientation="vertical",
                size_hint=(1, 1),
                padding=dp(2),
            )
            thumb_path = self._to_kivy_path(texture.get("thumb", ""))
            preview_btn = KivyButton(
                text="",
                size_hint=(1, 1),
                background_normal=thumb_path if thumb_path else "",
                background_down=thumb_path if thumb_path else "",
                border=(0, 0, 0, 0),
                background_color=(1, 1, 1, 1) if thumb_path else (0.2, 0.22, 0.28, 1),
            )
            preview_btn.bind(on_release=lambda _x, p=texture.get("source", ""): self._select_texture_card(p))
            shell.add_widget(preview_btn)
            name = texture.get("name", "")
            label = Label(
                text=name,
                font_name="MonSemiBold",
                font_size=sp(10),
                size_hint_y=None,
                height=dp(18),
                halign="center",
                valign="middle",
                shorten=True,
                shorten_from="right",
                color=(1, 1, 1, 0.85),
            )
            label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            card.add_widget(shell)
            card.add_widget(label)
            self.texture_grid.add_widget(card)

    def _change_texture_page(self, delta):
        if not self._loaded_textures:
            return
        total_pages = max(1, (len(self._loaded_textures) + self._textures_per_page - 1) // self._textures_per_page)
        self._texture_page = min(max(0, self._texture_page + delta), total_pages - 1)
        self._render_texture_page()

    def _select_texture_card(self, texture_path):
        self._active_texture = texture_path
        self._record_recent_texture(texture_path)
        if hasattr(self, "texture_status"):
            self.texture_status.text = f"Pincel: {os.path.splitext(os.path.basename(texture_path))[0]}"
        return None

    def _render_recent_textures(self):
        if not hasattr(self, "recent_texture_strip"):
            return
        self.recent_texture_strip.clear_widgets()
        items = []
        for texture_path in self._recent_textures:
            meta = self._get_texture_meta_for_path(texture_path)
            if meta:
                items.append(meta)
            if len(items) >= 8:
                break
        if not items:
            self.recent_texture_strip.add_widget(
                Label(text="Sin recientes", font_name="MonSemiBold", size_hint_x=None, width=dp(120), color=(1, 1, 1, 0.7))
            )
            return
        for meta in items:
            thumb_path = self._to_kivy_path(meta.get("thumb", ""))
            btn = KivyButton(
                text="",
                size_hint=(None, None),
                size=(dp(42), dp(42)),
                background_normal=thumb_path if thumb_path else "",
                background_down=thumb_path if thumb_path else "",
                background_color=(1, 1, 1, 1) if thumb_path else (0.2, 0.22, 0.28, 1),
                border=(0, 0, 0, 0),
            )
            btn.bind(on_release=lambda _x, p=meta.get("source", ""): self._select_texture_card(p))
            self.recent_texture_strip.add_widget(btn)

    def _render_config_tab(self):
        def add_row(title, widget):
            row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(6))
            row.add_widget(Label(text=title, font_name="MonBold", size_hint_x=None, width=dp(150)))
            row.add_widget(widget)
            self.tab_content.add_widget(row)

        def make_input(value):
            ti = TextInput(
                text=str(value),
                multiline=False,
                font_name="MonSemiBold",
            )
            self._style_form_input(ti)
            return ti

        self.map_name_input = make_input(self.map_config["name"])
        self.map_name_input.bind(text=lambda _i, val: self.map_config.__setitem__("name", val))
        add_row("Nombre", self.map_name_input)

        size_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(6))
        self.cols_input = make_input(self.map_config["cols"])
        self.rows_input = make_input(self.map_config["rows"])
        self.cols_input.input_filter = "int"
        self.rows_input.input_filter = "int"
        self.cols_input.bind(text=lambda _i, val: self._set_numeric_config("cols", val, 1))
        self.rows_input.bind(text=lambda _i, val: self._set_numeric_config("rows", val, 1))
        size_row.add_widget(self.cols_input)
        size_row.add_widget(self.rows_input)
        add_row("Celdas X/Y", size_row)

        self.cell_input = make_input(self.map_config["cell_px"])
        self.cell_input.input_filter = "int"
        self.cell_input.bind(text=lambda _i, val: self._set_numeric_config("cell_px", val, 8))
        add_row("Tamaño px", self.cell_input)

        self.texture_filter_dropdown = DropDown()
        self.texture_filter_button = GoldButton(
            text="Pixel perfect" if self.map_config.get("texture_filter", "smooth") == "pixel" else "Suavizado",
            size_hint_y=None,
            height=dp(36),
        )
        self._style_panel_button(self.texture_filter_button, fill=(0.33, 0.18, 0.14, 0.96))
        for label in ("Suavizado", "Pixel perfect"):
            item = GoldButton(text=label, size_hint_y=None, height=dp(38))
            item.bind(on_release=lambda btn: self.texture_filter_dropdown.select(btn.text))
            self.texture_filter_dropdown.add_widget(item)
        self.texture_filter_dropdown.bind(on_select=lambda _d, value: self._set_texture_filter_mode("pixel" if str(value).strip().lower().startswith("pixel") else "smooth"))
        self.texture_filter_button.bind(on_release=self.texture_filter_dropdown.open)
        add_row("Escalado", self.texture_filter_button)

        toggle_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(6))
        self.grid_toggle = GoldButton(text="Grid: Sí" if self.map_config["show_grid"] else "Grid: No")
        self.wall_toggle = GoldButton(text="Paredes: Sí" if self.map_config["wall_mode"] else "Paredes: No")
        self.grid_toggle.bind(on_release=lambda _x: self._toggle_map_flag("show_grid"))
        self.wall_toggle.bind(on_release=lambda _x: self._toggle_map_flag("wall_mode"))
        self._style_panel_button(self.grid_toggle, fill=(0.33, 0.18, 0.14, 0.96))
        self._style_panel_button(self.wall_toggle, fill=(0.33, 0.18, 0.14, 0.96))
        toggle_row.add_widget(self.grid_toggle)
        toggle_row.add_widget(self.wall_toggle)
        self.tab_content.add_widget(toggle_row)

        apply_btn = GoldButton(text="Aplicar", size_hint_y=None, height=dp(40))
        self._style_panel_button(apply_btn, fill=(0.42, 0.20, 0.16, 0.98))
        apply_btn.bind(on_release=self._apply_map_config_from_ui)
        self.tab_content.add_widget(apply_btn)

        import_btn = GoldButton(text="Importar imagen de mapa", size_hint_y=None, height=dp(40))
        self._style_panel_button(import_btn, fill=(0.36, 0.19, 0.15, 0.98))
        import_btn.bind(on_release=lambda *_: self._open_import_map_image_popup())
        self.tab_content.add_widget(import_btn)

    def _open_import_map_image_popup(self):
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        content.add_widget(
            Label(
                text="Pega la ruta de la imagen y define cuántos píxeles de esa imagen equivalen a 1 celda.",
                font_name="MonSemiBold",
                halign="left",
                valign="middle",
                color=(0.98, 0.93, 0.86, 1),
                size_hint_y=None,
                height=dp(54),
            )
        )

        path_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(6))
        path_input = TextInput(multiline=False, hint_text="Ruta de imagen (png/jpg/webp)", font_name="MonSemiBold")
        self._style_form_input(path_input)
        btn_browse = GoldButton(text="Examinar...", size_hint_x=None, width=dp(130))
        self._style_panel_button(btn_browse, fill=(0.30, 0.17, 0.14, 0.96))
        path_row.add_widget(path_input)
        path_row.add_widget(btn_browse)
        content.add_widget(path_row)

        row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(6))
        row.add_widget(Label(text="Celda en imagen (px)", font_name="MonBold", size_hint_x=None, width=dp(170)))
        cell_input = TextInput(text="32", multiline=False, input_filter="int", font_name="MonSemiBold")
        self._style_form_input(cell_input)
        row.add_widget(cell_input)
        content.add_widget(row)

        btn_calibrate = GoldButton(text="Ajustar celda visualmente", size_hint_y=None, height=dp(38))
        self._style_panel_button(btn_calibrate, fill=(0.33, 0.18, 0.14, 0.96))
        content.add_widget(btn_calibrate)

        btn_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        btn_import = GoldButton(text="Importar")
        btn_cancel = GoldButton(text="Cancelar")
        self._style_panel_button(btn_import, fill=(0.40, 0.20, 0.16, 0.98))
        self._style_panel_button(btn_cancel, fill=(0.30, 0.17, 0.14, 0.96))
        btn_row.add_widget(btn_import)
        btn_row.add_widget(btn_cancel)
        content.add_widget(btn_row)

        popup = Popup(title="Importar mapa por imagen", content=content, size_hint=(None, None), size=(dp(560), dp(290)))

        def _pick_native_file(*_args):
            selected = self._pick_image_file_windows()
            if selected:
                path_input.text = selected

        def _open_calibrator(*_args):
            image_path = self._to_fs_path(str(path_input.text or "").strip())
            if not image_path or not os.path.isfile(image_path):
                self._show_info_popup("Ajuste de celda", "Selecciona primero una imagen válida.")
                return
            box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
            info = Label(
                text="Mueve el cuadro y ajusta su tamaño desde la esquina superior derecha.\nDebe cubrir exactamente 1 celda del mapa.",
                font_name="MonSemiBold",
                size_hint_y=None,
                height=dp(52),
                halign="left",
                valign="middle",
                color=(0.98, 0.93, 0.86, 1),
            )
            info.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            box.add_widget(info)
            calibrator = GridCalibratorWidget(image_path, size_hint=(1, 1))
            box.add_widget(calibrator)
            zoom_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(6))
            zoom_row.add_widget(Label(text="Zoom", font_name="MonBold", size_hint_x=None, width=dp(70)))
            btn_zoom_out = GoldButton(text="-", size_hint_x=None, width=dp(46))
            btn_zoom_in = GoldButton(text="+", size_hint_x=None, width=dp(46))
            zoom_lbl = Label(text="100%", font_name="MonSemiBold", color=(0.98, 0.93, 0.86, 1))
            zoom_row.add_widget(btn_zoom_out)
            zoom_row.add_widget(btn_zoom_in)
            zoom_row.add_widget(zoom_lbl)
            box.add_widget(zoom_row)
            footer = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
            btn_use = GoldButton(text="Usar tamaño")
            btn_close = GoldButton(text="Cerrar")
            self._style_panel_button(btn_use, fill=(0.40, 0.20, 0.16, 0.98))
            self._style_panel_button(btn_close, fill=(0.30, 0.17, 0.14, 0.96))
            footer.add_widget(btn_use)
            footer.add_widget(btn_close)
            box.add_widget(footer)
            pop_cal = Popup(title="Calibrar celda", content=box, size_hint=(None, None), size=(dp(760), dp(620)))

            def _use(*_a):
                cell_input.text = str(calibrator.get_cell_px())
                pop_cal.dismiss()

            def _sync_zoom_label():
                zoom_lbl.text = f"{int(round((calibrator._zoom or 1.0) * 100))}%"

            def _zoom_in(*_a):
                calibrator.change_zoom(1)
                _sync_zoom_label()

            def _zoom_out(*_a):
                calibrator.change_zoom(-1)
                _sync_zoom_label()

            btn_use.bind(on_release=_use)
            btn_close.bind(on_release=pop_cal.dismiss)
            btn_zoom_in.bind(on_release=_zoom_in)
            btn_zoom_out.bind(on_release=_zoom_out)
            _sync_zoom_label()
            pop_cal.open()

        def _do_import(*_args):
            image_path = self._to_fs_path(str(path_input.text or "").strip())
            try:
                cell_src = max(4, int(cell_input.text or "32"))
            except Exception:
                cell_src = 32
            ok, message = self._import_map_image(image_path, cell_src)
            if ok:
                popup.dismiss()
                self._show_info_popup("Mapa importado", message)
            else:
                self._show_info_popup("Importar mapa", message)

        btn_import.bind(on_release=_do_import)
        btn_cancel.bind(on_release=popup.dismiss)
        btn_browse.bind(on_release=_pick_native_file)
        btn_calibrate.bind(on_release=_open_calibrator)
        popup.open()

    def _pick_image_file_windows(self):
        try:
            class OPENFILENAMEW(ctypes.Structure):
                _fields_ = [
                    ("lStructSize", ctypes.c_uint32),
                    ("hwndOwner", ctypes.c_void_p),
                    ("hInstance", ctypes.c_void_p),
                    ("lpstrFilter", ctypes.c_wchar_p),
                    ("lpstrCustomFilter", ctypes.c_wchar_p),
                    ("nMaxCustFilter", ctypes.c_uint32),
                    ("nFilterIndex", ctypes.c_uint32),
                    ("lpstrFile", ctypes.c_wchar_p),
                    ("nMaxFile", ctypes.c_uint32),
                    ("lpstrFileTitle", ctypes.c_wchar_p),
                    ("nMaxFileTitle", ctypes.c_uint32),
                    ("lpstrInitialDir", ctypes.c_wchar_p),
                    ("lpstrTitle", ctypes.c_wchar_p),
                    ("Flags", ctypes.c_uint32),
                    ("nFileOffset", ctypes.c_uint16),
                    ("nFileExtension", ctypes.c_uint16),
                    ("lpstrDefExt", ctypes.c_wchar_p),
                    ("lCustData", ctypes.c_void_p),
                    ("lpfnHook", ctypes.c_void_p),
                    ("lpTemplateName", ctypes.c_wchar_p),
                    ("pvReserved", ctypes.c_void_p),
                    ("dwReserved", ctypes.c_uint32),
                    ("FlagsEx", ctypes.c_uint32),
                ]

            buffer = ctypes.create_unicode_buffer(4096)
            filt = "Imágenes\0*.png;*.jpg;*.jpeg;*.webp;*.bmp\0Todos\0*.*\0\0"
            ofn = OPENFILENAMEW()
            ofn.lStructSize = ctypes.sizeof(OPENFILENAMEW)
            ofn.lpstrFilter = filt
            ofn.lpstrFile = ctypes.cast(buffer, ctypes.c_wchar_p)
            ofn.nMaxFile = 4096
            ofn.lpstrTitle = "Seleccionar imagen de mapa"
            ofn.Flags = 0x00000008 | 0x00001000 | 0x00080000  # OFN_PATHMUSTEXIST | OFN_FILEMUSTEXIST | OFN_EXPLORER
            ok = ctypes.windll.comdlg32.GetOpenFileNameW(ctypes.byref(ofn))
            if ok:
                return buffer.value
        except Exception:
            pass
        return ""

    def _import_map_image(self, image_path, source_cell_px):
        if not image_path or not os.path.isfile(image_path):
            return False, "Ruta inválida. Verifica que el archivo exista."
        try:
            src_cell = max(4, int(source_cell_px or 32))
        except Exception:
            src_cell = 32
        try:
            img = PILImage.open(image_path).convert("RGBA")
        except Exception as exc:
            return False, f"No se pudo abrir la imagen.\n{exc}"

        width, height = img.size
        cols = width // src_cell
        rows = height // src_cell
        if cols <= 0 or rows <= 0:
            return False, "La celda es demasiado grande para esa imagen."
        max_cells = 12000
        if cols * rows > max_cells:
            return False, f"El mapa resultante es demasiado grande ({cols}x{rows}). Aumenta el tamaño de celda o usa una imagen menor."

        base_name = self._sanitize_filename(os.path.splitext(os.path.basename(image_path))[0] or "mapa_importado")
        tiles_root = os.path.join(self._maps_dir, "imported_tiles")
        os.makedirs(tiles_root, exist_ok=True)
        folder_name = f"{base_name}_{int(time.time())}"
        out_dir = os.path.join(tiles_root, folder_name)
        os.makedirs(out_dir, exist_ok=True)

        rel_tiles = [["" for _ in range(cols)] for _ in range(rows)]
        for r in range(rows):
            for c in range(cols):
                left = c * src_cell
                top = r * src_cell
                crop = img.crop((left, top, left + src_cell, top + src_cell))
                tile_name = f"tile_{r}_{c}.png"
                tile_abs = os.path.join(out_dir, tile_name)
                crop.save(tile_abs, "PNG")
                rel_tiles[r][c] = os.path.join("saves", "maps", "imported_tiles", folder_name, tile_name)

        self.map_config["name"] = base_name
        self.map_config["cols"] = cols
        self.map_config["rows"] = rows
        if hasattr(self, "map_name_input"):
            self.map_name_input.text = str(base_name)
        if hasattr(self, "cols_input"):
            self.cols_input.text = str(cols)
        if hasattr(self, "rows_input"):
            self.rows_input.text = str(rows)

        self._apply_map_config()
        self.map_tiles = rel_tiles
        self.map_tile_rotations = [[0 for _ in range(cols)] for _ in range(rows)]
        self.map_overlay_tiles = [["" for _ in range(cols)] for _ in range(rows)]
        self.map_overlay_rotations = [[0 for _ in range(cols)] for _ in range(rows)]
        self.map_overlay_widths = [[1 for _ in range(cols)] for _ in range(rows)]
        self.map_overlay_heights = [[1 for _ in range(cols)] for _ in range(rows)]
        self.map_walls = set()
        self._refresh_map_cells()
        self._refresh_wall_overlay()
        self._dirty = True
        self._loaded_map_filename = ""
        return True, f"Imagen importada en {cols}x{rows} celdas (celda fuente: {src_cell}px)."

    def _toggle_map_flag(self, key):
        self.map_config[key] = not bool(self.map_config.get(key))
        if hasattr(self, "grid_toggle"):
            self.grid_toggle.text = "Grid: Sí" if self.map_config["show_grid"] else "Grid: No"
        if hasattr(self, "wall_toggle"):
            self.wall_toggle.text = "Paredes: Sí" if self.map_config["wall_mode"] else "Paredes: No"
        if key == "show_grid":
            self._apply_map_config()

    def _set_texture_filter_mode(self, mode):
        selected = "pixel" if str(mode or "").strip().lower() == "pixel" else "smooth"
        self.map_config["texture_filter"] = selected
        self.ui_prefs["map_texture_filter"] = selected
        self._save_ui_prefs()
        if hasattr(self, "texture_filter_button"):
            self.texture_filter_button.text = "Pixel perfect" if selected == "pixel" else "Suavizado"
        for texture in list(getattr(self, "_source_texture_cache", {}).values()):
            self._apply_texture_filter_to_texture(texture)
        self._refresh_map_cells()
        self._mark_dirty()

    def _set_numeric_config(self, key, value, minimum):
        try:
            parsed = max(minimum, int(value))
        except Exception:
            return
        self.map_config[key] = parsed

    def _toggle_export_flag(self, key):
        self.export_config[key] = not bool(self.export_config.get(key))
        self.ui_prefs["map_export"] = dict(self.export_config)
        self._save_ui_prefs()
        if hasattr(self, "_export_grid_toggle"):
            self._export_grid_toggle.text = "Grid: Sí" if self.export_config["with_grid"] else "Grid: No"

    def _set_export_dimensions(self, width_val, height_val):
        try:
            width_px = max(0, int(width_val or 0))
        except Exception:
            width_px = 0
        try:
            height_px = max(0, int(height_val or 0))
        except Exception:
            height_px = 0
        self.export_config["width_px"] = width_px
        self.export_config["height_px"] = height_px
        self.ui_prefs["map_export"] = dict(self.export_config)
        self._save_ui_prefs()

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
            height=dp(520),
            pos=(-self._side_tab_panel_w, 0),
        )
        with self._side_tab_panel.canvas.before:
            Color(0.16, 0.10, 0.09, 0.97)
            self._side_tab_panel_bg = RoundedRectangle(
                pos=self._side_tab_panel.pos, size=self._side_tab_panel.size, radius=[12]
            )
        with self._side_tab_panel.canvas.after:
            Color(0.90, 0.76, 0.62, 0.18)
            self._side_tab_panel_border = Line(rounded_rectangle=(self._side_tab_panel.x, self._side_tab_panel.y, self._side_tab_panel.width, self._side_tab_panel.height, 12), width=1.1)
            Color(0.44, 0.30, 0.24, 0.28)
            self._side_tab_panel_inner = Line(rounded_rectangle=(self._side_tab_panel.x + dp(4), self._side_tab_panel.y + dp(4), self._side_tab_panel.width - dp(8), self._side_tab_panel.height - dp(8), 10), width=0.9)
        self._side_tab_panel.bind(
            pos=lambda inst, _v: (
                setattr(self._side_tab_panel_bg, "pos", inst.pos),
                setattr(self._side_tab_panel_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 12)),
                setattr(self._side_tab_panel_inner, "rounded_rectangle", (inst.x + dp(4), inst.y + dp(4), max(0, inst.width - dp(8)), max(0, inst.height - dp(8)), 10)),
            ),
            size=lambda inst, _v: (
                setattr(self._side_tab_panel_bg, "size", inst.size),
                setattr(self._side_tab_panel_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, 12)),
                setattr(self._side_tab_panel_inner, "rounded_rectangle", (inst.x + dp(4), inst.y + dp(4), max(0, inst.width - dp(8)), max(0, inst.height - dp(8)), 10)),
            ),
        )

        self.btn_textures_panel = GoldButton(text="Opciones", size_hint_y=None, height=dp(40))
        self._style_panel_button(self.btn_textures_panel)
        self.btn_textures_panel.bind(on_release=lambda _x: self._open_textures_side())
        self._side_tab_panel.add_widget(self.btn_textures_panel)

        self.btn_tutorial = GoldButton(text="Tutorial", size_hint_y=None, height=dp(40))
        self._style_panel_button(self.btn_tutorial)
        self.btn_tutorial.bind(on_release=lambda _x: self.start_tutorial())
        self._side_tab_panel.add_widget(self.btn_tutorial)

        self._side_tab_panel.add_widget(Label(text="Recientes", font_name="MonBold", size_hint_y=None, height=dp(24)))
        self.recent_maps_box = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        self.recent_maps_box.bind(minimum_height=self.recent_maps_box.setter("height"))
        self._side_tab_panel.add_widget(self.recent_maps_box)
        self._refresh_recent_maps_ui()

        self.btn_save = GoldButton(text="Guardar", size_hint_y=None, height=dp(40))
        self.btn_load = GoldButton(text="Cargar", size_hint_y=None, height=dp(40))
        self.btn_export = GoldButton(text="Exportar", size_hint_y=None, height=dp(40))
        self._style_panel_button(self.btn_save)
        self._style_panel_button(self.btn_load)
        self._style_panel_button(self.btn_export)
        self.btn_save.bind(on_release=self._save_map_file)
        self.btn_load.bind(on_release=self._load_map_file)
        self.btn_export.bind(on_release=self._show_export_dialog)
        self._side_tab_panel.add_widget(self.btn_save)
        self._side_tab_panel.add_widget(self.btn_load)
        self._side_tab_panel.add_widget(self.btn_export)

        self.btn_menu = GoldButton(text="Menu", size_hint_y=None, height=dp(40))
        self._style_panel_button(self.btn_menu, fill=(0.36, 0.18, 0.18, 0.96))
        self.btn_menu.bind(on_release=self.go_to_menu)
        self._side_tab_panel.add_widget(self.btn_menu)

        self._side_tab_overlay.add_widget(self._side_tab_panel)

        self._side_tab_handle = GoldButton(
            text="≡",
            size_hint=(None, None),
            size=(dp(46), dp(46)),
            pos=(dp(10), max(dp(16), self.height - dp(120))),
            font_size=sp(16),
        )
        self._style_panel_button(self._side_tab_handle, fill=(0.36, 0.18, 0.18, 0.96))
        self._side_tab_handle.bind(on_release=lambda _x: self.toggle_side_tab())
        self._side_tab_overlay.add_widget(self._side_tab_handle)
        self.bind(size=lambda *_: self._update_side_tab_geometry(), pos=lambda *_: self._update_side_tab_geometry())
        self._update_side_tab_geometry()

    def _update_side_tab_geometry(self):
        top_margin = dp(10)
        self._side_tab_handle.pos = (dp(10), self.height - self._side_tab_handle.height - top_margin)
        panel_y = max(dp(10), self.height - self._side_tab_panel.height - top_margin)
        panel_x = dp(10) + self._side_tab_handle.width + dp(8) if self._side_tab_open else -self._side_tab_panel.width
        self._side_tab_panel.pos = (panel_x, panel_y)
        if self._side_tab_open:
            self._side_tab_scrim.size = self.size
            self._side_tab_scrim.pos = self.pos
            self._side_tab_scrim.disabled = False
            self._side_tab_scrim.opacity = 1
        else:
            self._side_tab_scrim.size = (0, 0)
            self._side_tab_scrim.pos = (-10000, -10000)
            self._side_tab_scrim.disabled = True
            self._side_tab_scrim.opacity = 0

    def toggle_side_tab(self):
        if self._side_tab_open:
            self.close_side_tab()
        else:
            self.open_side_tab()

    def open_side_tab(self):
        self._side_tab_open = True
        self._update_side_tab_geometry()

    def close_side_tab(self):
        self._side_tab_open = False
        self._update_side_tab_geometry()

    def go_to_menu(self, *_args):
        self.close_side_tab()
        if self.manager:
            self.manager.current = "menu"

    def _open_textures_side(self):
        self.close_side_tab()
        self._set_tab("texturas")
        self.open_top_tabs()
