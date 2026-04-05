import json
import json
import os
import random

from kivy.app import App
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.button import Button as KivyButton
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.graphics import Color, Rectangle, RoundedRectangle, Line
from kivy.metrics import dp, sp
from kivy.core.window import Window
from kivy.core.image import Image as CoreImage
from kivy.clock import Clock

from widgets.visual_widgets import GoldButton, RoundedBlock
from characterworkbench.ui.utils import saves_path
from network.party_client import PartyClient


class SessionCell(Widget):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            Color(52 / 255, 56 / 255, 68 / 255, 1)
            self._bg = Rectangle(pos=self.pos, size=self.size)
            self._base_color = Color(1, 1, 1, 0)
            self._base_rect = Rectangle(pos=self.pos, size=self.size, texture=None)
            self._overlay_color = Color(1, 1, 1, 0)
            self._overlay_rect = Rectangle(pos=self.pos, size=self.size, texture=None)
        self.bind(pos=self._update_canvas, size=self._update_canvas)

    def _update_canvas(self, *_args):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._base_rect.pos = self.pos
        self._base_rect.size = self.size
        self._overlay_rect.pos = self.pos
        self._overlay_rect.size = self.size

    def _rotate_tex_coords(self, texture, steps):
        coords = list(texture.tex_coords[:])
        pairs = [(coords[i], coords[i + 1]) for i in range(0, 8, 2)]
        steps = int(steps or 0) % 4
        if steps == 1:
            pairs = [pairs[1], pairs[2], pairs[3], pairs[0]]
        elif steps == 2:
            pairs = [pairs[2], pairs[3], pairs[0], pairs[1]]
        elif steps == 3:
            pairs = [pairs[3], pairs[0], pairs[1], pairs[2]]
        flat = []
        for u, v in pairs:
            flat.extend([u, v])
        return flat

    def _set_rect(self, rect, color, texture, rotation_steps=0):
        rect.texture = texture
        if texture is None:
            color.rgba = (1, 1, 1, 0)
        else:
            color.rgba = (1, 1, 1, 1)
            rect.tex_coords = self._rotate_tex_coords(texture, rotation_steps)

    def set_textures(self, base_texture=None, overlay_texture=None, base_rotation=0, overlay_rotation=0):
        self._set_rect(self._base_rect, self._base_color, base_texture, base_rotation)
        self._set_rect(self._overlay_rect, self._overlay_color, overlay_texture, overlay_rotation)
        self.canvas.ask_update()


class SessionScrollView(ScrollView):
    def __init__(self, screen, **kwargs):
        super().__init__(**kwargs)
        self.screen = screen


class BattleToken(Widget):
    def __init__(self, image_path="", label="", **kwargs):
        self._screen = kwargs.pop("screen", None)
        super().__init__(**kwargs)
        self.size_hint = (None, None)
        self.size = kwargs.get("size", (dp(52), dp(52)))
        self.image_path = image_path
        self.label = label
        self._dragging = False
        self._press_armed = False
        self._drag_offset = (0, 0)
        self._hold_event = None
        self._texture = None
        if image_path and os.path.isfile(image_path):
            try:
                self._texture = CoreImage(image_path).texture
            except Exception:
                self._texture = None
        with self.canvas.before:
            Color(0.92, 0.74, 0.18, 1)
            self._border = Rectangle(pos=self.pos, size=self.size)
            Color(0.15, 0.16, 0.22, 1)
            self._bg = Rectangle(pos=(self.x + dp(2), self.y + dp(2)), size=(self.width - dp(4), self.height - dp(4)))
            self._img_color = Color(1, 1, 1, 1 if self._texture else 0)
            self._img = Rectangle(
                pos=(self.x + dp(4), self.y + dp(4)),
                size=(self.width - dp(8), self.height - dp(8)),
                texture=self._texture,
            )
        self.bind(pos=self._update_canvas, size=self._update_canvas)

    def _update_canvas(self, *_args):
        self._border.pos = self.pos
        self._border.size = self.size
        self._bg.pos = (self.x + dp(2), self.y + dp(2))
        self._bg.size = (self.width - dp(4), self.height - dp(4))
        self._img.pos = (self.x + dp(4), self.y + dp(4))
        self._img.size = (self.width - dp(8), self.height - dp(8))

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        self._press_armed = True
        parent = self.parent
        if parent is not None:
            local_x, local_y = parent.to_widget(touch.x, touch.y)
            self._drag_offset = (local_x - self.x, local_y - self.y)
        else:
            self._drag_offset = (touch.x - self.x, touch.y - self.y)
        self._hold_event = Clock.schedule_once(lambda _dt: self._activate_drag(), 0.2)
        return True

    def _activate_drag(self):
        if self._press_armed:
            self._dragging = True

    def on_touch_move(self, touch):
        if not self._dragging:
            return False
        parent = self.parent
        if parent is None:
            return False
        local_x, local_y = parent.to_widget(touch.x, touch.y)
        self.pos = (local_x - self._drag_offset[0], local_y - self._drag_offset[1])
        return True

    def on_touch_up(self, touch):
        if self._hold_event is not None:
            self._hold_event.cancel()
            self._hold_event = None
        was_dragging = self._dragging
        self._press_armed = False
        self._dragging = False
        if was_dragging and self._screen is not None:
            self._screen._snap_token_to_grid(self)
        return was_dragging or self.collide_point(*touch.pos)


class MapSessionScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._maps_dir = os.path.join("saves", "maps")
        self._dm_saves_dir = saves_path("rollforge_main")
        self._thumb_texture_cache = {}
        self._texture_meta = {}
        self._session_tokens = []
        self._space_down = False
        self._fog_visible = False
        self.map_config = {
            "name": "Sin mapa",
            "cols": 1,
            "rows": 1,
            "cell_px": 32,
            "show_grid": True,
        }
        self.map_tiles = []
        self.map_tile_rotations = []
        self.map_overlay_tiles = []
        self.map_overlay_rotations = []
        self.map_walls = set()
        self.map_cell_widgets = []
        self._loaded_map_filename = ""
        self._dice_window = None
        self._dice_drag = {"active": False, "offset": (0, 0)}
        self._party_client = None
        self._party_host = "127.0.0.1"
        self._party_port = 8765
        self._room_id = ""
        self._player_id = ""
        self._party_role = ""

        root = BoxLayout(orientation="vertical", spacing=dp(6), padding=(dp(52), dp(10), dp(10), dp(10)))
        with root.canvas.before:
            Color(20 / 255, 21 / 255, 28 / 255, 1)
            self._bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda *_: self._sync_bg(root), size=lambda *_: self._sync_bg(root))

        header = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        self.title_label = Label(text="Partida", font_name="MonBold", font_size=sp(20), halign="left", valign="middle")
        self.title_label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        self.map_name_label = Label(text="Sin mapa cargado", font_name="MonSemiBold", font_size=sp(14), halign="right", valign="middle")
        self.map_name_label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        header.add_widget(self.title_label)
        header.add_widget(self.map_name_label)
        root.add_widget(header)

        body = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint=(1, 1))

        self.left_panel = RoundedBlock(
            bg_color=(27 / 255, 28 / 255, 36 / 255, 1),
            orientation="vertical",
            size_hint=(None, 1),
            width=dp(136),
            spacing=dp(6),
            padding=dp(8),
        )
        self.left_panel.add_widget(Label(text="Tokens", font_name="MonBold", size_hint_y=None, height=dp(32)))
        self.btn_tokens = GoldButton(text="Tokens", size_hint_y=None, height=dp(40))
        self.btn_tokens.bind(on_release=self._open_tokens_popup)
        self.left_panel.add_widget(self.btn_tokens)
        self.left_panel.add_widget(Label(text=""))
        body.add_widget(self.left_panel)

        self.map_panel = RoundedBlock(
            bg_color=(27 / 255, 28 / 255, 36 / 255, 1),
            orientation="vertical",
            size_hint=(1, 1),
            spacing=dp(6),
            padding=dp(4),
        )
        self.map_scroll = SessionScrollView(self, size_hint=(1, 1), do_scroll_x=False, do_scroll_y=False)
        self.map_canvas = FloatLayout(size_hint=(None, None))
        self.map_scroll.add_widget(self.map_canvas)
        self.map_panel.add_widget(self.map_scroll)
        body.add_widget(self.map_panel)

        self.right_panel = RoundedBlock(
            bg_color=(27 / 255, 28 / 255, 36 / 255, 1),
            orientation="vertical",
            size_hint=(None, 1),
            width=dp(136),
            spacing=dp(6),
            padding=dp(8),
        )
        self.right_panel.add_widget(Label(text="Partida", font_name="MonBold", size_hint_y=None, height=dp(32)))
        self.room_label = Label(text="Sala: -", font_name="MonSemiBold", size_hint_y=None, height=dp(28))
        self.right_panel.add_widget(self.room_label)
        btn_create_room = GoldButton(text="Crear sala", size_hint_y=None, height=dp(40))
        btn_join_room = GoldButton(text="Unirse", size_hint_y=None, height=dp(40))
        btn_dice = GoldButton(text="Dados", size_hint_y=None, height=dp(40))
        self.btn_fog = GoldButton(text="Niebla: Off", size_hint_y=None, height=dp(40))
        btn_load = GoldButton(text="Cargar", size_hint_y=None, height=dp(40))
        btn_leave = GoldButton(text="Salir sala", size_hint_y=None, height=dp(40))
        btn_menu = GoldButton(text="Menu", size_hint_y=None, height=dp(40))
        btn_create_room.bind(on_release=self._open_create_room_popup)
        btn_join_room.bind(on_release=self._open_join_room_popup)
        btn_dice.bind(on_release=self._open_dice_popup)
        self.btn_fog.bind(on_release=self._toggle_fog)
        btn_load.bind(on_release=self._load_map_file)
        btn_leave.bind(on_release=self._leave_room)
        btn_menu.bind(on_release=self.go_to_menu)
        self.right_panel.add_widget(btn_create_room)
        self.right_panel.add_widget(btn_join_room)
        self.right_panel.add_widget(btn_dice)
        self.right_panel.add_widget(self.btn_fog)
        self.right_panel.add_widget(btn_load)
        self.right_panel.add_widget(btn_leave)
        self.right_panel.add_widget(btn_menu)
        self.right_panel.add_widget(Label(text=""))
        body.add_widget(self.right_panel)

        root.add_widget(body)

        self._main_stack = FloatLayout()
        self._main_stack.add_widget(root)
        self.add_widget(self._main_stack)
        self._render_empty_canvas()
        Window.bind(on_key_down=self._on_key_down, on_key_up=self._on_key_up)

    def _sync_bg(self, root):
        self._bg.pos = root.pos
        self._bg.size = root.size

    def go_to_menu(self, *_args):
        if self.manager:
            self.manager.current = "menu"

    def on_leave(self, *_args):
        self._space_down = False
        self.map_scroll.do_scroll_x = False
        self.map_scroll.do_scroll_y = False

    def _on_key_down(self, _window, key, _scancode, _codepoint, _modifiers):
        if not self.get_root_window():
            return False
        if key == 32:
            self._space_down = True
            self.map_scroll.do_scroll_x = True
            self.map_scroll.do_scroll_y = True
            return True
        return False

    def _on_key_up(self, _window, key, _scancode):
        if key == 32:
            self._space_down = False
            self.map_scroll.do_scroll_x = False
            self.map_scroll.do_scroll_y = False
            return True
        return False

    def _set_room_label(self, text):
        if hasattr(self, "room_label"):
            self.room_label.text = text

    def _close_party_client(self):
        if self._party_client is not None:
            try:
                self._party_client.close()
            except Exception:
                pass
        self._party_client = None
        self._room_id = ""
        self._player_id = ""
        self._party_role = ""
        self._set_room_label("Sala: -")

    def _on_party_status(self, status):
        Clock.schedule_once(lambda _dt: self._handle_party_status(status), 0)

    def _handle_party_status(self, status):
        if status in ("disconnected", "closed"):
            self._close_party_client()

    def _on_party_message(self, payload):
        Clock.schedule_once(lambda _dt: self._handle_party_message(payload), 0)

    def _handle_party_message(self, payload):
        msg_type = payload.get("type")
        if msg_type == "room_created":
            self._room_id = str(payload.get("room_id", ""))
            self._player_id = str(payload.get("player_id", ""))
            self._party_role = "dm"
            self._set_room_label(f"Sala: {self._room_id}")
        elif msg_type == "room_joined":
            self._room_id = str(payload.get("room_id", ""))
            self._player_id = str(payload.get("player_id", ""))
            self._party_role = "player"
            self._set_room_label(f"Sala: {self._room_id}")
            state = payload.get("state") or {}
            if state.get("map_data"):
                self._apply_loaded_map(state["map_data"])
        elif msg_type == "map_loaded":
            map_data = payload.get("map_data") or {}
            if map_data:
                self._apply_loaded_map(map_data)
        elif msg_type == "token_upserted":
            self._upsert_remote_token(payload.get("token") or {})
        elif msg_type == "token_moved":
            self._move_remote_token(
                str(payload.get("token_id", "")),
                float(payload.get("x", 0)),
                float(payload.get("y", 0)),
            )
        elif msg_type == "token_resized":
            self._resize_remote_token(str(payload.get("token_id", "")), int(payload.get("size_cells", 1)))
        elif msg_type == "error":
            self._show_info_popup("Red", str(payload.get("message", "Error de conexión.")))

    def _ensure_party_client(self, host, port):
        if self._party_client is not None and self._party_host == host and self._party_port == int(port):
            return self._party_client
        self._close_party_client()
        self._party_host = host
        self._party_port = int(port)
        self._party_client = PartyClient(host, int(port), on_message=self._on_party_message, on_status=self._on_party_status)
        self._party_client.connect()
        return self._party_client

    def _open_create_room_popup(self, *_args):
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        host_input = TextInput(text=self._party_host, multiline=False, font_name="MonSemiBold")
        port_input = TextInput(text=str(self._party_port), multiline=False, input_filter="int", font_name="MonSemiBold")
        name_input = TextInput(text="DM", multiline=False, font_name="MonSemiBold")
        for title, widget in (("Host", host_input), ("Puerto", port_input), ("Nombre", name_input)):
            row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
            row.add_widget(Label(text=title, font_name="MonBold", size_hint_x=None, width=dp(80)))
            row.add_widget(widget)
            content.add_widget(row)
        buttons = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        btn_ok = GoldButton(text="Crear")
        btn_cancel = GoldButton(text="Cancelar")
        buttons.add_widget(btn_ok)
        buttons.add_widget(btn_cancel)
        content.add_widget(buttons)
        popup = Popup(title="Crear sala", content=content, size_hint=(None, None), size=(dp(420), dp(240)))

        def _do_create(*_args):
            try:
                client = self._ensure_party_client(host_input.text.strip() or "127.0.0.1", int(port_input.text or "8765"))
                client.send({"type": "create_room", "display_name": name_input.text.strip() or "DM"})
                popup.dismiss()
            except Exception as exc:
                self._show_info_popup("Red", f"No se pudo crear la sala.\n{exc}")

        btn_ok.bind(on_release=_do_create)
        btn_cancel.bind(on_release=popup.dismiss)
        popup.open()

    def _open_join_room_popup(self, *_args):
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        host_input = TextInput(text=self._party_host, multiline=False, font_name="MonSemiBold")
        port_input = TextInput(text=str(self._party_port), multiline=False, input_filter="int", font_name="MonSemiBold")
        room_input = TextInput(text="", multiline=False, font_name="MonSemiBold")
        name_input = TextInput(text="Jugador", multiline=False, font_name="MonSemiBold")
        for title, widget in (("Host", host_input), ("Puerto", port_input), ("Sala", room_input), ("Nombre", name_input)):
            row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
            row.add_widget(Label(text=title, font_name="MonBold", size_hint_x=None, width=dp(80)))
            row.add_widget(widget)
            content.add_widget(row)
        buttons = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        btn_ok = GoldButton(text="Unirse")
        btn_cancel = GoldButton(text="Cancelar")
        buttons.add_widget(btn_ok)
        buttons.add_widget(btn_cancel)
        content.add_widget(buttons)
        popup = Popup(title="Unirse a sala", content=content, size_hint=(None, None), size=(dp(420), dp(280)))

        def _do_join(*_args):
            try:
                client = self._ensure_party_client(host_input.text.strip() or "127.0.0.1", int(port_input.text or "8765"))
                client.send(
                    {
                        "type": "join_room",
                        "room_id": room_input.text.strip().upper(),
                        "display_name": name_input.text.strip() or "Jugador",
                        "role": "player",
                    }
                )
                popup.dismiss()
            except Exception as exc:
                self._show_info_popup("Red", f"No se pudo unir a la sala.\n{exc}")

        btn_ok.bind(on_release=_do_join)
        btn_cancel.bind(on_release=popup.dismiss)
        popup.open()

    def _leave_room(self, *_args):
        if self._party_client is not None:
            try:
                self._party_client.send({"type": "leave_room"})
            except Exception:
                pass
        self._close_party_client()

    def _to_fs_path(self, path):
        return os.path.abspath(os.path.normpath(path)) if path else ""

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

    def _get_texture_meta_for_path(self, texture_path):
        fs_path = self._to_fs_path(texture_path)
        if not fs_path or not os.path.isfile(fs_path):
            return {}
        meta = self._texture_meta.get(fs_path)
        if meta:
            return meta
        meta = {"name": os.path.splitext(os.path.basename(fs_path))[0], "source": fs_path, "thumb": fs_path}
        self._texture_meta[fs_path] = meta
        return meta

    def _list_available_tokens(self):
        tokens = []
        if not os.path.isdir(self._dm_saves_dir):
            return tokens
        for fname in sorted(os.listdir(self._dm_saves_dir)):
            if not fname.lower().endswith(".json"):
                continue
            path = os.path.join(self._dm_saves_dir, fname)
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    payload = json.load(fh)
            except Exception:
                continue
            for idx, card in enumerate(payload.get("sheet_cards", [])):
                sheet_state = card.get("sheet_state") or {}
                text_inputs = card.get("text_inputs") or []
                level_value = "1"
                if len(text_inputs) > 4 and str(text_inputs[4]).strip():
                    level_value = str(text_inputs[4]).strip()
                tokens.append(
                    {
                        "id": f"{fname}:{idx}",
                        "name": str(card.get("card_name") or "Ficha"),
                        "class_value": str(sheet_state.get("class_value") or "").strip(),
                        "level": level_value,
                        "image_path": self._to_fs_path(card.get("card_image") or ""),
                        "source_save": fname,
                    }
                )
        return tokens

    def _add_token_to_map(self, token_data, broadcast=True):
        image_path = token_data.get("image_path", "")
        label = token_data.get("name", "Token")
        cell_px = max(8, int(self.map_config.get("cell_px", 32)))
        size_cells = max(1, int(token_data.get("size_cells", 1) or 1))
        token = BattleToken(image_path=image_path, label=label, size=(cell_px * size_cells, cell_px * size_cells), screen=self)
        center_x = max(dp(12), (self.map_canvas.width - token.width) / 2)
        center_y = max(dp(12), (self.map_canvas.height - token.height) / 2)
        token.pos = (center_x, center_y)
        token.token_id = str(token_data.get("token_id") or f"tk_local_{len(self._session_tokens)+1}")
        token.size_cells = size_cells
        self._session_tokens.append(
            {
                "widget": token,
                "token_id": token.token_id,
                "name": label,
                "class_value": token_data.get("class_value", ""),
                "level": token_data.get("level", "1"),
                "image_path": image_path,
            }
        )
        self.map_canvas.add_widget(token)
        if broadcast and self._party_client is not None and self._room_id:
            try:
                self._party_client.send(
                    {
                        "type": "upsert_token",
                        "token_id": token.token_id,
                        "owner_player_id": self._player_id,
                        "name": label,
                        "class_value": token_data.get("class_value", ""),
                        "level": int(token_data.get("level", 1) or 1),
                        "image_path": image_path,
                        "x": float(token.x),
                        "y": float(token.y),
                        "size_cells": int(size_cells),
                    }
                )
            except Exception:
                pass

    def _confirm_add_token(self, token_data, list_popup):
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        text = f"Agregar al mapa:\n{token_data.get('name', 'Ficha')}\n{token_data.get('class_value', '')}  Lvl {token_data.get('level', '1')}"
        content.add_widget(Label(text=text, font_name="MonSemiBold"))
        buttons = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        btn_yes = GoldButton(text="Agregar")
        btn_no = GoldButton(text="Cancelar")
        buttons.add_widget(btn_yes)
        buttons.add_widget(btn_no)
        content.add_widget(buttons)
        popup = Popup(title="Confirmar token", content=content, size_hint=(None, None), size=(dp(420), dp(210)))

        def _do_add(*_args):
            self._add_token_to_map(token_data)
            popup.dismiss()
            list_popup.dismiss()

        btn_yes.bind(on_release=_do_add)
        btn_no.bind(on_release=popup.dismiss)
        popup.open()

    def _find_token_widget(self, token_id):
        for entry in self._session_tokens:
            widget = entry.get("widget")
            if widget is not None and getattr(widget, "token_id", "") == token_id:
                return widget
        return None

    def _upsert_remote_token(self, token_data):
        token_id = str(token_data.get("token_id", ""))
        existing = self._find_token_widget(token_id)
        if existing is not None:
            existing.pos = (float(token_data.get("x", existing.x)), float(token_data.get("y", existing.y)))
            self._resize_remote_token(token_id, int(token_data.get("size_cells", getattr(existing, "size_cells", 1) or 1)))
            return
        self._add_token_to_map(token_data, broadcast=False)
        widget = self._find_token_widget(token_id)
        if widget is not None:
            widget.pos = (float(token_data.get("x", widget.x)), float(token_data.get("y", widget.y)))

    def _move_remote_token(self, token_id, x, y):
        widget = self._find_token_widget(token_id)
        if widget is not None:
            widget.pos = (x, y)

    def _resize_remote_token(self, token_id, size_cells):
        widget = self._find_token_widget(token_id)
        if widget is None:
            return
        cell_px = max(8, int(self.map_config.get("cell_px", 32)))
        size_cells = max(1, int(size_cells or 1))
        widget.size_cells = size_cells
        widget.size = (cell_px * size_cells, cell_px * size_cells)

    def _open_tokens_popup(self, *_args):
        tokens = self._list_available_tokens()
        if not tokens:
            self._show_info_popup("Sin tokens", "No hay fichas guardadas en Herramientas DM.")
            return
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        scroll = ScrollView(size_hint=(1, 1))
        lst = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        lst.bind(minimum_height=lst.setter("height"))
        popup = Popup(title="Tokens", content=content, size_hint=(None, None), size=(dp(520), dp(480)))
        for token in tokens:
            row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
            label = f"{token['name']} | {token['class_value'] or 'Sin clase'} | Lvl {token['level']}"
            btn = GoldButton(text=label)
            btn.bind(on_release=lambda _x, t=token: self._confirm_add_token(t, popup))
            row.add_widget(btn)
            lst.add_widget(row)
        scroll.add_widget(lst)
        btn_close = GoldButton(text="Cerrar", size_hint_y=None, height=dp(40))
        btn_close.bind(on_release=popup.dismiss)
        content.add_widget(scroll)
        content.add_widget(btn_close)
        popup.open()

    def _render_empty_canvas(self):
        self.map_canvas.clear_widgets()
        self._session_tokens = []
        self.map_canvas.size = (dp(320), dp(240))
        self.map_canvas.canvas.after.clear()
        self.map_name_label.text = "Sin mapa cargado"
        self._refresh_fog_overlay()

    def _normalize_wall_segment(self, node_a, node_b):
        if not node_a or not node_b or node_a == node_b:
            return None
        return tuple(sorted((tuple(node_a), tuple(node_b))))

    def _node_to_canvas_pos(self, node):
        row, col = node
        cell_px = int(self.map_config.get("cell_px", 32))
        spacing = dp(1) if self.map_config.get("show_grid", True) else 0
        padding = dp(1) if self.map_config.get("show_grid", True) else 0
        step = cell_px + spacing
        x = padding + col * step
        y = self.map_canvas.height - padding - row * step
        return x, y

    def _snap_token_to_grid(self, token):
        cell_px = int(self.map_config.get("cell_px", 32))
        spacing = dp(1) if self.map_config.get("show_grid", True) else 0
        padding = dp(1) if self.map_config.get("show_grid", True) else 0
        step = cell_px + spacing
        local_x = token.x
        local_y = token.y
        if local_x < padding or local_y < padding:
            return
        col = round((local_x - padding) / step)
        row_from_bottom = round((local_y - padding) / step)
        rows = int(self.map_config.get("rows", 1))
        cols = int(self.map_config.get("cols", 1))
        col = min(max(col, 0), max(0, cols - 1))
        row_from_bottom = min(max(row_from_bottom, 0), max(0, rows - 1))
        snap_x = padding + col * step
        snap_y = padding + row_from_bottom * step
        token.pos = (snap_x, snap_y)
        if self._party_client is not None and self._room_id and getattr(token, "token_id", ""):
            try:
                self._party_client.send(
                    {
                        "type": "move_token",
                        "token_id": token.token_id,
                        "x": float(token.x),
                        "y": float(token.y),
                    }
                )
            except Exception:
                pass

    def _refresh_map_cells(self):
        rows = len(self.map_tiles)
        cols = len(self.map_tiles[0]) if rows else 0
        for r in range(rows):
            for c in range(cols):
                cell = self.map_cell_widgets[r][c]
                base_meta = self._get_texture_meta_for_path(self.map_tiles[r][c]) if self.map_tiles[r][c] else {}
                overlay_meta = self._get_texture_meta_for_path(self.map_overlay_tiles[r][c]) if self.map_overlay_tiles[r][c] else {}
                base_thumb = base_meta.get("thumb", "")
                overlay_thumb = overlay_meta.get("thumb", "")
                cell.set_textures(
                    self._get_thumb_texture(base_thumb) if base_thumb else None,
                    self._get_thumb_texture(overlay_thumb) if overlay_thumb else None,
                    self.map_tile_rotations[r][c] if r < len(self.map_tile_rotations) else 0,
                    self.map_overlay_rotations[r][c] if r < len(self.map_overlay_rotations) else 0,
                )

    def _refresh_wall_overlay(self):
        self.map_canvas.canvas.after.remove_group("walls")

    def _toggle_fog(self, *_args):
        self._fog_visible = not self._fog_visible
        if hasattr(self, "btn_fog"):
            self.btn_fog.text = f"Niebla: {'On' if self._fog_visible else 'Off'}"
        self._refresh_fog_overlay()

    def _refresh_fog_overlay(self):
        self.map_canvas.canvas.after.remove_group("fog")
        if not self._fog_visible:
            return
        with self.map_canvas.canvas.after:
            Color(0, 0, 0, 0.82, group="fog")
            Rectangle(pos=(0, 0), size=self.map_canvas.size, group="fog")

    def _apply_loaded_map(self, payload):
        self.map_config.update(dict(payload.get("config") or {}))
        self.map_config["name"] = payload.get("name") or self.map_config.get("name", "Mapa")
        cols = max(1, int(self.map_config.get("cols", 1)))
        rows = max(1, int(self.map_config.get("rows", 1)))
        cell_px = max(8, int(self.map_config.get("cell_px", 32)))
        spacing = dp(1) if self.map_config.get("show_grid", True) else 0
        padding = dp(1) if self.map_config.get("show_grid", True) else 0

        self.map_tiles = [["" for _ in range(cols)] for _ in range(rows)]
        self.map_tile_rotations = [[0 for _ in range(cols)] for _ in range(rows)]
        self.map_overlay_tiles = [["" for _ in range(cols)] for _ in range(rows)]
        self.map_overlay_rotations = [[0 for _ in range(cols)] for _ in range(rows)]
        self.map_walls = set()

        tiles = payload.get("tiles") or []
        tile_rotations = payload.get("tile_rotations") or []
        overlay_tiles = payload.get("overlay_tiles") or []
        overlay_rotations = payload.get("overlay_rotations") or []
        walls = payload.get("walls") or []

        for r in range(min(rows, len(tiles))):
            for c in range(min(cols, len(tiles[r]))):
                self.map_tiles[r][c] = tiles[r][c]
        for r in range(min(rows, len(tile_rotations))):
            for c in range(min(cols, len(tile_rotations[r]))):
                self.map_tile_rotations[r][c] = int(tile_rotations[r][c] or 0) % 4
        for r in range(min(rows, len(overlay_tiles))):
            for c in range(min(cols, len(overlay_tiles[r]))):
                self.map_overlay_tiles[r][c] = overlay_tiles[r][c]
        for r in range(min(rows, len(overlay_rotations))):
            for c in range(min(cols, len(overlay_rotations[r]))):
                self.map_overlay_rotations[r][c] = int(overlay_rotations[r][c] or 0) % 4
        for seg in walls:
            if isinstance(seg, (list, tuple)) and len(seg) == 2:
                norm = self._normalize_wall_segment(seg[0], seg[1])
                if norm is not None:
                    self.map_walls.add(norm)

        self.map_canvas.clear_widgets()
        self.map_canvas.canvas.after.clear()
        self._session_tokens = []
        self.map_canvas.width = cols * cell_px + max(0, cols - 1) * spacing + 2 * padding
        self.map_canvas.height = rows * cell_px + max(0, rows - 1) * spacing + 2 * padding
        self.map_cell_widgets = []
        for r in range(rows):
            row_widgets = []
            for c in range(cols):
                x = padding + c * (cell_px + spacing)
                y = padding + (rows - 1 - r) * (cell_px + spacing)
                cell = SessionCell(size_hint=(None, None), size=(cell_px, cell_px), pos=(x, y))
                row_widgets.append(cell)
                self.map_canvas.add_widget(cell)
            self.map_cell_widgets.append(row_widgets)
        self.map_name_label.text = self.map_config.get("name", "Mapa")
        self._refresh_map_cells()
        self._refresh_fog_overlay()

    def _list_saved_maps(self):
        if not os.path.isdir(self._maps_dir):
            return []
        return sorted([name for name in os.listdir(self._maps_dir) if name.lower().endswith(".json")])

    def _show_info_popup(self, title, message):
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        content.add_widget(Label(text=message, font_name="MonSemiBold"))
        btn = GoldButton(text="Cerrar", size_hint_y=None, height=dp(40))
        content.add_widget(btn)
        popup = Popup(title=title, content=content, size_hint=(None, None), size=(dp(420), dp(180)))
        btn.bind(on_release=popup.dismiss)
        popup.open()

    def _open_dice_popup(self, *_args):
        if self._dice_window is not None and self._dice_window.parent is not None:
            self._main_stack.remove_widget(self._dice_window)
            self._dice_window = None

        panel = BoxLayout(
            orientation="vertical",
            spacing=dp(8),
            padding=dp(8),
            size_hint=(None, None),
            size=(dp(205), dp(300)),
        )
        with panel.canvas.before:
            Color(0.10, 0.10, 0.12, 0.98)
            panel._bg = RoundedRectangle(pos=panel.pos, size=panel.size, radius=[10])
        panel.bind(
            pos=lambda inst, _v: setattr(inst._bg, "pos", inst.pos),
            size=lambda inst, _v: setattr(inst._bg, "size", inst.size),
        )

        header = BoxLayout(
            orientation="horizontal",
            size_hint=(1, None),
            height=dp(36),
            spacing=dp(6),
            padding=(0, 0, 0, 0),
        )
        lbl_title = Label(text="Dados", font_name="MonBold", font_size=sp(16), halign="left", valign="middle")
        lbl_title.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        btn_close = GoldButton(text="Cerrar", size_hint=(None, 1), width=dp(82), font_size=sp(13))
        header.add_widget(lbl_title)
        header.add_widget(btn_close)
        panel.add_widget(header)

        dice_block = RoundedBlock(
            bg_color=(40 / 255, 42 / 255, 54 / 255, 1),
            orientation="vertical",
            spacing=dp(6),
            padding=dp(6),
            size_hint=(1, 1),
        )

        dice_display = RoundedBlock(
            bg_color=(79 / 255, 109 / 255, 122 / 255, 1),
            orientation="vertical",
            size_hint=(1, None),
            height=dp(84),
            padding=dp(0),
        )
        result_grid = GridLayout(cols=1, spacing=dp(6), padding=dp(8), size_hint=(1, 1))
        result_label = Label(
            text="-",
            font_name="MonBold",
            font_size=sp(24),
            halign="center",
            valign="middle",
            color=(1, 1, 1, 1),
        )
        result_label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        result_grid.add_widget(result_label)
        dice_display.add_widget(result_grid)
        dice_block.add_widget(dice_display)

        qty_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        qty_row.add_widget(Label(text="Cantidad", font_name="MonBold", size_hint_x=None, width=dp(90)))
        qty_input = TextInput(
            text="1",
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
        qty_row.add_widget(qty_input)
        dice_block.add_widget(qty_row)

        dice_grid = GridLayout(cols=3, spacing=dp(4), size_hint=(1, None), height=dp(82))

        def _roll(sides):
            app = App.get_running_app()
            if app and getattr(app, "dice_sound", None):
                try:
                    app.dice_sound.stop()
                    app.dice_sound.play()
                except Exception:
                    pass
            try:
                count = max(1, int(qty_input.text or "1"))
            except Exception:
                count = 1
            rolls = [random.randint(1, sides) for _ in range(count)]
            result_label.text = " + ".join(str(r) for r in rolls) + f" = {sum(rolls)}"

        for sides in (4, 6, 8, 10, 12, 20):
            btn = GoldButton(text=f"d{sides}", font_size=sp(14))
            btn.bind(on_release=lambda _x, s=sides: _roll(s))
            dice_grid.add_widget(btn)
        dice_block.add_widget(dice_grid)

        panel.add_widget(dice_block)

        def _close(*_args):
            if panel.parent is not None:
                self._main_stack.remove_widget(panel)
            self._dice_window = None

        btn_close.bind(on_release=_close)

        def _header_down(_widget, touch):
            if not header.collide_point(*touch.pos):
                return False
            if btn_close.collide_point(*touch.pos):
                return False
            local_x, local_y = self._main_stack.to_widget(*touch.pos)
            self._dice_drag["active"] = True
            self._dice_drag["offset"] = (local_x - panel.x, local_y - panel.y)
            return True

        def _header_move(_widget, touch):
            if not self._dice_drag["active"]:
                return False
            local_x, local_y = self._main_stack.to_widget(*touch.pos)
            panel.pos = (
                local_x - self._dice_drag["offset"][0],
                local_y - self._dice_drag["offset"][1],
            )
            return True

        def _header_up(_widget, _touch):
            if self._dice_drag["active"]:
                self._dice_drag["active"] = False
                return True
            return False

        header.bind(on_touch_down=_header_down, on_touch_move=_header_move, on_touch_up=_header_up)

        panel.pos = (self.width - panel.width - dp(24), self.height - panel.height - dp(90))
        self._dice_window = panel
        self._main_stack.add_widget(panel)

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

        def _do_load(filename):
            path = os.path.join(self._maps_dir, filename)
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    payload = json.load(fh)
                self._loaded_map_filename = filename
                self._apply_loaded_map(payload)
                if self._party_client is not None and self._room_id and self._party_role == "dm":
                    try:
                        self._party_client.send(
                            {
                                "type": "load_map",
                                "map_data": payload,
                                "fog_enabled": bool(self._fog_visible),
                            }
                        )
                    except Exception:
                        pass
                popup.dismiss()
            except Exception as exc:
                self._show_info_popup("Error", f"No se pudo cargar el mapa.\n{exc}")

        for filename in maps:
            btn = GoldButton(text=filename, size_hint_y=None, height=dp(38))
            btn.bind(on_release=lambda _x, fn=filename: _do_load(fn))
            lst.add_widget(btn)
        scroll.add_widget(lst)
        btn_close = GoldButton(text="Cerrar", size_hint_y=None, height=dp(40))
        btn_close.bind(on_release=popup.dismiss)
        content.add_widget(scroll)
        content.add_widget(btn_close)
        popup.open()
