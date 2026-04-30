import asyncio
import hashlib
import json
import json
import math
import os
import random
import socket
import threading
import re
import unicodedata
from datetime import datetime
from openpyxl import load_workbook

from kivy.app import App
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.button import Button as KivyButton
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.textinput import TextInput
from kivy.uix.spinner import Spinner
from kivy.uix.widget import Widget
from kivy.uix.image import Image as KivyImage
from kivy.graphics import Color, Rectangle, RoundedRectangle, Line
from kivy.metrics import dp, sp
from kivy.core.window import Window
from kivy.core.image import Image as CoreImage
from kivy.core.audio import SoundLoader
from kivy.clock import Clock
from kivy.animation import Animation
from kivy.properties import NumericProperty

from widgets.visual_widgets import GoldButton, RoundedBlock
from characterworkbench.ui.components import InventorySlots, InventoryInputRow
from characterworkbench.ui.utils import saves_path, resource_path, data_path
from network.party_client import PartyClient
from systems.cards import CARD_DECKS_DIR
from server.party_server import run_server
from systems.cards import load_cards_for_actor, list_available_decks
from systems.campaign_notes_window import CampaignNotesWindow
from widgets.logic_widgets import ForgeSystem, LootSystem


class SessionCell(Widget):
    def __init__(self, **kwargs):
        self.screen = kwargs.pop("screen", None)
        self.grid_col = kwargs.pop("grid_col", None)
        self.grid_row = kwargs.pop("grid_row", None)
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

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos) and self.screen is not None and self.screen._has_pending_skill_target():
            pending = dict(self.screen._pending_skill_target or {})
            if str(pending.get("target_kind", "") or "") == "cell":
                self.screen._on_cell_target_selected(self)
                return True
        return super().on_touch_down(touch)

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
    heal_glow = NumericProperty(0)
    def __init__(self, image_path="", label="", **kwargs):
        self._screen = kwargs.pop("screen", None)
        self._crop_square = bool(kwargs.pop("crop_square", False))
        super().__init__(**kwargs)
        self.size_hint = (None, None)
        self.size = kwargs.get("size", (dp(52), dp(52)))
        self.image_path = image_path
        self.label = label
        self._dragging = False
        self._press_armed = False
        self._drag_offset = (0, 0)
        self._hold_event = None
        self.combat_attr = ""
        self.stats = {}
        self._drag_origin = (0, 0)
        self._texture = None
        self._selection_number = 0
        self._load_texture(image_path)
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
            self._heal_glow_c = Color(0.32, 0.92, 0.48, 0.0)
            self._heal_glow = Rectangle(pos=self.pos, size=self.size)
        self._selection_label = Label(
            text="",
            font_name="MonExtraBold",
            font_size=sp(16),
            color=(0.98, 0.92, 0.86, 1),
            size_hint=(None, None),
            size=(dp(24), dp(24)),
            halign="center",
            valign="middle",
        )
        self._selection_label.opacity = 0
        self._selection_label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        self.add_widget(self._selection_label)
        self.bind(pos=self._update_canvas, size=self._update_canvas, heal_glow=self._update_canvas)

    def _update_canvas(self, *_args):
        self._border.pos = self.pos
        self._border.size = self.size
        self._bg.pos = (self.x + dp(2), self.y + dp(2))
        self._bg.size = (self.width - dp(4), self.height - dp(4))
        self._img.pos = (self.x + dp(4), self.y + dp(4))
        self._img.size = (self.width - dp(8), self.height - dp(8))
        self._heal_glow.pos = self.pos
        self._heal_glow.size = self.size
        self._heal_glow_c.rgba = (0.32, 0.92, 0.48, max(0.0, float(self.heal_glow or 0)))
        self._selection_label.pos = (self.x + self.width - dp(22), self.y + self.height - dp(22))

    def _load_texture(self, image_path):
        self.image_path = image_path
        self._texture = None
        if image_path and os.path.isfile(image_path):
            try:
                base_tex = CoreImage(image_path).texture
                if base_tex is not None and self._crop_square:
                    side = min(base_tex.width, base_tex.height)
                    self._texture = base_tex.get_region(0, base_tex.height - side, side, side)
                else:
                    self._texture = base_tex
            except Exception:
                self._texture = None
        try:
            self._img.texture = self._texture
            self._img_color.rgba = (1, 1, 1, 1 if self._texture else 0)
        except Exception:
            pass

    def set_image(self, image_path, crop_square=False):
        self._crop_square = bool(crop_square)
        self._load_texture(image_path)

    def set_selection_number(self, value):
        try:
            number = int(value or 0)
        except Exception:
            number = 0
        self._selection_number = number
        if number > 0:
            self._selection_label.text = str(number)
            self._selection_label.opacity = 1
        else:
            self._selection_label.text = ""
            self._selection_label.opacity = 0

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        if self._screen is not None and not self._screen._can_control_token(self):
            return False
        self._press_armed = True
        self._drag_origin = (self.x, self.y)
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
        if self._screen is not None and not self._screen._can_control_token(self):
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
        tapped = self.collide_point(*touch.pos)
        if tapped and self._screen is not None and self._screen._has_pending_skill_target():
            self._screen._on_skill_target_selected(self)
            return True
        if tapped and not was_dragging and self._screen is not None:
            self._screen._on_token_tap(self)
        return was_dragging or tapped


class SessionCard(FloatLayout):
    passive_glow = NumericProperty(0)
    passive_shimmer = NumericProperty(-0.45)

    def __init__(self, screen, card_data, **kwargs):
        super().__init__(**kwargs)
        self.screen = screen
        self.card_data = dict(card_data or {})
        self.size_hint = (None, None)
        self.size = (dp(92), dp(132))
        self.home_pos = (0, 0)
        self.deployed = bool(self.card_data.get("deployed", False))
        self.draggable = bool(self.card_data.get("draggable", True))
        self._dealing_card = False
        self._dragging = False
        self._drag_offset = (0, 0)
        self._glint_event = None
        frame_name = str(self.card_data.get("card_frame", "card.png") or "card.png")
        if os.path.isabs(frame_name) and os.path.exists(frame_name):
            card_path = frame_name
        elif os.path.exists(frame_name):
            card_path = frame_name
        else:
            card_path = resource_path(os.path.join("assets", "images", frame_name))
        with self.canvas.before:
            self._shadow_c = Color(0, 0, 0, 0.28)
            self._shadow = RoundedRectangle(pos=(self.x, self.y - dp(3)), size=self.size, radius=[dp(10)])
            self._bg_c = Color(1, 1, 1, 1)
            self._bg = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[dp(10)],
                source=card_path if os.path.exists(card_path) else "",
            )
            self._type_glow_c = Color(0.86, 0.70, 0.92, 0.0)
            self._type_glow = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            self._passive_aura_c = Color(0.95, 0.78, 0.22, 0.0)
            self._passive_aura = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            self._shimmer_c = Color(1.0, 0.90, 0.45, 0.0)
            self._shimmer = Rectangle(pos=self.pos, size=(0, self.height))
            self._dim_c = Color(0, 0, 0, 0.0)
            self._dim = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
        with self.canvas.after:
            self._border_c = Color(0.90, 0.76, 0.62, 0.18)
            self._border = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(10)), width=1.0)
        self.badge = Label(
            text="En mapa" if self.deployed else "",
            font_name="MonBold",
            font_size=sp(11),
            color=(0.95, 0.93, 0.86, 1),
            size_hint=(1, None),
            height=dp(20),
            pos_hint={"x": 0, "y": 0},
            halign="center",
            valign="middle",
        )
        self.badge.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        self.add_widget(self.badge)
        self.cooldown_label = Label(
            text="",
            font_name="MonExtraBold",
            font_size=sp(16),
            color=(0.90, 0.90, 0.92, 1),
            size_hint=(1, None),
            height=dp(28),
            pos_hint={"x": 0, "center_y": 0.5},
            halign="center",
            valign="middle",
        )
        self.cooldown_label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        self.add_widget(self.cooldown_label)
        self.bind(pos=self._update_canvas, size=self._update_canvas, passive_glow=self._update_canvas, passive_shimmer=self._update_canvas)

    def set_frame(self, frame_name):
        frame_name = str(frame_name or "card.png")
        if os.path.isabs(frame_name) and os.path.exists(frame_name):
            card_path = frame_name
        elif os.path.exists(frame_name):
            card_path = frame_name
        else:
            card_path = resource_path(os.path.join("assets", "images", frame_name))
        self.card_data["card_frame"] = frame_name
        if os.path.exists(card_path):
            self._bg.source = card_path
        self._update_state_visual()
        self._sync_effect_animation()

    def _update_canvas(self, *_args):
        self._shadow.pos = (self.x, self.y - dp(3))
        self._shadow.size = self.size
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._type_glow.pos = (self.x + dp(1), self.y + dp(1))
        self._type_glow.size = (max(0, self.width - dp(2)), max(0, self.height - dp(2)))
        self._passive_aura.pos = (self.x + dp(2), self.y + dp(2))
        self._passive_aura.size = (max(0, self.width - dp(4)), max(0, self.height - dp(4)))
        band_w = max(dp(10), self.width * 0.22)
        shimmer_x = self.x + (self.width + band_w) * float(self.passive_shimmer or 0) - band_w
        self._shimmer.pos = (shimmer_x, self.y + dp(4))
        self._shimmer.size = (band_w, max(0, self.height - dp(8)))
        self._dim.pos = self.pos
        self._dim.size = self.size
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(10))

    def _update_state_visual(self):
        self._dim_c.rgba = (0, 0, 0, 0.28) if self.deployed else (0, 0, 0, 0.0)
        self.badge.text = "En mapa" if self.deployed else ""
        try:
            cooldown_remaining = int(self.card_data.get("cooldown_remaining", 0) or 0)
        except Exception:
            cooldown_remaining = 0
        in_cooldown = cooldown_remaining > 0 or self._normalized_card_state() == "cooldown"
        if in_cooldown:
            self._dim_c.rgba = (0, 0, 0, 0.40)
            self.cooldown_label.text = str(cooldown_remaining if cooldown_remaining > 0 else "")
            self.cooldown_label.opacity = 1
        else:
            self.cooldown_label.text = ""
            self.cooldown_label.opacity = 0
        card_type = self._normalized_card_type()
        card_state = self._normalized_card_state()
        border_rgba, glow_rgba = self._type_palette(card_type, card_state)
        if self.deployed:
            border_rgba = (0.78, 0.70, 0.52, 0.22)
            glow_rgba = (0.75, 0.66, 0.38, 0.08)
        self._border_c.rgba = border_rgba
        self._border.width = 1.6 if bool(self.card_data.get("is_skill_card")) else 1.0
        self._type_glow_c.rgba = glow_rgba
        passive_active = card_type == "passive" and card_state not in {"buff", "inactive"}
        if passive_active:
            glow_strength = max(0.12, float(self.passive_glow or 0.24))
            self._passive_aura_c.rgba = (0.98, 0.82, 0.26, glow_strength * 0.28)
            self._shimmer_c.rgba = (1.0, 0.93, 0.50, glow_strength * 0.42)
        else:
            self._passive_aura_c.rgba = (1.0, 0.82, 0.24, 0.0)
            self._shimmer_c.rgba = (1.0, 0.93, 0.50, 0.0)

    def set_deployed(self, value):
        self.deployed = bool(value)
        self.card_data["deployed"] = self.deployed
        self._update_state_visual()

    def tooltip_text(self):
        custom_tooltip = str(self.card_data.get("tooltip_text", "") or "").strip()
        if custom_tooltip:
            return custom_tooltip
        name = str(self.card_data.get("name", "Carta") or "Carta")
        class_value = str(self.card_data.get("class_value", "") or "").strip()
        return f"{name}\n{class_value or 'Sin clase'}"

    def _normalized_card_type(self):
        value = str(self.card_data.get("card_type", "") or "untyped").strip().lower()
        aliases = {
            "pasiva": "passive",
            "passive": "passive",
            "ataque": "attack",
            "attack": "attack",
            "apoyo": "support",
            "support": "support",
            "mejora": "buff",
            "buff": "buff",
            "defensa": "reactive",
            "reactiva": "reactive",
            "reactive": "reactive",
        }
        return aliases.get(value, "untyped")

    def _normalized_card_state(self):
        value = str(self.card_data.get("card_state", "") or "ready").strip().lower()
        aliases = {
            "lista": "ready",
            "ready": "ready",
            "activo": "active",
            "active": "active",
            "inactiva": "inactive",
            "inactive": "inactive",
            "buff": "buff",
            "cooldown": "cooldown",
        }
        return aliases.get(value, "ready")

    def _type_palette(self, card_type, card_state):
        palettes = {
            "passive": ((0.98, 0.84, 0.30, 0.92), (0.98, 0.84, 0.30, 0.18)),
            "attack": ((0.92, 0.36, 0.32, 0.94), (0.92, 0.32, 0.24, 0.16)),
            "support": ((0.34, 0.82, 0.76, 0.92), (0.26, 0.76, 0.72, 0.16)),
            "buff": ((0.44, 0.90, 0.46, 0.92), (0.34, 0.84, 0.40, 0.16)),
            "reactive": ((0.46, 0.66, 1.0, 0.94), (0.38, 0.56, 1.0, 0.16)),
            "untyped": ((0.96, 0.78, 0.92, 0.34), (0.86, 0.70, 0.92, 0.08)),
        }
        border_rgba, glow_rgba = palettes.get(card_type, palettes["untyped"])
        if card_state == "buff":
            return (0.40, 0.86, 0.72, 0.94), (0.30, 0.84, 0.70, 0.18)
        if card_state == "inactive":
            return (border_rgba[0], border_rgba[1], border_rgba[2], 0.46), (glow_rgba[0], glow_rgba[1], glow_rgba[2], 0.05)
        if card_state == "cooldown":
            return (0.56, 0.56, 0.62, 0.54), (0.46, 0.46, 0.52, 0.05)
        return border_rgba, glow_rgba

    def _sync_effect_animation(self):
        passive_active = self._normalized_card_type() == "passive" and self._normalized_card_state() not in {"buff", "inactive"}
        if passive_active and self._glint_event is None:
            self.passive_glow = 0.24
            self.passive_shimmer = -0.45
            self._glint_event = Clock.schedule_interval(self._advance_glint, 1 / 30.0)
        elif not passive_active and self._glint_event is not None:
            self._glint_event.cancel()
            self._glint_event = None
            self.passive_glow = 0
            self.passive_shimmer = -0.45
            self._update_state_visual()

    def _advance_glint(self, dt):
        phase = float(self.passive_shimmer or -0.45) + max(0.012, dt * 0.52)
        if phase > 1.18:
            phase = -0.45
        self.passive_shimmer = phase
        pulse = 0.18 + (0.10 * (0.5 + 0.5 * math.sin(phase * 6.28318)))
        self.passive_glow = pulse
        self._update_state_visual()

    def on_parent(self, _instance, parent):
        if parent is None and self._glint_event is not None:
            self._glint_event.cancel()
            self._glint_event = None

    def on_touch_down(self, touch):
        if self.screen is not None and self.screen._has_pending_skill_target() and self.collide_point(*touch.pos):
            self.screen._cancel_pending_skill_target()
            return True
        if self.deployed and self.collide_point(*touch.pos):
            if self.screen is not None:
                self.screen._on_deployed_hand_card_pressed(self)
            return True
        if not self.draggable and self.collide_point(*touch.pos):
            if self.screen is not None:
                self.screen._on_hand_card_pressed(self)
            return True
        if self.deployed or not self.draggable or not self.collide_point(*touch.pos):
            return False
        self._drag_offset = (touch.x - self.x, touch.y - self.y)
        self._dragging = True
        return True

    def on_touch_move(self, touch):
        if not self._dragging:
            return False
        self.pos = (touch.x - self._drag_offset[0], touch.y - self._drag_offset[1])
        return True

    def on_touch_up(self, touch):
        if not self._dragging:
            return False
        self._dragging = False
        if self.screen is not None:
            self.screen._handle_card_drop(self, touch)
        return True


class SessionTrackCard(Widget):
    anim_offset_y = NumericProperty(0)
    anim_scale = NumericProperty(1.0)

    def __init__(self, token_data=None, **kwargs):
        super().__init__(**kwargs)
        self.token_data = dict(token_data or {})
        self.size_hint = (None, None)
        self.size = (dp(42), dp(42))
        self._active_turn = False
        self._crop_square = bool(self.token_data.get("card_crop", False))
        card_path = resource_path(os.path.join("assets", "images", "card.png"))
        art_path = str(self.token_data.get("image_path", "") or "").strip()
        art_texture = None
        if art_path and os.path.exists(art_path):
            try:
                base_tex = CoreImage(art_path).texture
                if base_tex is not None and self._crop_square:
                    side = min(base_tex.width, base_tex.height)
                    art_texture = base_tex.get_region(0, base_tex.height - side, side, side)
                else:
                    art_texture = base_tex
            except Exception:
                art_texture = None
        with self.canvas.before:
            self._shadow_c = Color(0, 0, 0, 0.24)
            self._shadow = RoundedRectangle(radius=[dp(8)])
            self._bg_c = Color(1, 1, 1, 1)
            self._bg = RoundedRectangle(
                radius=[dp(8)],
                source=card_path if os.path.exists(card_path) else "",
            )
            self._art_c = Color(1, 1, 1, 1)
            self._art = RoundedRectangle(
                radius=[dp(6)],
                source=art_path if art_path and os.path.exists(art_path) else (card_path if os.path.exists(card_path) else ""),
                texture=art_texture,
            )
            self._turn_glow_c = Color(1.0, 0.85, 0.22, 0.0)
            self._turn_glow = RoundedRectangle(radius=[dp(7)])
        with self.canvas.after:
            self._border_c = Color(0.90, 0.76, 0.62, 0.18)
            self._border = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(8)))
        self.bind(pos=self._sync_canvas, size=self._sync_canvas, anim_offset_y=self._sync_canvas, anim_scale=self._sync_canvas)
        self._sync_canvas()

    def _sync_canvas(self, *_args):
        offset_y = float(self.anim_offset_y or 0)
        scale = max(0.6, float(self.anim_scale or 1.0))
        scaled_w = self.width * scale
        scaled_h = self.height * scale
        scaled_x = self.x + (self.width - scaled_w) / 2.0
        scaled_y = self.y + offset_y + (self.height - scaled_h) / 2.0
        self._shadow.pos = (scaled_x, scaled_y - dp(2))
        self._shadow.size = (scaled_w, scaled_h)
        self._bg.pos = (scaled_x, scaled_y)
        self._bg.size = (scaled_w, scaled_h)
        self._art.pos = (scaled_x + dp(3), scaled_y + dp(3))
        self._art.size = (max(0, scaled_w - dp(6)), max(0, scaled_h - dp(6)))
        self._turn_glow.pos = (scaled_x + dp(2), scaled_y + dp(2))
        self._turn_glow.size = (max(0, scaled_w - dp(4)), max(0, scaled_h - dp(4)))
        self._border.rounded_rectangle = (scaled_x, scaled_y, scaled_w, scaled_h, dp(8))

    def set_active_turn(self, active, combat_active=False):
        self._active_turn = bool(active)
        self._turn_glow_c.rgba = (1.0, 0.84, 0.24, 0.22) if self._active_turn else (1.0, 0.84, 0.24, 0.0)
        self._border_c.rgba = (1.0, 0.84, 0.24, 0.85) if self._active_turn else (0.90, 0.76, 0.62, 0.18)
        self._border.width = 1.8 if self._active_turn else 1.0
        if combat_active and not self._active_turn:
            self._bg_c.rgba = (1, 1, 1, 0.72)
            self._art_c.rgba = (1, 1, 1, 0.58)
            self._shadow_c.rgba = (0, 0, 0, 0.18)
        else:
            self._bg_c.rgba = (1, 1, 1, 1)
            self._art_c.rgba = (1, 1, 1, 1)
            self._shadow_c.rgba = (0, 0, 0, 0.24)

    def tooltip_text(self):
        name = str(self.token_data.get("name", "Combatiente") or "Combatiente")
        class_value = str(self.token_data.get("class_value", "") or "").strip() or "Sin clase"
        owner_name = str(self.token_data.get("owner_name", "") or "").strip() or "Sin jugador"
        return f"{name}\n{class_value}\n{owner_name}"


class SessionFrame(BoxLayout):
    def __init__(self, **kwargs):
        self.radius = kwargs.pop("radius", dp(18))
        super().__init__(**kwargs)
        with self.canvas.before:
            self._shadow_c = Color(0, 0, 0, 0.34)
            self._shadow = RoundedRectangle(radius=[self.radius])
            self._fill_c = Color(0.15, 0.08, 0.18, 0.90)
            self._fill = RoundedRectangle(radius=[self.radius])
            self._inner_c = Color(0.92, 0.64, 0.94, 0.05)
            self._inner = RoundedRectangle(radius=[max(dp(8), self.radius - dp(4))])
        with self.canvas.after:
            self._border_c = Color(0.82, 0.58, 0.82, 0.22)
            self._border = Line(width=1.2, rounded_rectangle=(0, 0, 0, 0, self.radius))
            self._highlight_c = Color(1.0, 0.85, 0.95, 0.08)
            self._highlight = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, max(dp(8), self.radius - dp(4))))
        self.bind(pos=self._sync_skin, size=self._sync_skin)

    def _sync_skin(self, *_args):
        self._shadow.pos = (self.x, self.y - dp(4))
        self._shadow.size = self.size
        self._fill.pos = self.pos
        self._fill.size = self.size
        self._inner.pos = (self.x + dp(3), self.y + dp(3))
        self._inner.size = (max(0, self.width - dp(6)), max(0, self.height - dp(6)))
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, self.radius)
        self._highlight.rounded_rectangle = (
            self.x + dp(3),
            self.y + dp(3),
            max(0, self.width - dp(6)),
            max(0, self.height - dp(6)),
            max(dp(8), self.radius - dp(4)),
        )


class SessionActionButton(KivyButton):
    def __init__(self, **kwargs):
        self.variant = kwargs.pop("variant", "purple")
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.color = (0.97, 0.92, 0.85, 1)
        self.font_name = "MonBold"
        self.font_size = sp(15)
        self.size_hint_y = None
        self.height = kwargs.get("height", dp(42))
        palette = {
            "purple": ((0.33, 0.15, 0.33, 0.96), (0.70, 0.48, 0.73, 0.20)),
            "danger": ((0.42, 0.14, 0.20, 0.96), (0.95, 0.62, 0.70, 0.24)),
            "teal": ((0.16, 0.30, 0.36, 0.96), (0.52, 0.82, 0.92, 0.22)),
        }
        fill, border = palette.get(self.variant, palette["purple"])
        with self.canvas.before:
            self._shadow_c = Color(0, 0, 0, 0.28)
            self._shadow = RoundedRectangle(radius=[dp(12)])
            self._fill_c = Color(*fill)
            self._fill = RoundedRectangle(radius=[dp(12)])
            self._glow_c = Color(1.0, 0.88, 0.96, 0.07)
            self._glow = RoundedRectangle(radius=[dp(10)])
        with self.canvas.after:
            self._border_c = Color(*border)
            self._border = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(12)))
        self.bind(pos=self._sync_skin, size=self._sync_skin)

    def _sync_skin(self, *_args):
        self._shadow.pos = (self.x, self.y - dp(3))
        self._shadow.size = self.size
        self._fill.pos = self.pos
        self._fill.size = self.size
        self._glow.pos = (self.x + dp(2), self.y + self.height * 0.48)
        self._glow.size = (max(0, self.width - dp(4)), max(0, self.height * 0.40))
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(12))

    def on_press(self):
        self._fill_c.rgba = tuple(max(0, c - 0.05) if idx < 3 else c for idx, c in enumerate(self._fill_c.rgba))
        return super().on_press()

    def on_release(self):
        palette = {
            "purple": (0.33, 0.15, 0.33, 0.96),
            "danger": (0.42, 0.14, 0.20, 0.96),
            "teal": (0.16, 0.30, 0.36, 0.96),
        }
        self._fill_c.rgba = palette.get(self.variant, palette["purple"])
        return super().on_release()


class SessionNavButton(ButtonBehavior, BoxLayout):
    def __init__(self, text="", icon_name="", variant="purple", **kwargs):
        super().__init__(**kwargs)
        self.orientation = "horizontal"
        self.spacing = dp(10)
        self.padding = (dp(12), dp(2), dp(12), 0)
        self.size_hint_y = None
        self.height = dp(52)
        self.variant = variant
        palette = {
            "purple": ((0.27, 0.12, 0.29, 0.96), (0.76, 0.56, 0.82, 0.18)),
            "teal": ((0.16, 0.30, 0.36, 0.96), (0.52, 0.82, 0.92, 0.22)),
        }
        fill, border = palette.get(self.variant, palette["purple"])
        with self.canvas.before:
            self._shadow_c = Color(0, 0, 0, 0.28)
            self._shadow = RoundedRectangle(radius=[dp(14)])
            self._fill_c = Color(*fill)
            self._fill = RoundedRectangle(radius=[dp(14)])
            self._glow_c = Color(1.0, 0.88, 0.96, 0.05)
            self._glow = RoundedRectangle(radius=[dp(12)])
        with self.canvas.after:
            self._border_c = Color(*border)
            self._border = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(14)))
        self.bind(pos=self._sync_skin, size=self._sync_skin)

        icon_path = resource_path(os.path.join("assets", "images", icon_name)) if icon_name else ""
        self.icon = KivyImage(
            source=icon_path if icon_path and os.path.exists(icon_path) else "",
            size_hint=(None, None),
            size=(dp(24), dp(24)),
            allow_stretch=True,
            keep_ratio=True,
        )
        self.icon_wrap = AnchorLayout(
            anchor_x="center",
            anchor_y="center",
            size_hint=(None, 1),
            width=dp(28),
            padding=(0, dp(4), 0, 0),
        )
        self.icon_wrap.add_widget(self.icon)
        self.label = Label(
            text=text,
            font_name="MonBold",
            font_size=sp(15),
            color=(0.97, 0.92, 0.85, 1),
            halign="left",
            valign="middle",
        )
        self.label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        self.add_widget(self.icon_wrap)
        self.add_widget(self.label)

    def _sync_skin(self, *_args):
        self._shadow.pos = (self.x, self.y - dp(3))
        self._shadow.size = self.size
        self._fill.pos = self.pos
        self._fill.size = self.size
        self._glow.pos = (self.x + dp(2), self.y + self.height * 0.52)
        self._glow.size = (max(0, self.width - dp(4)), max(0, self.height * 0.28))
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(14))

    def on_press(self):
        self._fill_c.rgba = tuple(max(0, c - 0.05) if idx < 3 else c for idx, c in enumerate(self._fill_c.rgba))
        return super().on_press()

    def on_release(self):
        palette = {
            "purple": (0.27, 0.12, 0.29, 0.96),
            "teal": (0.16, 0.30, 0.36, 0.96),
        }
        self._fill_c.rgba = palette.get(self.variant, palette["purple"])
        return super().on_release()


class MapSessionScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._maps_dir = os.path.join("saves", "maps")
        self._dm_saves_dir = saves_path("rollforge_main")
        self._party_saves_dir = saves_path("party_sessions")
        self._thumb_texture_cache = {}
        self._texture_meta = {}
        self.forge_system = ForgeSystem()
        self.loot_system = LootSystem()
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
        self._players = {}
        self._room_characters = {}
        self._room_rules = []
        self._room_rule_suggestions = []
        self._last_party_profile = {}
        self._pending_character_entries = {}
        self._hand_cards = []
        self._hand_page = 0
        self._hand_cards_per_page = 1
        self._hand_mode = "normal"
        self._saved_hand_cards_data = []
        self._hovered_hand_card_id = ""
        self._class_skills_cache = None
        self._track_cards = []
        self._deck_notice_done = set()
        self._combat_state = {}
        self._combat_started_at = ""
        self._combat_ready = False
        self._animate_track_reveal = False
        self._track_turn_pulse_actor_id = ""
        self._last_active_actor_id = ""
        self._last_turn_index = None
        self._last_round = None
        self._active_track_sounds = []
        self._active_hand_sounds = []
        self._active_effect_sounds = []
        self._combat_prompt_active = False
        self._combat_submission_done = False
        self._selected_skill_card_id = ""
        self._pending_skill_target = {}
        self._reaction_hand_restore = []
        self._reaction_hand_active = False
        self._movement_limit_enabled = False
        self._movement_remaining = {}
        self._movement_turn_actor_id = ""
        self._actions_per_turn = 1
        self._actions_remaining = {}
        self._actions_turn_actor_id = ""
        self._crit_enabled = True
        self._crit_multiplier = 2
        self._show_ac_in_status = False
        self._status_entries = []
        self._last_card_used = {}
        self._graveyard_visible = True
        self._character_card_cache = {}
        self._character_card_def_cache = {}
        self._graveyard_tokens = []
        self._campaign_notes_window = None
        self._treasures_popup = None
        self._treasures_mode = "loot"
        self._embedded_server_thread = None
        self._embedded_server_running = False
        self._cooldowns_by_actor = {}
        self._dm_inventory_data = {"inventory": [], "inventory_tier": 5, "oro": 0, "esmeraldas": 0}
        self._active_inventory_context = None
        self._online_notice_shown = False
        self._stun_prompt_turn_key = ""

        root = BoxLayout(orientation="vertical", spacing=dp(10), padding=(dp(24), dp(10), dp(24), dp(18)))
        self.root_layout = root
        bg_path = resource_path(os.path.join("assets", "images", "background_dm.png"))
        with root.canvas.before:
            self._bg_c = Color(1, 1, 1, 1)
            self._bg = Rectangle(pos=root.pos, size=root.size, source=bg_path if os.path.exists(bg_path) else "")
            self._shade_c = Color(0.10, 0.05, 0.10, 0.78)
            self._shade = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda *_: self._sync_bg(root), size=lambda *_: self._sync_bg(root))

        header = BoxLayout(size_hint_y=None, height=dp(56), spacing=dp(10), padding=(dp(18), 0, dp(18), 0))
        with header.canvas.before:
            self._header_shadow_c = Color(0, 0, 0, 0.28)
            self._header_shadow = RoundedRectangle(radius=[dp(18)])
            self._header_fill_c = Color(0.20, 0.10, 0.22, 0.95)
            self._header_fill = RoundedRectangle(radius=[dp(18)])
            self._header_glow_c = Color(0.95, 0.76, 0.95, 0.06)
            self._header_glow = RoundedRectangle(radius=[dp(14)])
        with header.canvas.after:
            self._header_border_c = Color(0.78, 0.56, 0.82, 0.24)
            self._header_border = Line(width=1.2, rounded_rectangle=(0, 0, 0, 0, dp(18)))
        header.bind(pos=lambda *_: self._sync_header_skin(header), size=lambda *_: self._sync_header_skin(header))
        self.header_track_scroll = ScrollView(size_hint=(1, 1), do_scroll_y=False, do_scroll_x=True, bar_width=0, scroll_type=["content"])
        self.header_track_strip = BoxLayout(orientation="horizontal", spacing=dp(8), size_hint=(None, 1), padding=(dp(8), dp(6), dp(8), dp(6)))
        self.header_track_strip.bind(minimum_width=self.header_track_strip.setter("width"))
        self.header_track_scroll.add_widget(self.header_track_strip)
        self.map_name_label = Label(text="", size_hint=(None, None), size=(0, 0), opacity=0)
        header.add_widget(self.header_track_scroll)
        root.add_widget(header)

        body = BoxLayout(orientation="horizontal", spacing=dp(10), size_hint=(1, 1))

        self.left_panel = SessionFrame(
            orientation="vertical",
            size_hint=(None, 1),
            width=dp(168),
            spacing=dp(8),
            padding=dp(10),
        )
        self.left_panel.add_widget(self._make_panel_title("Partida"))
        self.left_panel.add_widget(self._make_nav_button("Guardar", "combat.png", active=True))
        self.left_panel.add_widget(self._make_nav_button("Cargar", "preview.png"))
        self.left_panel.add_widget(self._make_nav_button("Jugadores", "charactersheet.png"))
        self.left_panel.add_widget(self._make_nav_button("Reglas", "opengrimoire.png"))
        self.left_panel.add_widget(self._make_nav_button("Tesoros", "woodchest.png"))
        self.btn_inventory_nav = self._make_nav_button("Inventario", "bundle.png")
        self.left_panel.add_widget(self.btn_inventory_nav)
        self.left_panel.add_widget(self._make_nav_button("Notas", "preview.png"))
        self.left_panel.add_widget(self._make_nav_button("Reclutar", "search.png"))
        self.left_panel.add_widget(Widget())
        body.add_widget(self.left_panel)

        self.center_panel = BoxLayout(orientation="vertical", spacing=dp(10), size_hint=(1, 1))

        self.map_panel = SessionFrame(
            orientation="vertical",
            size_hint=(1, 1),
            spacing=dp(6),
            padding=dp(8),
            radius=dp(20),
        )
        self.map_scroll = SessionScrollView(self, size_hint=(1, 1), do_scroll_x=False, do_scroll_y=False)
        self.map_canvas = FloatLayout(size_hint=(None, None))
        self.map_scroll.add_widget(self.map_canvas)
        self.map_panel.add_widget(self.map_scroll)
        self.center_panel.add_widget(self.map_panel)

        self.hand_panel = SessionFrame(
            orientation="vertical",
            size_hint=(1, None),
            height=dp(206),
            spacing=dp(6),
            padding=dp(10),
            radius=dp(18),
        )
        self.hand_panel.add_widget(self._make_panel_title("Mano"))
        self.hand_area = FloatLayout(size_hint=(1, 1))
        with self.hand_area.canvas.before:
            self._hand_base_c = Color(0.10, 0.05, 0.10, 0.38)
            self._hand_base = RoundedRectangle(radius=[dp(14)])
            self._hand_inner_c = Color(0.96, 0.78, 0.96, 0.03)
            self._hand_inner = RoundedRectangle(radius=[dp(10)])
        self.hand_area.bind(pos=lambda *_: self._sync_hand_skin(), size=lambda *_: self._sync_hand_skin())
        self.hand_panel.add_widget(self.hand_area)
        self.hand_footer = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        self.btn_hand_prev = SessionActionButton(text="◀", size_hint=(None, None), width=dp(44), height=dp(40))
        self.btn_hand_next = SessionActionButton(text="▶", size_hint=(None, None), width=dp(44), height=dp(40))
        self.btn_end_turn = SessionActionButton(text="Fin de turno", size_hint=(1, None), height=dp(40), variant="teal")
        self.btn_hand_prev.bind(on_release=lambda *_: self._change_hand_page(-1))
        self.btn_hand_next.bind(on_release=lambda *_: self._change_hand_page(1))
        self.btn_end_turn.bind(on_release=lambda *_: self._advance_combat_turn())
        self.hand_footer.add_widget(self.btn_hand_prev)
        self.hand_footer.add_widget(self.btn_end_turn)
        self.hand_footer.add_widget(self.btn_hand_next)
        self.hand_panel.add_widget(self.hand_footer)
        self.center_panel.add_widget(self.hand_panel)
        body.add_widget(self.center_panel)

        self.status_column = BoxLayout(
            orientation="vertical",
            size_hint=(None, 1),
            width=dp(168),
            spacing=dp(10),
        )
        self.status_panel = SessionFrame(
            orientation="vertical",
            size_hint=(1, 1),
            spacing=dp(8),
            padding=dp(10),
        )
        self.status_panel.add_widget(self._make_panel_title("Estados"))
        self.status_scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False, do_scroll_y=True)
        self.status_list = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        self.status_list.bind(minimum_height=self.status_list.setter("height"))
        self.status_scroll.add_widget(self.status_list)
        self.status_panel.add_widget(self.status_scroll)
        self.status_column.add_widget(self.status_panel)

        self.graveyard_panel = SessionFrame(
            orientation="vertical",
            size_hint=(1, None),
            height=dp(200),
            spacing=dp(8),
            padding=dp(10),
        )
        grave_header = BoxLayout(size_hint_y=None, height=dp(32), spacing=dp(8))
        grave_label = self._make_panel_title("Cementerio", height=dp(28), font_size=sp(16))
        self.btn_graveyard_toggle = SessionActionButton(text="Ver", size_hint=(None, None), width=dp(64), height=dp(30))
        self.btn_graveyard_toggle.bind(on_release=lambda *_: self._toggle_graveyard_view())
        grave_header.add_widget(grave_label)
        grave_header.add_widget(self.btn_graveyard_toggle)
        self.graveyard_panel.add_widget(grave_header)
        self.graveyard_scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False, do_scroll_y=True)
        self.graveyard_grid = GridLayout(cols=3, spacing=dp(6), size_hint_y=None)
        self.graveyard_grid.bind(minimum_height=self.graveyard_grid.setter("height"))
        self.graveyard_scroll.add_widget(self.graveyard_grid)
        self.graveyard_panel.add_widget(self.graveyard_scroll)
        self.status_column.add_widget(self.graveyard_panel)
        body.add_widget(self.status_column)

        self.right_column = BoxLayout(
            orientation="vertical",
            size_hint=(None, 1),
            width=dp(214),
            spacing=dp(10),
        )
        self.right_top_panel = SessionFrame(
            orientation="vertical",
            size_hint=(1, None),
            height=dp(290),
            spacing=dp(8),
            padding=dp(10),
        )
        self.right_top_panel.add_widget(self._make_panel_title("Añadir"))
        self.btn_tokens = SessionActionButton(text="Tokens", size_hint_y=None, height=dp(46))
        self.btn_tokens.bind(on_release=self._open_actor_popup)
        self.right_top_panel.add_widget(self.btn_tokens)
        self.room_label = Label(text="Sala: -", font_name="MonSemiBold", size_hint_y=None, height=dp(28), color=(0.97, 0.92, 0.85, 1))
        self.status_label = Label(text="Estado: desconectado", font_name="MonSemiBold", size_hint_y=None, height=dp(24), color=(0.85, 0.78, 0.92, 1))
        self.right_top_panel.add_widget(self.room_label)
        self.right_top_panel.add_widget(self.status_label)
        self.right_top_panel.add_widget(self._make_panel_title("Jugadores", height=dp(28), font_size=sp(16)))
        self.players_scroll = ScrollView(size_hint=(1, 1))
        self.players_list = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        self.players_list.bind(minimum_height=self.players_list.setter("height"))
        self.players_scroll.add_widget(self.players_list)
        self.right_top_panel.add_widget(self.players_scroll)
        self.right_column.add_widget(self.right_top_panel)

        self.btn_combat_toggle = SessionActionButton(
            text="Iniciar combate",
            size_hint=(1, None),
            height=dp(46),
            variant="danger",
        )
        self.btn_combat_toggle.bind(on_release=lambda *_: self._toggle_combat_phase())
        self.right_column.add_widget(self.btn_combat_toggle)

        self.btn_graveyard = SessionActionButton(text="Cementerio", size_hint=(1, None), height=dp(42))
        self.btn_graveyard.bind(on_release=lambda *_: self._toggle_graveyard_view(force_open=True))
        self.right_column.add_widget(self.btn_graveyard)

        self.right_bottom_panel = SessionFrame(
            orientation="vertical",
            size_hint=(1, 1),
            spacing=dp(8),
            padding=dp(10),
        )
        self.right_bottom_panel.add_widget(self._make_panel_title("Opciones"))
        self.options_scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False, do_scroll_y=True)
        self.options_list = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        self.options_list.bind(minimum_height=self.options_list.setter("height"))
        self.options_scroll.add_widget(self.options_list)
        self.right_bottom_panel.add_widget(self.options_scroll)
        btn_create_room = SessionActionButton(text="Crear sala", size_hint_y=None, height=dp(42))
        btn_join_room = SessionActionButton(text="Unirse", size_hint_y=None, height=dp(42))
        self.btn_start_server = SessionActionButton(text="Servidor local", size_hint_y=None, height=dp(42), variant="teal")
        self.btn_refresh_room = SessionActionButton(text="Actualizar sala", size_hint_y=None, height=dp(42))
        self.btn_reconnect = SessionActionButton(text="Reconectar", size_hint_y=None, height=dp(42))
        self.btn_movement_toggle = SessionActionButton(text="Movimiento: Off", size_hint_y=None, height=dp(42), variant="teal")
        self.btn_settings = SessionActionButton(text="Configuración", size_hint_y=None, height=dp(42))
        btn_dice = SessionActionButton(text="Dados", size_hint_y=None, height=dp(42))
        self.btn_fog = SessionActionButton(text="Niebla: Off", size_hint_y=None, height=dp(42), variant="teal")
        btn_load = SessionActionButton(text="Cargar mapa", size_hint_y=None, height=dp(42))
        btn_leave = SessionActionButton(text="Abandonar", size_hint_y=None, height=dp(42), variant="danger")
        btn_menu = SessionActionButton(text="Menú", size_hint_y=None, height=dp(42))
        btn_create_room.bind(on_release=self._open_create_room_popup)
        btn_join_room.bind(on_release=self._open_join_room_popup)
        self.btn_start_server.bind(on_release=self._start_local_server)
        self.btn_refresh_room.bind(on_release=self._request_room_state)
        self.btn_reconnect.bind(on_release=self._reconnect_last_room)
        self.btn_movement_toggle.bind(on_release=lambda *_: self._toggle_movement_limit())
        self.btn_settings.bind(on_release=lambda *_: self._open_settings_popup())
        btn_dice.bind(on_release=self._open_dice_popup)
        self.btn_fog.bind(on_release=self._toggle_fog)
        btn_load.bind(on_release=self._load_map_file)
        btn_leave.bind(on_release=self._leave_room)
        btn_menu.bind(on_release=self.go_to_menu)
        self.options_list.add_widget(btn_create_room)
        self.options_list.add_widget(btn_join_room)
        self.options_list.add_widget(self.btn_start_server)
        self.options_list.add_widget(self.btn_refresh_room)
        self.options_list.add_widget(self.btn_reconnect)
        self.options_list.add_widget(self.btn_movement_toggle)
        self.options_list.add_widget(self.btn_settings)
        self.options_list.add_widget(btn_dice)
        self.options_list.add_widget(self.btn_fog)
        self.options_list.add_widget(btn_load)
        self.options_list.add_widget(btn_leave)
        self.options_list.add_widget(btn_menu)
        self.options_list.add_widget(Widget(size_hint_y=None, height=dp(4)))
        self.right_column.add_widget(self.right_bottom_panel)
        body.add_widget(self.right_column)

        root.add_widget(body)

        self._main_stack = FloatLayout()
        self._main_stack.add_widget(root)
        self._tooltip = Label(
            text="",
            font_name="MonSemiBold",
            size_hint=(None, None),
            size=(dp(160), dp(44)),
            opacity=0,
            color=(0.98, 0.93, 0.86, 1),
            halign="center",
            valign="middle",
        )
        self._tooltip.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        with self._tooltip.canvas.before:
            self._tooltip_fill = Color(0.12, 0.08, 0.08, 0.94)
            self._tooltip_bg = RoundedRectangle(pos=self._tooltip.pos, size=self._tooltip.size, radius=[dp(8)])
        self._tooltip.bind(
            pos=lambda inst, _v: setattr(self._tooltip_bg, "pos", inst.pos),
            size=lambda inst, _v: setattr(self._tooltip_bg, "size", inst.size),
        )
        with self._main_stack.canvas.after:
            self._target_line_color = Color(0.82, 0.60, 1.0, 0)
            self._target_line = Line(points=[], width=dp(2.2), cap="round", joint="round")
        self._main_stack.add_widget(self._tooltip)
        self.add_widget(self._main_stack)
        self._render_empty_canvas()
        self._render_players_panel()
        self._sync_role_actions()
        self._sync_server_button()
        self._sync_hand_skin()
        self._render_status_panel()
        self._render_graveyard_panel()
        self.hand_area.bind(size=lambda *_: self._layout_hand_cards(), pos=lambda *_: self._layout_hand_cards())
        Window.bind(on_key_down=self._on_key_down, on_key_up=self._on_key_up, mouse_pos=self._on_mouse_pos)

    def on_touch_down(self, touch):
        if self._has_pending_skill_target():
            pending = dict(self._pending_skill_target or {})
            target_kind = str(pending.get("target_kind", "") or "")
            if target_kind == "cell":
                for row in list(self.map_cell_widgets or []):
                    for cell in list(row or []):
                        if cell is not None and self._widget_contains_window_pos(cell, touch.pos):
                            return super().on_touch_down(touch)
            for entry in list(self._session_tokens or []):
                widget = entry.get("widget")
                if widget is not None and self._widget_contains_window_pos(widget, touch.pos):
                    return super().on_touch_down(touch)
            self._cancel_pending_skill_target()
            return True
        return super().on_touch_down(touch)

    def on_pre_enter(self, *_args):
        if not getattr(self, "_online_notice_shown", False):
            self._online_notice_shown = True
            msg = (
                "Modo online actual: host + clientes.\n"
                "Para jugar desde distintas redes necesitas IP pública y puertos,\n"
                "o usar una VPN tipo Hamachi/ZeroTier/Tailscale (recomendado).\n"
                "Todos deben usar la IP virtual del host."
            )
            self._show_info_popup("Partidas en línea", msg)

    def _make_panel_title(self, text, height=dp(32), font_size=sp(18)):
        label = Label(
            text=text,
            font_name="MonBold",
            size_hint_y=None,
            height=height,
            font_size=font_size,
            color=(0.97, 0.90, 0.82, 1),
            halign="left",
            valign="middle",
        )
        label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        return label

    def _make_nav_button(self, text, icon_name="", active=False):
        button = SessionNavButton(
            text=text,
            icon_name=icon_name,
            variant="teal" if active else "purple",
        )
        if text == "Guardar":
            button.bind(on_release=lambda *_: self._open_save_campaign_popup())
        elif text == "Cargar":
            button.bind(on_release=lambda *_: self._open_load_campaign_popup())
        elif active:
            button.bind(on_release=lambda *_: self._set_status_label("Estado: vista de partida activa"))
        elif text == "Jugadores":
            button.bind(on_release=lambda *_: self.open_players_window())
        elif text == "Reclutar":
            button.bind(on_release=lambda *_: self._open_recruit_panel())
        elif text == "Notas":
            button.bind(on_release=lambda *_: self.open_notes_window())
        elif text == "Reglas":
            button.bind(on_release=lambda *_: self.open_rules_window())
        elif text == "Tesoros":
            button.bind(on_release=lambda *_: self.open_treasures_window())
        elif text in ("Inventario", "Inventarios"):
            button.bind(on_release=lambda *_: self.open_inventory_selector())
        else:
            button.bind(on_release=lambda *_args, t=text: self._show_info_popup("Partida", f"{t} llegará en una fase posterior."))
        return button

    def _open_recruit_panel(self):
        if not self._room_id:
            self._show_info_popup("Partida", "Primero crea o únete a una sala para invitar jugadores.")
            return
        self._show_room_code_popup(self._room_id)

    def _open_graveyard_popup(self):
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        scroll = ScrollView(size_hint=(1, 1))
        lst = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        lst.bind(minimum_height=lst.setter("height"))
        scroll.add_widget(lst)
        content.add_widget(scroll)
        btn_close = SessionActionButton(text="Cerrar", size_hint_y=None, height=dp(40))
        content.add_widget(btn_close)
        popup = Popup(title="Cementerio", content=content, size_hint=(None, None), size=(dp(480), dp(460)))

        role = str(self._party_role or "").strip().lower()
        if not self._graveyard_tokens:
            lbl = Label(text="No hay fichas en el cementerio.", font_name="MonSemiBold", size_hint_y=None, height=dp(34), color=(0.97, 0.92, 0.85, 1))
            lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            lst.add_widget(lbl)
        else:
            for entry in list(self._graveyard_tokens or []):
                row = SessionFrame(orientation="vertical", size_hint_y=None, height=dp(96 if role == "dm" else 64), spacing=dp(6), padding=dp(8), radius=dp(14))
                name = str(entry.get("name", "Ficha") or "Ficha")
                hp_value = self._safe_int(self._extract_stat_value(entry.get("stats") or {}, "HP", "hp"), 0)
                lbl = Label(
                    text=f"{name}\n{entry.get('class_value', '')} | HP {hp_value}",
                    font_name="MonSemiBold",
                    color=(0.97, 0.92, 0.85, 1),
                    halign="left",
                    valign="middle",
                )
                lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
                row.add_widget(lbl)
                if role == "dm":
                    revive_row = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(6))
                    hp_input = TextInput(text="1", multiline=False, input_filter="int", font_name="MonSemiBold")
                    self._style_session_input(hp_input)
                    btn_revive = SessionActionButton(text="Revivir", variant="teal", size_hint_x=0.52)
                    revive_row.add_widget(hp_input)
                    revive_row.add_widget(btn_revive)

                    def _revive_token(*_args, grave_entry=dict(entry), hp_field=hp_input):
                        hp_restore = max(1, self._safe_int(hp_field.text or "1", 1))
                        try:
                            if self._party_client is not None and self._room_id:
                                self._party_client.send({"type": "revive_token", "token_id": str(grave_entry.get("token_id", "")), "hp": hp_restore})
                        except Exception as exc:
                            self._show_info_popup("Cementerio", f"No se pudo revivir la ficha.\n{exc}")

                    btn_revive.bind(on_release=_revive_token)
                    row.add_widget(revive_row)
                lst.add_widget(row)
        btn_close.bind(on_release=popup.dismiss)
        popup.open()

    def _toggle_graveyard_view(self, force_open=False):
        if force_open:
            self._graveyard_visible = True
        else:
            self._graveyard_visible = not bool(self._graveyard_visible)
        if hasattr(self, "btn_graveyard_toggle"):
            self.btn_graveyard_toggle.text = "Ocultar" if self._graveyard_visible else "Ver"
        if hasattr(self, "graveyard_scroll"):
            self.graveyard_scroll.opacity = 1 if self._graveyard_visible else 0
            self.graveyard_scroll.disabled = not self._graveyard_visible
        self._render_graveyard_panel()

    def _open_graveyard_revive_popup(self, entry):
        role = str(self._party_role or "").strip().lower()
        if role != "dm":
            return
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        name = str(entry.get("name", "Ficha") or "Ficha")
        info = Label(
            text=f"Revivir a {name}",
            font_name="MonSemiBold",
            size_hint_y=None,
            height=dp(28),
            halign="center",
            valign="middle",
        )
        info.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(info)
        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        hp_input = TextInput(text="1", multiline=False, input_filter="int", font_name="MonSemiBold")
        self._style_session_input(hp_input)
        btn_revive = SessionActionButton(text="Revivir", variant="teal")
        row.add_widget(hp_input)
        row.add_widget(btn_revive)
        content.add_widget(row)
        btn_close = SessionActionButton(text="Cancelar", size_hint_y=None, height=dp(40))
        content.add_widget(btn_close)
        popup = Popup(title="Cementerio", content=content, size_hint=(None, None), size=(dp(360), dp(220)))

        def _do_revive(*_args):
            hp_restore = max(1, self._safe_int(hp_input.text or "1", 1))
            try:
                if self._party_client is not None and self._room_id:
                    self._party_client.send({"type": "revive_token", "token_id": str(entry.get("token_id", "")), "hp": hp_restore})
            except Exception as exc:
                self._show_info_popup("Cementerio", f"No se pudo revivir la ficha.\n{exc}")
            popup.dismiss()

        btn_revive.bind(on_release=_do_revive)
        btn_close.bind(on_release=popup.dismiss)
        popup.open()

    def _toggle_combat_phase(self):
        role = str(self._party_role or "").strip().lower()
        if role != "dm":
            self._show_info_popup("Combate", "Solo el DM puede controlar la fase de combate.")
            return
        if self._party_client is None or not self._room_id:
            self._show_info_popup("Combate", "Primero crea o únete a una sala.")
            return
        if bool((self._combat_state or {}).get("active")):
            try:
                self._party_client.send({"type": "end_combat"})
            except Exception as exc:
                self._show_info_popup("Combate", f"No se pudo finalizar el combate.\n{exc}")
            return

        tokens = self._collect_combat_tokens()
        if not tokens:
            self._show_info_popup("Combate", "Necesitas combatientes desplegados en el mapa para iniciar combate.")
            return
        expected_players = []
        seen = set()
        for token in tokens:
            player_id = str(token.get("owner_player_id", "") or "").strip()
            if player_id and player_id not in seen:
                seen.add(player_id)
                expected_players.append(player_id)
        if not expected_players:
            self._show_info_popup("Combate", "Los combatientes deben tener propietario para poder tirar iniciativa.")
            return
        try:
            self._party_client.send(
                {
                    "type": "start_combat",
                    "expected_players": expected_players,
                    "movement_enabled": bool(self._movement_limit_enabled),
                    "crit_enabled": bool(self._crit_enabled),
                    "crit_multiplier": int(self._crit_multiplier or 2),
                    "actions_per_turn": int(self._actions_per_turn or 1),
                    "show_ac": bool(self._show_ac_in_status),
                }
            )
        except Exception as exc:
            self._show_info_popup("Combate", f"No se pudo iniciar el combate.\n{exc}")

    def open_notes_window(self):
        role = str(self._party_role or "").strip().lower()
        notes_only = role != "dm"
        if self._campaign_notes_window is None or bool(getattr(self._campaign_notes_window, "notes_only", False)) != notes_only:
            self._campaign_notes_window = CampaignNotesWindow(notes_only=notes_only)
        self._campaign_notes_window.open()

    def _collect_combat_tokens(self):
        tokens = []
        for entry in list(self._session_tokens or []):
            widget = entry.get("widget")
            token_id = str(getattr(widget, "token_id", "") or entry.get("token_id", "") or "").strip()
            if not token_id:
                continue
            owner_player_id = str(getattr(widget, "owner_player_id", "") or entry.get("owner_player_id", "") or "").strip()
            character_id = str(getattr(widget, "character_id", "") or entry.get("character_id", "") or "").strip()
            stats = dict(getattr(widget, "stats", {}) or entry.get("stats") or {})
            des_mod = self._get_actor_initiative_mod(character_id, stats)
            tokens.append(
                {
                    "actor_id": token_id,
                    "token_id": token_id,
                    "owner_player_id": owner_player_id,
                    "character_id": character_id,
                    "name": str(entry.get("name", "") or getattr(widget, "label", "") or "Combatiente"),
                    "class_value": str(entry.get("class_value", "") or ""),
                    "subclass": str(entry.get("subclass", "") or ""),
                    "image_path": str(entry.get("image_path", "") or ""),
                    "des_mod": des_mod,
                    "stats": stats,
                    "combat_attr": str(getattr(widget, "combat_attr", "") or entry.get("combat_attr", "") or ""),
                }
            )
        return tokens

    def _safe_int(self, value, default=0):
        try:
            if isinstance(value, str):
                value = value.strip()
            return int(float(value or default))
        except Exception:
            return int(default or 0)

    def _extract_stat_value(self, source, *keys, default=0):
        source = dict(source or {})
        lowered = {str(key).strip().lower(): value for key, value in source.items()}
        for key in keys:
            if key in source:
                return source.get(key)
            low = str(key).strip().lower()
            if low in lowered:
                return lowered.get(low)
        return default

    def _get_actor_des_mod(self, character_id):
        if not character_id:
            return 0
        char = dict((self._room_characters or {}).get(str(character_id), {}) or {})
        attrs = dict(char.get("attributes") or {})
        sheet_data = dict(char.get("sheet_data") or {})
        raw = attrs.get("Des", attrs.get("des", sheet_data.get("Des", sheet_data.get("des", 0))))
        return self._safe_int(raw, 0)

    def _get_actor_initiative_mod(self, character_id, token_stats=None):
        token_stats = dict(token_stats or {})
        ini_value = self._extract_stat_value(token_stats, "Ini", "ini", "initiative", default=None)
        if ini_value not in (None, ""):
            return self._safe_int(ini_value, 0)
        return self._get_actor_des_mod(character_id)

    def _get_character_speed(self, character_id):
        if not character_id:
            return 0
        char = dict((self._room_characters or {}).get(str(character_id), {}) or {})
        attrs = dict(char.get("attributes") or {})
        sheet_data = dict(char.get("sheet_data") or {})
        raw = self._extract_stat_value(sheet_data, "velocidad", "Vel", "vel")
        if raw in ("", None):
            raw = self._extract_stat_value(attrs, "velocidad", "Vel", "vel")
        return max(0, self._safe_int(raw, 0))

    def _get_actor_speed(self, actor_entry=None, token=None):
        actor_entry = dict(actor_entry or {})
        token_stats = dict(actor_entry.get("stats") or {})
        if token is not None:
            token_stats.update(dict(getattr(token, "stats", {}) or {}))
        raw = self._extract_stat_value(token_stats, "Vel", "vel", "velocidad", default=None)
        if raw not in (None, ""):
            return max(0, self._safe_int(raw, 0))
        return self._get_character_speed(str(actor_entry.get("character_id", "") or getattr(token, "character_id", "") or ""))

    def _get_actor_combat_bonus(self, actor_entry):
        actor_entry = dict(actor_entry or {})
        character_id = str(actor_entry.get("character_id", "") or "")
        stats = dict(actor_entry.get("stats") or {})
        combat_attr = str(actor_entry.get("combat_attr", "") or "").strip()
        if not combat_attr:
            combat_attr = "Fue"
        if str(combat_attr).lower() in {"potencia", "competencia"}:
            if character_id:
                char = dict((self._room_characters or {}).get(character_id, {}) or {})
                payload = dict(char.get("sheet_data") or char.get("attributes") or {})
                return self._safe_int(self._extract_stat_value(payload, "potencia", "competencia"), 0)
            return self._safe_int(self._extract_stat_value(stats, "potencia", "competencia"), 0)
        if character_id:
            char = dict((self._room_characters or {}).get(character_id, {}) or {})
            attrs = dict(char.get("attributes") or {})
            sheet_data = dict(char.get("sheet_data") or {})
            return self._safe_int(self._extract_stat_value(attrs, combat_attr, combat_attr.lower(), default=self._extract_stat_value(sheet_data, combat_attr, combat_attr.lower(), default=0)), 0)
        return self._safe_int(self._extract_stat_value(stats, combat_attr, combat_attr.lower()), 0)

    def _build_attacker_payload(self, attacker_token):
        attacker_entry = self._find_token_entry(getattr(attacker_token, "token_id", "")) if attacker_token is not None else None
        attacker_payload = dict(attacker_entry or {})
        attacker_payload["character_id"] = str(getattr(attacker_token, "character_id", "") or attacker_payload.get("character_id", ""))
        attacker_payload["combat_attr"] = str(getattr(attacker_token, "combat_attr", "") or attacker_payload.get("combat_attr", ""))
        attacker_payload["stats"] = dict(getattr(attacker_token, "stats", {}) or attacker_payload.get("stats") or {})
        character_id = str(attacker_payload.get("character_id", "") or "")
        if character_id:
            char = dict((self._room_characters or {}).get(character_id, {}) or {})
            attacker_payload["sheet_data"] = dict(char.get("sheet_data") or {})
        return attacker_payload

    def _extract_equipped_weapon(self, attacker_payload):
        sheet_data = dict(attacker_payload.get("sheet_data") or {})
        equipment = dict(sheet_data.get("equipment") or sheet_data.get("equipo") or attacker_payload.get("equipment") or attacker_payload.get("equipo") or {})
        for key in ("Arma primaria", "Arma secundaria", "Arma", "arma"):
            item = equipment.get(key)
            if isinstance(item, dict) and item:
                return dict(item)
            if isinstance(item, str) and item.strip():
                raw_name = item.strip()
                inventory = list(sheet_data.get("inventory") or attacker_payload.get("inventory") or [])
                for obj in inventory:
                    if not isinstance(obj, dict):
                        continue
                    name = str(obj.get("nombre", "") or "").strip()
                    if name and (name.lower() == raw_name.lower() or raw_name.lower() in name.lower()):
                        return dict(obj)
                if self._extract_weapon_damage_from_text(raw_name):
                    return {"nombre": raw_name, "daño": raw_name, "danio": raw_name, "damage": raw_name}
        raw = sheet_data.get("arma") or attacker_payload.get("arma")
        if isinstance(raw, dict) and raw:
            return dict(raw)
        stats = dict(attacker_payload.get("stats") or {})
        weapon_damage = stats.get("weapon_damage", "") or stats.get("damage", "")
        weapon_name = stats.get("weapon_name", "") or stats.get("weapon", "")
        if weapon_damage or weapon_name:
            return {"nombre": weapon_name or "Arma", "daño": weapon_damage, "danio": weapon_damage, "damage": weapon_damage}
        return None

    def _get_equipped_weapon_name(self, attacker_payload):
        item = self._extract_equipped_weapon(attacker_payload)
        if not item:
            return ""
        for key in ("nombre", "name", "Nombre"):
            value = item.get(key)
            if value not in (None, ""):
                return str(value)
        return ""

    def _get_equipped_weapon_damage(self, attacker_payload):
        item = self._extract_equipped_weapon(attacker_payload)
        if not item:
            stats = dict(attacker_payload.get("stats") or {})
            weapon_damage = str(stats.get("weapon_damage", "") or stats.get("damage", "") or "")
            if weapon_damage:
                return weapon_damage
            weapon_raw = (
                stats.get("weapon_raw")
                or stats.get("weapon_text")
                or stats.get("weapon_damage_text")
                or stats.get("arma")
                or stats.get("weapon")
                or ""
            )
            parsed = self._extract_weapon_damage_from_text(weapon_raw)
            if parsed:
                return str(parsed)
            inventory = list(stats.get("inventory") or [])
            for obj in inventory:
                if not isinstance(obj, dict):
                    continue
                if str(obj.get("tipo", "")).strip().lower() != "arma":
                    continue
                for key in ("daño", "danio", "damage", "dnd_danoac", "daÃ±o", "daÃƒÆ’Ã‚Â±o"):
                    val = obj.get(key)
                    if val not in (None, ""):
                        return str(val)
                raw = obj.get("raw", "")
                parsed = self._extract_weapon_damage_from_text(raw)
                if parsed:
                    return str(parsed)
                named = self._lookup_weapon_damage_by_name(str(obj.get("nombre", "") or ""))
                if named:
                    return str(named)
            return ""
        for key in ("dnd_danoac", "daño", "danio", "dano", "damage", "daÃ±o", "daÃƒÆ’Ã‚Â±o"):
            val = item.get(key)
            if val not in (None, ""):
                return str(val)
        named = self._lookup_weapon_damage_by_name(str(item.get("nombre", "") or item.get("name", "") or ""))
        if named:
            return str(named)
        return ""

    def _lookup_weapon_damage_by_name(self, name):
        name = str(name or "").strip()
        if not name:
            return ""
        cache = getattr(self, "_weapon_damage_cache", None)
        if isinstance(cache, dict) and name in cache:
            return cache.get(name) or ""
        if not isinstance(cache, dict):
            cache = {}
            self._weapon_damage_cache = cache
        try:
            from openpyxl import load_workbook

            wb = load_workbook(os.path.join("data", "Objetos.xlsx"), data_only=True)
            if "InfoArmas" not in wb.sheetnames:
                return ""
            ws = wb["InfoArmas"]
            headers = {}
            first_row = next(ws.iter_rows(min_row=1, max_row=1, values_only=True), None)
            if first_row:
                for idx, col in enumerate(first_row):
                    if col is None:
                        continue
                    headers[str(col).strip().lower()] = idx
            i_name = headers.get("arma", headers.get("nombre", headers.get("name", 0)))
            i_damage = headers.get("daño", headers.get("dano", headers.get("danio", headers.get("damage", 1))))
            target = re.sub(r"\\s+", " ", name).strip().lower()
            for row in ws.iter_rows(min_row=2, values_only=True):
                if not row or i_name is None or i_name >= len(row):
                    continue
                raw_name = str(row[i_name] or "").strip().lower()
                if raw_name and raw_name == target:
                    dmg = row[i_damage] if i_damage is not None and i_damage < len(row) else ""
                    cache[name] = dmg
                    return dmg
        except Exception:
            pass
        cache[name] = ""
        return ""

    def _has_equipped_weapon(self, attacker_payload):
        if not attacker_payload:
            return False
        if self._extract_equipped_weapon(attacker_payload):
            return True
        stats = dict(attacker_payload.get("stats") or {})
        return bool(stats.get("weapon_damage") or stats.get("weapon_name") or stats.get("damage"))

    def _roll_damage_formula(self, formula):
        text = str(formula or "").strip().lower()
        if not text:
            return 0
        total = 0
        for part in re.split(r"\s*\+\s*", text):
            part = part.strip()
            if not part:
                continue
            if "d" in part:
                try:
                    count_str, sides_str = part.split("d", 1)
                    count = self._safe_int(count_str or 1, 1)
                    sides = self._safe_int(sides_str or 0, 0)
                    if sides <= 0:
                        continue
                    for _ in range(max(1, count)):
                        total += random.randint(1, sides)
                except Exception:
                    continue
            else:
                total += self._safe_int(part, 0)
        return total

    def _roll_weapon_formula(self, formula, attacker_payload=None, max_roll=False):
        raw = str(formula or "").strip()
        if not raw:
            return 0
        try:
            normalized = unicodedata.normalize("NFKD", raw)
            normalized = normalized.encode("ascii", "ignore").decode("ascii")
        except Exception:
            normalized = raw
        normalized = normalized.replace("×", "x")
        normalized = re.sub(r"(\d)\s*[x]\s*(\d)", r"\1d\2", normalized, flags=re.IGNORECASE)
        lowered = normalized.lower()
        lowered = re.sub(r"\[[^\]]*\]", "", lowered)
        lowered = re.sub(r"\s+", "", lowered)
        total = 0
        for count_str, sides_str in re.findall(r"(\d+)\s*d\s*(\d+)", lowered):
            try:
                count = self._safe_int(count_str or 1, 1)
                sides = self._safe_int(sides_str or 0, 0)
                if sides <= 0:
                    continue
                if max_roll:
                    total += max(1, count) * sides
                else:
                    for _ in range(max(1, count)):
                        total += random.randint(1, sides)
            except Exception:
                continue
        if total <= 0:
            cleaned = re.sub(r"[^0-9d]", "", lowered)
            for count_str, sides_str in re.findall(r"(\d+)d(\d+)", cleaned):
                try:
                    count = self._safe_int(count_str or 1, 1)
                    sides = self._safe_int(sides_str or 0, 0)
                    if sides <= 0:
                        continue
                    if max_roll:
                        total += max(1, count) * sides
                    else:
                        for _ in range(max(1, count)):
                            total += random.randint(1, sides)
                except Exception:
                    continue
        if total <= 0:
            total = self._roll_damage_formula(lowered)
        try:
            normalized = re.sub(r"[^a-z0-9]+", " ", lowered)
        except Exception:
            normalized = lowered
        for attr_key in ("fue", "des", "con", "int", "sab", "car", "potencia", "pot"):
            if re.search(rf"\b{attr_key}\b", normalized):
                total += self._resolve_stat_from_payload(attacker_payload, attr_key)
        return int(total or 0)

    def _resolve_stat_from_payload(self, attacker_payload, token_key):
        if not attacker_payload:
            return 0
        sheet_data = dict(attacker_payload.get("sheet_data") or {})
        stats = dict(attacker_payload.get("stats") or {})
        key = re.sub(r"[^a-zA-Z0-9_]+", "", str(token_key or "")).strip().lower()
        aliases = {
            "fue": "Fue",
            "fuerza": "Fue",
            "des": "Des",
            "destreza": "Des",
            "con": "Con",
            "constitucion": "Con",
            "int": "Int",
            "inteligencia": "Int",
            "sab": "Sab",
            "sabiduria": "Sab",
            "sabidura": "Sab",
            "car": "Car",
            "carisma": "Car",
            "pot": "Potencia",
            "potencia": "Potencia",
        }
        label = aliases.get(key, token_key)
        return self._safe_int(self._extract_stat_value(sheet_data, label, key, default=self._extract_stat_value(stats, label, key, default=0)), 0)

    def _resolve_formula_value(self, formula, attacker_payload=None, max_roll=False):
        text = str(formula or "").strip().lower()
        if text:
            text = re.sub(r"\[[^\]]*\]", "", text)
        if not text:
            return 0
        total = 0
        for part in re.split(r"\s*\+\s*", text):
            part = part.strip()
            if part:
                part = re.sub(r"[^0-9a-zA-Zd]+", "", part)
            if not part:
                continue
            if "d" in part:
                try:
                    count_str, sides_str = part.split("d", 1)
                    count = self._safe_int(count_str or 1, 1)
                    sides = self._safe_int(sides_str or 0, 0)
                    if sides <= 0:
                        continue
                    if max_roll:
                        total += max(1, count) * sides
                    else:
                        for _ in range(max(1, count)):
                            total += random.randint(1, sides)
                except Exception:
                    continue
            else:
                try:
                    total += int(part)
                except Exception:
                    total += self._resolve_stat_from_payload(attacker_payload, part)
        return total

    def _get_actor_ac(self, token):
        if token is None:
            return 0
        character_id = str(getattr(token, "character_id", "") or "")
        if character_id:
            char = dict((self._room_characters or {}).get(character_id, {}) or {})
            payload = dict(char.get("sheet_data") or char.get("attributes") or {})
            base_ac = self._safe_int(self._extract_stat_value(payload, "ac", "AC"), 0)
            stats = dict(getattr(token, "stats", {}) or {})
            mod = self._safe_int(stats.get("AC_mod", 0), 0)
            return base_ac + mod
        stats = dict(getattr(token, "stats", {}) or {})
        base = self._safe_int(self._extract_stat_value(stats, "ac", "AC"), 0)
        mod = self._safe_int(stats.get("AC_mod", 0), 0)
        return base + mod

    def _get_actor_hp(self, token):
        if token is None:
            return 0
        character_id = str(getattr(token, "character_id", "") or "")
        if character_id:
            char = dict((self._room_characters or {}).get(character_id, {}) or {})
            payload = dict(char.get("sheet_data") or char.get("attributes") or {})
            return self._safe_int(self._extract_stat_value(payload, "hp", "HP"), 0)
        stats = dict(getattr(token, "stats", {}) or {})
        return self._safe_int(self._extract_stat_value(stats, "hp", "HP"), 0)

    def _get_actor_hp_max(self, token):
        if token is None:
            return 0
        character_id = str(getattr(token, "character_id", "") or "")
        if character_id:
            char = dict((self._room_characters or {}).get(character_id, {}) or {})
            payload = dict(char.get("sheet_data") or char.get("attributes") or {})
            return self._safe_int(
                self._extract_stat_value(
                    payload,
                    "hpmax",
                    "HPMax",
                    "hp_max",
                    "hp_total",
                    "vida_max",
                    "vida_maxima",
                    default=self._safe_int(self._extract_stat_value(payload, "hp", "HP"), 0),
                ),
                0,
            )
        stats = dict(getattr(token, "stats", {}) or {})
        return self._safe_int(
            self._extract_stat_value(stats, "hpmax", "HPMax", "hp_max", "hp_total", "vida_max", "vida_maxima", default=self._safe_int(self._extract_stat_value(stats, "hp", "HP"), 0)),
            0,
        )

    def _is_hp_condition_met(self, card_data, attacker_token):
        if not card_data or not bool(card_data.get("hp_condition_enabled", False)):
            return True
        max_hp = max(1, self._get_actor_hp_max(attacker_token))
        current_hp = self._get_actor_hp(attacker_token)
        percent = (float(current_hp) / float(max_hp)) * 100.0 if max_hp else 0.0
        threshold = float(self._safe_int(card_data.get("hp_condition_value", 25), 25))
        op = str(card_data.get("hp_condition_op", "<=") or "<=")
        if op == ">=":
            return percent >= threshold
        return percent <= threshold

    def _extract_resistance(self, token_widget):
        if token_widget is None:
            return None
        stats = dict(getattr(token_widget, "stats", {}) or {})
        res = stats.get("resistance")
        if res:
            return dict(res)
        character_id = str(getattr(token_widget, "character_id", "") or "")
        if character_id:
            char = dict((self._room_characters or {}).get(character_id, {}) or {})
            sheet_data = dict(char.get("sheet_data") or {})
            res = sheet_data.get("resistance")
            if res:
                return dict(res)
        return None

    def _store_resistance(self, token_widget, data):
        if token_widget is None or not data:
            return
        stats = dict(getattr(token_widget, "stats", {}) or {})
        stats["resistance"] = dict(data)
        try:
            token_widget.stats = stats
        except Exception:
            pass
        character_id = str(getattr(token_widget, "character_id", "") or "")
        if character_id:
            char = dict((self._room_characters or {}).get(character_id, {}) or {})
            sheet_data = dict(char.get("sheet_data") or {})
            sheet_data["resistance"] = dict(data)
            char["sheet_data"] = sheet_data
            self._room_characters[character_id] = char

    def _apply_resistance_from_card(self, card_data, target_token):
        if not card_data or not bool(card_data.get("resistance_enabled", False)):
            return
        data = {
            "mode": str(card_data.get("resistance_mode", "stay_alive") or "stay_alive"),
            "value": self._safe_int(card_data.get("resistance_value", 1), 1),
            "value_type": str(card_data.get("resistance_value_type", "flat") or "flat"),
            "once": bool(card_data.get("resistance_once", True)),
            "used": False,
        }
        self._store_resistance(target_token, data)

    def _resolve_resistance_value(self, token_widget, res_data):
        if not res_data:
            return 0
        value = self._safe_int(res_data.get("value", 1), 1)
        if str(res_data.get("value_type", "flat") or "flat") == "percent_max":
            max_hp = max(1, self._get_actor_hp_max(token_widget))
            return max(1, int(max_hp * (value / 100.0)))
        return max(1, value)

    def _handle_resistance_death(self, target_token):
        res = self._extract_resistance(target_token)
        if not res:
            return 0
        if res.get("once") and res.get("used"):
            return 0
        mode = str(res.get("mode", "stay_alive") or "stay_alive")
        value = self._resolve_resistance_value(target_token, res)
        res["used"] = True if res.get("once") else False
        if mode in ("stay_alive", "self_revive"):
            self._store_resistance(target_token, res)
            return value
        return 0

    def _try_ally_revive(self, dead_token):
        if dead_token is None:
            return False
        owner_id = str(getattr(dead_token, "owner_player_id", "") or "")
        if not owner_id:
            return False
        for entry in list(self._session_tokens or []):
            widget = entry.get("widget")
            if widget is None or widget is dead_token:
                continue
            if str(getattr(widget, "owner_player_id", "") or "") != owner_id:
                continue
            res = self._extract_resistance(widget)
            if not res or str(res.get("mode", "")) != "ally_revive":
                continue
            if res.get("once") and res.get("used"):
                continue
            value = self._resolve_resistance_value(dead_token, res)
            res["used"] = True if res.get("once") else False
            self._store_resistance(widget, res)
            try:
                if self._party_client is not None and self._room_id:
                    self._party_client.send({"type": "revive_token", "token_id": str(getattr(dead_token, "token_id", "")), "hp": value})
                    return True
            except Exception:
                pass
            return False
        return False

    def _get_local_combat_actors(self):
        local_player_id = str(self._player_id or "").strip()
        role = str(self._party_role or "").strip().lower()
        tokens = []
        for token in self._collect_combat_tokens():
            owner_player_id = str(token.get("owner_player_id", "") or "").strip()
            if role == "dm":
                if owner_player_id == local_player_id:
                    tokens.append(token)
            elif owner_player_id == local_player_id:
                tokens.append(token)
        return tokens

    def open_players_window(self):
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        scroll = ScrollView(size_hint=(1, 1))
        lst = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        lst.bind(minimum_height=lst.setter("height"))

        players = list((self._players or {}).values())
        if not players:
            lbl = Label(text="No hay jugadores conectados.", font_name="MonSemiBold", size_hint_y=None, height=dp(40), color=(0.97, 0.92, 0.85, 1))
            lst.add_widget(lbl)
        else:
            players.sort(key=lambda p: (0 if str(p.get("role", "")).lower() == "dm" else 1, str(p.get("display_name", ""))))
            for player in players:
                player_id = str(player.get("player_id", ""))
                role = "DM" if str(player.get("role", "")).lower() == "dm" else "Jugador"
                connected = "Conectado" if player.get("connected", True) else "Desconectado"
                char_lines = []
                for char in (self._room_characters or {}).values():
                    if str(char.get("player_id", "")) == player_id:
                        gifts = list((((char.get("sheet_data") or {}).get("granted_items")) or []))
                        suffix = f" | Regalos: {len(gifts)}" if gifts else ""
                        char_lines.append(f"- {char.get('name', 'Personaje')} ({char.get('class_value', 'Sin clase')}){suffix}")
                block = Label(
                    text=f"{player.get('display_name', 'Jugador')} ({role})\nEstado: {connected}" + (f"\n" + "\n".join(char_lines) if char_lines else "\nSin personajes cargados."),
                    font_name="MonSemiBold",
                    size_hint_y=None,
                    halign="left",
                    valign="middle",
                    color=(0.97, 0.92, 0.85, 1),
                )
                block.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
                block.bind(texture_size=lambda inst, _v: setattr(inst, "height", max(dp(54), inst.texture_size[1] + dp(12))))
                lst.add_widget(block)
        scroll.add_widget(lst)
        content.add_widget(scroll)
        btn_close = SessionActionButton(text="Cerrar", size_hint_y=None, height=dp(40))
        popup = Popup(title="Jugadores", content=content, size_hint=(None, None), size=(dp(520), dp(460)))
        btn_close.bind(on_release=popup.dismiss)
        content.add_widget(btn_close)
        popup.open()

    def open_inventory_selector(self):
        if not self._room_id:
            self._show_info_popup("Inventario", "Primero crea o únete a una sala para ver inventarios.")
            return
        role = str(self._party_role or "").strip().lower()
        if role == "dm":
            self._open_dm_inventory_selector()
        else:
            self._open_inventory_for_player(str(self._player_id or ""), title="Tu inventario", read_only=False)

    def _open_dm_inventory_selector(self):
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        scroll = ScrollView(size_hint=(1, 1))
        lst = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        lst.bind(minimum_height=lst.setter("height"))
        popup = Popup(title="Inventarios", content=content, size_hint=(None, None), size=(dp(420), dp(420)))

        def _open_dm_inventory(*_args):
            popup.dismiss()
            self._open_dm_inventory_window()

        dm_button = SessionActionButton(text="Tu inventario", size_hint_y=None, height=dp(42), variant="teal")
        dm_button.bind(on_release=_open_dm_inventory)
        lst.add_widget(dm_button)

        players = list((self._players or {}).values())
        players.sort(key=lambda p: (0 if str(p.get("role", "")).lower() == "dm" else 1, str(p.get("display_name", ""))))
        for player in players:
            player_id = str(player.get("player_id", ""))
            if player_id == str(self._player_id or ""):
                continue
            display = str(player.get("display_name") or "Jugador")
            def _open_player_inventory(*_args, pid=player_id, name=display):
                popup.dismiss()
                self._open_inventory_for_player(pid, title=f"Inventario de {name}", read_only=True)

            btn = SessionActionButton(text=display, size_hint_y=None, height=dp(40))
            btn.bind(on_release=_open_player_inventory)
            lst.add_widget(btn)

        character_entries = list((self._room_characters or {}).values())
        if character_entries:
            lst.add_widget(Label(text="Personajes en sala", font_name="MonBold", size_hint_y=None, height=dp(26)))
        for char in character_entries:
            name = str(char.get("name") or "Personaje")
            class_value = str(char.get("class_value") or "Sin clase")
            def _open_char_inventory(*_args, c=dict(char)):
                popup.dismiss()
                self._open_inventory_window(c, title=f"Inventario de {c.get('name', 'Personaje')}", read_only=True)

            btn = SessionActionButton(text=f"{name} | {class_value}", size_hint_y=None, height=dp(40))
            btn.bind(on_release=_open_char_inventory)
            lst.add_widget(btn)

        scroll.add_widget(lst)
        content.add_widget(scroll)
        btn_close = SessionActionButton(text="Cerrar", size_hint_y=None, height=dp(40))
        content.add_widget(btn_close)
        btn_close.bind(on_release=popup.dismiss)
        popup.open()

    def _open_initiative_order_popup(self, actors):
        ordered = [dict(actor) for actor in list(actors or [])]
        self._combat_prompt_active = True
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        info = Label(
            text="Ordena tus combatientes para registrar sus iniciativas.",
            font_name="MonSemiBold",
            size_hint_y=None,
            height=dp(28),
            color=(0.97, 0.92, 0.85, 1),
            halign="left",
            valign="middle",
        )
        info.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(info)
        scroll = ScrollView(size_hint=(1, 1))
        lst = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        lst.bind(minimum_height=lst.setter("height"))
        scroll.add_widget(lst)
        content.add_widget(scroll)
        footer = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        btn_ok = SessionActionButton(text="Confirmar orden", variant="teal")
        btn_cancel = SessionActionButton(text="Cerrar")
        footer.add_widget(btn_ok)
        footer.add_widget(btn_cancel)
        content.add_widget(footer)
        popup = Popup(title="Orden de iniciativa", content=content, size_hint=(None, None), size=(dp(520), dp(520)))

        def _render_list():
            lst.clear_widgets()
            for idx, actor in enumerate(ordered):
                row = SessionFrame(orientation="horizontal", size_hint_y=None, height=dp(74), spacing=dp(8), padding=dp(8), radius=dp(14))
                image_path = str(actor.get("image_path", "") or "")
                art = KivyImage(
                    source=image_path if image_path and os.path.exists(image_path) else resource_path(os.path.join("assets", "images", "card.png")),
                    size_hint=(None, 1),
                    width=dp(48),
                    allow_stretch=True,
                    keep_ratio=True,
                )
                meta = BoxLayout(orientation="vertical", spacing=dp(2))
                lbl_name = Label(
                    text=str(actor.get("name", "Combatiente")),
                    font_name="MonBold",
                    color=(0.98, 0.93, 0.86, 1),
                    halign="left",
                    valign="middle",
                )
                lbl_class = Label(
                    text=f"{actor.get('class_value', 'Sin clase')} | Ini {actor.get('des_mod', 0)}",
                    font_name="MonSemiBold",
                    color=(0.86, 0.80, 0.90, 1),
                    halign="left",
                    valign="middle",
                )
                lbl_name.bind(size=lambda inst, val: setattr(inst, "text_size", val))
                lbl_class.bind(size=lambda inst, val: setattr(inst, "text_size", val))
                meta.add_widget(lbl_name)
                meta.add_widget(lbl_class)
                row.add_widget(art)
                row.add_widget(meta)
                controls = BoxLayout(orientation="vertical", size_hint=(None, 1), width=dp(40), spacing=dp(4))
                btn_up = SessionActionButton(text="▲", size_hint=(1, 1))
                btn_down = SessionActionButton(text="▼", size_hint=(1, 1))
                btn_up.disabled = idx == 0
                btn_down.disabled = idx >= len(ordered) - 1
                btn_up.bind(on_release=lambda *_args, i=idx: _move_actor(i, -1))
                btn_down.bind(on_release=lambda *_args, i=idx: _move_actor(i, 1))
                controls.add_widget(btn_up)
                controls.add_widget(btn_down)
                row.add_widget(controls)
                lst.add_widget(row)

        def _move_actor(index, delta):
            target = index + delta
            if target < 0 or target >= len(ordered):
                return
            ordered[index], ordered[target] = ordered[target], ordered[index]
            _render_list()

        def _confirm(*_args):
            popup.dismiss()
            self._open_initiative_roll_popup(ordered)

        def _cancel(*_args):
            self._combat_prompt_active = False
            popup.dismiss()

        btn_ok.bind(on_release=_confirm)
        btn_cancel.bind(on_release=_cancel)
        _render_list()
        popup.open()

    def _open_initiative_roll_popup(self, ordered_actors):
        actors = [dict(actor) for actor in list(ordered_actors or [])]
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        info = Label(
            text="Tira un d20 por cada combatiente. El sistema calculará el total con Ini o Des y lo enviará cuando estén todos listos.",
            font_name="MonSemiBold",
            size_hint_y=None,
            height=dp(36),
            color=(0.97, 0.92, 0.85, 1),
            halign="left",
            valign="middle",
        )
        info.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(info)
        scroll = ScrollView(size_hint=(1, 1))
        lst = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        lst.bind(minimum_height=lst.setter("height"))
        scroll.add_widget(lst)
        content.add_widget(scroll)
        footer = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        btn_send = SessionActionButton(text="Enviar iniciativas", variant="teal")
        btn_cancel = SessionActionButton(text="Cancelar")
        btn_send.disabled = True
        btn_send.opacity = 0.45
        footer.add_widget(btn_send)
        footer.add_widget(btn_cancel)
        content.add_widget(footer)
        popup = Popup(title="Tirar iniciativa", content=content, size_hint=(None, None), size=(dp(540), dp(520)))
        rolls = []
        for idx, actor in enumerate(actors):
            row = SessionFrame(orientation="horizontal", size_hint_y=None, height=dp(74), spacing=dp(8), padding=dp(8), radius=dp(14))
            text_box = BoxLayout(orientation="vertical", spacing=dp(2))
            lbl_name = Label(text=str(actor.get("name", "Combatiente")), font_name="MonBold", color=(0.98, 0.93, 0.86, 1), halign="left", valign="middle")
            lbl_meta = Label(text=f"d20 + Ini ({actor.get('des_mod', 0)})", font_name="MonSemiBold", color=(0.86, 0.80, 0.90, 1), halign="left", valign="middle")
            lbl_name.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            lbl_meta.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            text_box.add_widget(lbl_name)
            text_box.add_widget(lbl_meta)
            result_box = BoxLayout(orientation="vertical", size_hint=(None, 1), width=dp(164), spacing=dp(4))
            result_label = Label(
                text="Sin tirar",
                font_name="MonSemiBold",
                color=(0.97, 0.92, 0.85, 1),
                halign="center",
                valign="middle",
            )
            result_label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            btn_roll = SessionActionButton(text="Tirar d20", size_hint=(1, None), height=dp(40), variant="teal")

            def _refresh_send_button():
                ready = bool(rolls) and all(isinstance(entry.get("roll"), int) and 1 <= int(entry.get("roll")) <= 20 for entry in rolls)
                btn_send.disabled = not ready
                btn_send.opacity = 1 if ready else 0.45

            def _roll_for_actor(_btn, *, actor_ref=actor, label_ref=result_label, idx_ref=idx):
                roll_value = random.randint(1, 20)
                des_mod = int(actor_ref.get("des_mod", 0) or 0)
                total = roll_value + des_mod
                label_ref.text = f"d20: {roll_value}  |  Total: {total}"
                app = App.get_running_app()
                if app and getattr(app, "dice_sound", None):
                    try:
                        app.dice_sound.stop()
                        app.dice_sound.play()
                    except Exception:
                        pass
                rolls[idx_ref]["roll"] = roll_value
                rolls[idx_ref]["total"] = total
                _refresh_send_button()

            btn_roll.bind(on_release=_roll_for_actor)
            result_box.add_widget(result_label)
            result_box.add_widget(btn_roll)
            row.add_widget(text_box)
            row.add_widget(result_box)
            lst.add_widget(row)
            rolls.append({"index": idx, "actor": actor, "roll": None, "total": None})

        def _send(*_args):
            entries = []
            for item in rolls:
                idx = int(item.get("index", 0) or 0)
                actor = dict(item.get("actor") or {})
                roll_value = item.get("roll")
                if not isinstance(roll_value, int) or roll_value < 1 or roll_value > 20:
                    self._show_info_popup("Combate", f"Falta tirar iniciativa para {actor.get('name', 'combatiente')}.")
                    return
                des_mod = int(actor.get("des_mod", 0) or 0)
                entries.append(
                    {
                        "actor_id": str(actor.get("actor_id", "")),
                        "token_id": str(actor.get("token_id", "")),
                        "character_id": str(actor.get("character_id", "")),
                        "player_id": str(actor.get("owner_player_id", self._player_id or "") or ""),
                        "owner_player_id": str(actor.get("owner_player_id", self._player_id or "") or ""),
                        "name": str(actor.get("name", "Combatiente")),
                        "class_value": str(actor.get("class_value", "")),
                        "subclass": str(actor.get("subclass", actor.get("subclass_value", "")) or ""),
                        "des_mod": des_mod,
                        "combat_attr": str(actor.get("combat_attr", "") or ""),
                        "stats": dict(actor.get("stats") or {}),
                        "initiative_roll": roll_value,
                        "initiative_total": int(item.get("total", roll_value + des_mod) or (roll_value + des_mod)),
                        "order_index": idx,
                    }
                )
            try:
                self._party_client.send({"type": "submit_initiatives", "entries": entries})
                self._combat_submission_done = True
                self._combat_prompt_active = False
                popup.dismiss()
            except Exception as exc:
                self._show_info_popup("Combate", f"No se pudieron enviar las iniciativas.\n{exc}")

        def _cancel(*_args):
            self._combat_prompt_active = False
            popup.dismiss()

        btn_send.bind(on_release=_send)
        btn_cancel.bind(on_release=_cancel)
        popup.open()

    def _open_inventory_for_player(self, player_id, title="Inventario", read_only=True):
        chars = [dict(c) for c in (self._room_characters or {}).values() if str(c.get("player_id", "")) == str(player_id)]
        if not chars:
            if str(self._party_role or "").strip().lower() == "dm" and str(player_id) == str(self._player_id or ""):
                self._open_dm_inventory_window()
                return
            self._show_info_popup("Inventario", "No hay personajes cargados para este jugador.")
            return
        if len(chars) == 1:
            self._open_inventory_window(chars[0], title=title, read_only=read_only)
            return
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        scroll = ScrollView(size_hint=(1, 1))
        lst = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        lst.bind(minimum_height=lst.setter("height"))
        popup = Popup(title=title, content=content, size_hint=(None, None), size=(dp(520), dp(460)))
        for char in chars:
            label = f"{char.get('name', 'Personaje')} | {char.get('class_value', 'Sin clase')} | Lvl {char.get('level', 1)}"

            def _open_char(*_args, c=dict(char)):
                popup.dismiss()
                self._open_inventory_window(c, title=title, read_only=read_only)

            btn = SessionActionButton(text=label, size_hint_y=None, height=dp(40))
            btn.bind(on_release=_open_char)
            lst.add_widget(btn)
        scroll.add_widget(lst)
        content.add_widget(scroll)
        btn_close = SessionActionButton(text="Cerrar", size_hint_y=None, height=dp(40))
        btn_close.bind(on_release=popup.dismiss)
        content.add_widget(btn_close)
        popup.open()

    def _open_dm_inventory_window(self):
        data = dict(self._dm_inventory_data or {})
        inv_list = list(data.get("inventory") or [])
        tier = int(data.get("inventory_tier", 5) or 5)
        fake_char = {
            "character_id": "__dm_inventory__",
            "name": "DM",
            "class_value": "Inventario",
            "sheet_data": {
                "inventory": inv_list,
                "inventory_tier": tier,
                "tier_mochila": tier,
                "oro": int(data.get("oro", 0) or 0),
                "esmeraldas": int(data.get("esmeraldas", 0) or 0),
            },
        }
        self._open_inventory_window(fake_char, title="Tu inventario", read_only=False, dm_inventory=True)

    def _open_inventory_window(self, character, title="Inventario", read_only=True, dm_inventory=False):
        char = dict(character or {})
        sheet_data = dict(char.get("sheet_data") or {})
        inv_list = list(sheet_data.get("inventory") or [])
        tier = int(sheet_data.get("tier_mochila", sheet_data.get("inventory_tier", 0)) or 0)
        gold_value = int(sheet_data.get("oro", 0) or 0)
        emerald_value = int(sheet_data.get("esmeraldas", 0) or 0)

        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        if not dm_inventory:
            info = Label(
                text=f"{char.get('name', 'Personaje')} | {char.get('class_value', 'Sin clase')}",
                font_name="MonSemiBold",
                size_hint_y=None,
                height=dp(24),
                color=(0.97, 0.92, 0.85, 1),
            )
            content.add_widget(info)

        def _make_field_box(width=None):
            box = BoxLayout(size_hint=(1, None), height=dp(40), spacing=dp(6), padding=(dp(6), 0, dp(6), 0))
            if width is not None:
                box.size_hint_x = None
                box.width = width
            with box.canvas.before:
                box._fill_c = Color(0.33, 0.24, 0.20, 0.86)
                box._fill = RoundedRectangle(radius=[dp(8)])
                box._glow_c = Color(0.98, 0.88, 0.78, 0.06)
                box._glow = RoundedRectangle(radius=[dp(6)])
            with box.canvas.after:
                box._border_c = Color(0.88, 0.74, 0.60, 0.18)
                box._border = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(8)))

            def _sync(*_args):
                x, y = box.pos
                w, h = box.size
                box._fill.pos = (x, y)
                box._fill.size = (w, h)
                box._glow.pos = (x + dp(3), y + h * 0.52)
                box._glow.size = (max(0, w - dp(6)), max(0, h * 0.24))
                box._border.rounded_rectangle = (x, y, w, h, dp(8))

            box.bind(pos=_sync, size=_sync)
            return box

        def _make_icon(path, size=dp(26)):
            return KivyImage(source=path, size_hint=(None, 1), width=size, allow_stretch=True, keep_ratio=True)

        slots = InventorySlots(tier=tier, parent_screen=None if read_only else self)
        if read_only:
            slots.on_slot_pressed = lambda *_: None
            slots.on_slot_click = lambda *_: None
        for item in inv_list:
            if isinstance(item, dict):
                slots.add_object(dict(item))
        if not read_only:
            armas_list, grimorios_list, propiedades_list = self._load_inventory_reference_data()
            input_row = InventoryInputRow(slots, armas_list, grimorios_list, propiedades_list)

            def _update_type_spinner_from_input(*_args):
                low = str(input_row.text_input.text or "").strip().lower()
                if not low:
                    try:
                        type_spinner.disabled = False
                    except Exception:
                        pass
                    return
                is_weapon = any(low == str(a or "").strip().lower() for a in armas_list)
                is_grimo = any(low == str(g or "").strip().lower() for g in grimorios_list)
                try:
                    type_spinner.disabled = bool(is_weapon or is_grimo)
                except Exception:
                    pass

            try:
                input_row.text_input.fbind("text", _update_type_spinner_from_input)
            except Exception:
                pass

            inv_opts_row1 = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(40))
            rarity_box = _make_field_box()
            rarity_spinner = Spinner(
                text="comun",
                values=["comun", "raro", "epico", "legendario"],
                background_normal="",
                background_color=(0, 0, 0, 0),
                color=(1, 1, 1, 1),
                font_name="MonSemiBold",
            )
            rarity_box.add_widget(_make_icon(resource_path(os.path.join("assets", "images", "quality.png")), size=dp(32)))
            rarity_box.add_widget(rarity_spinner)
            type_box = _make_field_box()
            type_spinner = Spinner(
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
            )
            type_box.add_widget(_make_icon(resource_path(os.path.join("assets", "images", "equipment.png")), size=dp(32)))
            type_box.add_widget(type_spinner)
            inv_opts_row1.add_widget(rarity_box)
            inv_opts_row1.add_widget(type_box)

            inv_opts_row2 = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(40))
            qty_box = _make_field_box()
            qty_input = TextInput(
                text="1",
                multiline=False,
                input_filter="int",
                font_name="MonSemiBold",
                background_normal="",
                background_color=(0, 0, 0, 0),
                foreground_color=(1, 1, 1, 1),
                halign="center",
            )
            self._style_session_input(qty_input)
            qty_box.add_widget(Label(text="Cantidad", font_name="MonBold", size_hint=(None, 1), width=dp(70), color=(0.98, 0.93, 0.86, 1)))
            qty_box.add_widget(qty_input)
            set_box = _make_field_box()
            set_spinner = Spinner(
                text="Ninguno",
                values=["Ninguno"],
                background_normal="",
                background_color=(0, 0, 0, 0),
                color=(1, 1, 1, 1),
                font_name="MonSemiBold",
            )
            set_box.add_widget(_make_icon(resource_path(os.path.join("assets", "images", "set.png")), size=dp(32)))
            set_box.add_widget(set_spinner)
            inv_opts_row2.add_widget(qty_box)
            inv_opts_row2.add_widget(set_box)

            tier_row = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(40))
            tier_box = _make_field_box()
            tier_icon = _make_icon(resource_path(os.path.join("assets", "images", f"tier{min(5, max(0, tier))}.png")), size=dp(30))
            tier_spinner = Spinner(
                text=str(tier),
                values=[str(i) for i in range(0, 6)],
                background_normal="",
                background_color=(0, 0, 0, 0),
                color=(1, 1, 1, 1),
                font_name="MonSemiBold",
            )
            tier_box.add_widget(tier_icon)
            tier_box.add_widget(tier_spinner)
            tier_row.add_widget(tier_box)

            currency_row = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(40))
            gold_box = _make_field_box()
            gold_input = TextInput(
                text=str(gold_value),
                multiline=False,
                input_filter="int",
                font_name="MonSemiBold",
                background_normal="",
                background_color=(0, 0, 0, 0),
                foreground_color=(1, 1, 1, 1),
                halign="center",
            )
            emerald_box = _make_field_box()
            emerald_input = TextInput(
                text=str(emerald_value),
                multiline=False,
                input_filter="int",
                font_name="MonSemiBold",
                background_normal="",
                background_color=(0, 0, 0, 0),
                foreground_color=(1, 1, 1, 1),
                halign="center",
            )
            self._style_session_input(gold_input)
            self._style_session_input(emerald_input)
            gold_box.add_widget(_make_icon(resource_path(os.path.join("assets", "images", "gold_ingot.png")), size=dp(26)))
            gold_box.add_widget(gold_input)
            emerald_box.add_widget(_make_icon(resource_path(os.path.join("assets", "images", "emerald.png")), size=dp(26)))
            emerald_box.add_widget(emerald_input)
            currency_row.add_widget(gold_box)
            currency_row.add_widget(emerald_box)

            def _commit_meta():
                if dm_inventory:
                    self._dm_inventory_data["oro"] = int(str(gold_input.text or "0") or 0)
                    self._dm_inventory_data["esmeraldas"] = int(str(emerald_input.text or "0") or 0)
                    return
                self._apply_inventory_update(char, self._inventory_snapshot_from_slots(slots), inventory_tier=int(tier_spinner.text or 0), sync_server=True)
                sheet_data = dict((self._room_characters.get(char.get("character_id")) or {}).get("sheet_data") or {})
                sheet_data["oro"] = int(str(gold_input.text or "0") or 0)
                sheet_data["esmeraldas"] = int(str(emerald_input.text or "0") or 0)
                self._room_characters[char.get("character_id")] = dict(self._room_characters.get(char.get("character_id")) or {}, sheet_data=sheet_data)
                self._sync_character_snapshot(self._room_characters[char.get("character_id")])

            def _on_tier_change(*_args):
                try:
                    new_tier = int(tier_spinner.text or "0")
                except Exception:
                    new_tier = 0
                try:
                    tier_icon.source = resource_path(os.path.join("assets", "images", f"tier{min(5, max(0, new_tier))}.png"))
                except Exception:
                    pass
                if slots.set_tier(new_tier):
                    if dm_inventory:
                        self._dm_inventory_data["inventory_tier"] = new_tier
                    else:
                        self._apply_inventory_update(char, self._inventory_snapshot_from_slots(slots), inventory_tier=new_tier, sync_server=True)

            tier_spinner.bind(text=_on_tier_change)

            def _add_item(*_args):
                raw_name = str(input_row.text_input.text or "").strip()
                if not raw_name:
                    return
                low = raw_name.lower()
                if any(low == str(a or "").strip().lower() for a in armas_list):
                    tipo = "arma"
                elif any(low == str(g or "").strip().lower() for g in grimorios_list):
                    tipo = "grimorio"
                else:
                    tipo = str(type_spinner.text or "objeto").strip().lower()
                try:
                    qty = int(qty_input.text or "1")
                except Exception:
                    qty = 1
                rareza = str(rarity_spinner.text or "comun").strip().lower()
                set_name = str(set_spinner.text or "").strip()
                if set_name.lower() == "ninguno":
                    set_name = ""
                obj = {
                    "nombre": raw_name or "Objeto",
                    "tipo": tipo,
                    "rareza": rareza,
                    "set": set_name,
                    "cantidad": max(1, int(qty or 1)),
                    "slot_excel": "",
                }
                if slots.add_object(obj):
                    self._commit_inventory_from_slots(slots, char, dm_inventory)
                    input_row.text_input.text = ""
                else:
                    self._show_info_popup("Inventario", "Inventario lleno.")

            input_row.on_add_callback = _add_item

            def _add_bundle(*_args):
                bundle_item = {"nombre": "Mochila", "tipo": "bundle", "cantidad": 1, "bundle_locked": False}
                if slots.add_object(bundle_item):
                    self._commit_inventory_from_slots(slots, char, dm_inventory)
                else:
                    self._show_info_popup("Inventario", "Inventario lleno.")

            input_row.on_add_bundle_callback = _add_bundle

            def _on_currency_change(*_args):
                _commit_meta()

            gold_input.bind(text=_on_currency_change)
            emerald_input.bind(text=_on_currency_change)

            content.add_widget(input_row)
            content.add_widget(inv_opts_row1)
            content.add_widget(inv_opts_row2)
            content.add_widget(tier_row)
            content.add_widget(currency_row)

        content.add_widget(slots)

        btn_close = SessionActionButton(text="Cerrar", size_hint_y=None, height=dp(40))
        content.add_widget(btn_close)
        popup = Popup(title=title, content=content, size_hint=(None, None), size=(dp(560), dp(540)))
        btn_close.bind(on_release=popup.dismiss)
        popup.open()

        self._active_inventory_context = {
            "slots": slots,
            "character": dict(char),
            "dm_inventory": bool(dm_inventory),
            "read_only": bool(read_only),
        }

    def _inventory_snapshot_from_slots(self, slots):
        items = []
        try:
            grid = getattr(slots, "grid", None)
            for btn in reversed(list(getattr(grid, "children", []) or [])):
                data = getattr(btn, "slot_data", None)
                if isinstance(data, dict):
                    items.append(dict(data))
        except Exception:
            pass
        return items

    def _load_inventory_reference_data(self):
        if hasattr(self, "_inventory_ref_data"):
            return self._inventory_ref_data
        armas_list, grimorios_list, propiedades_list = [], [], []
        try:
            from openpyxl import load_workbook

            wb = load_workbook(os.path.join("data", "Objetos.xlsx"), data_only=True)
            if "InfoArmas" in wb.sheetnames:
                ws_armas = wb["InfoArmas"]
                armas_list = [row[0] for row in ws_armas.iter_rows(min_row=2, values_only=True) if row and row[0]]
            if "InfoGrimorios" in wb.sheetnames:
                ws_grim = wb["InfoGrimorios"]
                grimorios_list = [row[0] for row in ws_grim.iter_rows(min_row=2, values_only=True) if row and row[0]]
        except Exception:
            pass
        self._inventory_ref_data = (armas_list, grimorios_list, propiedades_list)
        return self._inventory_ref_data

    def _sanitize_save_name(self, name):
        name = str(name or "").strip()
        if not name:
            return "campania"
        safe = re.sub(r"[^\w\- ]+", "", name, flags=re.UNICODE).strip().replace(" ", "_")
        return safe or "campania"

    def _collect_map_payload(self):
        payload = dict(getattr(self, "_last_map_payload", {}) or {})
        if payload:
            return payload
        return {
            "name": self.map_config.get("name", "Mapa"),
            "config": dict(self.map_config),
            "tiles": self.map_tiles,
            "tile_rotations": self.map_tile_rotations,
            "overlay_tiles": self.map_overlay_tiles,
            "overlay_rotations": self.map_overlay_rotations,
            "walls": [list(seg) for seg in self.map_walls],
        }

    def _collect_token_snapshot(self):
        tokens = []
        for entry in list(self._session_tokens):
            widget = entry.get("widget")
            if widget is None:
                continue
            token_id = str(getattr(widget, "token_id", "") or entry.get("token_id", ""))
            if not token_id:
                continue
            tokens.append(
                {
                    "token_id": token_id,
                    "owner_player_id": str(getattr(widget, "owner_player_id", "") or entry.get("owner_player_id", "")),
                    "character_id": str(getattr(widget, "character_id", "") or entry.get("character_id", "")),
                    "name": str(entry.get("name", "") or getattr(widget, "label", "") or "Token"),
                    "class_value": str(entry.get("class_value", "")),
                    "level": int(entry.get("level", 1) or 1),
                    "image_path": str(entry.get("image_path", "")),
                    "x": float(widget.x),
                    "y": float(widget.y),
                    "size_cells": int(getattr(widget, "size_cells", 1) or 1),
                    "vision_cells": int(entry.get("vision_cells", 6) or 6),
                    "reveals_fog": bool(entry.get("reveals_fog", True)),
                    "combat_attr": str(getattr(widget, "combat_attr", "") or entry.get("combat_attr", "")),
                    "stats": dict(getattr(widget, "stats", {}) or entry.get("stats") or {}),
                }
            )
        return tokens

    def _collect_campaign_snapshot(self, name):
        cooldowns_by_actor = {}
        try:
            for actor_id, cache in dict(self._cooldowns_by_actor or {}).items():
                cooldowns_by_actor[str(actor_id)] = {
                    str(card_id): int(value or 0)
                    for card_id, value in dict(cache or {}).items()
                }
        except Exception:
            cooldowns_by_actor = {}
        hand_cards_snapshot = list(self._snapshot_current_hand())
        if str(self._hand_mode or "").strip().lower() in ("skills", "reactions"):
            base_cards = list(self._saved_hand_cards_data or [])
            if base_cards:
                hand_cards_snapshot = base_cards
        return {
            "name": str(name or "").strip() or "Campaña",
            "saved_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
            "map_data": self._collect_map_payload(),
            "fog": {"enabled": bool(self._fog_visible)},
            "tokens": list(self._collect_token_snapshot()),
            "characters": dict(self._room_characters or {}),
            "rules": list(self._room_rules or []),
            "dm_inventory": dict(self._dm_inventory_data or {}),
            "graveyard": list(self._graveyard_tokens or []),
            "combat_state": dict(self._combat_state or {}),
            "cooldowns_by_actor": cooldowns_by_actor,
            "last_card_used": dict(self._last_card_used or {}),
            "hand_state": {
                "mode": str(self._hand_mode or "normal"),
                "page": int(self._hand_page or 0),
                "cards": hand_cards_snapshot,
                "saved_cards": list(self._saved_hand_cards_data or []),
            },
            "combat_runtime": {
                "actions_remaining": {str(k): int(v or 0) for k, v in dict(self._actions_remaining or {}).items()},
                "movement_remaining": {str(k): int(v or 0) for k, v in dict(self._movement_remaining or {}).items()},
                "actions_turn_actor_id": str(self._actions_turn_actor_id or ""),
                "movement_turn_actor_id": str(self._movement_turn_actor_id or ""),
                "last_turn_index": self._last_turn_index,
                "last_round": self._last_round,
                "last_active_actor_id": str(self._last_active_actor_id or ""),
            },
        }

    def _open_save_campaign_popup(self):
        if str(self._party_role or "").strip().lower() != "dm":
            self._show_info_popup("Guardar", "Solo el DM puede guardar la partida.")
            return
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        name_input = TextInput(multiline=False, text="", hint_text="Nombre de la campaña", font_name="MonSemiBold")
        self._style_session_input(name_input)
        content.add_widget(name_input)
        row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        btn_save = SessionActionButton(text="Guardar", variant="teal")
        btn_cancel = SessionActionButton(text="Cancelar")
        row.add_widget(btn_save)
        row.add_widget(btn_cancel)
        content.add_widget(row)
        popup = Popup(title="Guardar partida", content=content, size_hint=(None, None), size=(dp(420), dp(220)))

        def _do_save(*_args):
            combat_active = bool((self._combat_state or {}).get("active"))
            if combat_active:
                self._show_info_popup("Guardar", "Termina el combate antes de guardar.")
                return
            name = str(name_input.text or "").strip() or "Campaña"
            safe = self._sanitize_save_name(name)
            if not os.path.isdir(self._party_saves_dir):
                os.makedirs(self._party_saves_dir, exist_ok=True)
            path = os.path.join(self._party_saves_dir, f"{safe}.json")
            payload = self._collect_campaign_snapshot(name)
            try:
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump(payload, fh, ensure_ascii=False, indent=2)
                self._show_info_popup("Guardar", f"Partida guardada: {safe}")
                popup.dismiss()
            except Exception as exc:
                self._show_info_popup("Guardar", f"No se pudo guardar la partida.\n{exc}")

        btn_save.bind(on_release=_do_save)
        btn_cancel.bind(on_release=popup.dismiss)
        popup.open()

    def _open_load_campaign_popup(self):
        if str(self._party_role or "").strip().lower() != "dm":
            self._show_info_popup("Cargar", "Solo el DM puede cargar partidas.")
            return
        if not os.path.isdir(self._party_saves_dir):
            self._show_info_popup("Cargar", "No hay partidas guardadas.")
            return
        files = [f for f in os.listdir(self._party_saves_dir) if f.lower().endswith(".json")]
        if not files:
            self._show_info_popup("Cargar", "No hay partidas guardadas.")
            return
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        scroll = ScrollView(size_hint=(1, 1))
        lst = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        lst.bind(minimum_height=lst.setter("height"))
        popup = Popup(title="Cargar partida", content=content, size_hint=(None, None), size=(dp(460), dp(420)))

        def _load_file(filename):
            path = os.path.join(self._party_saves_dir, filename)
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    payload = json.load(fh)
                self._apply_campaign_snapshot(payload, broadcast=True)
                popup.dismiss()
            except Exception as exc:
                self._show_info_popup("Cargar", f"No se pudo cargar la partida.\n{exc}")

        for filename in sorted(files):
            btn = GoldButton(text=filename, size_hint_y=None, height=dp(38))
            btn.bind(on_release=lambda _x, fn=filename: _load_file(fn))
            lst.add_widget(btn)
        scroll.add_widget(lst)
        btn_close = GoldButton(text="Cerrar", size_hint_y=None, height=dp(40))
        btn_close.bind(on_release=popup.dismiss)
        content.add_widget(scroll)
        content.add_widget(btn_close)
        popup.open()

    def _apply_campaign_snapshot(self, payload, broadcast=False):
        payload = dict(payload or {})
        map_data = payload.get("map_data") or {}
        if map_data:
            self._apply_loaded_map(map_data)
        self._fog_visible = bool(((payload.get("fog") or {}).get("enabled", self._fog_visible)))
        if hasattr(self, "btn_fog"):
            self.btn_fog.text = f"Niebla: {'On' if self._fog_visible else 'Off'}"
        self._refresh_fog_overlay()

        self._room_characters = dict(payload.get("characters") or {})
        self._room_rules = list(payload.get("rules") or [])
        self._dm_inventory_data = dict(payload.get("dm_inventory") or self._dm_inventory_data)
        self._graveyard_tokens = list(payload.get("graveyard") or [])
        self._cooldowns_by_actor = {
            str(actor_id): {str(card_id): int(value or 0) for card_id, value in dict(cache or {}).items()}
            for actor_id, cache in dict(payload.get("cooldowns_by_actor") or {}).items()
        }
        self._last_card_used = {str(k): str(v) for k, v in dict(payload.get("last_card_used") or {}).items()}
        runtime = dict(payload.get("combat_runtime") or {})
        self._ingest_combat_state(payload.get("combat_state") or {})
        self._actions_remaining = {str(k): int(v or 0) for k, v in dict(runtime.get("actions_remaining") or {}).items()}
        self._movement_remaining = {str(k): int(v or 0) for k, v in dict(runtime.get("movement_remaining") or {}).items()}
        self._actions_turn_actor_id = str(runtime.get("actions_turn_actor_id", "") or "")
        self._movement_turn_actor_id = str(runtime.get("movement_turn_actor_id", "") or "")
        self._last_turn_index = runtime.get("last_turn_index", self._last_turn_index)
        self._last_round = runtime.get("last_round", self._last_round)
        self._last_active_actor_id = str(runtime.get("last_active_actor_id", self._last_active_actor_id or "") or "")
        hand_state = dict(payload.get("hand_state") or {})
        self._saved_hand_cards_data = list(hand_state.get("saved_cards") or [])
        self._hand_mode = str(hand_state.get("mode", self._hand_mode or "normal") or "normal")
        cards_data = list(hand_state.get("cards") or [])
        if not cards_data and self._saved_hand_cards_data:
            cards_data = list(self._saved_hand_cards_data)
        if cards_data:
            self._rebuild_hand_from_data(cards_data)
            self._hand_page = max(0, int(hand_state.get("page", 0) or 0))
            self._layout_hand_cards()
        self._refresh_hand_for_turn()
        self._render_players_panel()

        for entry in list(self._session_tokens):
            widget = entry.get("widget")
            if widget is not None and widget.parent is not None:
                widget.parent.remove_widget(widget)
        self._session_tokens = []

        for token in payload.get("tokens") or []:
            self._add_token_to_map(token, broadcast=False, preserve_position=True)

        if broadcast and self._party_client is not None and self._room_id and str(self._party_role or "").strip().lower() == "dm":
            try:
                if map_data:
                    self._party_client.send(
                        {"type": "load_map", "map_data": map_data, "fog_enabled": bool(self._fog_visible)}
                    )
                for char in (self._room_characters or {}).values():
                    self._party_client.send(
                        {
                            "type": "character_sync",
                            "character_id": char.get("character_id"),
                            "name": char.get("name"),
                            "class_value": char.get("class_value"),
                            "level": char.get("level", 1),
                            "attributes": dict(char.get("attributes") or {}),
                            "sheet_data": dict(char.get("sheet_data") or {}),
                            "image_path": char.get("image_path", ""),
                        }
                    )
                for token in payload.get("tokens") or []:
                    self._party_client.send({"type": "upsert_token", **token})
                self._party_client.send({"type": "set_rules", "rules": list(self._room_rules or [])})
                self._party_client.send({"type": "load_combat_state", "combat_state": dict(payload.get("combat_state") or {})})
                self._set_status_label("Estado: campaña cargada y sincronizada")
            except Exception:
                self._set_status_label("Estado: campaña cargada")

    def _commit_inventory_from_slots(self, slots, character, dm_inventory=False):
        updated = self._inventory_snapshot_from_slots(slots)
        if dm_inventory:
            self._dm_inventory_data["inventory"] = list(updated)
            self._dm_inventory_data["inventory_tier"] = int(self._dm_inventory_data.get("inventory_tier", 5) or 5)
            return
        tier = int(((character.get("sheet_data") or {}).get("tier_mochila") or (character.get("sheet_data") or {}).get("inventory_tier") or 0) or 0)
        self._apply_inventory_update(character, updated, inventory_tier=tier, sync_server=True)

    def open_item_menu(self, slot_button):
        ctx = dict(self._active_inventory_context or {})
        if not ctx or ctx.get("read_only"):
            return
        slot = getattr(slot_button, "slot_data", None)
        if not isinstance(slot, dict):
            return

        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        label = Label(text=str(slot.get("nombre", "Objeto")), font_name="MonSemiBold", size_hint_y=None, height=dp(24))
        content.add_widget(label)
        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        btn_use = SessionActionButton(text="Usar", size_hint=(1, 1), variant="teal")
        is_weapon = str(slot.get("tipo", "")).strip().lower() == "arma"
        if not is_weapon:
            is_weapon = bool(self._extract_weapon_damage_from_text(slot.get("raw", "")))
        btn_equip = SessionActionButton(text="Equipar", size_hint=(1, 1), variant="teal") if is_weapon else None
        btn_del = SessionActionButton(text="Eliminar", size_hint=(1, 1), variant="danger")
        row.add_widget(btn_use)
        if btn_equip is not None:
            row.add_widget(btn_equip)
        row.add_widget(btn_del)
        content.add_widget(row)
        popup_h = dp(200) if btn_equip is not None else dp(180)
        popup = Popup(title="Inventario", content=content, size_hint=(None, None), size=(dp(360), popup_h))

        def _refresh_slot(btn):
            data = getattr(btn, "slot_data", None) or {}
            qty = int(data.get("cantidad", 1) or 1)
            name = str(data.get("nombre", "Objeto"))
            btn.text = f"{name} x{qty}" if qty > 1 else name

        def _use_item(*_args):
            data = getattr(slot_button, "slot_data", None) or {}
            qty = int(data.get("cantidad", 1) or 1)
            if qty > 1:
                data["cantidad"] = qty - 1
                slot_button.slot_data = data
                _refresh_slot(slot_button)
            else:
                slot_button.text = ""
                slot_button.slot_data = None
            popup.dismiss()
            self._commit_inventory_from_slots(ctx.get("slots"), ctx.get("character", {}), ctx.get("dm_inventory", False))

        def _delete_item(*_args):
            slot_button.text = ""
            slot_button.slot_data = None
            popup.dismiss()
            self._commit_inventory_from_slots(ctx.get("slots"), ctx.get("character", {}), ctx.get("dm_inventory", False))

        btn_use.bind(on_release=_use_item)
        if btn_equip is not None:
            def _equip_item(*_args):
                token_id = str(ctx.get("token_id") or "")
                if token_id:
                    stats = {}
                    entry = self._find_token_entry(token_id)
                    widget = self._find_token_widget(token_id)
                    if widget is not None:
                        stats = dict(getattr(widget, "stats", {}) or {})
                    elif entry is not None:
                        stats = dict(entry.get("stats") or {})
                    damage_val = (
                        slot.get("daño")
                        or slot.get("danio")
                        or slot.get("damage")
                        or slot.get("dnd_danoac")
                        or self._extract_weapon_damage_from_text(slot.get("raw", ""))
                        or ""
                    )
                    stats["weapon_damage"] = str(damage_val or "")
                    stats["weapon_name"] = str(slot.get("nombre", "Arma"))
                    stats["weapon_raw"] = str(slot.get("raw", "") or "")
                    stats["weapon_equipped"] = dict(slot)
                    equipment = dict(stats.get("equipment") or {})
                    equipment["Arma primaria"] = dict(slot)
                    stats["equipment"] = equipment
                    if widget is not None:
                        widget.stats = dict(stats)
                    if entry is not None:
                        entry["stats"] = dict(stats)
                    if self._party_client is not None and self._room_id:
                        try:
                            self._party_client.send(
                                {
                                    "type": "upsert_token",
                                    "token_id": token_id,
                                    "owner_player_id": str((entry or {}).get("owner_player_id", "") or getattr(widget, "owner_player_id", "")),
                                    "character_id": str((entry or {}).get("character_id", "") or getattr(widget, "character_id", "")),
                                    "name": str((entry or {}).get("name", "") or getattr(widget, "label", "") or "Token"),
                                    "class_value": str((entry or {}).get("class_value", "") or ""),
                                    "subclass": str((entry or {}).get("subclass", "") or ""),
                                    "level": int((entry or {}).get("level", 1) or 1),
                                    "image_path": str((entry or {}).get("image_path", "") or ""),
                                    "x": float(getattr(widget, "x", 0.0)),
                                    "y": float(getattr(widget, "y", 0.0)),
                                    "size_cells": int(getattr(widget, "size_cells", (entry or {}).get("size_cells", 1)) or 1),
                                    "combat_attr": str(getattr(widget, "combat_attr", "") or (entry or {}).get("combat_attr", "")),
                                    "stats": dict(stats),
                                    "card_crop": bool((entry or {}).get("card_crop", False)),
                                }
                            )
                        except Exception:
                            pass
                    self._show_info_popup("Inventario", "Arma equipada en la ficha.")
                    popup.dismiss()
                    return
                char = dict(ctx.get("character") or {})
                character_id = str(char.get("character_id", "") or "")
                if character_id and character_id in self._room_characters:
                    current = dict(self._room_characters.get(character_id) or {})
                    sheet_data = dict(current.get("sheet_data") or {})
                    equipment = dict(sheet_data.get("equipment") or sheet_data.get("equipo") or {})
                    equipment["Arma primaria"] = dict(slot)
                    sheet_data["equipment"] = equipment
                    sheet_data["equipo"] = equipment
                    current["sheet_data"] = sheet_data
                    self._room_characters[character_id] = current
                    self._sync_character_snapshot(current)
                    self._show_info_popup("Inventario", "Arma equipada en personaje.")
                popup.dismiss()

            btn_equip.bind(on_release=_equip_item)
        btn_del.bind(on_release=_delete_item)
        popup.open()

    def open_bundle_window(self, slot_data):
        self._show_info_popup("Mochila", "La gestión de sacos llegará en una fase posterior.")

    def _extract_weapon_damage_from_text(self, text):
        raw = str(text or "")
        if not raw:
            return ""
        matches = re.findall(r"(\d+d\d+[^\n\r]*)", raw, flags=re.IGNORECASE)
        if matches:
            return str(matches[0]).strip()
        for line in raw.splitlines():
            line_clean = str(line or "").strip()
            if not line_clean:
                continue
            lowered = line_clean.lower()
            if "daño" in lowered or "dano" in lowered or "damage" in lowered:
                if ":" in line_clean:
                    after = line_clean.split(":", 1)[1].strip()
                    if after:
                        return after
        alt = re.search(r"(daño|dano|damage)\s+([0-9][^\n\r]*)", raw, flags=re.IGNORECASE)
        if alt:
            return str(alt.group(2)).strip()
        return ""

    def _coerce_inventory_item(self, item):
        item = dict(item or {})
        if "nombre" in item:
            raw = str(item.get("raw", "") or "").strip()
            damage_formula = (
                item.get("daño")
                or item.get("danio")
                or item.get("damage")
                or item.get("dnd_danoac")
                or item.get("daÃ±o")
                or item.get("daÃƒÆ’Ã‚Â±o")
                or ""
            )
            if not damage_formula:
                damage_formula = self._extract_weapon_damage_from_text(raw)
            if damage_formula:
                item["daño"] = damage_formula
                item["danio"] = damage_formula
                item["damage"] = damage_formula
            source = str(item.get("source") or "loot").strip().lower()
            is_weapon = False
            try:
                armas_list, _grim, _props = self._load_inventory_reference_data()
                is_weapon = any(str(item.get("nombre", "") or "").strip().lower() == str(a or "").strip().lower() for a in armas_list)
            except Exception:
                is_weapon = False
            if damage_formula or ("daño" in raw.lower() or "dano" in raw.lower() or "damage" in raw.lower()):
                is_weapon = True
            if "tipo" not in item or not str(item.get("tipo") or "").strip():
                item["tipo"] = "arma" if (source == "forge" or is_weapon) else "botin"
            return item
        raw = str(item.get("raw", "") or "").strip()
        if raw:
            first_line = ""
            for line in raw.splitlines():
                if str(line).strip():
                    first_line = str(line).strip()
                    break
            if first_line:
                cleaned = re.sub(r"\[/?[^\]]+\]", "", first_line).strip()
                if " - " in cleaned:
                    cleaned = cleaned.split(" - ", 1)[0].strip()
                name = cleaned or "Tesoro"
            else:
                name = "Tesoro"
        else:
            name = "Tesoro"
        source = str(item.get("source") or "loot").strip().lower()
        damage_formula = self._extract_weapon_damage_from_text(raw)
        is_weapon = False
        try:
            armas_list, _grim, _props = self._load_inventory_reference_data()
            is_weapon = any(str(name or "").strip().lower() == str(a or "").strip().lower() for a in armas_list)
        except Exception:
            is_weapon = False
        if damage_formula or ("daño" in raw.lower() or "dano" in raw.lower() or "damage" in raw.lower()):
            is_weapon = True
        payload = {
            "nombre": name,
            "tipo": "arma" if (source == "forge" or is_weapon) else "botin",
            "cantidad": int(item.get("cantidad", 1) or 1),
            "raw": raw,
            "source": source,
        }
        if damage_formula:
            payload["daño"] = damage_formula
            payload["danio"] = damage_formula
            payload["damage"] = damage_formula
        return payload

    def _sync_character_snapshot(self, character):
        if self._party_client is None or not self._room_id:
            return
        char = dict(character or {})
        character_id = str(char.get("character_id", "") or "")
        if not character_id:
            return
        try:
            self._party_client.send(
                {
                    "type": "character_sync",
                    "character_id": character_id,
                    "name": str(char.get("name", "")),
                    "class_value": str(char.get("class_value", "")),
                    "level": int(char.get("level", 1) or 1),
                    "attributes": dict(char.get("attributes") or {}),
                    "sheet_data": dict(char.get("sheet_data") or {}),
                    "image_path": str(char.get("image_path", "")),
                }
            )
        except Exception:
            pass

    def _apply_inventory_update(self, character, updated_items, inventory_tier=None, sync_server=True):
        char = dict(character or {})
        character_id = str(char.get("character_id", "") or "")
        if not character_id:
            return
        sheet_data = dict(char.get("sheet_data") or {})
        if inventory_tier is None:
            inventory_tier = int(sheet_data.get("tier_mochila", sheet_data.get("inventory_tier", 0)) or 0)
        sheet_data["inventory"] = list(updated_items or [])
        sheet_data["inventory_tier"] = int(inventory_tier or 0)
        sheet_data["tier_mochila"] = int(inventory_tier or 0)
        char["sheet_data"] = sheet_data
        self._room_characters[character_id] = char
        if sync_server:
            self._sync_character_snapshot(char)

    def _prompt_inventory_replace(self, character, granted_item):
        char = dict(character or {})
        sheet_data = dict(char.get("sheet_data") or {})
        inv_list = list(sheet_data.get("inventory") or [])
        tier = int(sheet_data.get("tier_mochila", sheet_data.get("inventory_tier", 0)) or 0)
        if not inv_list:
            self._show_info_popup("Inventario", "No hay objetos para sustituir, el tesoro se perdió.")
            return

        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        title = Label(
            text="Inventario lleno. Elige un objeto para sustituir:",
            font_name="MonSemiBold",
            size_hint_y=None,
            height=dp(28),
            color=(0.97, 0.92, 0.85, 1),
            halign="left",
            valign="middle",
        )
        title.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(title)
        scroll = ScrollView(size_hint=(1, 1))
        lst = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        lst.bind(minimum_height=lst.setter("height"))
        popup = Popup(title="Inventario lleno", content=content, size_hint=(None, None), size=(dp(520), dp(460)))

        def _replace_at(index):
            working = list(inv_list)
            if 0 <= index < len(working):
                working.pop(index)
            slots = InventorySlots(tier=tier, parent_screen=None)
            slots.on_slot_pressed = lambda *_: None
            slots.on_slot_click = lambda *_: None
            for obj in working:
                if isinstance(obj, dict):
                    slots.add_object(dict(obj))
            if not slots.add_object(self._coerce_inventory_item(granted_item)):
                self._show_info_popup("Inventario", "No se pudo sustituir el objeto.")
                return
            updated = self._inventory_snapshot_from_slots(slots)
            self._apply_inventory_update(char, updated, inventory_tier=tier, sync_server=True)
            popup.dismiss()
            self._show_info_popup("Inventario", "Objeto añadido al inventario.")

        for idx, obj in enumerate(inv_list):
            if not isinstance(obj, dict):
                continue
            nombre = str(obj.get("nombre", "Objeto"))
            qty = int(obj.get("cantidad", 1) or 1)
            btn = SessionActionButton(text=f"{nombre} x{qty}", size_hint_y=None, height=dp(38))
            btn.bind(on_release=lambda *_args, i=idx: _replace_at(i))
            lst.add_widget(btn)

        scroll.add_widget(lst)
        content.add_widget(scroll)
        footer = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        btn_cancel = SessionActionButton(text="Perder objeto", size_hint=(1, 1), variant="danger")
        btn_cancel.bind(on_release=lambda *_: (popup.dismiss(), self._show_info_popup("Inventario", "El objeto se perdió.")))
        footer.add_widget(btn_cancel)
        content.add_widget(footer)
        popup.open()

    def open_rules_window(self):
        role = str(self._party_role or "").strip().lower()
        is_dm = role == "dm"
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))

        rules_title = Label(text="Reglas activas", font_name="MonBold", size_hint_y=None, height=dp(24))
        content.add_widget(rules_title)

        rules_scroll = ScrollView(size_hint=(1, None), height=dp(180))
        rules_list = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        rules_list.bind(minimum_height=rules_list.setter("height"))
        rules_scroll.add_widget(rules_list)

        if not self._room_rules:
            rules_list.add_widget(Label(text="Sin reglas activas.", font_name="MonSemiBold", size_hint_y=None, height=dp(28)))
        else:
            for rule in list(self._room_rules):
                row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
                row.add_widget(Label(text=f"• {rule}", font_name="MonSemiBold", halign="left", valign="middle"))
                if is_dm:
                    btn_remove = SessionActionButton(text="Quitar", size_hint=(None, None), width=dp(90), height=dp(36), variant="danger")
                    btn_remove.bind(on_release=lambda *_args, r=rule: self._remove_rule(r))
                    row.add_widget(btn_remove)
                rules_list.add_widget(row)
        content.add_widget(rules_scroll)

        if is_dm:
            add_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
            rule_input = TextInput(text="", hint_text="Añadir regla...", multiline=False, font_name="MonSemiBold")
            self._style_session_input(rule_input)
            btn_add = SessionActionButton(text="Añadir", size_hint=(None, None), width=dp(110), height=dp(38), variant="teal")
            btn_add.bind(on_release=lambda *_: self._add_rule(rule_input))
            add_row.add_widget(rule_input)
            add_row.add_widget(btn_add)
            content.add_widget(add_row)

            content.add_widget(Label(text="Sugerencias", font_name="MonBold", size_hint_y=None, height=dp(24)))
            sugg_scroll = ScrollView(size_hint=(1, None), height=dp(140))
            sugg_list = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
            sugg_list.bind(minimum_height=sugg_list.setter("height"))
            if not self._room_rule_suggestions:
                sugg_list.add_widget(Label(text="Sin sugerencias pendientes.", font_name="MonSemiBold", size_hint_y=None, height=dp(24)))
            else:
                for sugg in list(self._room_rule_suggestions):
                    row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
                    who = str(sugg.get("player_name") or "Jugador")
                    text = str(sugg.get("rule") or "")
                    row.add_widget(Label(text=f"{who}: {text}", font_name="MonSemiBold", halign="left", valign="middle"))
                    btn_ok = SessionActionButton(text="Aceptar", size_hint=(None, None), width=dp(90), height=dp(34), variant="teal")
                    btn_no = SessionActionButton(text="Rechazar", size_hint=(None, None), width=dp(90), height=dp(34), variant="danger")
                    btn_ok.bind(on_release=lambda *_args, s=dict(sugg): self._resolve_rule_suggestion(s, "approve"))
                    btn_no.bind(on_release=lambda *_args, s=dict(sugg): self._resolve_rule_suggestion(s, "reject"))
                    row.add_widget(btn_ok)
                    row.add_widget(btn_no)
                    sugg_list.add_widget(row)
            sugg_scroll.add_widget(sugg_list)
            content.add_widget(sugg_scroll)
        else:
            suggest_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
            suggest_input = TextInput(text="", hint_text="Recomendar nueva regla...", multiline=False, font_name="MonSemiBold")
            self._style_session_input(suggest_input)
            btn_suggest = SessionActionButton(text="Enviar", size_hint=(None, None), width=dp(100), height=dp(38), variant="teal")
            btn_suggest.bind(on_release=lambda *_: self._suggest_rule(suggest_input))
            suggest_row.add_widget(suggest_input)
            suggest_row.add_widget(btn_suggest)
            content.add_widget(suggest_row)

        btn_close = SessionActionButton(text="Cerrar", size_hint_y=None, height=dp(40))
        popup = Popup(title="Reglas", content=content, size_hint=(None, None), size=(dp(580), dp(560 if is_dm else 420)))
        btn_close.bind(on_release=popup.dismiss)
        content.add_widget(btn_close)
        popup.open()

    def _add_rule(self, rule_input):
        rule = str(getattr(rule_input, "text", "")).strip()
        if not rule:
            self._show_info_popup("Reglas", "Escribe una regla antes de añadir.")
            return
        if self._party_client is None or not self._room_id:
            self._show_info_popup("Reglas", "No hay una sala activa.")
            return
        try:
            self._party_client.send({"type": "add_rule", "rule": rule})
            rule_input.text = ""
        except Exception as exc:
            self._show_info_popup("Reglas", f"No se pudo añadir la regla.\n{exc}")

    def _remove_rule(self, rule_text):
        if self._party_client is None or not self._room_id:
            self._show_info_popup("Reglas", "No hay una sala activa.")
            return
        try:
            self._party_client.send({"type": "remove_rule", "rule": rule_text})
        except Exception as exc:
            self._show_info_popup("Reglas", f"No se pudo quitar la regla.\n{exc}")

    def _suggest_rule(self, rule_input):
        suggestion = str(getattr(rule_input, "text", "")).strip()
        if not suggestion:
            self._show_info_popup("Reglas", "Escribe una sugerencia antes de enviar.")
            return
        if self._party_client is None or not self._room_id:
            self._show_info_popup("Reglas", "No hay una sala activa.")
            return
        try:
            self._party_client.send({"type": "suggest_rule", "rule": suggestion})
            rule_input.text = ""
        except Exception as exc:
            self._show_info_popup("Reglas", f"No se pudo enviar la sugerencia.\n{exc}")

    def _resolve_rule_suggestion(self, suggestion, decision):
        if self._party_client is None or not self._room_id:
            self._show_info_popup("Reglas", "No hay una sala activa.")
            return
        try:
            self._party_client.send(
                {
                    "type": "resolve_rule_suggestion",
                    "suggestion_id": str(suggestion.get("id", "")),
                    "decision": decision,
                }
            )
        except Exception as exc:
            self._show_info_popup("Reglas", f"No se pudo resolver la sugerencia.\n{exc}")

    def _style_session_input(self, text_input):
        if text_input is None:
            return
        text_input.background_normal = ""
        text_input.background_active = ""
        text_input.background_color = (0.16, 0.10, 0.17, 0.96)
        text_input.foreground_color = (0.97, 0.92, 0.85, 1)
        text_input.hint_text_color = (0.75, 0.67, 0.78, 0.95)
        text_input.cursor_color = (0.95, 0.88, 0.96, 1)
        text_input.padding = [dp(10), dp(10), dp(10), dp(8)]

    def _style_session_spinner(self, spinner):
        if spinner is None:
            return
        spinner.background_normal = ""
        spinner.background_down = ""
        spinner.background_color = (0.16, 0.10, 0.17, 0.96)
        spinner.color = (0.97, 0.92, 0.85, 1)
        spinner.font_name = "MonSemiBold"
        spinner.font_size = sp(15)

    def open_treasures_window(self):
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))

        top_switch = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        self._treasure_mode_loot_btn = SessionActionButton(text="Generador de botín", variant="teal" if self._treasures_mode == "loot" else "purple")
        self._treasure_mode_forge_btn = SessionActionButton(text="Generador de objetos", variant="teal" if self._treasures_mode == "forge" else "purple")
        self._treasure_mode_loot_btn.bind(on_release=lambda *_: self._render_treasures_mode("loot"))
        self._treasure_mode_forge_btn.bind(on_release=lambda *_: self._render_treasures_mode("forge"))
        top_switch.add_widget(self._treasure_mode_loot_btn)
        top_switch.add_widget(self._treasure_mode_forge_btn)
        content.add_widget(top_switch)

        self._treasures_body = BoxLayout(orientation="vertical", spacing=dp(8))
        content.add_widget(self._treasures_body)

        btn_close = SessionActionButton(text="Cerrar", size_hint_y=None, height=dp(40))
        btn_close.bind(on_release=lambda *_: self._treasures_popup.dismiss() if self._treasures_popup else None)
        content.add_widget(btn_close)

        self._treasures_popup = Popup(
            title="Tesoros",
            content=content,
            size_hint=(None, None),
            size=(dp(560), dp(520)),
        )
        self._render_treasures_mode(self._treasures_mode)
        self._treasures_popup.open()

    def _render_treasures_mode(self, mode):
        self._treasures_mode = mode
        if hasattr(self, "_treasure_mode_loot_btn"):
            self._treasure_mode_loot_btn.variant = "teal" if mode == "loot" else "purple"
            self._treasure_mode_loot_btn._fill_c.rgba = (0.16, 0.30, 0.36, 0.96) if mode == "loot" else (0.33, 0.15, 0.33, 0.96)
        if hasattr(self, "_treasure_mode_forge_btn"):
            self._treasure_mode_forge_btn.variant = "teal" if mode == "forge" else "purple"
            self._treasure_mode_forge_btn._fill_c.rgba = (0.16, 0.30, 0.36, 0.96) if mode == "forge" else (0.33, 0.15, 0.33, 0.96)
        if not hasattr(self, "_treasures_body"):
            return
        self._treasures_body.clear_widgets()
        if mode == "forge":
            self._build_forge_mode()
        else:
            self._build_loot_mode()

    def _build_forge_mode(self):
        filters = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        filters.bind(minimum_height=filters.setter("height"))
        object_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        object_row.add_widget(Label(text="Objeto", font_name="MonBold", size_hint_x=0.28))
        self._forge_name_input = TextInput(multiline=False, text="", hint_text="Buscar objeto...", font_name="MonSemiBold")
        self._style_session_input(self._forge_name_input)
        object_row.add_widget(self._forge_name_input)
        filters.add_widget(object_row)

        rarity_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        rarity_row.add_widget(Label(text="Rareza", font_name="MonBold", size_hint_x=0.28))
        self._forge_rarity_input = TextInput(multiline=False, text="", hint_text="Común / Raro / Épico...", font_name="MonSemiBold")
        self._style_session_input(self._forge_rarity_input)
        rarity_row.add_widget(self._forge_rarity_input)
        filters.add_widget(rarity_row)

        btn_generate = SessionActionButton(text="Generar objeto", size_hint_y=None, height=dp(42))
        btn_generate.bind(on_release=lambda *_: self._generate_forge_result())
        filters.add_widget(btn_generate)
        btn_grant = SessionActionButton(text="Otorgar", size_hint_y=None, height=dp(42), variant="teal")
        btn_grant.bind(on_release=lambda *_: self._open_grant_popup("forge"))
        filters.add_widget(btn_grant)

        self._treasures_body.add_widget(filters)
        self._forge_result_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8), padding=(0, dp(8), 0, dp(8)))
        self._forge_result_box.bind(minimum_height=self._forge_result_box.setter("height"))
        self._forge_result = Label(
            text="Usa los filtros y genera un objeto.",
            markup=True,
            font_name="MonSemiBold",
            halign="left",
            valign="top",
            color=(0.97, 0.92, 0.85, 1),
            size_hint_y=None,
        )
        self._forge_result.bind(texture_size=lambda inst, _v: setattr(inst, "height", max(dp(180), inst.texture_size[1] + dp(20))))
        self._forge_result.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
        self._forge_result_box.add_widget(self._forge_result)
        scroll = ScrollView(size_hint=(1, 1))
        scroll.add_widget(self._forge_result_box)
        self._treasures_body.add_widget(scroll)

    def _build_loot_mode(self):
        filters = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        filters.bind(minimum_height=filters.setter("height"))
        enemy_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        enemy_row.add_widget(Label(text="Enemigo", font_name="MonBold", size_hint_x=0.28))
        self._loot_enemy_input = TextInput(multiline=False, text="", hint_text="Buscar criatura...", font_name="MonSemiBold")
        self._style_session_input(self._loot_enemy_input)
        enemy_row.add_widget(self._loot_enemy_input)
        filters.add_widget(enemy_row)

        pct_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        pct_row.add_widget(Label(text="Porcentual", font_name="MonBold", size_hint_x=0.28))
        self._loot_pct_input = TextInput(multiline=False, text="50", hint_text="0-100", input_filter="int", font_name="MonSemiBold")
        self._style_session_input(self._loot_pct_input)
        pct_row.add_widget(self._loot_pct_input)
        filters.add_widget(pct_row)

        btn_generate = SessionActionButton(text="Generar botín", size_hint_y=None, height=dp(42))
        btn_generate.bind(on_release=lambda *_: self._generate_loot_result())
        filters.add_widget(btn_generate)
        btn_grant = SessionActionButton(text="Otorgar", size_hint_y=None, height=dp(42), variant="teal")
        btn_grant.bind(on_release=lambda *_: self._open_grant_popup("loot"))
        filters.add_widget(btn_grant)

        self._treasures_body.add_widget(filters)
        self._loot_result_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8), padding=(0, dp(8), 0, dp(8)))
        self._loot_result_box.bind(minimum_height=self._loot_result_box.setter("height"))
        self._loot_result = Label(
            text="Usa los filtros y genera botín.",
            markup=True,
            font_name="MonSemiBold",
            halign="left",
            valign="top",
            color=(0.97, 0.92, 0.85, 1),
            size_hint_y=None,
        )
        self._loot_result.bind(texture_size=lambda inst, _v: setattr(inst, "height", max(dp(180), inst.texture_size[1] + dp(20))))
        self._loot_result.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
        self._loot_result_box.add_widget(self._loot_result)
        scroll = ScrollView(size_hint=(1, 1))
        scroll.add_widget(self._loot_result_box)
        self._treasures_body.add_widget(scroll)

    def _generate_forge_result(self):
        name = str(getattr(self, "_forge_name_input", None).text if hasattr(self, "_forge_name_input") else "").strip()
        rarity = str(getattr(self, "_forge_rarity_input", None).text if hasattr(self, "_forge_rarity_input") else "").strip()
        name = name or None
        rarity = rarity or None
        app = App.get_running_app()
        duration = 1.8
        if hasattr(self, "_forge_result_box"):
            gif_path = resource_path(os.path.join("assets", "gifs", "Anvil.gif"))
            self._forge_result_box.clear_widgets()
            if os.path.exists(gif_path):
                holder = KivyImage(source=gif_path, anim_delay=0.08, size_hint=(None, None), size=(dp(150), dp(150)), allow_stretch=True)
                anchor = AnchorLayout(size_hint_y=None, height=dp(170), anchor_x="center", anchor_y="center")
                anchor.add_widget(holder)
                self._forge_result_box.add_widget(anchor)
            loading = Label(text="Forjando...", font_name="MonSemiBold", size_hint_y=None, height=dp(28), color=(0.97, 0.92, 0.85, 1))
            self._forge_result_box.add_widget(loading)
        if app and getattr(app, "forge_sound", None):
            app.forge_sound.stop()
            app.forge_sound.play()
            Clock.schedule_once(lambda _dt: app.forge_sound.stop(), duration)
        Clock.schedule_once(lambda _dt: self._finish_generate_forge(name, rarity), duration)

    def _finish_generate_forge(self, name, rarity):
        result = self.forge_system.generar_arma(name, rarity)
        self._last_treasure_result = {"mode": "forge", "raw": result}
        if hasattr(self, "_forge_result_box"):
            self._forge_result_box.clear_widgets()
            self._forge_result_box.add_widget(self._forge_result)
            self._forge_result.text = result

    def _generate_loot_result(self):
        enemy = str(getattr(self, "_loot_enemy_input", None).text if hasattr(self, "_loot_enemy_input") else "").strip()
        if not enemy:
            if hasattr(self, "_loot_result"):
                self._loot_result.text = "[font=MonSemiBold]Escribe un enemigo para generar botín.[/font]"
            return
        try:
            pct = int(str(getattr(self, "_loot_pct_input", None).text if hasattr(self, "_loot_pct_input") else "50").strip() or "50")
        except Exception:
            pct = 50
        pct = max(0, min(100, pct))
        app = App.get_running_app()
        duration = 1.8
        if app and getattr(app, "loot_sound", None):
            app.loot_sound.stop()
            app.loot_sound.play()
            Clock.schedule_once(lambda _dt: app.loot_sound.stop(), duration)
        Clock.schedule_once(lambda _dt: self._finish_generate_loot(enemy, pct), duration)
        if hasattr(self, "_loot_result_box"):
            self._loot_result_box.clear_widgets()
            gif_path = resource_path(os.path.join("assets", "gifs", "Loot.gif"))
            if os.path.exists(gif_path):
                holder = KivyImage(source=gif_path, anim_delay=0.08, size_hint=(None, None), size=(dp(120), dp(120)), allow_stretch=True)
                anchor = AnchorLayout(size_hint_y=None, height=dp(140), anchor_x="center", anchor_y="center")
                anchor.add_widget(holder)
                self._loot_result_box.add_widget(anchor)
            loading = Label(text="Buscando botín...", font_name="MonSemiBold", size_hint_y=None, height=dp(28), color=(0.97, 0.92, 0.85, 1))
            self._loot_result_box.add_widget(loading)

    def _finish_generate_loot(self, enemy, pct):
        result = self.loot_system.generar_loot(enemy, pct)
        self._last_treasure_result = {"mode": "loot", "raw": result}
        if hasattr(self, "_loot_result_box"):
            self._loot_result_box.clear_widgets()
            self._loot_result_box.add_widget(self._loot_result)
            self._loot_result.text = result

    def _open_grant_popup(self, mode):
        current = dict(getattr(self, "_last_treasure_result", {}) or {})
        if current.get("mode") != mode or not current.get("raw"):
            self._show_info_popup("Tesoros", "Primero genera un resultado antes de otorgarlo.")
            return
        chars = [dict(v) for v in (self._room_characters or {}).values()]
        tokens = []
        seen_ids = set()
        for entry in list(self._session_tokens or []):
            token_id = str(entry.get("token_id", "") or "")
            if not token_id:
                widget = entry.get("widget")
                token_id = str(getattr(widget, "token_id", "") or "")
            if not token_id:
                continue
            if token_id in seen_ids:
                continue
            seen_ids.add(token_id)
            tokens.append(dict(entry, token_id=token_id))
        for child in list(getattr(self, "map_canvas", None).children or []):
            token_id = str(getattr(child, "token_id", "") or "")
            if not token_id or token_id in seen_ids:
                continue
            seen_ids.add(token_id)
            tokens.append(
                {
                    "token_id": token_id,
                    "name": str(getattr(child, "label", "") or "Ficha"),
                    "class_value": "",
                    "owner_player_id": str(getattr(child, "owner_player_id", "") or ""),
                }
            )
        for track in self._get_track_tokens():
            token_id = str(track.get("actor_id", "") or "")
            if not token_id or token_id in seen_ids:
                continue
            seen_ids.add(token_id)
            tokens.append(
                {
                    "token_id": token_id,
                    "name": track.get("name", "Ficha"),
                    "class_value": track.get("class_value", ""),
                    "owner_player_id": track.get("owner_player_id", ""),
                }
            )
        if not chars and not tokens:
            self._show_info_popup("Tesoros", "No hay personajes ni fichas cargadas en la sala.")
            return
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        scroll = ScrollView(size_hint=(1, 1))
        lst = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        lst.bind(minimum_height=lst.setter("height"))
        popup = Popup(title="Otorgar", content=content, size_hint=(None, None), size=(dp(520), dp(460)))
        if chars:
            lst.add_widget(Label(text="Personajes", font_name="MonBold", size_hint_y=None, height=dp(26)))
        for char in chars:
            row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
            btn = SessionActionButton(
                text=f"{char.get('name', 'Personaje')} | {char.get('class_value', 'Sin clase')}",
                size_hint=(1, None),
                height=dp(42),
            )
            btn.bind(on_release=lambda *_args, c=dict(char): self._grant_result_to_character(c, popup))
            row.add_widget(btn)
            lst.add_widget(row)
        if tokens:
            lst.add_widget(Label(text="Fichas en mapa", font_name="MonBold", size_hint_y=None, height=dp(26)))
        for token in tokens:
            row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
            btn = SessionActionButton(
                text=f"{token.get('name', 'Ficha')} | {token.get('class_value', 'Sin clase')}",
                size_hint=(1, None),
                height=dp(42),
            )
            btn.bind(on_release=lambda *_args, t=dict(token): self._grant_result_to_token(t, popup))
            row.add_widget(btn)
            lst.add_widget(row)
        scroll.add_widget(lst)
        content.add_widget(scroll)
        btn_close = SessionActionButton(text="Cerrar", size_hint_y=None, height=dp(40))
        btn_close.bind(on_release=popup.dismiss)
        content.add_widget(btn_close)
        popup.open()

    def _grant_result_to_character(self, character, popup=None):
        current = dict(getattr(self, "_last_treasure_result", {}) or {})
        raw = str(current.get("raw", "") or "").strip()
        if not raw:
            return
        player_id = str(character.get("player_id", "") or "")
        character_id = str(character.get("character_id", "") or "")
        item = {
            "source": str(current.get("mode", "") or "loot"),
            "raw": raw,
            "name": str(character.get("name", "") or "Personaje"),
            "target_character_id": character_id,
        }
        if self._party_client is not None and self._room_id and player_id:
            try:
                self._party_client.send({"type": "grant_item", "target_player_id": player_id, "item": item})
                self._set_status_label(f"Estado: tesoro otorgado a {character.get('name', 'Personaje')}")
            except Exception as exc:
                self._show_info_popup("Tesoros", f"No se pudo otorgar el tesoro.\n{exc}")
                return
        if popup is not None:
            popup.dismiss()

    def _grant_result_to_token(self, token_entry, popup=None):
        current = dict(getattr(self, "_last_treasure_result", {}) or {})
        raw = str(current.get("raw", "") or "").strip()
        if not raw:
            return
        token_id = str(token_entry.get("token_id", "") or "")
        if not token_id:
            return
        item = {
            "source": str(current.get("mode", "") or "loot"),
            "raw": raw,
            "name": str(token_entry.get("name", "") or "Ficha"),
            "target_token_id": token_id,
        }
        if self._party_client is not None and self._room_id:
            try:
                self._party_client.send({"type": "grant_item", "target_player_id": str(self._player_id or ""), "item": item})
                self._set_status_label(f"Estado: tesoro otorgado a {token_entry.get('name', 'Ficha')}")
            except Exception as exc:
                self._show_info_popup("Tesoros", f"No se pudo otorgar el tesoro.\n{exc}")
                return
        else:
            self._apply_item_to_token(token_id, item)
        if popup is not None:
            popup.dismiss()

    def _apply_item_to_token(self, token_id, item):
        token_widget = self._find_token_widget(token_id)
        entry = self._find_token_entry(token_id)
        if token_widget is None and entry is None:
            return
        inv_item = self._coerce_inventory_item(item)
        damage_hint = (
            inv_item.get("daño")
            or inv_item.get("danio")
            or inv_item.get("damage")
            or inv_item.get("dnd_danoac")
            or ""
        )
        if not damage_hint:
            damage_hint = self._extract_weapon_damage_from_text(inv_item.get("raw", ""))
        stats = dict(getattr(token_widget, "stats", {}) or (entry or {}).get("stats") or {})
        inventory = list(stats.get("inventory") or [])
        inventory.append(dict(inv_item))
        stats["inventory"] = inventory
        if str(inv_item.get("tipo", "")).strip().lower() == "arma":
            stats["weapon_damage"] = str(damage_hint or "")
            stats["weapon_name"] = str(inv_item.get("nombre", "Arma"))
            stats["weapon_raw"] = str(inv_item.get("raw", "") or "")
            stats["weapon_equipped"] = dict(inv_item)
            equipment = dict(stats.get("equipment") or {})
            equipment["Arma primaria"] = dict(inv_item)
            stats["equipment"] = equipment
        if token_widget is not None:
            token_widget.stats = dict(stats)
        if entry is not None:
            entry["stats"] = dict(stats)
        if self._party_client is not None and self._room_id:
            try:
                self._party_client.send(
                    {
                        "type": "upsert_token",
                        "token_id": str(token_id),
                        "owner_player_id": str((entry or {}).get("owner_player_id", "") or getattr(token_widget, "owner_player_id", "")),
                        "character_id": str((entry or {}).get("character_id", "") or getattr(token_widget, "character_id", "")),
                        "name": str((entry or {}).get("name", "") or getattr(token_widget, "label", "") or "Token"),
                        "class_value": str((entry or {}).get("class_value", "") or ""),
                        "subclass": str((entry or {}).get("subclass", "") or ""),
                        "level": int((entry or {}).get("level", 1) or 1),
                        "image_path": str((entry or {}).get("image_path", "") or ""),
                        "x": float(getattr(token_widget, "x", 0.0)),
                        "y": float(getattr(token_widget, "y", 0.0)),
                        "size_cells": int(getattr(token_widget, "size_cells", (entry or {}).get("size_cells", 1)) or 1),
                        "combat_attr": str(getattr(token_widget, "combat_attr", "") or (entry or {}).get("combat_attr", "")),
                        "stats": dict(stats),
                        "card_crop": bool((entry or {}).get("card_crop", False)),
                    }
                )
            except Exception:
                pass

    def _sync_bg(self, root):
        self._bg.pos = root.pos
        self._bg.size = root.size
        self._shade.pos = root.pos
        self._shade.size = root.size

    def _sync_header_skin(self, header):
        self._header_shadow.pos = (header.x, header.y - dp(4))
        self._header_shadow.size = header.size
        self._header_fill.pos = header.pos
        self._header_fill.size = header.size
        self._header_glow.pos = (header.x + dp(3), header.y + header.height * 0.55)
        self._header_glow.size = (max(0, header.width - dp(6)), max(0, header.height * 0.28))
        self._header_border.rounded_rectangle = (header.x, header.y, header.width, header.height, dp(18))

    def _sync_hand_skin(self):
        if not hasattr(self, "hand_area"):
            return
        self._hand_base.pos = self.hand_area.pos
        self._hand_base.size = self.hand_area.size
        self._hand_inner.pos = (self.hand_area.x + dp(3), self.hand_area.y + dp(3))
        self._hand_inner.size = (max(0, self.hand_area.width - dp(6)), max(0, self.hand_area.height - dp(6)))

    def _sync_empty_canvas_skin(self):
        if not hasattr(self, "_empty_canvas_fill"):
            return
        self._empty_canvas_fill.pos = self.map_canvas.pos
        self._empty_canvas_fill.size = self.map_canvas.size
        self._empty_canvas_glow.pos = self.map_canvas.pos
        self._empty_canvas_glow.size = self.map_canvas.size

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

    def _set_status_label(self, text):
        if hasattr(self, "status_label"):
            self.status_label.text = text

    def _normalize_text(self, value):
        value = str(value or "").strip().lower()
        replacements = (
            ("á", "a"),
            ("é", "e"),
            ("í", "i"),
            ("ó", "o"),
            ("ú", "u"),
            ("ñ", "n"),
        )
        for old, new in replacements:
            value = value.replace(old, new)
        return value

    def _load_class_skills(self):
        if self._class_skills_cache is not None:
            return self._class_skills_cache
        skills = []
        try:
            wb = load_workbook(os.path.join(data_path("data"), "characters.xlsx"), data_only=True)
            ws = wb["Clases"]
            for row in ws.iter_rows(min_row=2, values_only=True):
                if not row or len(row) < 6:
                    continue
                cl, sub, lvl, _m, name, desc, *extra = row
                tipo = ""
                estado = ""
                cooldown = 0
                requires_roll = None
                damage = 0
                if len(extra) >= 1:
                    tipo = str(extra[0] or "").strip()
                if len(extra) >= 2:
                    estado = str(extra[1] or "").strip()
                if len(extra) >= 3:
                    try:
                        cooldown = int(extra[2] or 0)
                    except Exception:
                        cooldown = 0
                if len(extra) >= 4:
                    val = str(extra[3] or "").strip().lower()
                    if val in {"si", "sí", "true", "1", "yes"}:
                        requires_roll = True
                    elif val in {"no", "false", "0"}:
                        requires_roll = False
                if len(extra) >= 5:
                    try:
                        damage = int(extra[4] or 0)
                    except Exception:
                        damage = 0
                if cl and name:
                    skills.append(
                        {
                            "Clase": str(cl).strip(),
                            "Subclase": str(sub or "").strip(),
                            "NivelRequerido": int(lvl or 1),
                            "Nombre": str(name).strip(),
                            "Descripcion": str(desc or "").strip(),
                            "Tipo": tipo,
                            "Estado": estado,
                            "Cooldown": cooldown,
                            "RequiresRoll": requires_roll,
                            "Damage": damage,
                        }
                    )
        except Exception:
            skills = []
        self._class_skills_cache = skills
        return skills

    def _infer_skill_card_type(self, skill):
        raw_type = self._normalize_text(skill.get("Tipo", ""))
        if raw_type in {"pasiva", "passive"}:
            return "passive"
        if raw_type in {"ataque", "attack"}:
            return "attack"
        if raw_type in {"apoyo", "support"}:
            return "support"
        if raw_type in {"mejora", "buff"}:
            return "buff"
        if raw_type in {"reactiva", "defensa", "reactive"}:
            return "reactive"
        name = self._normalize_text(skill.get("Nombre", ""))
        desc = self._normalize_text(skill.get("Descripcion", ""))
        merged = f"{name} {desc}"
        if any(key in merged for key in ("pasiva", "siempre activa", "aura", "permanente")):
            return "passive"
        if any(key in merged for key in ("reaccion", "reactiva", "defensa", "bloqueo", "esquiva")):
            return "reactive"
        if any(key in merged for key in ("apoyo", "cura", "cura a", "aliado", "otorga", "bendicion")):
            return "support"
        if any(key in merged for key in ("mejora", "buff", "potencia", "mejora propia")):
            return "buff"
        if any(key in merged for key in ("ataque", "golpe", "daño", "danio", "impacto")):
            return "attack"
        return "untyped"

    def _infer_skill_card_state(self, skill, card_type):
        raw_state = self._normalize_text(skill.get("Estado", ""))
        if raw_state in {"activo", "active"}:
            return "active"
        if raw_state in {"inactiva", "inactive"}:
            return "inactive"
        if raw_state == "buff":
            return "buff"
        if card_type == "passive":
            merged = self._normalize_text(f"{skill.get('Nombre', '')} {skill.get('Descripcion', '')}")
            if any(key in merged for key in ("activa esta pasiva", "activar", "activalo", "modo buff")):
                return "inactive"
            return "active"
        return "ready"

    def _get_active_combat_entry(self):
        combat_state = dict(self._combat_state or {})
        initiatives = list(combat_state.get("initiatives") or [])
        if not combat_state.get("active") or not combat_state.get("ready") or not initiatives:
            return {}
        turn_index = max(0, min(int(combat_state.get("turn_index", 0) or 0), len(initiatives) - 1))
        return dict(initiatives[turn_index] or {})

    def _load_character_deck_notice(self, sheet_data, class_value, level, name, character_id=None, owner_player_id=None):
        sheet_data = dict(sheet_data or {})
        class_name = str(class_value or sheet_data.get("clase") or sheet_data.get("class") or "").strip()
        if not class_name:
            return []
        subclass_name = str(sheet_data.get("subclase") or sheet_data.get("subclass") or "").strip()
        sistema = sheet_data.get("custom_system_name") or sheet_data.get("system_name") or sheet_data.get("sistema")
        if isinstance(sistema, list):
            sistema = sistema[0] if sistema else ""
        source_system = str(sistema or "DungeonCraft").strip() or "DungeonCraft"
        cards = list(load_cards_for_actor(source_system, class_name, subclass_name, int(level or 1)))
        if not cards:
            if owner_player_id is None or str(owner_player_id) == str(self._player_id or ""):
                notice_key = str(character_id or name or class_name)
                if notice_key and notice_key in self._deck_notice_done:
                    return []
                if notice_key:
                    self._deck_notice_done.add(notice_key)
                self._show_info_popup(
                    "Cartas",
                    f"No se encontró mazo para {name} ({class_name or 'Sin clase'}).\nSe continuará sin cartas.",
                )
            return []
        if character_id:
            char = dict((self._room_characters or {}).get(character_id, {}) or {})
            char["card_deck"] = list(cards)
            self._room_characters[character_id] = char
        return cards

    def _build_skill_cards_for_actor(self, actor_entry):
        actor_entry = dict(actor_entry or {})
        actor_id = str(actor_entry.get("actor_id") or actor_entry.get("token_id") or "")
        character_id = str(actor_entry.get("character_id", "") or "")
        character = dict((self._room_characters or {}).get(character_id, {}) or {}) if character_id else {}
        sheet_data = dict(character.get("sheet_data") or {})
        level = int(
            character.get(
                "level",
                actor_entry.get("level", sheet_data.get("nivel", 1)),
            )
            or 1
        )
        class_name = str(
            character.get(
                "class_value",
                actor_entry.get("class_value", sheet_data.get("clase", "")),
            )
            or ""
        ).strip()
        subclass_name = str(
            sheet_data.get("subclase", "")
            or character.get("subclase", "")
            or actor_entry.get("subclass", "")
            or actor_entry.get("subclass_value", "")
            or ""
        ).strip()
        source_system = str(
            character.get(
                "custom_system_name",
                sheet_data.get("custom_system_name", ((sheet_data.get("sistema") or ["DungeonCraft"])[0] if isinstance(sheet_data.get("sistema"), list) and sheet_data.get("sistema") else sheet_data.get("sistema", "DungeonCraft"))),
            )
            or "DungeonCraft"
        ).strip()
        if not class_name:
            return []
        cached_cards = list(actor_entry.get("card_deck") or character.get("card_deck") or sheet_data.get("card_deck") or [])
        if cached_cards:
            cards = []
            for idx, custom in enumerate(cached_cards):
                card_name = str(custom.get("name", "") or "Habilidad").strip() or "Habilidad"
                desc = str(custom.get("description", "") or "Sin descripcion").strip() or "Sin descripcion"
                preview_image = str((custom.get("ui") or {}).get("preview_image") or custom.get("image") or custom.get("card_frame") or "cardskill.png")
                cards.append(
                    {
                        "card_id": str(custom.get("id") or f"skill_{character_id}_{idx}"),
                        "name": card_name,
                        "class_value": class_name,
                        "tooltip_text": f"{card_name}\n{desc}",
                        "card_frame": self._resolve_card_frame_path(preview_image),
                        "draggable": False,
                        "is_skill_card": True,
                        "card_type": self._normalize_card_type_value(custom.get("card_type", "attack")),
                        "card_state": self._normalize_card_state_value(custom.get("card_state", "ready")),
                        "card_type_secondary": self._normalize_card_type_value(custom.get("card_type_secondary", "none")),
                        "cooldown_rounds": self._safe_int(custom.get("cooldown_rounds", 0), 0),
                        "cooldown_remaining": self._safe_int(custom.get("cooldown_remaining", 0), 0),
                        "consume_action": bool(custom.get("consume_action", False)),
                        "action_cost": self._safe_int(custom.get("action_cost", 1), 1),
                        "requires_roll": bool(custom.get("requires_roll", False)),
                        "roll_advantage": bool(custom.get("roll_advantage", False)),
                        "roll_disadvantage": bool(custom.get("roll_disadvantage", False)),
                        "recurrence_condition": str(custom.get("recurrence_condition", "") or ""),
                        "recurrence_count": self._safe_int(custom.get("recurrence_count", 0), 0),
                        "passive_on_hit": bool(custom.get("passive_on_hit", False)),
                        "debuff_ac": self._safe_int(custom.get("debuff_ac", 0), 0),
                        "debuff_duration": str(custom.get("debuff_duration", "1") or "1"),
                        "debuff_duration_mode": str(custom.get("debuff_duration_mode", "turn") or "turn"),
                        "stackable": bool(custom.get("stackable", False)),
                        "resistance_enabled": bool(custom.get("resistance_enabled", False)),
                        "resistance_mode": str(custom.get("resistance_mode", "stay_alive") or "stay_alive"),
                        "resistance_value": self._safe_int(custom.get("resistance_value", 1), 1),
                        "resistance_value_type": str(custom.get("resistance_value_type", "flat") or "flat"),
                        "resistance_once": bool(custom.get("resistance_once", True)),
                        "consume_action": bool(custom.get("consume_action", False)),
                        "action_cost": self._safe_int(custom.get("action_cost", 1), 1),
                        "grants_actions": self._safe_int(custom.get("grants_actions", 0), 0),
                        "extra_attacks": self._safe_int(custom.get("extra_attacks", 0), 0),
                        "extra_attack_condition": str(custom.get("extra_attack_condition", "") or ""),
                        "hp_condition_enabled": bool(custom.get("hp_condition_enabled", False)),
                        "hp_condition_value": self._safe_int(custom.get("hp_condition_value", 25), 25),
                        "hp_condition_op": str(custom.get("hp_condition_op", "<=") or "<="),
                        "hit_count_formula": str(custom.get("hit_count_formula", "1") or "1"),
                        "range_cells": self._safe_int(custom.get("range_cells", 0), 0),
                        "damage": str(custom.get("damage_formula") or custom.get("damage") or custom.get("Damage") or ""),
                        "damage_formula": str(custom.get("damage_formula") or custom.get("damage") or custom.get("Damage") or ""),
                        "damage_type": str(custom.get("damage_type", "") or ""),
                        "heal_formula": str(custom.get("heal_formula", "") or ""),
                        "target_type": str(custom.get("target_type", "enemy") or "enemy"),
                        "target_scope": str(custom.get("target_scope", "single") or "single"),
                        "combat_attr_override": str(custom.get("combat_attr_override", "") or ""),
                        "reactive_trigger": str(custom.get("reactive_trigger", "") or ""),
                        "use_weapon_damage": bool(custom.get("use_weapon_damage", False)),
                        "requires_weapon": bool(custom.get("requires_weapon", False)),
                        "skill_name": card_name,
                        "skill_description": desc,
                        "card_definition": dict(custom),
                    }
                )
                self._apply_actor_cooldown_to_card(actor_id, cards[-1])
            return cards
        custom_cards = list(load_cards_for_actor(source_system, class_name, subclass_name, level))
        if not custom_cards and not subclass_name and class_name:
            try:
                def _norm(text_value):
                    return re.sub(r"[^a-z0-9]+", "_", str(text_value or "").strip().lower()).strip("_")
                decks = list_available_decks(source_system)
                class_norm = _norm(class_name)
                subdecks = []
                for entry in decks:
                    deck_name = _norm(entry.get("deck", ""))
                    if deck_name and deck_name == class_norm:
                        sub = str(entry.get("subdeck", "") or "").strip()
                        if sub:
                            subdecks.append(sub)
                seen_ids = set()
                for sub in subdecks:
                    for card in load_cards_for_actor(source_system, class_name, sub, level):
                        card_id = str(card.get("id") or card.get("name") or "")
                        if card_id and card_id in seen_ids:
                            continue
                        seen_ids.add(card_id)
                        custom_cards.append(card)
            except Exception:
                pass
        if custom_cards:
            cards = []
            for idx, custom in enumerate(custom_cards):
                card_name = str(custom.get("name", "") or "Habilidad").strip() or "Habilidad"
                desc = str(custom.get("description", "") or "Sin descripcion").strip() or "Sin descripcion"
                preview_image = str((custom.get("ui") or {}).get("preview_image") or custom.get("image") or custom.get("card_frame") or "cardskill.png")
                cards.append(
                    {
                        "card_id": str(custom.get("id") or f"skill_{character_id}_{idx}"),
                        "name": card_name,
                        "class_value": class_name,
                        "tooltip_text": f"{card_name}\n{desc}",
                        "card_frame": self._resolve_card_frame_path(preview_image),
                        "draggable": False,
                        "is_skill_card": True,
                        "card_type": self._normalize_card_type_value(custom.get("card_type", "attack")),
                        "card_state": self._normalize_card_state_value(custom.get("card_state", "ready")),
                        "card_type_secondary": self._normalize_card_type_value(custom.get("card_type_secondary", "none")),
                        "cooldown_rounds": self._safe_int(custom.get("cooldown_rounds", 0), 0),
                        "cooldown_remaining": self._safe_int(custom.get("cooldown_remaining", 0), 0),
                        "consume_action": bool(custom.get("consume_action", False)),
                        "action_cost": self._safe_int(custom.get("action_cost", 1), 1),
                        "requires_roll": bool(custom.get("requires_roll", False)),
                        "roll_advantage": bool(custom.get("roll_advantage", False)),
                        "roll_disadvantage": bool(custom.get("roll_disadvantage", False)),
                        "recurrence_condition": str(custom.get("recurrence_condition", "") or ""),
                        "recurrence_count": self._safe_int(custom.get("recurrence_count", 0), 0),
                        "passive_on_hit": bool(custom.get("passive_on_hit", False)),
                        "debuff_ac": self._safe_int(custom.get("debuff_ac", 0), 0),
                        "debuff_duration": str(custom.get("debuff_duration", "1") or "1"),
                        "debuff_duration_mode": str(custom.get("debuff_duration_mode", "turn") or "turn"),
                        "stackable": bool(custom.get("stackable", False)),
                        "resistance_enabled": bool(custom.get("resistance_enabled", False)),
                        "resistance_mode": str(custom.get("resistance_mode", "stay_alive") or "stay_alive"),
                        "resistance_value": self._safe_int(custom.get("resistance_value", 1), 1),
                        "resistance_value_type": str(custom.get("resistance_value_type", "flat") or "flat"),
                        "resistance_once": bool(custom.get("resistance_once", True)),
                        "consume_action": bool(custom.get("consume_action", False)),
                        "action_cost": self._safe_int(custom.get("action_cost", 1), 1),
                        "grants_actions": self._safe_int(custom.get("grants_actions", 0), 0),
                        "extra_attacks": self._safe_int(custom.get("extra_attacks", 0), 0),
                        "extra_attack_condition": str(custom.get("extra_attack_condition", "") or ""),
                        "hp_condition_enabled": bool(custom.get("hp_condition_enabled", False)),
                        "hp_condition_value": self._safe_int(custom.get("hp_condition_value", 25), 25),
                        "hp_condition_op": str(custom.get("hp_condition_op", "<=") or "<="),
                        "hit_count_formula": str(custom.get("hit_count_formula", "1") or "1"),
                        "range_cells": self._safe_int(custom.get("range_cells", 0), 0),
                        "damage": str(custom.get("damage_formula") or custom.get("damage") or custom.get("Damage") or ""),
                        "damage_formula": str(custom.get("damage_formula") or custom.get("damage") or custom.get("Damage") or ""),
                        "damage_type": str(custom.get("damage_type", "") or ""),
                        "heal_formula": str(custom.get("heal_formula", "") or ""),
                        "target_type": str(custom.get("target_type", "enemy") or "enemy"),
                        "target_scope": str(custom.get("target_scope", "single") or "single"),
                        "combat_attr_override": str(custom.get("combat_attr_override", "") or ""),
                        "reactive_trigger": str(custom.get("reactive_trigger", "") or ""),
                        "use_weapon_damage": bool(custom.get("use_weapon_damage", False)),
                        "requires_weapon": bool(custom.get("requires_weapon", False)),
                        "skill_name": card_name,
                        "skill_description": desc,
                        "card_definition": dict(custom),
                    }
                )
                self._apply_actor_cooldown_to_card(actor_id, cards[-1])
            return cards
        cl = self._normalize_text(class_name)
        sub = self._normalize_text(subclass_name)
        all_skills = list(self._load_class_skills())
        skills = [
            s for s in all_skills
            if self._normalize_text(s.get("Clase", "")) == cl
            and self._normalize_text(s.get("Subclase", "")) == sub
            and int(s.get("NivelRequerido", 1) or 1) <= level
        ]
        if not skills:
            skills = [
                s for s in all_skills
                if self._normalize_text(s.get("Clase", "")) == cl
                and not self._normalize_text(s.get("Subclase", ""))
                and int(s.get("NivelRequerido", 1) or 1) <= level
            ]
        if not skills:
            skills = [
                s for s in all_skills
                if self._normalize_text(s.get("Clase", "")) == cl
                and int(s.get("NivelRequerido", 1) or 1) <= level
            ]
        cards = []
        for idx, skill in enumerate(skills):
            name = str(skill.get("Nombre", "") or "Habilidad").strip() or "Habilidad"
            desc = str(skill.get("Descripcion", "") or "Sin descripcion").strip() or "Sin descripcion"
            card_type = self._infer_skill_card_type(skill)
            card_state = self._infer_skill_card_state(skill, card_type)
            cooldown_rounds = 0
            try:
                cooldown_rounds = int(skill.get("Cooldown", 0) or 0)
            except Exception:
                cooldown_rounds = 0
            cards.append(
                {
                    "card_id": f"skill_{character_id}_{idx}",
                    "name": name,
                    "class_value": class_name,
                    "tooltip_text": f"{name}\n{desc}",
                    "card_frame": self._resolve_card_frame_path("cardskill.png"),
                    "draggable": False,
                    "is_skill_card": True,
                    "card_type": card_type,
                    "card_state": card_state,
                    "cooldown_rounds": cooldown_rounds,
                    "cooldown_remaining": 0,
                    "requires_roll": skill.get("RequiresRoll") if skill.get("RequiresRoll") is not None else (card_type in {"attack", "support"}),
                    "damage": self._safe_int(skill.get("Damage", 0), 0),
                    "skill_name": name,
                    "skill_description": desc,
                }
            )
        return cards

    def _snapshot_current_hand(self):
        return [dict(getattr(card, "card_data", {}) or {}) for card in list(self._hand_cards or [])]

    def _actor_cooldown_cache(self, actor_id):
        actor_id = str(actor_id or "")
        if not actor_id:
            return {}
        return self._cooldowns_by_actor.setdefault(actor_id, {})

    def _apply_actor_cooldown_to_card(self, actor_id, card_data):
        if not actor_id or not card_data:
            return
        cache = self._actor_cooldown_cache(actor_id)
        card_id = str(card_data.get("card_id", "") or "")
        if not card_id or card_id not in cache:
            return
        remaining = int(cache.get(card_id, 0) or 0)
        card_data["cooldown_remaining"] = remaining
        card_data["card_state"] = "cooldown" if remaining > 0 else str(card_data.get("card_state", "ready") or "ready")

    def _rebuild_hand_from_data(self, cards_data):
        for card in list(self._hand_cards or []):
            try:
                if card.parent is not None:
                    card.parent.remove_widget(card)
            except Exception:
                pass
        self._hand_cards = []
        for idx, card_data in enumerate(list(cards_data or [])):
            card = SessionCard(self, dict(card_data or {}))
            self._hand_cards.append(card)
            self.hand_area.add_widget(card)
            self._animate_card_draw(card, delay=idx * 0.10)
        self._hand_page = 0
        self._layout_hand_cards()
        Clock.schedule_once(lambda *_: self._layout_hand_cards(), 0)

    def _refresh_hand_for_turn(self):
        active_entry = self._get_active_combat_entry()
        local_player_id = str(self._player_id or "").strip()
        active_player_id = str(active_entry.get("player_id", "") or "").strip()
        if active_entry and not active_player_id:
            actor_id = str(active_entry.get("actor_id", "") or "")
            entry = self._find_token_entry(actor_id)
            active_player_id = str((entry or {}).get("owner_player_id", "") or "")
        role = str(self._party_role or "").strip().lower()
        if active_entry and active_player_id and active_player_id == local_player_id:
            skill_cards = self._build_skill_cards_for_actor(active_entry)
            if self._hand_mode != "skills":
                self._saved_hand_cards_data = self._snapshot_current_hand()
            self._hand_mode = "skills"
            self._rebuild_hand_from_data(skill_cards)
            self._set_status_label(
                f"Estado: combate activo | mano de habilidades ({len(skill_cards)})"
                if skill_cards
                else "Estado: combate activo | sin habilidades disponibles para este turno"
            )
            return
        if active_entry and not active_player_id and role == "dm":
            skill_cards = self._build_skill_cards_for_actor(active_entry)
            if self._hand_mode != "skills":
                self._saved_hand_cards_data = self._snapshot_current_hand()
            self._hand_mode = "skills"
            self._rebuild_hand_from_data(skill_cards)
            self._set_status_label(
                f"Estado: combate activo | mano de habilidades ({len(skill_cards)})"
                if skill_cards
                else "Estado: combate activo | sin habilidades disponibles para este turno"
            )
            return
        if self._hand_mode == "skills":
            self._hand_mode = "normal"
            self._rebuild_hand_from_data(self._saved_hand_cards_data)
            self._saved_hand_cards_data = []

    def _tick_cooldowns(self, actor_id=None):
        actor_id = str(actor_id or "")
        if actor_id:
            cache = self._actor_cooldown_cache(actor_id)
            for card_id in list(cache.keys()):
                remaining = int(cache.get(card_id, 0) or 0)
                if remaining > 0:
                    remaining = max(0, remaining - 1)
                    cache[card_id] = remaining
                else:
                    cache[card_id] = 0
        updated = False
        for card in list(self._hand_cards or []):
            data = dict(getattr(card, "card_data", {}) or {})
            if actor_id:
                cache = self._actor_cooldown_cache(actor_id)
                card_id = str(data.get("card_id", "") or "")
                if card_id:
                    remaining = int(cache.get(card_id, data.get("cooldown_remaining", 0) or 0) or 0)
                    data["cooldown_remaining"] = remaining
                    data["card_state"] = "cooldown" if remaining > 0 else "ready"
                    card.card_data = data
                    updated = True
                    continue
            try:
                remaining = int(data.get("cooldown_remaining", 0) or 0)
            except Exception:
                remaining = 0
            if remaining > 0:
                remaining = max(0, remaining - 1)
                data["cooldown_remaining"] = remaining
                data["card_state"] = "cooldown" if remaining > 0 else "ready"
                card.card_data = data
                updated = True
        if updated:
            self._layout_hand_cards()

    def _refresh_movement_budget(self):
        combat_state = dict(self._combat_state or {})
        if not combat_state.get("active") or not combat_state.get("ready") or not self._movement_limit_enabled:
            self._movement_remaining = {}
            self._movement_turn_actor_id = ""
            return
        active_entry = self._get_active_combat_entry()
        actor_id = str(active_entry.get("actor_id", "") or "")
        if not actor_id:
            return
        if actor_id != str(self._movement_turn_actor_id or ""):
            self._movement_turn_actor_id = actor_id
            self._movement_remaining[actor_id] = self._get_actor_speed(active_entry)

    def _get_actions_limit(self):
        return max(1, int(self._actions_per_turn or 1))

    def _refresh_action_budget(self):
        combat_state = dict(self._combat_state or {})
        if not combat_state.get("active") or not combat_state.get("ready"):
            self._actions_remaining = {}
            self._actions_turn_actor_id = ""
            return
        active_entry = self._get_active_combat_entry()
        actor_id = str(active_entry.get("actor_id", "") or "")
        if not actor_id:
            return
        limit = self._get_actions_limit()
        if actor_id != str(self._actions_turn_actor_id or ""):
            self._actions_turn_actor_id = actor_id
            self._actions_remaining[actor_id] = limit
        else:
            current = int(self._actions_remaining.get(actor_id, limit) or limit)
            if current > limit:
                self._actions_remaining[actor_id] = limit

    def _ingest_combat_state(self, combat_state):
        combat_state = dict(combat_state or {})
        self._movement_limit_enabled = bool(combat_state.get("movement_enabled", self._movement_limit_enabled))
        self._crit_enabled = bool(combat_state.get("crit_enabled", self._crit_enabled))
        self._crit_multiplier = max(1, int(combat_state.get("crit_multiplier", self._crit_multiplier or 2)))
        self._actions_per_turn = max(1, int(combat_state.get("actions_per_turn", self._actions_per_turn or 1)))
        self._show_ac_in_status = bool(combat_state.get("show_ac", self._show_ac_in_status))
        if hasattr(self, "btn_movement_toggle"):
            self.btn_movement_toggle.text = f"Movimiento: {'On' if self._movement_limit_enabled else 'Off'}"
        started_at = str(combat_state.get("started_at", "") or "")
        active = bool(combat_state.get("active"))
        was_ready = bool(self._combat_ready)
        is_ready = bool(combat_state.get("ready"))
        initiatives = list(combat_state.get("initiatives") or [])
        turn_index = int(combat_state.get("turn_index", 0) or 0)
        round_num = int(combat_state.get("round", 1) or 1)
        active_actor_id = ""
        active_player_id = ""
        if initiatives and 0 <= turn_index < len(initiatives):
            active_entry = dict(initiatives[turn_index] or {})
            active_actor_id = str(active_entry.get("actor_id", "") or "")
            active_player_id = str(active_entry.get("player_id", "") or "")
        if active and is_ready and self._last_turn_index is not None and int(self._last_turn_index) != int(turn_index):
            self._tick_cooldowns(active_actor_id)
            self._tick_status_effects(active_actor_id)
        if active and is_ready and self._last_round is not None and int(round_num) != int(self._last_round):
            self._apply_round_level_ups(round_num)
        if not active:
            self._reset_combat_effects()
            self._combat_submission_done = False
            self._combat_prompt_active = False
            self._combat_started_at = ""
            self._combat_ready = False
            self._animate_track_reveal = False
            self._track_turn_pulse_actor_id = ""
            self._last_active_actor_id = ""
        elif started_at and started_at != str(self._combat_started_at or ""):
            self._reset_combat_effects()
            self._combat_submission_done = False
            self._combat_prompt_active = False
            self._combat_started_at = started_at
            self._combat_ready = False
            self._animate_track_reveal = False
            self._track_turn_pulse_actor_id = ""
            self._last_active_actor_id = ""
        local_player_id = str(self._player_id or "").strip()
        submitted_players = [str(pid) for pid in list(combat_state.get("submitted_players") or []) if str(pid).strip()]
        if local_player_id and local_player_id in submitted_players:
            self._combat_submission_done = True
        if active and is_ready and not was_ready:
            self._animate_track_reveal = True
        elif active and is_ready and active_actor_id and active_actor_id != str(self._last_active_actor_id or ""):
            self._track_turn_pulse_actor_id = active_actor_id
            self._reset_actor_turn_stats(active_actor_id)
        self._combat_ready = bool(is_ready)
        self._last_active_actor_id = active_actor_id if active and is_ready else ""
        self._combat_state = combat_state
        self._last_turn_index = int(turn_index) if active and is_ready else None
        self._last_round = int(round_num) if active and is_ready else None
        self._maybe_prompt_stunned_turn(active_actor_id, active_player_id, turn_index, round_num)
        self._render_header_track()
        self._render_status_panel()
        self._refresh_hand_for_turn()
        self._refresh_movement_budget()
        self._refresh_action_budget()

    def _apply_round_level_ups(self, round_num):
        if round_num <= 1:
            return
        for entry in list(self._session_tokens or []):
            if not bool(entry.get("level_up_each_round", False)):
                continue
            base_level = int(entry.get("base_level", entry.get("level", 1)) or 1)
            new_level = base_level + max(0, int(round_num) - 1)
            if int(entry.get("level", base_level) or base_level) == new_level:
                continue
            entry["level"] = new_level
            widget = entry.get("widget")
            if self._party_role == "dm" and widget is not None and self._party_client is not None and self._room_id:
                try:
                    self._party_client.send(
                        {
                            "type": "upsert_token",
                            "token_id": str(getattr(widget, "token_id", "")),
                            "owner_player_id": str(getattr(widget, "owner_player_id", "") or ""),
                            "character_id": str(getattr(widget, "character_id", "") or ""),
                            "name": str(getattr(widget, "label", "") or "Token"),
                            "class_value": str(entry.get("class_value", "") or ""),
                            "level": int(new_level),
                            "base_level": int(base_level),
                            "level_up_each_round": True,
                            "image_path": str(entry.get("image_path", "") or ""),
                            "x": float(widget.x),
                            "y": float(widget.y),
                            "size_cells": int(getattr(widget, "size_cells", 1) or 1),
                            "combat_attr": str(getattr(widget, "combat_attr", "") or ""),
                            "stats": dict(getattr(widget, "stats", {}) or {}),
                            "card_crop": bool(entry.get("card_crop", False)),
                            "team": entry.get("team", ""),
                        }
                    )
                except Exception:
                    pass
        self._render_status_panel()

    def _refresh_combat_status(self):
        combat_state = dict(self._combat_state or {})
        if not combat_state.get("active"):
            self._sync_end_turn_button()
            return
        if combat_state.get("ready"):
            initiatives = list(combat_state.get("initiatives") or [])
            if initiatives:
                idx = max(0, min(int(combat_state.get("turn_index", 0) or 0), len(initiatives) - 1))
                active_entry = dict(initiatives[idx] or {})
                round_num = max(1, int(combat_state.get("round", 1) or 1))
                move_suffix = ""
                if self._movement_limit_enabled:
                    actor_id = str(active_entry.get("actor_id", "") or "")
                    move_suffix = f" | mov {int(self._movement_remaining.get(actor_id, self._get_actor_speed(active_entry)) or 0)}"
                action_suffix = ""
                if self._actions_per_turn:
                    actor_id = str(active_entry.get("actor_id", "") or "")
                    remaining = int(self._actions_remaining.get(actor_id, self._get_actions_limit()) or self._get_actions_limit())
                    action_suffix = f" | acc {remaining}"
                self._set_status_label(
                    f"Estado: combate activo | ronda {round_num} | turno de {active_entry.get('name', 'combatiente')}{move_suffix}{action_suffix}"
                )
            else:
                self._set_status_label("Estado: combate activo")
        else:
            submitted = len(list(combat_state.get("submitted_players") or []))
            expected = len(list(combat_state.get("expected_players") or []))
            self._set_status_label(f"Estado: esperando iniciativas ({submitted}/{expected})")
        self._sync_end_turn_button()

    def _maybe_prompt_initiative_submission(self):
        combat_state = dict(self._combat_state or {})
        if not combat_state.get("active"):
            self._combat_submission_done = False
            self._combat_prompt_active = False
            return
        if self._combat_submission_done or self._combat_prompt_active:
            return
        local_player_id = str(self._player_id or "").strip()
        expected_players = [str(pid) for pid in list(combat_state.get("expected_players") or []) if str(pid).strip()]
        submitted_players = [str(pid) for pid in list(combat_state.get("submitted_players") or []) if str(pid).strip()]
        if local_player_id not in expected_players or local_player_id in submitted_players:
            if local_player_id in submitted_players:
                self._combat_submission_done = True
            return
        actors = self._get_local_combat_actors()
        if not actors:
            return
        self._open_initiative_order_popup(actors)

    def _get_track_tokens(self):
        entries = []
        initiatives = list((self._combat_state or {}).get("initiatives") or [])
        order_map = {str(entry.get("actor_id", "")): idx for idx, entry in enumerate(initiatives)}
        turn_index = int((self._combat_state or {}).get("turn_index", 0) or 0)
        active_actor_id = ""
        if initiatives and 0 <= turn_index < len(initiatives):
            active_actor_id = str((initiatives[turn_index] or {}).get("actor_id", "") or "")
        for entry in list(self._session_tokens or []):
            owner_player_id = str(entry.get("owner_player_id", "") or "")
            owner_name = str(((self._players or {}).get(owner_player_id, {}) or {}).get("display_name", "") or owner_player_id or "Sin jugador")
            token_data = {
                "actor_id": str(entry.get("token_id", "") or ""),
                "name": str(entry.get("name", "") or "Combatiente"),
                "class_value": str(entry.get("class_value", "") or ""),
                "image_path": str(entry.get("image_path", "") or ""),
                "card_crop": bool(entry.get("card_crop", False)),
                "owner_name": owner_name,
                "owner_player_id": owner_player_id,
                "active_turn": str(entry.get("token_id", "") or "") == active_actor_id,
                "initiative_index": order_map.get(str(entry.get("token_id", "") or ""), 10_000),
            }
            entries.append(token_data)
        if bool((self._combat_state or {}).get("active")) and initiatives:
            entries.sort(key=lambda item: (int(item.get("initiative_index", 10_000)), str(item.get("name", ""))))
        else:
            entries.sort(key=lambda item: (str(item.get("owner_name", "")), str(item.get("name", ""))))
        return entries

    def _resolve_card_frame_path(self, frame_name):
        frame_name = str(frame_name or "").strip()
        if not frame_name:
            return ""
        if os.path.isabs(frame_name) and os.path.exists(frame_name):
            return frame_name
        if os.path.exists(frame_name):
            return frame_name
        candidate = resource_path(os.path.join("assets", "cards", "background", frame_name))
        if candidate and os.path.exists(candidate):
            return candidate
        candidate = resource_path(os.path.join("assets", "cards", frame_name))
        if candidate and os.path.exists(candidate):
            return candidate
        candidate = resource_path(os.path.join("assets", "images", frame_name))
        if candidate and os.path.exists(candidate):
            return candidate
        return frame_name

    def _render_header_track(self):
        if not hasattr(self, "header_track_strip"):
            return
        self.header_track_strip.clear_widgets()
        self._track_cards = []
        animate_reveal = bool(self._animate_track_reveal)
        combat_active = bool((self._combat_state or {}).get("active"))
        pulse_actor_id = str(self._track_turn_pulse_actor_id or "")
        for token_data in self._get_track_tokens():
            card = SessionTrackCard(token_data=token_data)
            if animate_reveal:
                card.opacity = 0
                card.anim_offset_y = dp(62)
                card.anim_scale = 0.92
            card.set_active_turn(bool(token_data.get("active_turn")), combat_active=combat_active)
            self._track_cards.append(card)
            self.header_track_strip.add_widget(card)
        if animate_reveal and self._track_cards:
            self._animate_track_reveal = False
            self._track_turn_pulse_actor_id = ""
            for idx, card in enumerate(self._track_cards):
                anim = Animation(opacity=1, anim_offset_y=0, anim_scale=1.0, d=0.46, t="out_cubic")
                Clock.schedule_once(lambda _dt, a=anim, c=card: self._start_track_drop(a, c), idx * 0.17)
        elif pulse_actor_id:
            self._track_turn_pulse_actor_id = ""
            for card in self._track_cards:
                if str((card.token_data or {}).get("actor_id", "") or "") == pulse_actor_id:
                    self._animate_track_turn_pulse(card)
                    break
        self._render_status_panel()

    def _play_track_sound(self, sound_name, volume=0.45, duration=0.55):
        sound_path = resource_path(os.path.join("assets", "sounds", sound_name))
        if not os.path.exists(sound_path):
            return
        sound = SoundLoader.load(sound_path)
        if sound is None:
            return
        try:
            sound.volume = float(volume)
            sound.play()
            self._active_track_sounds.append(sound)
            Clock.schedule_once(lambda _dt, s=sound: self._stop_track_sound(s), duration)
        except Exception:
            pass

    def _stop_track_sound(self, sound):
        if sound is None:
            return
        try:
            sound.stop()
        except Exception:
            pass
        try:
            if sound in self._active_track_sounds:
                self._active_track_sounds.remove(sound)
        except Exception:
            pass

    def _start_track_drop(self, animation, card):
        self._play_track_sound("slash.mp3", volume=0.40, duration=0.42)
        animation.start(card)

    def _animate_track_turn_pulse(self, card):
        self._play_track_sound("Slide.mp3", volume=0.36, duration=0.48)
        anim = (
            Animation(anim_scale=0.82, d=0.12, t="out_quad")
            + Animation(anim_scale=1.16, d=0.18, t="out_back")
            + Animation(anim_scale=1.0, d=0.14, t="in_out_quad")
        )
        anim.start(card)

    def _sync_role_actions(self):
        if not hasattr(self, "btn_tokens"):
            return
        role = str(self._party_role or "").strip().lower()
        if role == "player":
            self.btn_tokens.text = "Tu personaje"
            if hasattr(self, "btn_inventory_nav"):
                self.btn_inventory_nav.label.text = "Inventario"
        else:
            self.btn_tokens.text = "Tokens"
            if hasattr(self, "btn_inventory_nav"):
                self.btn_inventory_nav.label.text = "Inventarios"
        if hasattr(self, "btn_movement_toggle"):
            self.btn_movement_toggle.disabled = role != "dm"
            self.btn_movement_toggle.opacity = 1 if role == "dm" else 0.5
            self.btn_movement_toggle.text = f"Movimiento: {'On' if self._movement_limit_enabled else 'Off'}"
        self._sync_combat_button()
        self._render_status_panel()

    def _render_status_panel(self):
        if not hasattr(self, "status_list"):
            return
        self.status_list.clear_widgets()
        self._status_entries = []
        if not self._session_tokens:
            lbl = Label(
                text="Sin fichas activas.",
                font_name="MonSemiBold",
                size_hint_y=None,
                height=dp(34),
                color=(0.86, 0.78, 0.90, 1),
                halign="center",
                valign="middle",
            )
            lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            self.status_list.add_widget(lbl)
            return
        tokens_by_id = {}
        for entry in list(self._session_tokens or []):
            widget = entry.get("widget")
            if widget is None:
                continue
            token_id = str(getattr(widget, "token_id", "") or entry.get("token_id", "") or "")
            if token_id:
                tokens_by_id[token_id] = widget
        for token_data in self._get_track_tokens():
            actor_id = str(token_data.get("actor_id", "") or "")
            token_widget = tokens_by_id.get(actor_id)
            frame = SessionFrame(
                orientation="vertical",
                size_hint_y=None,
                height=dp(96),
                spacing=dp(4),
                padding=dp(6),
                radius=dp(12),
            )
            bg_path = ""
            if token_widget is not None:
                bg_path = str(getattr(token_widget, "image_path", "") or "")
            if not bg_path:
                bg_path = str(token_data.get("image_path", "") or "")
            bg_path = self._to_fs_path(bg_path)
            with frame.canvas.before:
                frame._bg_img_c = Color(1, 1, 1, 0.38)
                frame._bg_img = Rectangle(pos=frame.pos, size=frame.size, source=bg_path if os.path.exists(bg_path) else "")
            frame.bind(
                pos=lambda inst, _v: setattr(inst._bg_img, "pos", inst.pos),
                size=lambda inst, _v: setattr(inst._bg_img, "size", inst.size),
            )
            name = str(token_data.get("name", "Combatiente") or "Combatiente")
            hp_value = self._get_actor_hp(token_widget) if token_widget is not None else 0
            ac_value = self._get_actor_ac(token_widget) if token_widget is not None else 0
            last_card = str(self._last_card_used.get(actor_id, "—") or "—")
            last_damage = "—"
            effects = "—"
            status_effects = []
            if token_widget is not None:
                status_effects = list((getattr(token_widget, "stats", {}) or {}).get("status_effects") or [])
                last_damage = str((getattr(token_widget, "stats", {}) or {}).get("last_damage", "—") or "—")
            if status_effects:
                parts = []
                for eff in status_effects:
                    if not eff:
                        continue
                    turns = int(eff.get("turns", 0) or 0)
                    ac_delta = int(eff.get("ac_delta", 0) or 0)
                    if ac_delta:
                        parts.append(f"{ac_delta:+} AC [{turns}]")
                    else:
                        parts.append(f"{eff.get('name','')}[{turns}]")
                effects = ", ".join(parts) if parts else "—"
            line1 = f"{name} | HP {hp_value}"
            if self._show_ac_in_status:
                line1 = f"{line1} | AC {ac_value}"
            info = Label(
                text=f"{line1}\nCarta: {last_card}\nDaño recibido: {last_damage}\nEfectos: {effects}",
                font_name="MonSemiBold",
                font_size=sp(12),
                color=(0.97, 0.92, 0.85, 1),
                halign="left",
                valign="middle",
            )
            info.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
            info.bind(texture_size=lambda inst, _v: setattr(inst, "height", max(dp(54), inst.texture_size[1] + dp(6))))
            frame.add_widget(info)
            self.status_list.add_widget(frame)
            self._status_entries.append({"actor_id": actor_id, "widget": frame})

    def _render_graveyard_panel(self):
        if not hasattr(self, "graveyard_grid"):
            return
        self.graveyard_grid.clear_widgets()
        if not self._graveyard_visible:
            return
        if not self._graveyard_tokens:
            lbl = Label(
                text="Sin fichas",
                font_name="MonSemiBold",
                size_hint_y=None,
                height=dp(28),
                color=(0.86, 0.78, 0.90, 1),
                halign="center",
                valign="middle",
            )
            lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            self.graveyard_grid.add_widget(lbl)
            return
        for entry in list(self._graveyard_tokens or []):
            image_path = str(entry.get("image_path", "") or "")
            if image_path and not os.path.isabs(image_path):
                image_path = resource_path(os.path.join("assets", "images", image_path))
            card = SessionCard(self, {"card_frame": image_path or "card.png", "draggable": False, "graveyard_entry": dict(entry)})
            card.size = (dp(74), dp(108))
            card.card_data["tooltip_text"] = f"{entry.get('name', 'Ficha')}\n{entry.get('class_value', '')}"
            self.graveyard_grid.add_widget(card)

    def _sync_combat_button(self):
        if not hasattr(self, "btn_combat_toggle"):
            return
        active = bool((self._combat_state or {}).get("active"))
        role = str(self._party_role or "").strip().lower()
        self.btn_combat_toggle.text = "Finalizar combate" if active else "Iniciar combate"
        self.btn_combat_toggle.variant = "danger" if active else "teal"
        self.btn_combat_toggle._fill_c.rgba = (0.42, 0.14, 0.20, 0.96) if active else (0.16, 0.30, 0.36, 0.96)
        self.btn_combat_toggle.disabled = role != "dm"
        self.btn_combat_toggle.opacity = 1 if role == "dm" else 0.5
        self._sync_end_turn_button()

    def _can_advance_turn(self):
        combat_state = dict(self._combat_state or {})
        if not combat_state.get("active") or not combat_state.get("ready"):
            return False
        initiatives = list(combat_state.get("initiatives") or [])
        if not initiatives:
            return False
        turn_index = max(0, min(int(combat_state.get("turn_index", 0) or 0), len(initiatives) - 1))
        active_entry = dict(initiatives[turn_index] or {})
        local_player_id = str(self._player_id or "").strip()
        role = str(self._party_role or "").strip().lower()
        if role == "dm":
            return True
        return local_player_id and local_player_id == str(active_entry.get("player_id", "") or "").strip()

    def _sync_end_turn_button(self):
        if not hasattr(self, "btn_end_turn"):
            return
        enabled = self._can_advance_turn()
        self.btn_end_turn.disabled = not enabled
        self.btn_end_turn.opacity = 1 if enabled else 0.45

    def _toggle_movement_limit(self):
        if str(self._party_role or "").strip().lower() != "dm":
            return
        self._movement_limit_enabled = not bool(self._movement_limit_enabled)
        if hasattr(self, "btn_movement_toggle"):
            self.btn_movement_toggle.text = f"Movimiento: {'On' if self._movement_limit_enabled else 'Off'}"
        self._refresh_movement_budget()
        if self._party_client is not None and self._room_id:
            try:
                self._party_client.send({"type": "set_combat_option", "name": "movement_enabled", "value": bool(self._movement_limit_enabled)})
            except Exception:
                pass
        self._set_status_label(
            f"Estado: límite de movimiento {'activado' if self._movement_limit_enabled else 'desactivado'}"
        )

    def _open_settings_popup(self):
        if str(self._party_role or "").strip().lower() != "dm":
            self._show_info_popup("Configuración", "Solo el DM puede modificar estas opciones.")
            return
        content = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))
        tab_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        btn_combat = SessionActionButton(text="Combate", size_hint=(1, None), height=dp(38))
        tab_row.add_widget(btn_combat)
        content.add_widget(tab_row)
        body = BoxLayout(orientation="vertical", spacing=dp(8))
        content.add_widget(body)

        def _apply_option(name, value):
            if name == "crit_enabled":
                self._crit_enabled = bool(value)
            elif name == "crit_multiplier":
                self._crit_multiplier = max(1, int(value or 1))
            elif name == "actions_per_turn":
                self._actions_per_turn = max(1, int(value or 1))
                self._refresh_action_budget()
            if self._party_client is not None and self._room_id:
                try:
                    self._party_client.send({"type": "set_combat_option", "name": name, "value": value})
                except Exception:
                    pass

        def _build_combat_settings():
            body.clear_widgets()
            lbl = Label(
                text="Configuración de combate",
                font_name="MonSemiBold",
                size_hint_y=None,
                height=dp(28),
                color=(0.97, 0.92, 0.85, 1),
                halign="left",
                valign="middle",
            )
            lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            body.add_widget(lbl)
            toggle_row = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(8))
            toggle_label = Label(
                text="Daño crítico",
                font_name="MonSemiBold",
                color=(0.90, 0.82, 0.92, 1),
                halign="left",
                valign="middle",
            )
            toggle_label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            toggle_btn = SessionActionButton(
                text="On" if self._crit_enabled else "Off",
                size_hint=(None, None),
                width=dp(86),
                height=dp(34),
                variant="teal" if self._crit_enabled else "purple",
            )

            def _toggle(*_args):
                self._crit_enabled = not bool(self._crit_enabled)
                toggle_btn.text = "On" if self._crit_enabled else "Off"
                toggle_btn.variant = "teal" if self._crit_enabled else "purple"
                _apply_option("crit_enabled", self._crit_enabled)

            toggle_btn.bind(on_release=_toggle)
            toggle_row.add_widget(toggle_label)
            toggle_row.add_widget(toggle_btn)
            body.add_widget(toggle_row)
            body.add_widget(self._make_panel_title("Multiplicador de crítico", height=dp(26), font_size=sp(14)))
            mult_input = TextInput(
                text=str(int(self._crit_multiplier or 2)),
                input_filter="int",
                multiline=False,
                size_hint_y=None,
                height=dp(36),
                padding=(dp(8), dp(8)),
            )
            self._style_session_input(mult_input)
            mult_input.bind(text=lambda inst, val: _apply_option("crit_multiplier", val or 1))
            body.add_widget(mult_input)
            body.add_widget(self._make_panel_title("Límite de acciones por turno", height=dp(26), font_size=sp(14)))
            act_input = TextInput(
                text=str(int(self._actions_per_turn or 1)),
                input_filter="int",
                multiline=False,
                size_hint_y=None,
                height=dp(36),
                padding=(dp(8), dp(8)),
            )
            self._style_session_input(act_input)
            act_input.bind(text=lambda inst, val: _apply_option("actions_per_turn", val or 1))
            body.add_widget(act_input)
            toggle_ac_row = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(8))
            ac_label = Label(
                text="Mostrar AC en estados",
                font_name="MonSemiBold",
                color=(0.90, 0.82, 0.92, 1),
                halign="left",
                valign="middle",
            )
            ac_label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            ac_btn = SessionActionButton(
                text="On" if self._show_ac_in_status else "Off",
                size_hint=(None, None),
                width=dp(86),
                height=dp(34),
                variant="teal" if self._show_ac_in_status else "purple",
            )

            def _toggle_ac(*_args):
                self._show_ac_in_status = not bool(self._show_ac_in_status)
                ac_btn.text = "On" if self._show_ac_in_status else "Off"
                ac_btn.variant = "teal" if self._show_ac_in_status else "purple"
                _apply_option("show_ac", self._show_ac_in_status)
                self._render_status_panel()

            ac_btn.bind(on_release=_toggle_ac)
            toggle_ac_row.add_widget(ac_label)
            toggle_ac_row.add_widget(ac_btn)
            body.add_widget(toggle_ac_row)

        btn_combat.bind(on_release=lambda *_: _build_combat_settings())
        _build_combat_settings()
        close_btn = SessionActionButton(text="Cerrar", size_hint_y=None, height=dp(40))
        content.add_widget(close_btn)
        popup = Popup(title="Configuración", content=content, size_hint=(None, None), size=(dp(420), dp(420)))
        close_btn.bind(on_release=popup.dismiss)
        popup.open()

    def _advance_combat_turn(self):
        if self._party_client is None or not self._room_id:
            self._show_info_popup("Combate", "Primero crea o únete a una sala.")
            return
        if not self._can_advance_turn():
            self._show_info_popup("Combate", "Solo el combatiente activo o el DM pueden finalizar este turno.")
            return
        try:
            self._party_client.send({"type": "advance_turn"})
        except Exception as exc:
            self._show_info_popup("Combate", f"No se pudo avanzar el turno.\n{exc}")

    def _add_card_to_hand(self, card_data):
        card = SessionCard(self, card_data)
        self._hand_cards.append(card)
        self.hand_area.add_widget(card)
        self._clamp_hand_page()
        self._layout_hand_cards()
        self._animate_card_draw(card, delay=0)
        Clock.schedule_once(lambda *_: self._layout_hand_cards(), 0)
        Clock.schedule_once(lambda *_: self._layout_hand_cards(), 0.05)
        return card

    def _play_hand_sound(self, sound_name="Card_Flip.mp3", volume=0.42, duration=0.38):
        sound_path = resource_path(os.path.join("assets", "sounds", sound_name))
        if not os.path.exists(sound_path):
            return
        sound = SoundLoader.load(sound_path)
        if sound is None:
            return
        try:
            sound.volume = float(volume)
            sound.play()
            self._active_hand_sounds.append(sound)
            Clock.schedule_once(lambda _dt, s=sound: self._stop_hand_sound(s), duration)
        except Exception:
            pass

    def _stop_hand_sound(self, sound):
        if sound is None:
            return
        try:
            sound.stop()
        except Exception:
            pass
        try:
            if sound in self._active_hand_sounds:
                self._active_hand_sounds.remove(sound)
        except Exception:
            pass

    def _animate_card_draw(self, card, delay=0):
        if card is None or not hasattr(self, "hand_area"):
            return
        card._dealing_card = True
        card.opacity = 0
        start_x = self.hand_area.right + dp(96)
        start_y = self.hand_area.y + max(dp(6), (self.hand_area.height - card.height) / 2.0)
        card.pos = (start_x, start_y)

        def _start(*_args):
            self._play_hand_sound("Card_Flip.mp3", volume=0.40, duration=0.34)
            target_x, target_y = card.home_pos
            anim = Animation(opacity=1, x=target_x, y=target_y, d=0.34, t="out_cubic")

            def _finish(_anim, _widget):
                card._dealing_card = False
                if not getattr(card, "_dragging", False):
                    card.pos = card.home_pos

            anim.bind(on_complete=_finish)
            anim.start(card)

        Clock.schedule_once(_start, max(0, float(delay or 0)))

    def _get_hand_cards_per_page(self):
        if not hasattr(self, "hand_area"):
            return 1
        card_w = dp(92)
        gap = dp(10)
        usable_w = max(0, float(self.hand_area.width) - dp(16))
        per_page = int((usable_w + gap) // (card_w + gap)) if usable_w > 0 else 1
        return max(1, per_page)

    def _get_hand_page_count(self):
        per_page = max(1, int(getattr(self, "_hand_cards_per_page", 1) or 1))
        total = len(self._hand_cards)
        return max(1, (total + per_page - 1) // per_page)

    def _clamp_hand_page(self):
        self._hand_cards_per_page = self._get_hand_cards_per_page()
        page_count = self._get_hand_page_count()
        self._hand_page = max(0, min(int(self._hand_page or 0), page_count - 1))

    def _sync_hand_pagination(self):
        if not hasattr(self, "btn_hand_prev"):
            return
        self._clamp_hand_page()
        page_count = self._get_hand_page_count()
        has_prev = self._hand_page > 0
        has_next = self._hand_page < page_count - 1
        self.btn_hand_prev.disabled = not has_prev
        self.btn_hand_next.disabled = not has_next
        self.btn_hand_prev.opacity = 1 if has_prev else 0.45
        self.btn_hand_next.opacity = 1 if has_next else 0.45

    def _change_hand_page(self, delta):
        self._clamp_hand_page()
        page_count = self._get_hand_page_count()
        next_page = max(0, min(self._hand_page + int(delta or 0), page_count - 1))
        if next_page == self._hand_page:
            self._sync_hand_pagination()
            return
        self._hand_page = next_page
        self._layout_hand_cards()

    def _layout_hand_cards(self, *_args):
        if not hasattr(self, "hand_area"):
            return
        self._clamp_hand_page()
        start_x = dp(8)
        card_w = dp(92)
        card_h = dp(132)
        gap = dp(10)
        base_y = max(dp(6), (self.hand_area.height - card_h) / 2.0)
        per_page = max(1, int(self._hand_cards_per_page or 1))
        start_idx = self._hand_page * per_page
        end_idx = start_idx + per_page
        page_cards = list(self._hand_cards[start_idx:end_idx])
        visible_cards = set(page_cards)
        hovered_idx = -1
        hovered_id = str(self._hovered_hand_card_id or "").strip()
        for idx, card in enumerate(page_cards):
            if hovered_id and str(getattr(card, "card_data", {}).get("card_id", "") or "") == hovered_id:
                hovered_idx = idx
                break
        push_distance = dp(16)
        hover_y_boost = dp(8)
        for idx, card in enumerate(page_cards):
            is_hovered_skill = hovered_idx == idx and bool(getattr(card, "card_data", {}).get("is_skill_card"))
            scale = 1.08 if is_hovered_skill else 1.0
            current_w = card_w * scale
            current_h = card_h * scale
            home_x = start_x + idx * (card_w + gap)
            if hovered_idx >= 0:
                if idx < hovered_idx:
                    home_x -= push_distance
                elif idx > hovered_idx:
                    home_x += push_distance
            if is_hovered_skill:
                home_x -= (current_w - card_w) / 2.0
            cooldown_remaining = 0
            try:
                cooldown_remaining = int((getattr(card, "card_data", {}) or {}).get("cooldown_remaining", 0) or 0)
            except Exception:
                cooldown_remaining = 0
            cooldown_offset = dp(6) if cooldown_remaining > 0 else 0
            home_y = base_y + (hover_y_boost if is_hovered_skill else 0) - cooldown_offset
            card.size = (current_w, current_h)
            card.home_pos = (self.hand_area.x + home_x, self.hand_area.y + home_y)
            if cooldown_remaining > 0:
                card.opacity = 0.72
                card.disabled = True
            else:
                card.opacity = 1
                card.disabled = False
            try:
                card._update_state_visual()
            except Exception:
                pass
            if not getattr(card, "_dragging", False) and not getattr(card, "_dealing_card", False):
                card.pos = card.home_pos
        for card in self._hand_cards:
            if card in visible_cards:
                continue
            card.opacity = 0
            card.disabled = True
            if not getattr(card, "_dragging", False) and not getattr(card, "_dealing_card", False):
                card.pos = (self.hand_area.x - card.width - dp(40), self.hand_area.y + base_y)
        self._sync_hand_pagination()

    def _set_card_deployed(self, token_id=None, character_id=None, deployed=True, remove=False):
        for card in list(self._hand_cards):
            data = getattr(card, "card_data", {}) or {}
            if token_id and str(data.get("token_id", "")) == str(token_id):
                if remove:
                    try:
                        if card.parent is not None:
                            card.parent.remove_widget(card)
                    except Exception:
                        pass
                    try:
                        self._hand_cards.remove(card)
                    except Exception:
                        pass
                else:
                    card.set_deployed(deployed)
                self._clamp_hand_page()
                self._layout_hand_cards()
                return
            if character_id and str(data.get("character_id", "")) == str(character_id):
                if remove:
                    try:
                        if card.parent is not None:
                            card.parent.remove_widget(card)
                    except Exception:
                        pass
                    try:
                        self._hand_cards.remove(card)
                    except Exception:
                        pass
                else:
                    card.set_deployed(deployed)
                self._clamp_hand_page()
                self._layout_hand_cards()
                return

    def _clear_selection_numbers(self):
        for entry in list(self._session_tokens or []):
            widget = entry.get("widget")
            if widget is not None and hasattr(widget, "set_selection_number"):
                widget.set_selection_number(0)

    def _update_target_line(self, window_pos):
        pending = dict(self._pending_skill_target or {})
        card = pending.get("card_widget")
        if not card or not self._has_pending_skill_target():
            self._target_line.points = []
            self._target_line_color.a = 0
            return
        try:
            start_wx, start_wy = card.to_window(*card.center)
            start_x, start_y = self._main_stack.to_widget(start_wx, start_wy)
            end_x, end_y = self._main_stack.to_widget(*window_pos)
            mid_x = (start_x + end_x) / 2.0
            mid_y = (start_y + end_y) / 2.0
            offset = dp(60) if end_x >= start_x else -dp(60)
            ctrl_x = mid_x + offset
            ctrl_y = mid_y + dp(40)
            points = []
            steps = 20
            for i in range(steps + 1):
                t = i / float(steps)
                xa = start_x + (ctrl_x - start_x) * t
                ya = start_y + (ctrl_y - start_y) * t
                xb = ctrl_x + (end_x - ctrl_x) * t
                yb = ctrl_y + (end_y - ctrl_y) * t
                x = xa + (xb - xa) * t
                y = ya + (yb - ya) * t
                points.extend([x, y])
            self._target_line.points = points
            self._target_line_color.a = 0.55
        except Exception:
            self._target_line.points = []
            self._target_line_color.a = 0

    def _on_mouse_pos(self, _window, pos):
        if not self.get_root_window() or not hasattr(self, "_tooltip"):
            return
        if self._has_pending_skill_target():
            self._update_target_line(pos)
        else:
            self._target_line.points = []
            self._target_line_color.a = 0
        hovered = None
        hovered_hand_card_id = ""
        for card in self._track_cards:
            if card.parent is None or getattr(card, "opacity", 1) <= 0:
                continue
            if self._widget_contains_window_pos(card, pos):
                hovered = card
                break
        for card in self._hand_cards:
            if hovered is not None:
                break
            if card.parent is None:
                continue
            if self._widget_contains_window_pos(card, pos):
                hovered = card
                if bool(getattr(card, "card_data", {}).get("is_skill_card")):
                    hovered_hand_card_id = str(getattr(card, "card_data", {}).get("card_id", "") or "")
                break
        if hovered is None and hasattr(self, "graveyard_grid"):
            for card in list(self.graveyard_grid.children or []):
                if card.parent is None:
                    continue
                if self._widget_contains_window_pos(card, pos):
                    hovered = card
                    break
        if hovered_hand_card_id != str(self._hovered_hand_card_id or ""):
            self._hovered_hand_card_id = hovered_hand_card_id
            self._layout_hand_cards()
        if hovered is None or not hasattr(hovered, "tooltip_text"):
            self._tooltip.opacity = 0
            return
        self._tooltip.text = hovered.tooltip_text()
        max_w = dp(220)
        self._tooltip.text_size = (max_w - dp(20), None)
        self._tooltip.texture_update()
        tooltip_w = max(dp(160), min(max_w, self._tooltip.texture_size[0] + dp(20)))
        tooltip_h = max(dp(44), self._tooltip.texture_size[1] + dp(14))
        self._tooltip.size = (tooltip_w, tooltip_h)
        local_x, local_y = self._main_stack.to_widget(*pos)
        self._tooltip.pos = (min(self.width - self._tooltip.width - dp(10), local_x + dp(14)), min(self.height - self._tooltip.height - dp(10), local_y + dp(14)))
        self._tooltip.opacity = 1

    def _widget_contains_window_pos(self, widget, window_pos):
        if widget is None or widget.parent is None or getattr(widget, "opacity", 1) <= 0:
            return False
        try:
            parent_x, parent_y = widget.parent.to_widget(window_pos[0], window_pos[1], relative=False)
        except Exception:
            return False
        return widget.collide_point(parent_x, parent_y)

    def _handle_card_drop(self, card, touch):
        if card is None:
            return
        drop_on_map = False
        try:
            local_map = self.map_panel.to_widget(*touch.pos)
            drop_on_map = self.map_panel.collide_point(*local_map)
        except Exception:
            drop_on_map = False
        if drop_on_map and not card.deployed:
            token_data = dict((getattr(card, "card_data", {}) or {}).get("token_data") or {})
            if token_data and not str(token_data.get("combat_attr", "") or "").strip():
                self._open_combat_attr_popup(card, touch)
            else:
                self._deploy_card_to_map(card, touch)
        card.pos = card.home_pos

    def _open_combat_attr_popup(self, card, touch):
        data = dict(getattr(card, "card_data", {}) or {})
        token_data = dict(data.get("token_data") or {})
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        info = Label(
            text="Selecciona el atributo de combate para esta ficha.",
            font_name="MonSemiBold",
            size_hint_y=None,
            height=dp(32),
            color=(0.97, 0.92, 0.85, 1),
            halign="left",
            valign="middle",
        )
        info.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(info)
        spinner = Spinner(
            text=self._default_combat_attr_for_token(token_data),
            values=("Fue", "Des", "Con", "Int", "Sab", "Car", "Potencia"),
            size_hint_y=None,
            height=dp(40),
            font_name="MonSemiBold",
        )
        spinner.background_normal = ""
        spinner.background_color = (0.16, 0.10, 0.16, 0.96)
        spinner.color = (0.97, 0.92, 0.85, 1)
        content.add_widget(spinner)
        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        btn_ok = SessionActionButton(text="Confirmar", variant="teal")
        btn_cancel = SessionActionButton(text="Cancelar")
        row.add_widget(btn_ok)
        row.add_widget(btn_cancel)
        content.add_widget(row)
        popup = Popup(title="Atributo de combate", content=content, size_hint=(None, None), size=(dp(420), dp(220)))

        def _confirm(*_args):
            selected = str(spinner.text or "Fue").strip() or "Fue"
            token_data["combat_attr"] = selected
            data["token_data"] = token_data
            card.card_data = data
            popup.dismiss()
            self._deploy_card_to_map(card, touch)

        btn_ok.bind(on_release=_confirm)
        btn_cancel.bind(on_release=popup.dismiss)
        popup.open()

    def _default_combat_attr_for_token(self, token_data):
        token_data = dict(token_data or {})
        character_id = str(token_data.get("character_id", "") or "")
        if character_id:
            char = dict((self._room_characters or {}).get(character_id, {}) or {})
            payload = dict(char.get("sheet_data") or char.get("attributes") or {})
            for key in ("Fue", "Des", "Int", "Sab", "Con", "Car"):
                if self._safe_int(self._extract_stat_value(payload, key, key.lower()), 0) > 0:
                    return key
            if self._safe_int(self._extract_stat_value(payload, "potencia", "competencia"), 0) > 0:
                return "Potencia"
        return "Fue"

    def _deploy_card_to_map(self, card, touch):
        data = dict(getattr(card, "card_data", {}) or {})
        token_data = dict(data.get("token_data") or {})
        if not token_data:
            return
        role = str(self._party_role or "").strip().lower()
        team = str(token_data.get("team", "") or "").strip().lower()
        if role == "dm" and not team:
            self._open_team_select_popup(card, token_data, touch)
            return
        parent = self.map_canvas
        local_x, local_y = parent.to_widget(*touch.pos)
        token_data["x"] = max(0.0, float(local_x))
        token_data["y"] = max(0.0, float(local_y))
        self._add_token_to_map(token_data, broadcast=True, preserve_position=True)
        card.set_deployed(True)

    def _has_pending_skill_target(self):
        return bool(self._pending_skill_target)

    def _cancel_pending_skill_target(self):
        self._pending_skill_target = {}
        self._target_line.points = []
        self._target_line_color.a = 0
        self._clear_selection_numbers()
        self._set_status_label("Estado: selección cancelada")

    def _coerce_token_stats(self, token_data):
        stats = dict(token_data.get("stats") or {})
        sheet_state = dict(token_data.get("sheet_state") or {})
        text_inputs = list(token_data.get("text_inputs") or [])
        def _get_val(primary, fallback=None, idx=None):
            val = self._extract_stat_value(sheet_state, *primary, default=None)
            if val in (None, "") and fallback is not None:
                val = fallback
            if val in (None, "") and idx is not None and len(text_inputs) > idx:
                val = text_inputs[idx]
            return val
        hp_val = stats.get("HP") if stats.get("HP") not in (None, "") else _get_val(("HP", "hp"))
        ac_val = stats.get("AC") if stats.get("AC") not in (None, "") else _get_val(("AC", "ac"))
        ini_val = stats.get("Ini") if stats.get("Ini") not in (None, "") else _get_val(("Ini", "ini", "initiative"))
        vel_val = stats.get("Vel") if stats.get("Vel") not in (None, "") else _get_val(("Vel", "vel", "velocidad"))
        if hp_val in (None, "") and len(text_inputs) > 1:
            hp_val = text_inputs[1]
        if ac_val in (None, "") and len(text_inputs) > 0:
            ac_val = text_inputs[0]
        if ini_val in (None, "") and len(text_inputs) > 2:
            ini_val = text_inputs[2]
        if vel_val in (None, "") and len(text_inputs) > 3:
            vel_val = text_inputs[3]
        if hp_val not in (None, ""):
            stats["HP"] = self._safe_int(hp_val, 0)
        if ac_val not in (None, ""):
            stats["AC"] = self._safe_int(ac_val, 0)
        if ini_val not in (None, ""):
            stats["Ini"] = self._safe_int(ini_val, 0)
        if vel_val not in (None, ""):
            stats["Vel"] = self._safe_int(vel_val, 0)
        return stats

    def _open_team_select_popup(self, card, token_data, touch):
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        label = Label(
            text="Selecciona el equipo de la ficha",
            font_name="MonSemiBold",
            halign="center",
            valign="middle",
        )
        label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(label)
        buttons = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        btn_ally = GoldButton(text="Equipo azul (aliado)")
        btn_enemy = GoldButton(text="Equipo rojo (enemigo)")
        buttons.add_widget(btn_ally)
        buttons.add_widget(btn_enemy)
        content.add_widget(buttons)
        btn_cancel = GoldButton(text="Cancelar", size_hint_y=None, height=dp(40))
        content.add_widget(btn_cancel)
        popup = Popup(title="Equipo", content=content, size_hint=(None, None), size=(dp(420), dp(230)))

        def _select(team_value, *_args):
            token_data["team"] = team_value
            parent = self.map_canvas
            local_x, local_y = parent.to_widget(*touch.pos)
            token_data["x"] = max(0.0, float(local_x))
            token_data["y"] = max(0.0, float(local_y))
            self._add_token_to_map(token_data, broadcast=True, preserve_position=True)
            card.set_deployed(True)
            popup.dismiss()

        btn_ally.bind(on_release=lambda *_: _select("blue"))
        btn_enemy.bind(on_release=lambda *_: _select("red"))
        btn_cancel.bind(on_release=popup.dismiss)
        popup.open()

    def _normalize_recurrence_condition(self, value):
        raw = str(value or "").strip().lower()
        if not raw or raw in {"none", "ninguna", "sin condición"}:
            return "none"
        if "arma" in raw and "turno" in raw:
            return "same_weapon_last_turn"
        if "atacó" in raw or "ataco" in raw or "ataques" in raw:
            return "attacked_x_times"
        if "crit" in raw:
            return "critical_hit"
        return raw

    def _normalize_card_type_value(self, value):
        raw = str(value or "").strip().lower()
        if raw in {"pasiva", "passive"}:
            return "passive"
        if raw in {"ataque", "attack"}:
            return "attack"
        if raw in {"apoyo", "support"}:
            return "support"
        if raw in {"mejora", "buff"}:
            return "buff"
        if raw in {"reactiva", "defensa", "reactive"}:
            return "reactive"
        if raw in {"none", "", "untyped"}:
            return "untyped"
        return raw

    def _normalize_card_state_value(self, value):
        raw = str(value or "").strip().lower()
        if raw in {"activo", "active"}:
            return "active"
        if raw in {"inactiva", "inactive"}:
            return "inactive"
        if raw == "buff":
            return "buff"
        if raw in {"cooldown", "enfriamiento"}:
            return "cooldown"
        return raw or "ready"

    def _collect_passive_roll_modifiers(self, attacker_token, return_card=False):
        adv = False
        dis = False
        chosen = None
        owner_id = str(getattr(attacker_token, "owner_player_id", "") or "")
        for card in list(self._hand_cards or []):
            data = dict(getattr(card, "card_data", {}) or {})
            if not data:
                continue
            if self._normalize_card_type_value(data.get("card_type", "")) != "passive":
                continue
            token_data = dict(data.get("token_data") or {})
            token_owner = str(token_data.get("owner_player_id", "") or "")
            if token_owner and owner_id and token_owner != owner_id:
                continue
            if not self._is_recurrence_condition_met(data, attacker_token, False):
                continue
            if bool(data.get("roll_advantage", False)):
                adv = True
                if chosen is None:
                    chosen = data
            if bool(data.get("roll_disadvantage", False)):
                dis = True
                if chosen is None:
                    chosen = data
        return (adv, dis, chosen) if return_card else (adv, dis)

    def _is_recurrence_condition_met(self, card_data, attacker_token, critical_hit=False):
        condition = self._normalize_recurrence_condition(card_data.get("recurrence_condition", ""))
        if condition in {"none", ""}:
            return True
        stats = dict(getattr(attacker_token, "stats", {}) or {})
        if condition == "same_weapon_last_turn":
            prev_weapon = str(stats.get("prev_turn_weapon_name", "") or "")
            attacker_payload = self._build_attacker_payload(attacker_token)
            current_weapon = self._get_equipped_weapon_name(attacker_payload)
            return bool(prev_weapon and current_weapon and prev_weapon == current_weapon)
        if condition == "attacked_x_times":
            try:
                required = int(card_data.get("recurrence_count", 0) or 0)
            except Exception:
                required = 0
            if required <= 0:
                return True
            return int(stats.get("attacks_this_turn", 0) or 0) >= required
        if condition == "critical_hit":
            return bool(critical_hit or stats.get("last_attack_critical", False))
        return True

    def _reset_actor_turn_stats(self, actor_id):
        widget = self._find_token_widget(actor_id)
        if widget is None:
            return
        stats = dict(getattr(widget, "stats", {}) or {})
        last_weapon = str(stats.get("last_weapon_name", "") or "")
        attacks_last_turn = int(stats.get("attacks_this_turn", 0) or 0)
        stats["prev_turn_weapon_name"] = last_weapon if attacks_last_turn > 0 else ""
        stats["attacks_this_turn"] = 0
        stats["last_attack_critical"] = False
        widget.stats = stats
        entry = self._find_token_entry(actor_id)
        if entry is not None:
            entry["stats"] = dict(stats)
        if self._party_client is not None and self._room_id:
            try:
                self._party_client.send(
                    {
                        "type": "upsert_token",
                        "token_id": str(actor_id),
                        "owner_player_id": str(getattr(widget, "owner_player_id", "") or ""),
                        "character_id": str(getattr(widget, "character_id", "") or ""),
                        "name": str(getattr(widget, "label", "") or "Token"),
                        "class_value": str((entry or {}).get("class_value", "") or ""),
                        "level": int((entry or {}).get("level", 1) or 1),
                        "image_path": str((entry or {}).get("image_path", "") or ""),
                        "x": float(widget.x),
                        "y": float(widget.y),
                        "size_cells": int(getattr(widget, "size_cells", 1) or 1),
                        "combat_attr": str(getattr(widget, "combat_attr", "") or ""),
                        "stats": dict(stats),
                        "card_crop": bool((entry or {}).get("card_crop", False)),
                    }
                )
            except Exception:
                pass

    def _register_attack_attempt(self, attacker_token, card_data, critical_hit=False):
        if attacker_token is None:
            return
        card_type = str(card_data.get("card_type", "") or "").strip().lower()
        card_type_secondary = str(card_data.get("card_type_secondary", "") or "").strip().lower()
        if card_type not in {"attack", "support"} and card_type_secondary not in {"attack", "support"}:
            return
        stats = dict(getattr(attacker_token, "stats", {}) or {})
        stats["attacks_this_turn"] = int(stats.get("attacks_this_turn", 0) or 0) + 1
        stats["last_attack_critical"] = bool(critical_hit)
        attacker_payload = self._build_attacker_payload(attacker_token)
        weapon_name = self._get_equipped_weapon_name(attacker_payload)
        if weapon_name:
            stats["last_weapon_name"] = weapon_name
        attacker_token.stats = stats
        entry = self._find_token_entry(getattr(attacker_token, "token_id", ""))
        if entry is not None:
            entry["stats"] = dict(stats)

    def _on_hand_card_pressed(self, card):
        if card is None:
            return
        card_data = dict(getattr(card, "card_data", {}) or {})
        grave_entry = dict(card_data.get("graveyard_entry") or {})
        if grave_entry:
            role = str(self._party_role or "").strip().lower()
            if role == "dm":
                self._open_graveyard_revive_popup(grave_entry)
            return
        if not bool(card_data.get("is_skill_card")):
            return
        try:
            cooldown_remaining = int(card_data.get("cooldown_remaining", 0) or 0)
        except Exception:
            cooldown_remaining = 0
        if cooldown_remaining > 0 or str(card_data.get("card_state", "") or "").strip().lower() == "cooldown":
            self._set_status_label("Estado: habilidad en cooldown")
            return
        card_id = str(card_data.get("card_id", "") or "")
        card_type = str(card_data.get("card_type", "untyped") or "untyped").strip().lower()
        secondary_type = str(card_data.get("card_type_secondary", "none") or "none").strip().lower()
        self._selected_skill_card_id = card_id
        if card_type == "passive" and secondary_type in {"none", "", "passive"}:
            self._set_status_label(f"Estado: pasiva activa | {card_data.get('name', 'Carta')}")
            return
        if card_type == "buff":
            self._set_status_label(f"Estado: mejora preparada | {card_data.get('name', 'Carta')}")
            return
        if card_type == "reactive":
            self._set_status_label(f"Estado: reactiva lista | {card_data.get('name', 'Carta')}")
            return
        definition = dict(card_data.get("card_definition") or {})
        effect_lines = list(definition.get("effect_lines") or card_data.get("effect_lines") or [])
        move_line = None
        use_on_select = False
        for line in effect_lines:
            if isinstance(line, dict) and str(line.get("effect", "") or "") == "Se mueve en linea recta":
                move_line = line
            if isinstance(line, dict) and str(line.get("activator", "") or "") == "Al usar esta carta":
                use_on_select = True
        target_type = str(card_data.get("target_type", "") or "").strip().lower()
        needs_target = any(t in {"attack", "support"} for t in (card_type, secondary_type))
        if not needs_target:
            target_type = ""
        if not target_type:
            target_kind = "enemy" if "attack" in (card_type, secondary_type) else "ally"
        elif target_type in {"enemy", "dead_any"}:
            target_kind = "enemy"
        elif target_type in {"ally", "self", "dead_ally"}:
            target_kind = "ally"
        else:
            target_kind = "any"
        if target_type == "self":
            attacker = self._get_active_token_widget()
            if attacker is not None:
                self._resolve_skill_card_use(card_data, attacker, attacker)
            return
        attacker = self._get_active_token_widget()
        if attacker is None:
            return
        if not self._is_hp_condition_met(card_data, attacker):
            self._show_info_popup("Condición", "La condición de vida no se cumple para usar esta carta.")
            return
        if use_on_select and move_line is None and (not needs_target or target_type in {"", "self"}):
            self._resolve_skill_card_use(card_data, attacker, attacker)
            return
        if not self._can_use_card_actions(card_data, attacker):
            return
        self._consume_card_actions(card_data, attacker)
        hits = self._roll_hit_count(card_data, attacker)
        self._clear_selection_numbers()
        if move_line is not None:
            move_cells = self._safe_int(move_line.get("value", 0), 0)
            stop_on_hit = bool(move_line.get("stop_on_hit", True))
            self._pending_skill_target = {
                "card_data": card_data,
                "target_kind": "cell",
                "move_cells": move_cells,
                "stop_on_hit": stop_on_hit,
                "card_widget": card,
            }
            self._set_status_label("Estado: selecciona una casilla en línea recta")
            return
        self._pending_skill_target = {
            "card_data": card_data,
            "target_kind": target_kind,
            "hits_remaining": hits,
            "selected_ids": set(),
            "card_widget": card,
        }
        self._set_status_label(
            f"Estado: {card_data.get('name', 'Carta')} seleccionada | elige un {'enemigo' if target_kind == 'enemy' else 'aliado'}"
        )

    def _on_deployed_hand_card_pressed(self, card):
        if card is None:
            return
        data = dict(getattr(card, "card_data", {}) or {})
        token_id = str(data.get("token_id", "") or "")
        if not token_id:
            return
        entry = self._find_token_entry(token_id)
        if not entry:
            return
        owner_player_id = str(entry.get("owner_player_id", "") or "")
        role = str(self._party_role or "").strip().lower()
        if role != "dm" and owner_player_id != str(self._player_id or ""):
            return
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        label = Label(
            text=f"¿Quitar del mapa a {data.get('name', 'esta ficha')}?",
            font_name="MonSemiBold",
            halign="center",
            valign="middle",
        )
        label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(label)
        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        btn_yes = SessionActionButton(text="Quitar", variant="danger")
        btn_no = SessionActionButton(text="Cancelar")
        row.add_widget(btn_yes)
        row.add_widget(btn_no)
        content.add_widget(row)
        popup = Popup(title="Quitar del mapa", content=content, size_hint=(None, None), size=(dp(360), dp(200)))

        def _confirm(*_args):
            try:
                if self._party_client is not None and self._room_id:
                    self._party_client.send({"type": "remove_token", "token_id": token_id})
                else:
                    self._remove_token_local(token_id)
                    self._set_card_deployed(token_id=token_id, deployed=False)
            except Exception as exc:
                self._show_info_popup("Mapa", f"No se pudo quitar la ficha.\n{exc}")
            finally:
                popup.dismiss()

        btn_yes.bind(on_release=_confirm)
        btn_no.bind(on_release=popup.dismiss)
        popup.open()

    def _find_card_by_id(self, card_id):
        for card in list(self._hand_cards or []):
            data = dict(getattr(card, "card_data", {}) or {})
            if str(data.get("card_id", "") or "") == str(card_id or ""):
                return card
        return None

    def _get_active_token_widget(self):
        active_entry = self._get_active_combat_entry()
        actor_id = str(active_entry.get("actor_id", "") or "")
        return self._find_token_widget(actor_id)

    def _is_enemy_target(self, source_token, target_token):
        if source_token is None or target_token is None:
            return False
        source_team = self._get_token_team(source_token)
        target_team = self._get_token_team(target_token)
        if source_team and target_team:
            return source_team != target_team
        return str(getattr(source_token, "owner_player_id", "") or "") != str(getattr(target_token, "owner_player_id", "") or "")

    def _get_token_team(self, token):
        if token is None:
            return ""
        stats = dict(getattr(token, "stats", {}) or {})
        entry = self._find_token_entry(getattr(token, "token_id", ""))
        team = str(stats.get("team") or (entry or {}).get("team") or "").strip().lower()
        if team:
            return team
        owner = str(getattr(token, "owner_player_id", "") or "").strip()
        role = str(self._party_role or "").strip().lower()
        if role == "player" and owner == str(self._player_id or "").strip():
            return "blue"
        return ""

    def _on_skill_target_selected(self, target_token):
        pending = dict(self._pending_skill_target or {})
        if not pending:
            return
        attacker = self._get_active_token_widget()
        if attacker is None or target_token is None:
            self._pending_skill_target = {}
            self._target_line.points = []
            self._target_line_color.a = 0
            return
        target_kind = str(pending.get("target_kind", "enemy") or "enemy")
        if target_kind == "enemy" and not self._is_enemy_target(attacker, target_token):
            self._show_info_popup("Objetivo", "Debes seleccionar un enemigo.")
            return
        if target_kind == "ally" and self._is_enemy_target(attacker, target_token):
            self._show_info_popup("Objetivo", "Debes seleccionar un aliado.")
            return
        card_data = dict(pending.get("card_data") or {})
        if not self._is_hp_condition_met(card_data, attacker):
            self._show_info_popup("Condición", "La condición de vida no se cumple para usar esta carta.")
            return
        if not self._is_target_in_range(attacker, target_token, card_data):
            self._show_info_popup("Rango", "El objetivo está fuera de rango.")
            return
        selected_ids = pending.get("selected_ids") or set()
        token_id = str(getattr(target_token, "token_id", "") or "")
        if token_id and token_id in selected_ids:
            self._show_info_popup("Objetivo", "Ya elegiste ese objetivo.")
            return
        hits_remaining = int(pending.get("hits_remaining", 1) or 1)
        if hasattr(target_token, "set_selection_number"):
            target_token.set_selection_number(hits_remaining)
        if token_id:
            try:
                selected_ids.add(token_id)
            except Exception:
                selected_ids = set([token_id])
        self._resolve_skill_card_use(card_data, attacker, target_token, consume_actions=False)
        hits_remaining -= 1
        if hits_remaining <= 0:
            self._pending_skill_target = {}
            self._target_line.points = []
            self._target_line_color.a = 0
            Clock.schedule_once(lambda *_: self._clear_selection_numbers(), 0.2)
            return
        self._pending_skill_target = {
            "card_data": card_data,
            "target_kind": target_kind,
            "hits_remaining": hits_remaining,
            "selected_ids": selected_ids,
            "card_widget": pending.get("card_widget"),
        }
        self._set_status_label(f"Estado: selecciona otro objetivo ({hits_remaining} restantes)")

    def _resolve_skill_card_use(self, card_data, attacker_token, target_token, consume_actions=True):
        card_type = str(card_data.get("card_type", "untyped") or "untyped").strip().lower()
        if bool(card_data.get("requires_weapon", False)):
            attacker_payload = self._build_attacker_payload(attacker_token)
            if not self._has_equipped_weapon(attacker_payload):
                self._show_info_popup("Ataque", "Necesitas un arma equipada para usar esta carta.")
                return
        if consume_actions:
            if not self._can_use_card_actions(card_data, attacker_token):
                return
            self._consume_card_actions(card_data, attacker_token)
        requires_roll = bool(card_data.get("requires_roll", card_type in {"attack", "support"}))
        if card_type in {"attack", "support"} and requires_roll:
            self._open_skill_roll_popup(card_data, attacker_token, target_token)
            return
        self._finalize_skill_resolution(card_data, attacker_token, target_token, True, None, None)

    def _compute_damage_value(self, card_data, attacker_token=None, critical_hit=False):
        formula = card_data.get("damage", card_data.get("damage_formula", card_data.get("base_damage", 0)))
        if not str(formula or "").strip():
            definition = dict(card_data.get("card_definition") or {})
            formula = definition.get("damage_formula") or definition.get("damage") or formula
        attacker_payload = self._build_attacker_payload(attacker_token)
        damage_value = 0
        if isinstance(formula, (int, float)):
            damage_value = int(formula or 0)
        else:
            damage_value = self._resolve_formula_value(formula, attacker_payload, max_roll=bool(critical_hit))
        if bool(card_data.get("use_weapon_damage", False)):
            weapon_formula = self._get_equipped_weapon_damage(attacker_payload)
            if not weapon_formula:
                stats = dict(attacker_payload.get("stats") or {})
                equipped = dict(stats.get("weapon_equipped") or {})
                if equipped:
                    for key in ("daño", "danio", "damage", "dnd_danoac", "daÃ±o", "daÃƒÆ’Ã‚Â±o"):
                        val = equipped.get(key)
                        if val not in (None, ""):
                            weapon_formula = str(val)
                            break
                    if not weapon_formula:
                        weapon_formula = self._extract_weapon_damage_from_text(equipped.get("raw", ""))
                if not weapon_formula:
                    equipment = dict(stats.get("equipment") or {})
                    for key in ("Arma primaria", "Arma secundaria", "Arma", "arma"):
                        item = equipment.get(key)
                        if isinstance(item, dict):
                            for k2 in ("daño", "danio", "damage", "dnd_danoac", "daÃ±o", "daÃƒÆ’Ã‚Â±o"):
                                val = item.get(k2)
                                if val not in (None, ""):
                                    weapon_formula = str(val)
                                    break
                            if weapon_formula:
                                break
                            weapon_formula = self._extract_weapon_damage_from_text(item.get("raw", ""))
                        if weapon_formula:
                            break
            if weapon_formula:
                weapon_roll = self._resolve_formula_value(weapon_formula, attacker_payload, max_roll=bool(critical_hit))
                if weapon_roll <= 0:
                    weapon_roll = self._roll_weapon_formula(weapon_formula, attacker_payload, max_roll=bool(critical_hit))
                damage_value += weapon_roll
        if damage_value <= 0:
            weapon_fallback = self._get_equipped_weapon_damage(attacker_payload)
            if weapon_fallback:
                weapon_roll = self._resolve_formula_value(weapon_fallback, attacker_payload, max_roll=bool(critical_hit))
                if weapon_roll <= 0:
                    weapon_roll = self._roll_weapon_formula(weapon_fallback, attacker_payload, max_roll=bool(critical_hit))
                damage_value = weapon_roll
        if critical_hit and damage_value > 0:
            damage_value = int(damage_value * max(1, int(self._crit_multiplier or 2)))
        return max(0, int(damage_value or 0))

    def _apply_damage_value(self, target_token, damage_value, damage_type=""):
        if damage_value <= 0 or target_token is None:
            return 0
        if damage_type and self._is_damage_resisted(target_token, damage_type):
            return 0
        character_id = str(getattr(target_token, "character_id", "") or "")
        if character_id:
            char = dict((self._room_characters or {}).get(character_id, {}) or {})
            sheet_data = dict(char.get("sheet_data") or {})
            current_hp = self._safe_int(self._extract_stat_value(sheet_data, "hp", "HP"), 0)
            new_hp = max(0, current_hp - damage_value)
            if new_hp <= 0:
                revive_hp = self._handle_resistance_death(target_token)
                if revive_hp > 0:
                    new_hp = revive_hp
            sheet_data["hp"] = new_hp
            sheet_data["HP"] = new_hp
            char["sheet_data"] = sheet_data
            self._room_characters[character_id] = char
            self._sync_character_snapshot(char)
            try:
                stats = dict(getattr(target_token, "stats", {}) or {})
                stats["last_damage"] = int(damage_value)
                target_token.stats = stats
                entry = self._find_token_entry(getattr(target_token, "token_id", ""))
                if entry is not None:
                    entry["stats"] = dict(stats)
            except Exception:
                pass
            if new_hp <= 0:
                if not self._try_ally_revive(target_token):
                    self._send_token_to_graveyard(target_token)
            return damage_value
        stats = dict(getattr(target_token, "stats", {}) or {})
        current_hp = self._safe_int(self._extract_stat_value(stats, "hp", "HP"), 0)
        new_hp = max(0, current_hp - damage_value)
        if new_hp <= 0:
            revive_hp = self._handle_resistance_death(target_token)
            if revive_hp > 0:
                new_hp = revive_hp
        stats["HP"] = new_hp
        stats["last_damage"] = int(damage_value)
        target_token.stats = stats
        entry = self._find_token_entry(getattr(target_token, "token_id", ""))
        if entry is not None:
            entry["stats"] = dict(stats)
        if new_hp <= 0:
            if not self._try_ally_revive(target_token):
                self._send_token_to_graveyard(target_token)
            return damage_value
        if self._party_client is not None and self._room_id:
            try:
                self._party_client.send(
                    {
                        "type": "upsert_token",
                        "token_id": str(getattr(target_token, "token_id", "")),
                        "owner_player_id": str(getattr(target_token, "owner_player_id", "") or ""),
                        "character_id": str(getattr(target_token, "character_id", "") or ""),
                        "name": str(getattr(target_token, "label", "") or "Token"),
                        "class_value": str((entry or {}).get("class_value", "") or ""),
                        "subclass": str((entry or {}).get("subclass", "") or ""),
                        "level": int((entry or {}).get("level", 1) or 1),
                        "image_path": str((entry or {}).get("image_path", "") or ""),
                        "x": float(target_token.x),
                        "y": float(target_token.y),
                        "size_cells": int(getattr(target_token, "size_cells", 1) or 1),
                        "combat_attr": str(getattr(target_token, "combat_attr", "") or ""),
                        "stats": dict(stats),
                        "card_crop": bool((entry or {}).get("card_crop", False)),
                    }
                )
            except Exception:
                pass
        return damage_value

    def _is_damage_resisted(self, target_token, damage_type):
        if not target_token or not damage_type:
            return False
        types = self._get_resist_types(target_token)
        if not types:
            return False
        dmg = str(damage_type or "").strip().lower()
        return any(dmg == t for t in types)

    def _get_resist_types(self, target_token):
        if target_token is None:
            return []
        stats = dict(getattr(target_token, "stats", {}) or {})
        effects = list(stats.get("status_effects") or [])
        types = []
        for eff in effects:
            for raw in str(eff.get("resist_types", "") or "").split(","):
                val = str(raw).strip().lower()
                if val:
                    types.append(val)
        return list(dict.fromkeys(types))

    def _open_damage_roll_popup(self, card_data, attacker_token, target_token, critical_hit, on_complete, damage_value=None, broadcast=True):
        formula = card_data.get("damage", card_data.get("damage_formula", ""))
        if not str(formula or "").strip():
            definition = dict(card_data.get("card_definition") or {})
            formula = definition.get("damage_formula") or definition.get("damage") or formula
        if damage_value is None:
            damage_value = self._compute_damage_value(card_data, attacker_token, critical_hit)
        if not str(formula or "").strip():
            formula = "0"
        if broadcast:
            self._broadcast_combat_popup(
                "damage",
                {
                    "card_name": str(card_data.get("name", "Carta") or "Carta"),
                    "formula": str(formula or "0"),
                    "damage": int(damage_value or 0),
                },
            )
        content = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))
        title = Label(
            text=f"Daño de {card_data.get('name', 'Carta')}",
            font_name="MonSemiBold",
            size_hint_y=None,
            height=dp(38),
            color=(0.97, 0.92, 0.85, 1),
            halign="center",
            valign="middle",
        )
        title.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(title)
        result = Label(
            text="Calculando...",
            font_name="MonExtraBold",
            font_size=sp(28),
            size_hint_y=None,
            height=dp(64),
            color=(0.99, 0.93, 0.80, 1),
            halign="center",
            valign="middle",
        )
        result.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(result)
        popup = Popup(title="Daño", content=content, size_hint=(None, None), size=(dp(420), dp(220)), auto_dismiss=False)
        popup.open()

        def _finish():
            try:
                popup.dismiss()
            except Exception:
                pass
            if callable(on_complete):
                on_complete(max(0, int(damage_value or 0)))

        self._animate_formula_result(result, str(formula or "Daño"), int(damage_value or 0), _finish, prefix="Daño")

    def _open_skill_roll_popup(self, card_data, attacker_token, target_token):
        def _start_popup():
            attacker_payload = self._build_attacker_payload(attacker_token)
            attack_bonus = self._get_actor_combat_bonus(attacker_payload)
            target_ac = self._get_actor_ac(target_token)
            content = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))
            title = Label(
                text=f"{card_data.get('name', 'Ataque')}\n{getattr(attacker_token, 'label', 'Atacante')} → {getattr(target_token, 'label', 'Objetivo')}",
                font_name="MonSemiBold",
                size_hint_y=None,
                height=dp(52),
                color=(0.97, 0.92, 0.85, 1),
                halign="center",
                valign="middle",
            )
            title.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            content.add_widget(title)
            result_label = Label(
                text="Preparando tirada...",
                font_name="MonBold",
                size_hint_y=None,
                height=dp(72),
                font_size=sp(28),
                color=(0.99, 0.93, 0.80, 1),
                halign="center",
                valign="middle",
            )
            result_label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            with result_label.canvas.before:
                result_label._roll_glow_c = Color(1.0, 0.84, 0.24, 0.06)
                result_label._roll_glow = RoundedRectangle(pos=result_label.pos, size=result_label.size, radius=[dp(12)])
            result_label.bind(
                pos=lambda inst, _v: setattr(inst._roll_glow, "pos", inst.pos),
                size=lambda inst, _v: setattr(inst._roll_glow, "size", inst.size),
            )
            content.add_widget(result_label)
            detail_label = Label(
                text=f"d20 + {attacker_payload.get('combat_attr', 'Fue')} ({attack_bonus}) vs AC {target_ac}",
                font_name="MonSemiBold",
                size_hint_y=None,
                height=dp(34),
                color=(0.86, 0.80, 0.90, 1),
                halign="center",
                valign="middle",
            )
            detail_label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            content.add_widget(detail_label)
            popup = Popup(title="Tirada de habilidad", content=content, size_hint=(None, None), size=(dp(460), dp(250)), auto_dismiss=False)
            popup.open()

            def _finish_attack(natural_roll):
                total = natural_roll + attack_bonus
                hit = total > target_ac
                if total == target_ac:
                    result_label.text = f"{natural_roll} + {attack_bonus} = {total}\nSalvación..."
                    self._broadcast_combat_popup(
                        "precision",
                        {
                            "title": f"{card_data.get('name', 'Ataque')} | {getattr(attacker_token, 'label', 'Atacante')} → {getattr(target_token, 'label', 'Objetivo')}",
                            "line_1": f"{natural_roll} + {attack_bonus} = {total}",
                            "line_2": "Salvación...",
                        },
                    )
                    self._present_reactive_cards_for_target(target_token)
                    Clock.schedule_once(lambda _dt: self._open_defense_save_popup(card_data, attacker_token, target_token, natural_roll, popup, result_label), 0.5)
                    return
                result_label.text = f"{natural_roll} + {attack_bonus} = {total}\n{'Impacta' if hit else 'Falla'}"
                self._broadcast_combat_popup(
                    "precision",
                    {
                        "title": f"{card_data.get('name', 'Ataque')} | {getattr(attacker_token, 'label', 'Atacante')} → {getattr(target_token, 'label', 'Objetivo')}",
                        "line_1": f"{natural_roll} + {attack_bonus} = {total}",
                        "line_2": "Impacta" if hit else "Falla",
                    },
                )
                self._present_reactive_cards_for_target(target_token)
                Clock.schedule_once(lambda _dt, ok=hit, roll=natural_roll: self._finalize_skill_resolution(card_data, attacker_token, target_token, ok, popup, roll), 0.7)

            adv = bool(card_data.get("roll_advantage", False))
            dis = bool(card_data.get("roll_disadvantage", False))
            if attacker_token is not None:
                p_adv, p_dis, _ = self._collect_passive_roll_modifiers(attacker_token, return_card=True)
                if p_adv:
                    adv = True
                if p_dis:
                    dis = True
            self._animate_d20_result(result_label, _finish_attack, glow_color=(1.0, 0.84, 0.24, 0.18), advantage=adv, disadvantage=dis)

        passive_card = None
        if attacker_token is not None:
            _a, _d, passive_card = self._collect_passive_roll_modifiers(attacker_token, return_card=True)
        if passive_card is not None:
            self._play_passive_pre_roll_animation(attacker_token, passive_card, on_complete=_start_popup)
        else:
            _start_popup()

    def _open_defense_save_popup(self, card_data, attacker_token, target_token, attack_roll, parent_popup, result_label):
        def _finish_save(defense_roll):
            saved = defense_roll > int(attack_roll or 0)
            result_label.text = f"Salvación: {defense_roll}\n{'Evade' if saved else 'Impacta'}"
            self._broadcast_combat_popup(
                "save",
                {
                    "title": f"Salvación | {getattr(target_token, 'label', 'Objetivo')}",
                    "line_1": f"Salvación: {defense_roll}",
                    "line_2": "Evade" if saved else "Impacta",
                },
            )
            Clock.schedule_once(lambda _dt, roll=attack_roll: self._finalize_skill_resolution(card_data, attacker_token, target_token, not saved, parent_popup, roll), 0.7)

        self._animate_d20_result(result_label, _finish_save, prefix="Salvación", glow_color=(0.46, 0.72, 1.0, 0.18))

    def _animate_d20_result(self, label_widget, on_complete, prefix="Tirada", glow_color=(1.0, 0.84, 0.24, 0.18), advantage=False, disadvantage=False):
        app = App.get_running_app()
        if app and getattr(app, "dice_sound", None):
            try:
                app.dice_sound.stop()
                app.dice_sound.play()
            except Exception:
                pass
        ticks = {"count": 0}
        pulse = Animation(font_size=sp(34), d=0.10, t="out_quad") + Animation(font_size=sp(28), d=0.10, t="in_out_quad")
        pulse.repeat = True
        try:
            label_widget._roll_glow_c.rgba = glow_color
            pulse.start(label_widget)
        except Exception:
            pass

        total_ticks = 12
        def _step(_dt):
            ticks["count"] += 1
            if ticks["count"] < total_ticks:
                label_widget.text = f"{prefix}\n{random.randint(1, 20)}"
                return
            roll_a = random.randint(1, 20)
            roll_b = random.randint(1, 20) if (advantage or disadvantage) and not (advantage and disadvantage) else None
            if roll_b is not None:
                final_roll = max(roll_a, roll_b) if advantage else min(roll_a, roll_b)
                tag = "Ventaja" if advantage else "Desventaja"
                label_widget.text = f"{prefix} ({tag})\n{roll_a} | {roll_b}\n{final_roll}"
            else:
                final_roll = roll_a
                label_widget.text = f"{prefix}\n{final_roll}"
            try:
                Animation.cancel_all(label_widget, "font_size")
                label_widget.font_size = sp(28)
                label_widget._roll_glow_c.rgba = (glow_color[0], glow_color[1], glow_color[2], 0.08)
            except Exception:
                pass
            if callable(on_complete):
                Clock.schedule_once(lambda _dt: on_complete(final_roll), 0.7)
            return False

        Clock.schedule_interval(_step, 0.06)

    def _animate_formula_result(self, label_widget, formula, final_value, on_complete, prefix="Tirada"):
        ticks = {"count": 0}
        max_side = 20
        try:
            match = re.search(r"(\d+)d(\d+)", str(formula or "").lower())
            if match:
                max_side = max(2, int(match.group(2)))
        except Exception:
            max_side = 20
        pulse = Animation(font_size=sp(32), d=0.10, t="out_quad") + Animation(font_size=sp(26), d=0.10, t="in_out_quad")
        pulse.repeat = True
        try:
            pulse.start(label_widget)
        except Exception:
            pass

        def _step(_dt):
            ticks["count"] += 1
            if ticks["count"] < 16:
                label_widget.text = f"{prefix}\n{random.randint(1, max_side)}"
                return
            label_widget.text = f"{prefix}\n{int(final_value)}"
            try:
                Animation.cancel_all(label_widget, "font_size")
                label_widget.font_size = sp(26)
            except Exception:
                pass
            if callable(on_complete):
                Clock.schedule_once(lambda _dt: on_complete(), 0.8)
            return False

        Clock.schedule_interval(_step, 0.08)

    def _finalize_skill_resolution(self, card_data, attacker_token, target_token, hit, popup, natural_roll):
        try:
            actor_id = str(getattr(attacker_token, "token_id", "") or "")
            if actor_id:
                self._last_card_used[actor_id] = str(card_data.get("name", "Carta") or "Carta")
            critical_hit = bool(self._crit_enabled and self._safe_int(natural_roll, 0) == 20)
            self._register_attack_attempt(attacker_token, card_data, critical_hit)
            if hit:
                def _after_damage(damage_value):
                    if bool(card_data.get("resistance_enabled", False)):
                        self._apply_resistance_from_card(card_data, target_token)
                    if self._is_positive_effect(card_data):
                        self._broadcast_skill_positive(target_token)
                    if damage_value:
                        self._animate_token_hit(target_token)
                        self._broadcast_skill_hit(target_token, damage_value)
                    heal_value = self._apply_skill_heal(card_data, target_token, attacker_token)
                    if heal_value:
                        self._broadcast_skill_heal(target_token, heal_value)
                    self._apply_movement_effects(card_data, attacker_token, target_token)
                    self._apply_effect_lines_on_hit(card_data, attacker_token, target_token)
                    self._apply_passive_on_hit(attacker_token, target_token, critical_hit, dismiss_popup=popup)
                    self._apply_action_rewards(card_data, attacker_token)
                    self._apply_card_cooldown(card_data, attacker_token)
                    self._set_status_label(f"Estado: {card_data.get('name', 'Carta')} impactó")
                    self._render_status_panel()

                damage_value = self._compute_damage_value(card_data, attacker_token, critical_hit)
                damage_type = str(card_data.get("damage_type", "") or "")
                self._open_damage_roll_popup(
                    card_data,
                    attacker_token,
                    target_token,
                    critical_hit,
                    lambda dmg: _after_damage(self._apply_damage_value(target_token, dmg, damage_type=damage_type)),
                    damage_value=damage_value,
                )
                return
            else:
                self._apply_card_cooldown(card_data, attacker_token)
                self._set_status_label(f"Estado: {card_data.get('name', 'Carta')} falló")
            self._render_status_panel()
        finally:
            try:
                if popup is not None:
                    popup.dismiss()
            except Exception:
                pass
            self._restore_reaction_hand()

    def _is_positive_effect(self, card_data):
        if not card_data:
            return False
        if str(card_data.get("heal_formula", "") or "").strip():
            return True
        card_type = str(card_data.get("card_type", "") or "").strip().lower()
        card_type_secondary = str(card_data.get("card_type_secondary", "") or "").strip().lower()
        if card_type in {"buff", "support"} or card_type_secondary in {"buff", "support"}:
            return True
        target_type = str(card_data.get("target_type", "") or "").strip().lower()
        return target_type in {"ally", "self"}

    def _apply_card_cooldown(self, card_data, attacker_token=None):
        if not card_data:
            return
        card_id = str(card_data.get("card_id", "") or "")
        if not card_id:
            return
        cooldown_rounds = self._safe_int(card_data.get("cooldown_rounds", 0), 0)
        if cooldown_rounds <= 0:
            return
        actor_id = str(getattr(attacker_token, "token_id", "") or "")
        if actor_id:
            cache = self._actor_cooldown_cache(actor_id)
            cache[card_id] = int(cooldown_rounds)
        target_card = self._find_card_by_id(card_id)
        if target_card is None:
            return
        data = dict(getattr(target_card, "card_data", {}) or {})
        data["cooldown_remaining"] = int(cooldown_rounds)
        data["card_state"] = "cooldown"
        target_card.card_data = data
        try:
            target_card._update_state_visual()
        except Exception:
            pass
        self._layout_hand_cards()

    def _get_action_cost(self, card_data):
        if not card_data:
            return 0
        if bool(card_data.get("consume_action", False)):
            return max(1, self._safe_int(card_data.get("action_cost", 1), 1))
        card_type = str(card_data.get("card_type", "") or "").strip().lower()
        secondary = str(card_data.get("card_type_secondary", "") or "").strip().lower()
        if card_type in {"attack", "support"} or secondary in {"attack", "support"}:
            return 1
        return 0

    def _can_use_card_actions(self, card_data, attacker_token):
        cost = self._get_action_cost(card_data)
        if cost <= 0:
            return True
        active_entry = self._get_active_combat_entry()
        actor_id = str(active_entry.get("actor_id", "") or "")
        if not actor_id:
            return True
        remaining = int(self._actions_remaining.get(actor_id, self._get_actions_limit()) or self._get_actions_limit())
        if remaining < cost:
            self._show_info_popup("Combate", "No te quedan acciones para usar esta carta.")
            return False
        return True

    def _consume_card_actions(self, card_data, attacker_token):
        cost = self._get_action_cost(card_data)
        if cost <= 0:
            return
        active_entry = self._get_active_combat_entry()
        actor_id = str(active_entry.get("actor_id", "") or "")
        if not actor_id:
            return
        remaining = int(self._actions_remaining.get(actor_id, self._get_actions_limit()) or self._get_actions_limit())
        remaining = max(0, remaining - cost)
        self._actions_remaining[actor_id] = remaining
        self._refresh_combat_status()

    def _grant_extra_actions(self, amount, attacker_token):
        extra = self._safe_int(amount, 0)
        if extra <= 0:
            return
        active_entry = self._get_active_combat_entry()
        actor_id = str(active_entry.get("actor_id", "") or "")
        if not actor_id:
            return
        remaining = int(self._actions_remaining.get(actor_id, self._get_actions_limit()) or self._get_actions_limit())
        self._actions_remaining[actor_id] = remaining + extra
        self._refresh_combat_status()

    def _roll_hit_count(self, card_data, attacker_token):
        formula = str(card_data.get("hit_count_formula", "1") or "1").strip()
        if not formula:
            return 1
        attacker_payload = self._build_attacker_payload(attacker_token)
        try:
            count = int(formula)
        except Exception:
            count = self._resolve_formula_value(formula, attacker_payload, max_roll=False)
        return max(1, int(count or 1))

    def _get_token_cell(self, token_widget):
        cell_px = int(self.map_config.get("cell_px", 32))
        spacing = dp(1) if self.map_config.get("show_grid", True) else 0
        padding = dp(1) if self.map_config.get("show_grid", True) else 0
        step = cell_px + spacing
        center_x = token_widget.x + token_widget.width * 0.5 - padding
        center_y = token_widget.y + token_widget.height * 0.5 - padding
        col = int(round(center_x / step))
        row = int(round(center_y / step))
        return col, row

    def _distance_cells(self, source_token, target_token):
        try:
            s_col, s_row = self._get_token_cell(source_token)
            t_col, t_row = self._get_token_cell(target_token)
        except Exception:
            return 0
        return max(abs(t_col - s_col), abs(t_row - s_row))

    def _is_target_in_range(self, source_token, target_token, card_data):
        if source_token is None or target_token is None:
            return True
        range_cells = self._safe_int(card_data.get("range_cells", 0), 0)
        if range_cells <= 0:
            return True
        return self._distance_cells(source_token, target_token) <= range_cells

    def _find_token_at_cell(self, col, row, exclude_token_id=""):
        for entry in list(self._session_tokens or []):
            widget = entry.get("widget")
            if widget is None:
                continue
            token_id = str(getattr(widget, "token_id", "") or "")
            if exclude_token_id and token_id == exclude_token_id:
                continue
            try:
                t_col, t_row = self._token_grid_pos(widget)
            except Exception:
                continue
            if int(t_col) == int(col) and int(t_row) == int(row):
                return widget
        return None

    def _on_cell_target_selected(self, cell):
        pending = dict(self._pending_skill_target or {})
        if not pending:
            return
        card_data = dict(pending.get("card_data") or {})
        attacker = self._get_active_token_widget()
        if attacker is None or cell is None:
            self._cancel_pending_skill_target()
            return
        if not self._is_hp_condition_met(card_data, attacker):
            self._show_info_popup("Condición", "La condición de vida no se cumple para usar esta carta.")
            return
        move_cells = int(pending.get("move_cells", 0) or 0)
        if move_cells <= 0:
            self._show_info_popup("Movimiento", "Cantidad de movimiento inválida.")
            return
        target_col = int(getattr(cell, "grid_col", 0))
        target_row = int(getattr(cell, "grid_row", 0))
        att_col, att_row = self._token_grid_pos(attacker)
        if target_col != att_col and target_row != att_row:
            self._show_info_popup("Movimiento", "Solo puedes avanzar en línea recta.")
            return
        step_col = 0 if target_col == att_col else (1 if target_col > att_col else -1)
        step_row = 0 if target_row == att_row else (1 if target_row > att_row else -1)
        dist = max(abs(target_col - att_col), abs(target_row - att_row))
        stop_on_hit = bool(pending.get("stop_on_hit", True))
        path_tokens = []
        max_steps = min(move_cells, dist if dist > 0 else move_cells)
        for i in range(1, max_steps + 1):
            c = att_col + step_col * i
            r = att_row + step_row * i
            token = self._find_token_at_cell(c, r, exclude_token_id=str(getattr(attacker, "token_id", "") or ""))
            if token is not None:
                path_tokens.append((i, token))
                if stop_on_hit:
                    max_steps = max(0, i - 1)
                    break
        final_col = att_col + step_col * max_steps
        final_row = att_row + step_row * max_steps
        if not stop_on_hit and path_tokens:
            for _idx, token in path_tokens:
                self._move_token_to_grid(token, final_col, final_row)
        self._move_token_to_grid(attacker, final_col, final_row)
        self._apply_action_rewards(card_data, attacker)
        self._apply_card_cooldown(card_data, attacker)
        self._pending_skill_target = {}
        self._target_line.points = []
        self._target_line_color.a = 0
        self._set_status_label(f"Estado: {card_data.get('name', 'Carta')} ejecutada")

    def _token_grid_pos(self, token_widget):
        cell_px = int(self.map_config.get("cell_px", 32))
        spacing = dp(1) if self.map_config.get("show_grid", True) else 0
        padding = dp(1) if self.map_config.get("show_grid", True) else 0
        step = cell_px + spacing
        center_x = token_widget.x + token_widget.width * 0.5 - padding
        center_y = token_widget.y + token_widget.height * 0.5 - padding
        col = int(round(center_x / step))
        row = int(round(center_y / step))
        cols = int(self.map_config.get("cols", 1))
        rows = int(self.map_config.get("rows", 1))
        col = min(max(col, 0), max(0, cols - 1))
        row = min(max(row, 0), max(0, rows - 1))
        return col, row

    def _grid_to_pos(self, col, row):
        cell_px = int(self.map_config.get("cell_px", 32))
        spacing = dp(1) if self.map_config.get("show_grid", True) else 0
        padding = dp(1) if self.map_config.get("show_grid", True) else 0
        step = cell_px + spacing
        return (padding + col * step, padding + row * step)

    def _move_token_to_grid(self, token_widget, col, row):
        if token_widget is None:
            return
        cols = int(self.map_config.get("cols", 1))
        rows = int(self.map_config.get("rows", 1))
        col = min(max(int(col), 0), max(0, cols - 1))
        row = min(max(int(row), 0), max(0, rows - 1))
        token_widget.pos = self._grid_to_pos(col, row)
        token_id = str(getattr(token_widget, "token_id", "") or "")
        if self._party_client is not None and self._room_id and token_id:
            try:
                self._party_client.send({"type": "move_token", "token_id": token_id, "x": float(token_widget.x), "y": float(token_widget.y)})
            except Exception:
                pass

    def _apply_movement_effects(self, card_data, attacker_token, target_token):
        if not card_data:
            return
        definition = dict(card_data.get("card_definition") or {})
        effect_lines = list(definition.get("effect_lines") or card_data.get("effect_lines") or [])
        if not effect_lines:
            return
        if attacker_token is None or target_token is None:
            return
        a_col, a_row = self._token_grid_pos(attacker_token)
        t_col, t_row = self._token_grid_pos(target_token)
        for line in effect_lines:
            if not isinstance(line, dict):
                continue
            effect = str(line.get("effect", "") or "").strip()
            value = self._safe_int(line.get("value", 0), 0)
            stop_on_hit = bool(line.get("stop_on_hit", True))
            if value <= 0:
                continue
            dx = t_col - a_col
            dy = t_row - a_row
            if dx == 0 and dy == 0:
                continue
            if abs(dx) >= abs(dy):
                step_col = 1 if dx > 0 else -1
                step_row = 0
                dist = abs(dx)
            else:
                step_col = 0
                step_row = 1 if dy > 0 else -1
                dist = abs(dy)
            if effect == "Se mueve en linea recta":
                move_cells = value
                if stop_on_hit and dist > 0:
                    move_cells = min(move_cells, max(0, dist - 1))
                self._move_token_to_grid(attacker_token, a_col + step_col * move_cells, a_row + step_row * move_cells)
            if effect == "Empuja a un objetivo":
                self._move_token_to_grid(target_token, t_col + step_col * value, t_row + step_row * value)

    def _animate_token_hit(self, target_token):
        if target_token is None:
            return
        try:
            self._play_effect_sound("punch1.mp3", volume=0.4, duration=0.35)
        except Exception:
            pass
        try:
            self._shake_token_widget(target_token)
        except Exception:
            pass

    def _animate_token_positive(self, target_token):
        if target_token is None:
            return
        try:
            Animation.cancel_all(target_token, "heal_glow")
            anim = Animation(heal_glow=0.65, d=0.2, t="out_quad") + Animation(heal_glow=0.0, d=0.8, t="in_quad")
            anim.start(target_token)
        except Exception:
            pass

    def _shake_token_widget(self, token_widget):
        if token_widget is None:
            return
        original = (float(token_widget.x), float(token_widget.y))
        amp = max(1.0, dp(3))
        Animation.cancel_all(token_widget, "x", "y")
        anim = (
            Animation(x=original[0] - amp, y=original[1], d=0.04, t="in_out_quad")
            + Animation(x=original[0] + amp, y=original[1], d=0.06, t="in_out_quad")
            + Animation(x=original[0] - amp, y=original[1], d=0.06, t="in_out_quad")
            + Animation(x=original[0], y=original[1], d=0.05, t="in_out_quad")
        )
        anim.start(token_widget)

    def _broadcast_skill_hit(self, target_token, damage_value):
        if target_token is None or damage_value is None:
            return
        token_id = str(getattr(target_token, "token_id", "") or "")
        if self._party_client is not None and self._room_id and token_id:
            try:
                self._party_client.send(
                    {
                        "type": "skill_hit",
                        "token_id": token_id,
                        "damage": int(damage_value),
                        "source_player_id": str(self._player_id or ""),
                    }
                )
                return
            except Exception:
                pass
        self._animate_token_hit(target_token)
        self._show_damage_popup(target_token, int(damage_value))

    def _broadcast_skill_positive(self, target_token):
        if target_token is None:
            return
        token_id = str(getattr(target_token, "token_id", "") or "")
        if self._party_client is not None and self._room_id and token_id:
            try:
                self._party_client.send(
                    {
                        "type": "skill_positive",
                        "token_id": token_id,
                        "source_player_id": str(self._player_id or ""),
                    }
                )
                return
            except Exception:
                pass
        self._animate_token_positive(target_token)

    def _broadcast_skill_heal(self, target_token, heal_value):
        if target_token is None or heal_value is None:
            return
        token_id = str(getattr(target_token, "token_id", "") or "")
        if self._party_client is not None and self._room_id and token_id:
            try:
                self._party_client.send(
                    {
                        "type": "skill_heal",
                        "token_id": token_id,
                        "heal": int(heal_value),
                        "source_player_id": str(self._player_id or ""),
                    }
                )
                return
            except Exception:
                pass
        self._show_heal_popup(target_token, int(heal_value))

    def _broadcast_combat_fx(self, fx_type, actor_token=None, target_token=None, card_frame=""):
        actor_id = str(getattr(actor_token, "token_id", "") or "")
        if not fx_type or not actor_id:
            return
        if self._party_client is not None and self._room_id:
            try:
                self._party_client.send(
                    {
                        "type": "combat_fx",
                        "fx_type": str(fx_type),
                        "actor_id": actor_id,
                        "target_id": str(getattr(target_token, "token_id", "") or ""),
                        "card_frame": str(card_frame or ""),
                        "source_player_id": str(self._player_id or ""),
                    }
                )
            except Exception:
                pass

    def _broadcast_combat_popup(self, popup_kind, payload):
        if not popup_kind:
            return
        if self._party_client is not None and self._room_id:
            try:
                self._party_client.send(
                    {
                        "type": "combat_popup",
                        "popup_kind": str(popup_kind),
                        "payload": dict(payload or {}),
                        "source_player_id": str(self._player_id or ""),
                    }
                )
            except Exception:
                pass

    def _show_network_combat_popup(self, popup_kind, payload):
        kind = str(popup_kind or "").strip().lower()
        data = dict(payload or {})
        if kind == "damage":
            card_name = str(data.get("card_name", "Carta") or "Carta")
            formula = str(data.get("formula", "0") or "0")
            dmg = self._safe_int(data.get("damage", 0), 0)
            self._open_damage_roll_popup(
                {"name": card_name, "damage_formula": formula, "damage": formula},
                None,
                None,
                False,
                lambda *_: None,
                damage_value=int(dmg),
                broadcast=False,
            )
            return
        if kind not in {"precision", "save"}:
            return
        title_text = str(data.get("title", "Tirada") or "Tirada")
        line_1 = str(data.get("line_1", "") or "")
        line_2 = str(data.get("line_2", "") or "")
        content = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))
        title = Label(
            text=title_text,
            font_name="MonSemiBold",
            size_hint_y=None,
            height=dp(50),
            color=(0.97, 0.92, 0.85, 1),
            halign="center",
            valign="middle",
        )
        title.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(title)
        body = Label(
            text=f"{line_1}\n{line_2}".strip(),
            font_name="MonBold",
            font_size=sp(24),
            size_hint_y=None,
            height=dp(88),
            color=(0.99, 0.93, 0.80, 1),
            halign="center",
            valign="middle",
        )
        body.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(body)
        popup = Popup(
            title="Tirada compartida",
            content=content,
            size_hint=(None, None),
            size=(dp(460), dp(240)),
            auto_dismiss=False,
        )
        popup.open()
        Clock.schedule_once(lambda *_: popup.dismiss(), 1.9)

    def _apply_passive_on_hit(self, attacker_token, target_token, critical_hit=False, dismiss_popup=None):
        if attacker_token is None or target_token is None:
            return
        owner_id = str(getattr(attacker_token, "owner_player_id", "") or "")
        passive_cards = []
        for card in list(self._hand_cards or []):
            data = dict(getattr(card, "card_data", {}) or {})
            if not data:
                continue
            if str(data.get("card_type", "") or "").strip().lower() != "passive":
                continue
            if not bool(data.get("passive_on_hit", False)):
                continue
            token_data = dict(data.get("token_data") or {})
            token_owner = str(token_data.get("owner_player_id", "") or "")
            if token_owner and owner_id and token_owner != owner_id:
                continue
            if not self._is_recurrence_condition_met(data, attacker_token, critical_hit):
                continue
            passive_cards.append(data)
        for passive in passive_cards:
            self._apply_passive_debuff(attacker_token, target_token, passive, dismiss_popup=dismiss_popup)

    def _apply_passive_debuff(self, attacker_token, target_token, card_data, dismiss_popup=None):
        try:
            debuff_ac = int(card_data.get("debuff_ac", 0) or 0)
        except Exception:
            debuff_ac = 0
        if debuff_ac == 0:
            return
        duration_formula = str(card_data.get("debuff_duration", "1") or "1")
        effect_name = str(card_data.get("name", "Pasiva") or "Pasiva").strip()
        if not bool(card_data.get("stackable", False)):
            existing = list((getattr(target_token, "stats", {}) or {}).get("status_effects") or [])
            for eff in existing:
                if str(eff.get("name", "")).strip().lower() == effect_name.lower():
                    try:
                        if dismiss_popup is not None:
                            dismiss_popup.dismiss()
                    except Exception:
                        pass
                    return
        try:
            if dismiss_popup is not None:
                dismiss_popup.dismiss()
        except Exception:
            pass
        duration = max(1, self._resolve_formula_value(duration_formula, self._build_attacker_payload(attacker_token), max_roll=False))
        stackable = bool(card_data.get("stackable", False))
        holder = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(8))
        title = Label(text=f"{effect_name}", font_name="MonSemiBold", size_hint_y=None, height=dp(28), halign="center", valign="middle")
        title.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        result = Label(text="...", font_name="MonBold", font_size=sp(26), size_hint_y=None, height=dp(40), halign="center", valign="middle", color=(0.98, 0.92, 0.85, 1))
        result.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        holder.add_widget(title)
        holder.add_widget(result)
        container = Popup(title="Pasiva", content=holder, size_hint=(None, None), size=(dp(260), dp(170)), auto_dismiss=False)
        container.open()

        def _apply_effect():
            stats = dict(getattr(target_token, "stats", {}) or {})
            effects = list(stats.get("status_effects") or [])
            updated = False
            if not stackable:
                for eff in effects:
                    if str(eff.get("name", "")).strip().lower() == effect_name.lower():
                        try:
                            container.dismiss()
                        except Exception:
                            pass
                        return
            if not updated:
                effects.append(
                    {
                        "name": effect_name,
                        "turns": int(duration),
                        "ac_delta": int(debuff_ac),
                        "duration_mode": str(card_data.get("debuff_duration_mode", "turn") or "turn"),
                        "target_token_id": str(getattr(target_token, "token_id", "") or ""),
                    }
                )
            stats["status_effects"] = effects
            stats["AC_mod"] = sum(int(eff.get("ac_delta", 0) or 0) for eff in effects)
            target_token.stats = stats
            entry = self._find_token_entry(getattr(target_token, "token_id", ""))
            if entry is not None:
                entry["stats"] = dict(stats)
            if self._party_client is not None and self._room_id:
                try:
                    self._party_client.send(
                        {
                            "type": "upsert_token",
                            "token_id": str(getattr(target_token, "token_id", "")),
                            "owner_player_id": str(getattr(target_token, "owner_player_id", "") or ""),
                            "character_id": str(getattr(target_token, "character_id", "") or ""),
                        "name": str(getattr(target_token, "label", "") or "Token"),
                        "class_value": str((entry or {}).get("class_value", "") or ""),
                        "subclass": str((entry or {}).get("subclass", "") or ""),
                        "level": int((entry or {}).get("level", 1) or 1),
                            "image_path": str((entry or {}).get("image_path", "") or ""),
                            "x": float(target_token.x),
                            "y": float(target_token.y),
                            "size_cells": int(getattr(target_token, "size_cells", 1) or 1),
                            "combat_attr": str(getattr(target_token, "combat_attr", "") or ""),
                            "stats": dict(stats),
                            "card_crop": bool((entry or {}).get("card_crop", False)),
                        }
                    )
                except Exception:
                    pass
            self._render_status_panel()
            self._play_passive_trigger_animation(attacker_token, card_data, target_token=target_token)
            try:
                container.dismiss()
            except Exception:
                pass
        self._animate_formula_result(result, duration_formula, duration, _apply_effect, prefix="Duración")

    def _extract_line_duration(self, line, attacker_token=None):
        explicit = str(line.get("duration_value", "") or "").strip()
        if explicit:
            try:
                payload = self._build_attacker_payload(attacker_token)
                return max(1, int(self._resolve_formula_value(explicit, payload, max_roll=False)))
            except Exception:
                return 1
        for key in ("condition_1", "condition_2", "condition_3"):
            if str(line.get(key, "") or "") == "Cooldown (rondas)":
                value = str(line.get(f"{key}_value", "") or "").strip()
                try:
                    payload = self._build_attacker_payload(attacker_token)
                    return max(1, int(self._resolve_formula_value(value or "1", payload, max_roll=False)))
                except Exception:
                    return 1
        return 1

    def _apply_effect_lines_on_hit(self, card_data, attacker_token, target_token):
        if not card_data or target_token is None:
            return
        definition = dict(card_data.get("card_definition") or {})
        effect_lines = list(definition.get("effect_lines") or card_data.get("effect_lines") or [])
        if not effect_lines:
            return
        stats = dict(getattr(target_token, "stats", {}) or {})
        effects = list(stats.get("status_effects") or [])
        updated = False
        for line in effect_lines:
            if not isinstance(line, dict):
                continue
            activator = str(line.get("activator", "") or "").strip()
            if activator and activator != "Al golpear":
                continue
            effect = str(line.get("effect", "") or "").strip()
            value = str(line.get("value", "") or "").strip()
            if effect == "Aturdido":
                turns = self._extract_line_duration(line, attacker_token=attacker_token)
                effects.append(
                    {
                        "name": "Aturdido",
                        "turns": turns,
                        "stun": True,
                        "duration_mode": "round",
                        "target_token_id": str(getattr(target_token, "token_id", "") or ""),
                    }
                )
                updated = True
            if effect == "Daño por turno":
                duration = self._extract_line_duration(line, attacker_token=attacker_token)
                damage_type = str(line.get("damage_type", "") or "").strip()
                effects.append(
                    {
                        "name": "Daño por turno",
                        "turns": int(duration),
                        "dot_damage": str(value or ""),
                        "damage_type": damage_type,
                        "duration_mode": "round",
                        "target_token_id": str(getattr(target_token, "token_id", "") or ""),
                    }
                )
                updated = True
            if effect == "Resistencia a":
                duration = self._extract_line_duration(line, attacker_token=attacker_token)
                types = str(line.get("resist_types", "") or value or "").strip()
                effects.append(
                    {
                        "name": "Resistencia",
                        "turns": int(duration),
                        "resist_types": types,
                        "duration_mode": "turn",
                        "target_token_id": str(getattr(target_token, "token_id", "") or ""),
                    }
                )
                updated = True
        if not updated:
            return
        stats["status_effects"] = effects
        target_token.stats = stats
        entry = self._find_token_entry(getattr(target_token, "token_id", ""))
        if entry is not None:
            entry["stats"] = dict(stats)
        if self._party_client is not None and self._room_id:
            try:
                self._party_client.send(
                    {
                        "type": "upsert_token",
                        "token_id": str(getattr(target_token, "token_id", "")),
                        "owner_player_id": str(getattr(target_token, "owner_player_id", "") or ""),
                        "character_id": str(getattr(target_token, "character_id", "") or ""),
                        "name": str(getattr(target_token, "label", "") or "Token"),
                        "class_value": str((entry or {}).get("class_value", "") or ""),
                        "subclass": str((entry or {}).get("subclass", "") or ""),
                        "level": int((entry or {}).get("level", 1) or 1),
                        "image_path": str((entry or {}).get("image_path", "") or ""),
                        "x": float(target_token.x),
                        "y": float(target_token.y),
                        "size_cells": int(getattr(target_token, "size_cells", 1) or 1),
                        "combat_attr": str(getattr(target_token, "combat_attr", "") or ""),
                        "stats": dict(stats),
                        "card_crop": bool((entry or {}).get("card_crop", False)),
                        "team": (entry or {}).get("team", ""),
                    }
                )
            except Exception:
                pass
        self._render_status_panel()

    def _tick_status_effects(self, active_actor_id=""):
        for entry in list(self._session_tokens or []):
            widget = entry.get("widget")
            if widget is None:
                continue
            token_id = str(getattr(widget, "token_id", "") or "")
            stats = dict(getattr(widget, "stats", {}) or {})
            effects = list(stats.get("status_effects") or [])
            if not effects:
                continue
            new_effects = []
            for eff in effects:
                eff_target = str(eff.get("target_token_id", "") or "")
                if eff_target and eff_target != token_id:
                    continue
                mode = str(eff.get("duration_mode", "turn") or "turn")
                is_active_actor = bool(active_actor_id and token_id == str(active_actor_id))
                if mode == "round" and not is_active_actor:
                    new_effects.append(eff)
                    continue
                if bool(eff.get("stun")) and is_active_actor:
                    new_effects.append(eff)
                    continue
                if eff.get("dot_damage") and is_active_actor:
                    formula = str(eff.get("dot_damage", "") or "").strip()
                    if formula:
                        dmg = self._resolve_formula_value(formula, self._build_attacker_payload(widget), max_roll=False)
                        dmg_type = str(eff.get("damage_type", "") or "")
                        self._apply_damage_value(widget, int(dmg or 0), damage_type=dmg_type)
                turns = int(eff.get("turns", 0) or 0) - 1
                if turns > 0:
                    eff["turns"] = turns
                    new_effects.append(eff)
            stats["status_effects"] = new_effects
            stats["AC_mod"] = sum(int(eff.get("ac_delta", 0) or 0) for eff in new_effects)
            widget.stats = stats
            entry["stats"] = dict(stats)
            if self._party_client is not None and self._room_id:
                try:
                    self._party_client.send(
                        {
                            "type": "upsert_token",
                            "token_id": str(getattr(widget, "token_id", "")),
                            "owner_player_id": str(getattr(widget, "owner_player_id", "") or ""),
                            "character_id": str(getattr(widget, "character_id", "") or ""),
                            "name": str(getattr(widget, "label", "") or "Token"),
                            "class_value": str(entry.get("class_value", "") or ""),
                            "level": int(entry.get("level", 1) or 1),
                            "image_path": str(entry.get("image_path", "") or ""),
                            "x": float(widget.x),
                            "y": float(widget.y),
                            "size_cells": int(getattr(widget, "size_cells", 1) or 1),
                            "combat_attr": str(getattr(widget, "combat_attr", "") or ""),
                            "stats": dict(stats),
                            "card_crop": bool(entry.get("card_crop", False)),
                        }
                    )
                except Exception:
                    pass
        self._render_status_panel()

    def _token_has_stun_effect(self, token_widget):
        if token_widget is None:
            return False
        stats = dict(getattr(token_widget, "stats", {}) or {})
        for eff in list(stats.get("status_effects") or []):
            eff_target = str(eff.get("target_token_id", "") or "")
            if eff_target and eff_target != str(getattr(token_widget, "token_id", "") or ""):
                continue
            if bool(eff.get("stun")) and int(eff.get("turns", 0) or 0) > 0:
                return True
        return False

    def _consume_stun_turn(self, token_widget):
        if token_widget is None:
            return
        stats = dict(getattr(token_widget, "stats", {}) or {})
        effects = list(stats.get("status_effects") or [])
        if not effects:
            return
        changed = False
        remaining = []
        for eff in effects:
            eff_target = str(eff.get("target_token_id", "") or "")
            if eff_target and eff_target != str(getattr(token_widget, "token_id", "") or ""):
                continue
            if bool(eff.get("stun")):
                turns = int(eff.get("turns", 0) or 0) - 1
                changed = True
                if turns > 0:
                    eff["turns"] = turns
                    remaining.append(eff)
            else:
                remaining.append(eff)
        if not changed:
            return
        stats["status_effects"] = remaining
        token_widget.stats = stats
        entry = self._find_token_entry(getattr(token_widget, "token_id", ""))
        if entry is not None:
            entry["stats"] = dict(stats)
        if self._party_client is not None and self._room_id:
            try:
                self._party_client.send(
                    {
                        "type": "upsert_token",
                        "token_id": str(getattr(token_widget, "token_id", "")),
                        "owner_player_id": str(getattr(token_widget, "owner_player_id", "") or ""),
                        "character_id": str(getattr(token_widget, "character_id", "") or ""),
                        "name": str(getattr(token_widget, "label", "") or "Token"),
                        "class_value": str((entry or {}).get("class_value", "") or ""),
                        "subclass": str((entry or {}).get("subclass", "") or ""),
                        "level": int((entry or {}).get("level", 1) or 1),
                        "image_path": str((entry or {}).get("image_path", "") or ""),
                        "x": float(token_widget.x),
                        "y": float(token_widget.y),
                        "size_cells": int(getattr(token_widget, "size_cells", 1) or 1),
                        "combat_attr": str(getattr(token_widget, "combat_attr", "") or ""),
                        "stats": dict(stats),
                        "card_crop": bool((entry or {}).get("card_crop", False)),
                        "team": (entry or {}).get("team", ""),
                    }
                )
            except Exception:
                pass
        self._render_status_panel()

    def _maybe_prompt_stunned_turn(self, active_actor_id, active_player_id, turn_index, round_num):
        actor_id = str(active_actor_id or "")
        if not actor_id:
            return
        local_player_id = str(self._player_id or "").strip()
        if not local_player_id or local_player_id != str(active_player_id or "").strip():
            return
        widget = self._find_token_widget(actor_id)
        if widget is None or not self._token_has_stun_effect(widget):
            return
        turn_key = f"{round_num}:{turn_index}:{actor_id}"
        if turn_key == str(self._stun_prompt_turn_key or ""):
            return
        self._stun_prompt_turn_key = turn_key
        content = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))
        lbl = Label(
            text="Te encuentras aturdido este turno.",
            font_name="MonSemiBold",
            color=(0.97, 0.92, 0.85, 1),
            halign="center",
            valign="middle",
        )
        lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(lbl)
        btn = GoldButton(text="Ok", size_hint_y=None, height=dp(40))
        content.add_widget(btn)
        popup = Popup(
            title="Aturdido",
            content=content,
            size_hint=(None, None),
            size=(dp(400), dp(180)),
            auto_dismiss=False,
        )

        def _confirm(*_args):
            try:
                popup.dismiss()
            except Exception:
                pass
            self._consume_stun_turn(widget)
            if self._party_client is not None and self._room_id and self._can_advance_turn():
                try:
                    self._party_client.send({"type": "advance_turn"})
                except Exception:
                    pass

        btn.bind(on_release=_confirm)
        popup.open()

    def _reset_combat_effects(self):
        self._cooldowns_by_actor = {}
        self._last_card_used = {}
        self._stun_prompt_turn_key = ""
        for card in list(self._hand_cards or []):
            data = dict(getattr(card, "card_data", {}) or {})
            data["cooldown_remaining"] = 0
            if str(data.get("card_state", "") or "").strip().lower() == "cooldown":
                data["card_state"] = "ready"
            card.card_data = data
            try:
                card._update_state_visual()
            except Exception:
                pass
        for entry in list(self._session_tokens or []):
            widget = entry.get("widget")
            if widget is None:
                continue
            stats = dict(getattr(widget, "stats", {}) or {})
            level_changed = False
            if bool(entry.get("level_up_each_round", False)):
                base_level = int(entry.get("base_level", entry.get("level", 1)) or 1)
                if int(entry.get("level", base_level) or base_level) != base_level:
                    entry["level"] = base_level
                    level_changed = True
            if stats.get("status_effects"):
                stats["status_effects"] = []
                stats["AC_mod"] = 0
                widget.stats = stats
                entry["stats"] = dict(stats)
            if level_changed or stats.get("status_effects"):
                if self._party_client is not None and self._room_id:
                    try:
                        self._party_client.send(
                            {
                                "type": "upsert_token",
                                "token_id": str(getattr(widget, "token_id", "")),
                                "owner_player_id": str(getattr(widget, "owner_player_id", "") or ""),
                                "character_id": str(getattr(widget, "character_id", "") or ""),
                                "name": str(getattr(widget, "label", "") or "Token"),
                                "class_value": str(entry.get("class_value", "") or ""),
                                "level": int(entry.get("level", 1) or 1),
                                "base_level": int(entry.get("base_level", entry.get("level", 1)) or 1),
                                "level_up_each_round": bool(entry.get("level_up_each_round", False)),
                                "image_path": str(entry.get("image_path", "") or ""),
                                "x": float(widget.x),
                                "y": float(widget.y),
                                "size_cells": int(getattr(widget, "size_cells", 1) or 1),
                                "combat_attr": str(getattr(widget, "combat_attr", "") or ""),
                                "stats": dict(stats),
                                "card_crop": bool(entry.get("card_crop", False)),
                                "team": entry.get("team", ""),
                            }
                        )
                    except Exception:
                        pass
        self._render_status_panel()

    def _play_passive_trigger_animation(self, attacker_token, passive_card_data, target_token=None, broadcast=True):
        if attacker_token is None:
            return
        try:
            card_frame = str(passive_card_data.get("card_frame") or passive_card_data.get("image") or "cardskill.png")
        except Exception:
            card_frame = "cardskill.png"
        if broadcast:
            self._broadcast_combat_fx("passive_trigger", actor_token=attacker_token, target_token=target_token, card_frame=card_frame)
        base_frame = str(getattr(attacker_token, "image_path", "") or "card.png")
        overlay = SessionCard(self, {"card_frame": base_frame, "draggable": False})
        overlay.size = (dp(140), dp(200))
        overlay.center = self._main_stack.center
        self._main_stack.add_widget(overlay)
        overlay.opacity = 0
        pop = Animation(opacity=1, d=0.18) + Animation(size=(dp(170), dp(242)), d=0.25, t="out_back")

        def _flip(_anim, _wid):
            def _swap(_a, _w):
                overlay.set_frame(card_frame)
            shrink = Animation(size=(dp(2), overlay.height), d=0.18, t="in_quad")
            grow = Animation(size=(dp(190), dp(270)), d=0.24, t="out_quad")
            shrink.bind(on_complete=_swap)
            seq = shrink + grow
            def _glow(_a, _w):
                glow_color = (0.86, 0.22, 0.22, 0.36)
                if target_token is not None and not self._is_enemy_target(attacker_token, target_token):
                    glow_color = (0.22, 0.86, 0.36, 0.36)
                with overlay.canvas.after:
                    overlay._passive_glow_c = Color(*glow_color)
                    overlay._passive_glow = RoundedRectangle(pos=overlay.pos, size=overlay.size, radius=[dp(14)])
                overlay.bind(
                    pos=lambda inst, _v: setattr(inst._passive_glow, "pos", inst.pos),
                    size=lambda inst, _v: setattr(inst._passive_glow, "size", inst.size),
                )
                pulse = Animation(opacity=1, d=0.2) + Animation(opacity=1, d=1.0) + Animation(opacity=0, d=0.2)
                pulse.start(overlay)
                Clock.schedule_once(lambda _dt: self._safe_remove_widget(overlay), 1.2)
            seq.bind(on_complete=_glow)
            seq.start(overlay)

        pop.bind(on_complete=_flip)
        pop.start(overlay)
        Clock.schedule_once(lambda _dt: self._safe_remove_widget(overlay), 2.4)

    def _find_status_frame(self, actor_id):
        for entry in list(self._status_entries or []):
            if str(entry.get("actor_id", "")) == str(actor_id or ""):
                return entry.get("widget")
        return None

    def _play_passive_pre_roll_animation(self, attacker_token, passive_card_data, on_complete=None, broadcast=True):
        if attacker_token is None:
            if callable(on_complete):
                on_complete()
            return
        try:
            card_frame = str(passive_card_data.get("card_frame") or passive_card_data.get("image") or "cardskill.png")
        except Exception:
            card_frame = "cardskill.png"
        if broadcast:
            self._broadcast_combat_fx("passive_pre_roll", actor_token=attacker_token, card_frame=card_frame)
        actor_id = str(getattr(attacker_token, "token_id", "") or "")
        origin_widget = None
        if str(self._party_role or "").strip().lower() == "player":
            for card in list(self._hand_cards or []):
                data = dict(getattr(card, "card_data", {}) or {})
                if str(data.get("card_id", "")) == str(passive_card_data.get("card_id", "")):
                    origin_widget = card
                    break
        if origin_widget is None:
            origin_widget = self._find_status_frame(actor_id)
        overlay = SessionCard(self, {"card_frame": card_frame, "draggable": False})
        overlay.size = (dp(120), dp(170))
        if origin_widget is not None and origin_widget.get_root_window() is not None:
            wx, wy = origin_widget.to_window(origin_widget.center_x, origin_widget.center_y)
            overlay.center = self._main_stack.to_widget(wx, wy)
        else:
            overlay.center = self._main_stack.center
        self._main_stack.add_widget(overlay)
        overlay.opacity = 0
        glow = Animation(opacity=1, d=0.2) + Animation(size=(dp(180), dp(260)), d=0.5, t="out_back")
        hold = Animation(opacity=1, d=1.0)
        shrink = Animation(size=(dp(120), dp(170)), opacity=0, d=0.35, t="in_quad")
        seq = glow + hold + shrink

        def _finish(*_args):
            self._safe_remove_widget(overlay)
            if callable(on_complete):
                on_complete()

        seq.bind(on_complete=_finish)
        seq.start(overlay)

    def _show_damage_popup(self, token_widget, damage_value):
        if token_widget is None or not getattr(self, "map_canvas", None):
            return
        try:
            dmg = int(damage_value or 0)
        except Exception:
            dmg = 0
        if dmg <= 0:
            return
        label = Label(
            text=f"-{dmg}",
            font_name="MonExtraBold",
            font_size=sp(16),
            color=(1.0, 0.38, 0.28, 1),
            size_hint=(None, None),
            size=(dp(90), dp(32)),
            halign="left",
            valign="middle",
        )
        label.opacity = 0
        label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        base_x = token_widget.x + token_widget.width + dp(6)
        base_y = token_widget.y + token_widget.height * 0.5
        if base_x + label.width > self.map_canvas.width:
            base_x = max(dp(6), token_widget.x - label.width - dp(6))
        if base_y + label.height > self.map_canvas.height:
            base_y = max(dp(6), self.map_canvas.height - label.height - dp(6))
        label.pos = (base_x, base_y)
        self.map_canvas.add_widget(label)
        anim = (
            Animation(opacity=1, font_size=sp(30), d=0.16, t="out_back")
            + Animation(y=base_y + dp(24), opacity=0, d=0.95, t="out_quad")
        )
        anim.bind(on_complete=lambda *_: self._remove_damage_popup(label))
        anim.start(label)

    def _show_heal_popup(self, token_widget, heal_value):
        if token_widget is None or not getattr(self, "map_canvas", None):
            return
        try:
            heal = int(heal_value or 0)
        except Exception:
            heal = 0
        if heal <= 0:
            return
        label = Label(
            text=f"+{heal}",
            font_name="MonExtraBold",
            font_size=sp(16),
            color=(0.32, 0.92, 0.48, 1),
            size_hint=(None, None),
            size=(dp(90), dp(32)),
            halign="left",
            valign="middle",
        )
        label.opacity = 0
        label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        base_x = token_widget.x + token_widget.width + dp(6)
        base_y = token_widget.y + token_widget.height * 0.5
        if base_x + label.width > self.map_canvas.width:
            base_x = max(dp(6), token_widget.x - label.width - dp(6))
        if base_y + label.height > self.map_canvas.height:
            base_y = max(dp(6), self.map_canvas.height - label.height - dp(6))
        label.pos = (base_x, base_y)
        self.map_canvas.add_widget(label)
        anim = (
            Animation(opacity=1, font_size=sp(30), d=0.16, t="out_back")
            + Animation(y=base_y + dp(24), opacity=0, d=0.95, t="out_quad")
        )
        anim.bind(on_complete=lambda *_: self._remove_damage_popup(label))
        anim.start(label)

    def _remove_damage_popup(self, label):
        if label is None:
            return
        try:
            if label.parent is not None:
                label.parent.remove_widget(label)
        except Exception:
            pass

    def _safe_remove_widget(self, widget):
        if widget is None:
            return
        try:
            if widget.parent is not None:
                widget.parent.remove_widget(widget)
        except Exception:
            pass

    def _play_effect_sound(self, sound_name, volume=0.4, duration=0.35):
        sound_path = resource_path(os.path.join("assets", "sounds", sound_name))
        if not os.path.exists(sound_path):
            return
        sound = SoundLoader.load(sound_path)
        if sound is None:
            return
        try:
            sound.volume = float(volume)
            sound.play()
            self._active_effect_sounds.append(sound)
            Clock.schedule_once(lambda _dt, s=sound: self._stop_effect_sound(s), duration)
        except Exception:
            pass

    def _stop_effect_sound(self, sound):
        if sound is None:
            return
        try:
            sound.stop()
        except Exception:
            pass
        if sound in self._active_effect_sounds:
            self._active_effect_sounds.remove(sound)

    def _apply_skill_damage(self, card_data, target_token, attacker_token=None, critical_hit=False):
        damage_value = self._compute_damage_value(card_data, attacker_token, critical_hit)
        damage_type = str(card_data.get("damage_type", "") or "")
        return self._apply_damage_value(target_token, damage_value, damage_type=damage_type)

    def _apply_skill_heal(self, card_data, target_token, attacker_token=None):
        formula = str(card_data.get("heal_formula", "") or "").strip()
        if not formula:
            return 0
        attacker_payload = self._build_attacker_payload(attacker_token)
        heal_value = self._resolve_formula_value(formula, attacker_payload, max_roll=False)
        if heal_value <= 0:
            return 0
        character_id = str(getattr(target_token, "character_id", "") or "")
        if character_id:
            char = dict((self._room_characters or {}).get(character_id, {}) or {})
            sheet_data = dict(char.get("sheet_data") or {})
            current_hp = self._safe_int(self._extract_stat_value(sheet_data, "hp", "HP"), 0)
            new_hp = current_hp + heal_value
            sheet_data["hp"] = new_hp
            char["sheet_data"] = sheet_data
            self._room_characters[character_id] = char
            return heal_value
        stats = dict(getattr(target_token, "stats", {}) or {})
        current_hp = self._safe_int(self._extract_stat_value(stats, "hp", "HP"), 0)
        stats["hp"] = current_hp + heal_value
        try:
            target_token.stats = stats
        except Exception:
            pass
        return heal_value

    def _apply_action_rewards(self, card_data, attacker_token):
        if not card_data:
            return
        grant = self._safe_int(card_data.get("grants_actions", 0), 0)
        if grant > 0:
            self._grant_extra_actions(grant, attacker_token)
        extra_attacks = self._safe_int(card_data.get("extra_attacks", 0), 0)
        if extra_attacks <= 0:
            return
        condition = str(card_data.get("extra_attack_condition", "") or "").strip()
        if not condition:
            self._grant_extra_actions(extra_attacks, attacker_token)
            return
        owner_id = str(getattr(attacker_token, "owner_player_id", "") or "")
        if owner_id and owner_id != str(self._player_id or ""):
            return
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        label = Label(
            text=f"¿Se cumple la condición de ataques extra?\n{condition}",
            font_name="MonSemiBold",
            halign="center",
            valign="middle",
            color=(0.97, 0.92, 0.85, 1),
        )
        label.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
        label.bind(texture_size=lambda inst, _v: setattr(inst, "height", max(dp(60), inst.texture_size[1] + dp(12))))
        content.add_widget(label)
        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        btn_yes = SessionActionButton(text="Sí", variant="teal")
        btn_no = SessionActionButton(text="No")
        row.add_widget(btn_yes)
        row.add_widget(btn_no)
        content.add_widget(row)
        popup = Popup(title="Ataques extra", content=content, size_hint=(None, None), size=(dp(460), dp(260)))

        def _confirm(*_args):
            self._grant_extra_actions(extra_attacks, attacker_token)
            popup.dismiss()

        btn_yes.bind(on_release=_confirm)
        btn_no.bind(on_release=popup.dismiss)
        popup.open()

    def _send_token_to_graveyard(self, target_token):
        if target_token is None:
            return
        token_id = str(getattr(target_token, "token_id", "") or "")
        if not token_id:
            return
        if self._party_client is not None and self._room_id:
            try:
                self._party_client.send({"type": "send_to_graveyard", "token_id": token_id})
                return
            except Exception:
                pass
        entry = self._find_token_entry(token_id)
        if entry:
            grave_entry = {
                "token_id": token_id,
                "owner_player_id": str(getattr(target_token, "owner_player_id", "") or entry.get("owner_player_id", "")),
                "character_id": str(getattr(target_token, "character_id", "") or entry.get("character_id", "")),
                "name": str(getattr(target_token, "label", "") or entry.get("name", "Token")),
                "class_value": str(entry.get("class_value", "")),
                "level": int(entry.get("level", 1) or 1),
                "image_path": str(entry.get("image_path", "")),
                "x": float(target_token.x),
                "y": float(target_token.y),
                "size_cells": int(getattr(target_token, "size_cells", 1) or 1),
                "combat_attr": str(getattr(target_token, "combat_attr", "") or entry.get("combat_attr", "")),
                "stats": dict(getattr(target_token, "stats", {}) or entry.get("stats") or {}),
            }
            self._graveyard_tokens.append(grave_entry)
            self._remove_token_local(token_id)
            self._set_card_deployed(token_id=token_id, deployed=False)

    def _present_reactive_cards_for_target(self, target_token):
        if target_token is None:
            return
        target_owner = str(getattr(target_token, "owner_player_id", "") or "")
        local_player_id = str(self._player_id or "")
        role = str(self._party_role or "").strip().lower()
        if role != "dm" and target_owner != local_player_id:
            return
        actor_entry = dict(self._find_token_entry(getattr(target_token, "token_id", "")) or {})
        actor_entry["character_id"] = str(getattr(target_token, "character_id", "") or actor_entry.get("character_id", ""))
        actor_entry["class_value"] = str(actor_entry.get("class_value", "") or "")
        actor_entry["stats"] = dict(getattr(target_token, "stats", {}) or actor_entry.get("stats") or {})
        reaction_cards = [card for card in self._build_skill_cards_for_actor(actor_entry) if str(card.get("card_type", "") or "") == "reactive"]
        if not reaction_cards:
            return
        if not self._reaction_hand_active:
            self._reaction_hand_restore = self._snapshot_current_hand()
        self._reaction_hand_active = True
        self._hand_mode = "reactions"
        self._rebuild_hand_from_data(reaction_cards)
        self._set_status_label(f"Estado: reactivas disponibles para {getattr(target_token, 'label', 'objetivo')}")

    def _restore_reaction_hand(self):
        if not self._reaction_hand_active:
            return
        self._reaction_hand_active = False
        restore = list(self._reaction_hand_restore or [])
        self._reaction_hand_restore = []
        if restore:
            self._rebuild_hand_from_data(restore)
        else:
            self._rebuild_hand_from_data([])
        active_entry = self._get_active_combat_entry()
        local_player_id = str(self._player_id or "").strip()
        if active_entry and str(active_entry.get("player_id", "") or "").strip() == local_player_id:
            self._hand_mode = "skills"
        else:
            self._hand_mode = "normal"

    def _is_local_server_reachable(self, host=None, port=None):
        host = host or self._party_host or "127.0.0.1"
        port = int(port or self._party_port or 8765)
        try:
            with socket.create_connection((host, port), timeout=0.6):
                return True
        except Exception:
            return False

    def _prefer_local_server_ui(self):
        return self._embedded_server_running or self._is_local_server_reachable("127.0.0.1", self._party_port)

    def _sync_server_button(self):
        if hasattr(self, "btn_start_server"):
            if self._embedded_server_running or self._is_local_server_reachable("127.0.0.1", self._party_port):
                self.btn_start_server.text = "Servidor activo"
            else:
                self.btn_start_server.text = "Servidor local"

    def _start_local_server(self, *_args):
        port = int(self._party_port or 8765)
        if self._embedded_server_running or self._is_local_server_reachable("127.0.0.1", port):
            self._embedded_server_running = True
            self._sync_server_button()
            self._set_status_label("Estado: servidor local activo")
            return

        def _runner():
            self._embedded_server_running = True
            Clock.schedule_once(lambda _dt: self._sync_server_button(), 0)
            Clock.schedule_once(lambda _dt: self._set_status_label("Estado: iniciando servidor local..."), 0)
            try:
                asyncio.run(run_server("127.0.0.1", port))
            except Exception as exc:
                self._embedded_server_running = False
                Clock.schedule_once(lambda _dt, msg=str(exc): self._show_info_popup("Servidor", f"No se pudo iniciar el servidor local.\n{msg}"), 0)
                Clock.schedule_once(lambda _dt: self._set_status_label("Estado: error al iniciar servidor"), 0)
                Clock.schedule_once(lambda _dt: self._sync_server_button(), 0)

        self._embedded_server_thread = threading.Thread(target=_runner, daemon=True, name="RollForgePartyServer")
        self._embedded_server_thread.start()
        Clock.schedule_once(lambda _dt: self._confirm_local_server_started(), 0.8)

    def _confirm_local_server_started(self):
        if self._is_local_server_reachable("127.0.0.1", self._party_port):
            self._embedded_server_running = True
            self._party_host = "127.0.0.1"
            self._sync_server_button()
            self._set_status_label(f"Estado: servidor activo en 127.0.0.1:{self._party_port}")
        else:
            self._embedded_server_running = False
            self._sync_server_button()

    def _render_players_panel(self):
        if not hasattr(self, "players_list"):
            return
        self.players_list.clear_widgets()
        players = list((self._players or {}).values())
        if not players:
            lbl = Label(text="Sin jugadores", font_name="MonSemiBold", size_hint_y=None, height=dp(26), halign="left", valign="middle", color=(0.88, 0.80, 0.92, 1))
            lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            self.players_list.add_widget(lbl)
            return
        self._render_header_track()
        players.sort(key=lambda p: (0 if str(p.get("role", "")).lower() == "dm" else 1, str(p.get("display_name", ""))))
        for player in players:
            role = "DM" if str(player.get("role", "")).lower() == "dm" else "Jugador"
            state = "●" if player.get("connected", True) else "○"
            player_id = str(player.get("player_id", ""))
            char_names = []
            for char in (self._room_characters or {}).values():
                if str(char.get("player_id", "")) == player_id:
                    char_name = str(char.get("name", "") or "Personaje").strip() or "Personaje"
                    if char_name not in char_names:
                        char_names.append(char_name)
            token_count = 0
            for entry in self._session_tokens:
                if str(entry.get("owner_player_id", "")) == player_id:
                    token_count += 1
            lines = [f"{state} {player.get('display_name', 'Jugador')} ({role})"]
            if char_names:
                lines.append("Pjs: " + ", ".join(char_names))
            if token_count:
                lines.append(f"Tokens: {token_count}")
            lbl = Label(
                text="\\n".join(lines),
                font_name="MonSemiBold",
                size_hint_y=None,
                height=dp(26 + (len(lines) - 1) * 18),
                halign="left",
                valign="middle",
                color=(0.97, 0.92, 0.85, 1),
            )
            lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            self.players_list.add_widget(lbl)
        self._render_header_track()

    def _apply_room_state(self, state):
        state = dict(state or {})
        self._players = dict(state.get("players") or {})
        self._room_characters = dict(state.get("characters") or {})
        self._room_rules = list(state.get("rules") or [])
        self._room_rule_suggestions = list(state.get("rule_suggestions") or [])
        self._graveyard_tokens = list(state.get("graveyard") or [])
        self._ingest_combat_state(state.get("combat_state") or {})
        self._render_players_panel()
        self._sync_combat_button()
        map_data = state.get("map_data") or {}
        if map_data:
            self._apply_loaded_map(map_data)
        else:
            self.map_name_label.text = "Sin mapa cargado"
        fog = dict(state.get("fog") or {})
        self._fog_visible = bool(fog.get("enabled", self._fog_visible))
        if hasattr(self, "btn_fog"):
            self.btn_fog.text = f"Niebla: {'On' if self._fog_visible else 'Off'}"
        tokens = dict(state.get("tokens") or {})
        remote_ids = {str(token.get("token_id", "")) for token in tokens.values() if str(token.get("token_id", ""))}
        for entry in list(self._session_tokens):
            widget = entry.get("widget")
            token_id = str(getattr(widget, "token_id", "") or entry.get("token_id", ""))
            if token_id and token_id not in remote_ids:
                try:
                    if widget is not None and widget.parent is not None:
                        widget.parent.remove_widget(widget)
                except Exception:
                    pass
                try:
                    self._session_tokens.remove(entry)
                except Exception:
                    pass
        for token in tokens.values():
            self._upsert_remote_token(token)
        self._ensure_owned_character_cards_in_hand()
        self._refresh_fog_overlay()
        self._refresh_combat_status()
        self._maybe_prompt_initiative_submission()
        self._render_status_panel()
        self._render_graveyard_panel()

    def _ensure_owned_character_cards_in_hand(self):
        if not self._player_id:
            return
        role = str(self._party_role or "").strip().lower()
        local_player_id = str(self._player_id or "").strip()
        if role != "player" or not local_player_id:
            return
        existing_character_ids = {
            str((getattr(card, "card_data", {}) or {}).get("character_id", "") or "").strip()
            for card in list(self._hand_cards or [])
        }
        for character_id, character in dict(self._room_characters or {}).items():
            character_id = str(character_id or "").strip()
            if not character_id:
                continue
            owner_id = str(character.get("player_id", "") or "").strip()
            if owner_id != local_player_id:
                continue
            if character_id in existing_character_ids:
                continue
            name = str(character.get("name") or "Personaje").strip() or "Personaje"
            class_value = str(character.get("class_value") or "").strip()
            level = int(character.get("level", 1) or 1)
            sheet_data = dict(character.get("sheet_data") or {})
            image_path = self._to_fs_path(str(character.get("image_path", "") or ""))
            token_id = f"player_{local_player_id}_{character_id}"
            token_stats = {
                "AC": self._safe_int(sheet_data.get("ac", sheet_data.get("AC", 0)), 0),
                "HP": self._safe_int(sheet_data.get("hp", sheet_data.get("HP", 0)), 0),
                "Vel": self._safe_int(sheet_data.get("velocidad", sheet_data.get("Vel", 0)), 0),
                "Potencia": self._safe_int(sheet_data.get("potencia", sheet_data.get("competencia", 0)), 0),
            }
            self._add_card_to_hand(
                {
                    "card_id": character_id,
                    "name": name,
                    "class_value": class_value,
                    "character_id": character_id,
                    "token_id": token_id,
                    "card_frame": image_path or "card.png",
                    "tooltip_text": self._character_card_tooltip(sheet_data),
                    "token_data": {
                        "token_id": token_id,
                        "character_id": character_id,
                        "owner_player_id": local_player_id,
                        "name": name,
                        "class_value": class_value,
                        "level": level,
                        "base_level": level,
                        "level_up_each_round": bool(character.get("level_up_each_round", False)),
                        "image_path": image_path,
                        "card_crop": bool(image_path),
                        "size_cells": 1,
                        "stats": token_stats,
                        "combat_attr": str(sheet_data.get("combat_attr", "") or ""),
                    },
                }
            )
            existing_character_ids.add(character_id)

    def _clear_session_state_view(self):
        self._players = {}
        self._room_characters = {}
        self._graveyard_tokens = []
        self._combat_state = {}
        self._combat_submission_done = False
        self._combat_prompt_active = False
        self._hand_mode = "normal"
        self._saved_hand_cards_data = []
        self._render_players_panel()
        self._fog_visible = False
        self._hand_page = 0
        if hasattr(self, "btn_fog"):
            self.btn_fog.text = "Niebla: Off"
        for card in list(self._hand_cards):
            try:
                if card.parent is not None:
                    card.parent.remove_widget(card)
            except Exception:
                pass
        self._hand_cards.clear()
        self._render_empty_canvas()
        self._sync_hand_pagination()
        self._sync_combat_button()
        self._render_header_track()
        self._render_status_panel()
        self._render_graveyard_panel()

    def _remember_party_profile(self, display_name=""):
        self._last_party_profile = {
            "host": self._party_host,
            "port": int(self._party_port or 8765),
            "room_id": str(self._room_id or "").strip().upper(),
            "player_id": str(self._player_id or "").strip(),
            "role": str(self._party_role or "").strip() or "player",
            "display_name": str(display_name or "").strip(),
        }

    def _request_room_state(self, *_args):
        if self._party_client is None or not self._room_id:
            self._show_info_popup("Partida", "No hay una sala activa para actualizar.")
            return
        try:
            self._party_client.send({"type": "get_state"})
            self._set_status_label("Estado: actualizando sala...")
        except Exception as exc:
            self._show_info_popup("Red", f"No se pudo actualizar la sala.\n{exc}")

    def _reconnect_last_room(self, *_args):
        profile = dict(self._last_party_profile or {})
        room_id = str(profile.get("room_id", "")).strip().upper()
        if not room_id:
            self._show_info_popup("Partida", "Todavía no hay una sala reciente para reconectar.")
            return
        host = str(profile.get("host") or self._party_host or "127.0.0.1").strip() or "127.0.0.1"
        port = int(profile.get("port") or self._party_port or 8765)
        display_name = str(profile.get("display_name") or "Jugador").strip() or "Jugador"
        role = str(profile.get("role") or "player").strip() or "player"
        try:
            client = self._ensure_party_client(host, port)
            self._set_status_label("Estado: reconectando...")
            client.send(
                {
                    "type": "join_room",
                    "room_id": room_id,
                    "player_id": profile.get("player_id") or "",
                    "display_name": display_name,
                    "role": role,
                }
            )
        except Exception as exc:
            self._show_info_popup("Red", f"No se pudo reconectar a la sala.\n{exc}")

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
        self._players = {}
        self._set_room_label("Sala: -")
        self._set_status_label("Estado: desconectado")
        self._clear_session_state_view()
        self._sync_role_actions()
        self._sync_server_button()

    def _on_party_status(self, status):
        Clock.schedule_once(lambda _dt: self._handle_party_status(status), 0)

    def _handle_party_status(self, status):
        status_map = {
            "connected": "Estado: conectado",
            "closed": "Estado: desconectado",
            "disconnected": "Estado: conexión perdida",
            "invalid_json": "Estado: error de red",
        }
        self._set_status_label(status_map.get(status, f"Estado: {status}"))
        if status in ("disconnected", "closed"):
            self._close_party_client()

    def _on_party_message(self, payload):
        Clock.schedule_once(lambda _dt: self._handle_party_message(payload), 0)

    def _handle_party_message(self, payload):
        msg_type = payload.get("type")
        if msg_type == "room_created":
            self._room_id = str(payload.get("room_id") or ((payload.get("state") or {}).get("room_id")) or "").strip().upper()
            self._player_id = str(payload.get("player_id", ""))
            self._party_role = "dm"
            self._sync_role_actions()
            self._set_room_label(f"Sala: {self._room_id}")
            self._apply_room_state(payload.get("state") or {})
            self._set_status_label("Estado: sala creada")
            display_name = ""
            player = (self._players or {}).get(self._player_id) if self._player_id else None
            if player:
                display_name = str(player.get("display_name") or "").strip()
            self._remember_party_profile(display_name=display_name or "DM")
            self._show_room_code_popup(self._room_id)
        elif msg_type == "room_joined":
            self._room_id = str(payload.get("room_id") or ((payload.get("state") or {}).get("room_id")) or "").strip().upper()
            self._player_id = str(payload.get("player_id", ""))
            self._party_role = "player"
            self._sync_role_actions()
            self._set_room_label(f"Sala: {self._room_id}")
            self._apply_room_state(payload.get("state") or {})
            self._set_status_label("Estado: unido a sala")
            display_name = ""
            player = (self._players or {}).get(self._player_id) if self._player_id else None
            if player:
                display_name = str(player.get("display_name") or "").strip()
            self._remember_party_profile(display_name=display_name or "Jugador")
        elif msg_type == "state":
            self._apply_room_state(payload.get("state") or {})
            self._set_status_label("Estado: sala actualizada")
            self._render_status_panel()
            self._render_graveyard_panel()
        elif msg_type == "combat_updated":
            self._ingest_combat_state(payload.get("combat_state") or {})
            self._sync_combat_button()
            self._refresh_combat_status()
            self._maybe_prompt_initiative_submission()
        elif msg_type == "player_joined":
            player = dict(payload.get("player") or {})
            player_id = str(player.get("player_id", ""))
            if player_id:
                self._players[player_id] = player
                self._render_players_panel()
        elif msg_type == "player_left":
            player_id = str(payload.get("player_id", ""))
            if player_id and player_id in self._players:
                self._players[player_id]["connected"] = False
                self._render_players_panel()
        elif msg_type == "character_synced":
            character = dict(payload.get("character") or {})
            character_id = str(character.get("character_id", ""))
            if character_id:
                self._room_characters[character_id] = character
                owner_id = str(character.get("player_id", "") or "")
                if owner_id and owner_id == str(self._player_id or ""):
                    sheet_data = dict(character.get("sheet_data") or {})
                    class_value = str(character.get("class_value") or "")
                    level = int(character.get("level", 1) or 1)
                    name = str(character.get("name") or "Personaje")
                    self._load_character_deck_notice(
                        sheet_data,
                        class_value,
                        level,
                        name,
                        character_id=character_id,
                        owner_player_id=owner_id,
                    )
                self._ensure_owned_character_cards_in_hand()
                self._render_players_panel()
        elif msg_type == "character_load_requested":
            request = dict(payload.get("request") or {})
            if str(self._party_role or "").strip().lower() == "dm":
                self._open_character_request_popup(request)
        elif msg_type == "character_load_approved":
            request_id = str(payload.get("request_id", ""))
            entry = self._pending_character_entries.pop(request_id, None) or dict(payload.get("entry") or {})
            if entry:
                self._commit_player_character(entry)
        elif msg_type == "character_load_rejected":
            request_id = str(payload.get("request_id", ""))
            self._pending_character_entries.pop(request_id, None)
            self._show_info_popup("Partida", str(payload.get("message", "El DM rechazó la carga de personaje.")))
        elif msg_type == "map_loaded":
            map_data = payload.get("map_data") or {}
            if map_data:
                self._apply_loaded_map(map_data)
            fog = dict(payload.get("fog") or {})
            self._fog_visible = bool(fog.get("enabled", self._fog_visible))
            if hasattr(self, "btn_fog"):
                self.btn_fog.text = f"Niebla: {'On' if self._fog_visible else 'Off'}"
            self._refresh_fog_overlay()
        elif msg_type == "token_upserted":
            self._upsert_remote_token(payload.get("token") or {})
            self._render_status_panel()
        elif msg_type == "token_moved":
            self._move_remote_token(
                str(payload.get("token_id", "")),
                float(payload.get("x", 0)),
                float(payload.get("y", 0)),
            )
        elif msg_type == "token_resized":
            self._resize_remote_token(str(payload.get("token_id", "")), int(payload.get("size_cells", 1)))
        elif msg_type == "token_removed":
            self._remove_token_local(str(payload.get("token_id", "")))
            self._set_card_deployed(token_id=str(payload.get("token_id", "")), deployed=False)
            self._render_status_panel()
        elif msg_type == "token_graveyarded":
            self._graveyard_tokens = list(payload.get("graveyard") or [])
            self._remove_token_local(str(payload.get("token_id", "")))
            self._set_card_deployed(token_id=str(payload.get("token_id", "")), deployed=False)
            self._show_info_popup("Cementerio", "Una ficha cayó a 0 HP y fue enviada al cementerio.")
            self._render_graveyard_panel()
            self._render_status_panel()
        elif msg_type == "token_revived":
            self._graveyard_tokens = list(payload.get("graveyard") or [])
            self._upsert_remote_token(payload.get("token") or {})
            revived = dict(payload.get("token") or {})
            self._set_card_deployed(token_id=str(revived.get("token_id", "")), deployed=True)
            self._render_graveyard_panel()
            self._render_status_panel()
        elif msg_type == "skill_hit":
            token_id = str(payload.get("token_id", "") or "")
            dmg = self._safe_int(payload.get("damage", 0), 0)
            widget = self._find_token_widget(token_id)
            if widget is not None and dmg > 0:
                try:
                    stats = dict(getattr(widget, "stats", {}) or {})
                    stats["last_damage"] = int(dmg)
                    widget.stats = stats
                    entry = self._find_token_entry(token_id)
                    if entry is not None:
                        entry["stats"] = dict(stats)
                except Exception:
                    pass
                self._animate_token_hit(widget)
                self._show_damage_popup(widget, dmg)
                self._render_status_panel()
        elif msg_type == "skill_positive":
            token_id = str(payload.get("token_id", "") or "")
            widget = self._find_token_widget(token_id)
            if widget is not None:
                self._animate_token_positive(widget)
        elif msg_type == "skill_heal":
            token_id = str(payload.get("token_id", "") or "")
            heal = self._safe_int(payload.get("heal", 0), 0)
            widget = self._find_token_widget(token_id)
            if widget is not None and heal > 0:
                self._show_heal_popup(widget, heal)
        elif msg_type == "combat_fx":
            source_player_id = str(payload.get("source_player_id", "") or "")
            if source_player_id and source_player_id == str(self._player_id or ""):
                return
            fx_type = str(payload.get("fx_type", "") or "").strip().lower()
            actor_id = str(payload.get("actor_id", "") or "")
            target_id = str(payload.get("target_id", "") or "")
            card_frame = str(payload.get("card_frame", "") or "")
            actor = self._find_token_widget(actor_id)
            if actor is None:
                return
            card_data = {"card_frame": card_frame, "image": card_frame}
            if fx_type == "passive_trigger":
                target = self._find_token_widget(target_id) if target_id else None
                self._play_passive_trigger_animation(actor, card_data, target_token=target, broadcast=False)
            elif fx_type == "passive_pre_roll":
                self._play_passive_pre_roll_animation(actor, card_data, on_complete=None, broadcast=False)
        elif msg_type == "combat_popup":
            source_player_id = str(payload.get("source_player_id", "") or "")
            if source_player_id and source_player_id == str(self._player_id or ""):
                return
            self._show_network_combat_popup(
                str(payload.get("popup_kind", "") or ""),
                dict(payload.get("payload") or {}),
            )
        elif msg_type == "character_removed":
            character_id = str(payload.get("character_id", ""))
            if character_id and character_id in self._room_characters:
                self._room_characters.pop(character_id, None)
            self._render_status_panel()
            for token_id in list(payload.get("removed_tokens") or []):
                self._remove_token_local(str(token_id))
                self._set_card_deployed(token_id=str(token_id), deployed=False)
            self._set_card_deployed(character_id=character_id, remove=True)
            self._render_players_panel()
        elif msg_type == "fog_updated":
            fog = dict(payload.get("fog") or {})
            self._fog_visible = bool(fog.get("enabled", self._fog_visible))
            if hasattr(self, "btn_fog"):
                self.btn_fog.text = f"Niebla: {'On' if self._fog_visible else 'Off'}"
            self._refresh_fog_overlay()
        elif msg_type == "item_granted":
            item = dict(payload.get("item") or {})
            target_player_id = str(payload.get("target_player_id", "") or "")
            target_character_id = str(item.get("target_character_id", "") or "")
            target_token_id = str(item.get("target_token_id", "") or "")
            if target_token_id:
                role = str(self._party_role or "").strip().lower()
                if (
                    target_player_id == str(self._player_id or "")
                    or role == "dm"
                    or self._find_token_widget(target_token_id) is not None
                ):
                    self._apply_item_to_token(target_token_id, item)
                    self._show_info_popup("Inventario", "La ficha recibió un objeto o botín.")
                return
            if target_character_id and target_character_id in self._room_characters:
                char = dict(self._room_characters.get(target_character_id) or {})
                if target_player_id == str(self._player_id or ""):
                    inv_item = self._coerce_inventory_item(item)
                    sheet_data = dict(char.get("sheet_data") or {})
                    inv_list = list(sheet_data.get("inventory") or [])
                    tier = int(sheet_data.get("tier_mochila", sheet_data.get("inventory_tier", 0)) or 0)
                    slots = InventorySlots(tier=tier, parent_screen=None)
                    slots.on_slot_pressed = lambda *_: None
                    slots.on_slot_click = lambda *_: None
                    for obj in inv_list:
                        if isinstance(obj, dict):
                            slots.add_object(dict(obj))
                    if slots.add_object(inv_item):
                        updated = self._inventory_snapshot_from_slots(slots)
                        self._apply_inventory_update(char, updated, inventory_tier=tier, sync_server=True)
                        if str(inv_item.get("tipo", "")).strip().lower() == "arma":
                            equipment = dict(sheet_data.get("equipment") or sheet_data.get("equipo") or {})
                            equipment["Arma primaria"] = dict(inv_item)
                            sheet_data["equipment"] = equipment
                            sheet_data["equipo"] = equipment
                            char["sheet_data"] = sheet_data
                            self._room_characters[target_character_id] = char
                            self._sync_character_snapshot(char)
                        self._show_info_popup("Inventario", "Has recibido un objeto o botín.")
                    else:
                        self._prompt_inventory_replace(char, inv_item)
                    self._render_players_panel()
            elif target_player_id == str(self._player_id or "") and str(self._party_role or "").strip().lower() == "dm":
                inv_item = self._coerce_inventory_item(item)
                slots = InventorySlots(tier=int(self._dm_inventory_data.get("inventory_tier", 5) or 5), parent_screen=None)
                slots.on_slot_pressed = lambda *_: None
                slots.on_slot_click = lambda *_: None
                for obj in list(self._dm_inventory_data.get("inventory") or []):
                    if isinstance(obj, dict):
                        slots.add_object(dict(obj))
                if slots.add_object(inv_item):
                    self._dm_inventory_data["inventory"] = self._inventory_snapshot_from_slots(slots)
                    self._show_info_popup("Inventario", "Objeto añadido a tu inventario.")
                else:
                    self._show_info_popup("Inventario", "Inventario del DM lleno, el objeto se perdió.")
        elif msg_type == "rules_updated":
            self._room_rules = list(payload.get("rules") or [])
            self._show_info_popup("Reglas", "El DM actualizó las reglas de la partida.")
        elif msg_type == "rule_suggestion_added":
            suggestion = dict(payload.get("suggestion") or {})
            if suggestion:
                self._room_rule_suggestions.append(suggestion)
                if str(self._party_role or "").strip().lower() == "dm":
                    self._show_info_popup("Reglas", "Tienes una nueva sugerencia de regla.")
        elif msg_type == "rule_suggestion_resolved":
            suggestion_id = str(payload.get("suggestion_id", "") or "")
            self._room_rule_suggestions = [s for s in self._room_rule_suggestions if str(s.get("id", "")) != suggestion_id]
            self._room_rules = list(payload.get("rules") or [])
        elif msg_type == "error":
            self._show_info_popup("Red", str(payload.get("message", "Error de conexión.")))

    def _ensure_party_client(self, host, port):
        if (
            self._party_client is not None
            and self._party_host == host
            and self._party_port == int(port)
            and getattr(self._party_client, "_running", False)
            and getattr(self._party_client, "_socket", None) is not None
        ):
            return self._party_client
        self._close_party_client()
        self._party_host = host
        self._party_port = int(port)
        self._party_client = PartyClient(host, int(port), on_message=self._on_party_message, on_status=self._on_party_status)
        self._party_client.connect()
        return self._party_client

    def _open_create_room_popup(self, *_args):
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        use_local = self._prefer_local_server_ui()
        host_input = TextInput(text="127.0.0.1" if use_local else self._party_host, multiline=False, font_name="MonSemiBold")
        port_input = TextInput(text=str(self._party_port), multiline=False, input_filter="int", font_name="MonSemiBold")
        name_input = TextInput(text="DM", multiline=False, font_name="MonSemiBold")
        self._style_session_input(host_input)
        self._style_session_input(port_input)
        self._style_session_input(name_input)
        rows = [("Nombre", name_input)] if use_local else [("Host", host_input), ("Puerto", port_input), ("Nombre", name_input)]
        if use_local:
            info = Label(
                text=f"Usando servidor local en 127.0.0.1:{self._party_port}",
                font_name="MonSemiBold",
                size_hint_y=None,
                height=dp(28),
                halign="left",
                valign="middle",
            )
            info.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            content.add_widget(info)
        for title, widget in rows:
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
                host = "127.0.0.1" if use_local else (host_input.text.strip() or "127.0.0.1")
                port = self._party_port if use_local else int(port_input.text or "8765")
                client = self._ensure_party_client(host, int(port))
                self._set_status_label("Estado: creando sala...")
                client.send({"type": "create_room", "display_name": name_input.text.strip() or "DM"})
                popup.dismiss()
            except Exception as exc:
                self._show_info_popup("Red", f"No se pudo crear la sala.\nAsegúrate de que el servidor esté activo.\n{exc}")

        btn_ok.bind(on_release=_do_create)
        btn_cancel.bind(on_release=popup.dismiss)
        popup.open()

    def _open_join_room_popup(self, *_args):
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        use_local = self._prefer_local_server_ui()
        host_input = TextInput(text="127.0.0.1" if use_local else self._party_host, multiline=False, font_name="MonSemiBold")
        port_input = TextInput(text=str(self._party_port), multiline=False, input_filter="int", font_name="MonSemiBold")
        room_input = TextInput(text="", multiline=False, font_name="MonSemiBold")
        name_input = TextInput(text="Jugador", multiline=False, font_name="MonSemiBold")
        self._style_session_input(host_input)
        self._style_session_input(port_input)
        self._style_session_input(room_input)
        self._style_session_input(name_input)
        rows = [("Sala", room_input), ("Nombre", name_input)] if use_local else [("Host", host_input), ("Puerto", port_input), ("Sala", room_input), ("Nombre", name_input)]
        if use_local:
            info = Label(
                text=f"Usando servidor local en 127.0.0.1:{self._party_port}",
                font_name="MonSemiBold",
                size_hint_y=None,
                height=dp(28),
                halign="left",
                valign="middle",
            )
            info.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            content.add_widget(info)
        for title, widget in rows:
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
                host = "127.0.0.1" if use_local else (host_input.text.strip() or "127.0.0.1")
                port = self._party_port if use_local else int(port_input.text or "8765")
                client = self._ensure_party_client(host, int(port))
                self._set_status_label("Estado: uniéndose...")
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
                self._show_info_popup("Red", f"No se pudo unir a la sala.\nAsegúrate de que el servidor esté activo.\n{exc}")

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
        if not path:
            return ""
        raw = str(path)
        candidate = os.path.abspath(os.path.normpath(raw))
        if os.path.isfile(candidate):
            return candidate
        if os.path.isfile(raw):
            return raw
        resolved = resource_path(raw)
        if resolved and os.path.isfile(resolved):
            return resolved
        return candidate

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

    def _can_control_token(self, token):
        role = str(self._party_role or "").strip().lower()
        if role == "dm":
            return True
        owner = str(getattr(token, "owner_player_id", "") or "").strip()
        return bool(owner and owner == str(self._player_id or "").strip())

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
            system_name = str(payload.get("current_system") or "DungeonCraft").strip() or "DungeonCraft"
            deck_lookup = {}
            subdeck_lookup = {}
            try:
                for entry in list_available_decks(system_name):
                    deck_raw = str(entry.get("deck", "") or "").strip()
                    sub_raw = str(entry.get("subdeck", "") or "").strip()
                    if not deck_raw:
                        continue
                    deck_key = re.sub(r"[^a-z0-9]+", "_", deck_raw.lower()).strip("_")
                    deck_lookup.setdefault(deck_key, deck_raw)
                    if sub_raw:
                        sub_key = re.sub(r"[^a-z0-9]+", "_", sub_raw.lower()).strip("_")
                        subdeck_lookup.setdefault(deck_key, {})
                        subdeck_lookup[deck_key].setdefault(sub_key, sub_raw)
            except Exception:
                deck_lookup = {}
                subdeck_lookup = {}
            for idx, card in enumerate(payload.get("sheet_cards", [])):
                sheet_state = card.get("sheet_state") or {}
                text_inputs = card.get("text_inputs") or []
                level_value = "1"
                if len(text_inputs) > 4 and str(text_inputs[4]).strip():
                    level_value = str(text_inputs[4]).strip()
                combat_attr = ""
                combat_attr_bonus = 0
                if len(text_inputs) > 5:
                    combat_attr = str(text_inputs[5] or "").strip()[:3]
                if len(text_inputs) > 6:
                    combat_attr_bonus = self._safe_int(text_inputs[6], 0)
                ini_value = self._extract_stat_value(sheet_state, "Ini", "ini")
                vel_value = self._extract_stat_value(sheet_state, "Vel", "vel", "velocidad")
                ac_value = self._extract_stat_value(sheet_state, "AC", "ac")
                hp_value = self._extract_stat_value(sheet_state, "HP", "hp")
                if ini_value in (None, "") and len(text_inputs) > 2:
                    ini_value = text_inputs[2]
                if vel_value in (None, "") and len(text_inputs) > 3:
                    vel_value = text_inputs[3]
                if ac_value in (None, "") and len(text_inputs) > 0:
                    ac_value = text_inputs[0]
                if hp_value in (None, "") and len(text_inputs) > 1:
                    hp_value = text_inputs[1]
                stats = {
                    "Ini": self._safe_int(ini_value, 0),
                    "Vel": self._safe_int(vel_value, 0),
                    "AC": self._safe_int(ac_value, 0),
                    "HP": self._safe_int(hp_value, 0),
                }
                if combat_attr:
                    stats[combat_attr] = combat_attr_bonus
                raw_class = str(sheet_state.get("class_value") or "").strip()
                raw_subclass = str(
                    sheet_state.get("subclase")
                    or sheet_state.get("subclass")
                    or sheet_state.get("selected_subclass")
                    or ""
                ).strip()
                class_key = re.sub(r"[^a-z0-9]+", "_", raw_class.lower()).strip("_")
                class_value = deck_lookup.get(class_key, raw_class)
                subclass_value = raw_subclass
                if class_key in subdeck_lookup and raw_subclass:
                    sub_key = re.sub(r"[^a-z0-9]+", "_", raw_subclass.lower()).strip("_")
                    subclass_value = subdeck_lookup.get(class_key, {}).get(sub_key, raw_subclass)
                tokens.append(
                    {
                        "id": f"{fname}:{idx}",
                        "name": str(card.get("card_name") or "Ficha"),
                        "class_value": class_value,
                        "subclass_value": subclass_value,
                        "level": level_value,
                        "image_path": self._to_fs_path(card.get("card_image") or ""),
                        "sheet_state": dict(sheet_state),
                        "text_inputs": list(text_inputs),
                        "source_save": fname,
                        "stats": stats,
                        "combat_attr": combat_attr,
                        "source_system": system_name,
                    }
                )
        return tokens

    def _list_available_characters(self):
        items = []
        base = saves_path()
        if not os.path.isdir(base):
            return items
        for filename in sorted(os.listdir(base), key=lambda item: item.lower()):
            if not filename.lower().endswith(".json") or filename.lower() in ("autosave.json", "ui_prefs.json"):
                continue
            path = os.path.join(base, filename)
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
            except Exception:
                continue
            if not isinstance(data, dict):
                continue
            name = str(data.get("nombre", "") or "").strip()
            if not name:
                continue
            items.append(
                {
                    "path": path,
                    "nombre": name,
                    "clase": str(data.get("clase", data.get("custom_system_name", "")) or "").strip(),
                    "nivel": int(data.get("nivel", 1) or 1),
                    "image_path": self._to_fs_path(data.get("image_path", "") or data.get("portrait", "") or ""),
                    "payload": data,
                }
            )
        return items

    def _find_character_card_image(self, entry):
        if not entry:
            return ""
        cache_key = str(entry.get("path") or entry.get("nombre") or "")
        if cache_key in self._character_card_cache:
            return self._character_card_cache.get(cache_key, "")
        target_name = str(entry.get("nombre") or "").strip().lower()
        target_path = str(entry.get("path") or "").strip()
        if not os.path.isdir(CARD_DECKS_DIR):
            self._character_card_cache[cache_key] = ""
            return ""
        for root, _dirs, files in os.walk(CARD_DECKS_DIR):
            for filename in files:
                if not filename.lower().endswith(".json"):
                    continue
                path = os.path.join(root, filename)
                try:
                    with open(path, "r", encoding="utf-8") as fh:
                        payload = json.load(fh)
                except Exception:
                    continue
                if not isinstance(payload, dict):
                    continue
                card_kind = str(payload.get("card_kind", "")).strip().lower()
                deck_name = str(payload.get("deck", "")).strip().lower()
                if card_kind != "character" and deck_name != "characters":
                    continue
                card_name = str(payload.get("name") or "").strip().lower()
                linked_path = str(payload.get("linked_character_path", "") or "").strip()
                linked_name = str(payload.get("linked_character_name", "") or "").strip().lower()
                if linked_path and target_path and os.path.normpath(linked_path) == os.path.normpath(target_path):
                    image = str(payload.get("ui", {}).get("preview_image") or payload.get("image") or "")
                    image = self._resolve_card_image_path(image, os.path.dirname(path))
                    self._character_card_cache[cache_key] = image
                    return image
                if linked_name and target_name and linked_name == target_name:
                    image = str(payload.get("ui", {}).get("preview_image") or payload.get("image") or "")
                    image = self._resolve_card_image_path(image, os.path.dirname(path))
                    self._character_card_cache[cache_key] = image
                    return image
                if card_name and target_name and card_name == target_name:
                    image = str(payload.get("ui", {}).get("preview_image") or payload.get("image") or "")
                    image = self._resolve_card_image_path(image, os.path.dirname(path))
                    self._character_card_cache[cache_key] = image
                    return image
        self._character_card_cache[cache_key] = ""
        return ""

    def _find_character_card_definition(self, entry):
        if not entry:
            return {}
        cache_key = str(entry.get("path") or entry.get("nombre") or "")
        if cache_key in self._character_card_def_cache:
            return dict(self._character_card_def_cache.get(cache_key) or {})
        target_name = str(entry.get("nombre") or "").strip().lower()
        target_path = str(entry.get("path") or "").strip()
        if not os.path.isdir(CARD_DECKS_DIR):
            self._character_card_def_cache[cache_key] = {}
            return {}
        for root, _dirs, files in os.walk(CARD_DECKS_DIR):
            for filename in files:
                if not filename.lower().endswith(".json"):
                    continue
                path = os.path.join(root, filename)
                try:
                    with open(path, "r", encoding="utf-8") as fh:
                        payload = json.load(fh)
                except Exception:
                    continue
                if not isinstance(payload, dict):
                    continue
                card_kind = str(payload.get("card_kind", "")).strip().lower()
                deck_name = str(payload.get("deck", "")).strip().lower()
                if card_kind != "character" and deck_name != "characters":
                    continue
                card_name = str(payload.get("name") or "").strip().lower()
                linked_path = str(payload.get("linked_character_path", "") or "").strip()
                linked_name = str(payload.get("linked_character_name", "") or "").strip().lower()
                if linked_path and target_path and os.path.normpath(linked_path) == os.path.normpath(target_path):
                    self._character_card_def_cache[cache_key] = payload
                    return dict(payload)
                if linked_name and target_name and linked_name == target_name:
                    self._character_card_def_cache[cache_key] = payload
                    return dict(payload)
                if card_name and target_name and card_name == target_name:
                    self._character_card_def_cache[cache_key] = payload
                    return dict(payload)
        self._character_card_def_cache[cache_key] = {}
        return {}

    def _resolve_card_image_path(self, image, base_dir):
        if not image:
            return ""
        fs_path = self._to_fs_path(image)
        if os.path.isfile(fs_path):
            return fs_path
        if base_dir:
            candidate = os.path.join(base_dir, image)
            if os.path.isfile(candidate):
                return candidate
        candidate = resource_path(image)
        return candidate if candidate and os.path.isfile(candidate) else image

    def _character_card_tooltip(self, payload):
        name = str(payload.get("nombre") or payload.get("name") or "Personaje")
        class_value = str(payload.get("clase") or payload.get("class_value") or payload.get("custom_system_name") or "")
        hp = self._safe_int(payload.get("hp", payload.get("HP", 0)), 0)
        equipment = dict(payload.get("equipment") or payload.get("equipo") or {})
        weapons = []
        for key in ("Arma primaria", "Arma secundaria", "Arma", "arma"):
            item = equipment.get(key)
            if isinstance(item, dict):
                weapons.append(str(item.get("nombre") or item.get("Nombre") or item.get("name") or key))
            elif isinstance(item, str) and item.strip():
                weapons.append(item.strip())
        weapons_text = ", ".join([w for w in weapons if w]) or "Sin armas"
        return f"{name}\n{class_value or 'Sin clase'} | HP {hp}\nArmas: {weapons_text}"

    def _add_token_to_map(self, token_data, broadcast=True, preserve_position=False):
        image_path = token_data.get("image_path", "")
        label = token_data.get("name", "Token")
        cell_px = max(8, int(self.map_config.get("cell_px", 32)))
        size_cells = max(1, int(token_data.get("size_cells", 1) or 1))
        token = BattleToken(
            image_path=image_path,
            label=label,
            size=(cell_px * size_cells, cell_px * size_cells),
            screen=self,
            crop_square=bool(token_data.get("card_crop", False)),
        )
        if preserve_position:
            token.pos = (float(token_data.get("x", 0) or 0), float(token_data.get("y", 0) or 0))
        else:
            center_x = max(dp(12), (self.map_canvas.width - token.width) / 2)
            center_y = max(dp(12), (self.map_canvas.height - token.height) / 2)
            token.pos = (center_x, center_y)
        token.token_id = str(token_data.get("token_id") or f"tk_local_{len(self._session_tokens)+1}")
        token.owner_player_id = str(token_data.get("owner_player_id", self._player_id or ""))
        token.character_id = str(token_data.get("character_id", ""))
        token.size_cells = size_cells
        token.stats = self._coerce_token_stats(token_data)
        team = str(token_data.get("team") or "").strip().lower()
        if team:
            token.stats["team"] = team
        else:
            role = str(self._party_role or "").strip().lower()
            if role == "player" and str(token.owner_player_id or "") == str(self._player_id or ""):
                token.stats["team"] = "blue"
        token.combat_attr = str(token_data.get("combat_attr", "") or "")
        token.subclass = str(token_data.get("subclass", token_data.get("subclass_value", "")) or "").strip()
        self._session_tokens.append(
            {
                "widget": token,
                "token_id": token.token_id,
                "owner_player_id": str(token_data.get("owner_player_id", self._player_id or "")),
                "character_id": str(token_data.get("character_id", "")),
                "name": label,
                "class_value": token_data.get("class_value", ""),
                "subclass": str(token_data.get("subclass", token_data.get("subclass_value", "")) or "").strip(),
                "level": token_data.get("level", "1"),
                "base_level": token_data.get("base_level", token_data.get("level", "1")),
                "level_up_each_round": bool(token_data.get("level_up_each_round", False)),
                "image_path": image_path,
                "card_crop": bool(token_data.get("card_crop", False)),
                "stats": dict(token.stats),
                "combat_attr": str(token_data.get("combat_attr", "") or ""),
                "team": token.stats.get("team", ""),
            }
        )
        self.map_canvas.add_widget(token)
        self._render_header_track()
        if broadcast and self._party_client is not None and self._room_id:
            try:
                self._party_client.send(
                    {
                        "type": "upsert_token",
                        "token_id": token.token_id,
                        "owner_player_id": self._player_id,
                        "name": label,
                        "class_value": token_data.get("class_value", ""),
                        "subclass": str(token_data.get("subclass", token_data.get("subclass_value", "")) or ""),
                        "level": int(token_data.get("level", 1) or 1),
                        "base_level": int(token_data.get("base_level", token_data.get("level", 1)) or 1),
                        "level_up_each_round": bool(token_data.get("level_up_each_round", False)),
                        "image_path": image_path,
                        "x": float(token.x),
                        "y": float(token.y),
                        "size_cells": int(size_cells),
                        "character_id": str(token_data.get("character_id", "")),
                        "combat_attr": str(token_data.get("combat_attr", "") or ""),
                        "stats": dict(token_data.get("stats") or {}),
                        "card_crop": bool(token_data.get("card_crop", False)),
                        "team": token.stats.get("team", ""),
                    }
                )
            except Exception:
                pass

    def _confirm_add_token(self, token_data, list_popup):
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        text = f"Añadir a la mano:\n{token_data.get('name', 'Ficha')}\n{token_data.get('class_value', '')}  Lvl {token_data.get('level', '1')}"
        content.add_widget(Label(text=text, font_name="MonSemiBold"))
        buttons = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        btn_yes = GoldButton(text="Añadir")
        btn_no = GoldButton(text="Cancelar")
        buttons.add_widget(btn_yes)
        buttons.add_widget(btn_no)
        content.add_widget(buttons)
        popup = Popup(title="Carta", content=content, size_hint=(None, None), size=(dp(420), dp(210)))

        def _do_add(*_args):
            card_id = str(token_data.get("id") or token_data.get("token_id") or token_data.get("name") or f"card_{len(self._hand_cards)+1}")
            token_id = f"dm_card_{card_id.replace(':', '_').replace(' ', '_')}"
            self._add_card_to_hand(
                    {
                        "card_id": card_id,
                        "name": str(token_data.get("name", "Ficha")),
                        "class_value": str(token_data.get("class_value", "")),
                        "subclass": str(token_data.get("subclass", token_data.get("subclass_value", "")) or ""),
                        "token_id": token_id,
                        "token_data": {
                            "token_id": token_id,
                            "owner_player_id": str(self._player_id or ""),
                            "name": str(token_data.get("name", "Ficha")),
                            "class_value": str(token_data.get("class_value", "")),
                            "subclass": str(token_data.get("subclass", token_data.get("subclass_value", "")) or ""),
                            "level": int(token_data.get("level", 1) or 1),
                            "image_path": str(token_data.get("image_path", "")),
                            "size_cells": 1,
                            "stats": dict(token_data.get("stats") or {}),
                        "sheet_state": dict(token_data.get("sheet_state") or {}),
                        "text_inputs": list(token_data.get("text_inputs") or []),
                        "combat_attr": str(token_data.get("combat_attr", "") or ""),
                    },
                }
            )
            popup.dismiss()
            list_popup.dismiss()

        btn_yes.bind(on_release=_do_add)
        btn_no.bind(on_release=popup.dismiss)
        popup.open()

    def _open_actor_popup(self, *_args):
        role = str(self._party_role or "").strip().lower()
        if role == "player":
            self._open_character_popup()
        else:
            content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
            btn_create = SessionActionButton(text="Crear token", size_hint_y=None, height=dp(42), variant="teal")
            btn_tokens = SessionActionButton(text="Fichas DM", size_hint_y=None, height=dp(42))
            btn_chars = SessionActionButton(text="Personajes completos", size_hint_y=None, height=dp(42), variant="teal")
            btn_close = SessionActionButton(text="Cerrar", size_hint_y=None, height=dp(40))
            content.add_widget(btn_create)
            content.add_widget(btn_tokens)
            content.add_widget(btn_chars)
            content.add_widget(btn_close)
            popup = Popup(title="Añadir al mapa", content=content, size_hint=(None, None), size=(dp(360), dp(220)))
            btn_create.bind(on_release=lambda *_: (popup.dismiss(), self._open_create_token_popup()))
            btn_tokens.bind(on_release=lambda *_: (popup.dismiss(), self._open_tokens_popup()))
            btn_chars.bind(on_release=lambda *_: (popup.dismiss(), self._open_character_popup(dm_mode=True)))
            btn_close.bind(on_release=popup.dismiss)
            popup.open()

    def _open_character_popup(self, *_args, dm_mode=False):
        if not self._room_id or self._party_client is None:
            self._show_info_popup("Partida", "Primero debes estar conectado a una sala.")
            return
        entries = self._list_available_characters()
        if not entries:
            self._show_info_popup("Personajes", "No hay personajes guardados para cargar.")
            return
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        scroll = ScrollView(size_hint=(1, 1))
        lst = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        lst.bind(minimum_height=lst.setter("height"))
        popup = Popup(title="Tu personaje" if not dm_mode else "Personajes para el DM", content=content, size_hint=(None, None), size=(dp(520), dp(480)))
        for entry in entries:
            row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
            label = f"{entry['nombre']} | {entry['clase'] or 'Sin clase'} | Lvl {entry['nivel']}"
            btn = GoldButton(text=label)
            if dm_mode:
                btn.bind(on_release=lambda _x, e=entry: self._load_dm_character(e, popup))
            else:
                btn.bind(on_release=lambda _x, e=entry: self._load_player_character(e, popup))
            row.add_widget(btn)
            lst.add_widget(row)
        scroll.add_widget(lst)
        btn_close = GoldButton(text="Cerrar", size_hint_y=None, height=dp(40))
        btn_close.bind(on_release=popup.dismiss)
        content.add_widget(scroll)
        content.add_widget(btn_close)
        popup.open()

    def _load_dm_character(self, entry, popup=None):
        payload = dict(entry.get("payload") or {})
        name = str(entry.get("nombre") or payload.get("nombre") or "Personaje").strip() or "Personaje"
        class_value = str(entry.get("clase") or payload.get("clase") or payload.get("custom_system_name") or "").strip()
        level = int(entry.get("nivel", payload.get("nivel", 1)) or 1)
        image_path = str(entry.get("image_path") or "").strip()
        card_image = self._find_character_card_image(entry)
        card_def = self._find_character_card_definition(entry)
        if card_image:
            image_path = card_image
        image_path = self._to_fs_path(image_path)
        source_key = str(entry.get("path") or payload.get("nombre") or name).strip()
        unique_suffix = hashlib.md5(source_key.encode("utf-8", errors="ignore")).hexdigest()[:8]
        character_id = str(payload.get("character_id") or f"dm_char_{unique_suffix}").strip()
        token_id = f"dm_{character_id}"
        token_stats = {
            "AC": self._safe_int(payload.get("ac", payload.get("AC", 0)), 0),
            "HP": self._safe_int(payload.get("hp", payload.get("HP", 0)), 0),
            "Vel": self._safe_int(payload.get("velocidad", payload.get("Vel", 0)), 0),
            "Potencia": self._safe_int(payload.get("potencia", payload.get("competencia", 0)), 0),
        }
        level_up_each_round = bool(card_def.get("level_up_each_round", False))
        try:
            self._party_client.send(
                {
                    "type": "character_sync",
                    "character_id": character_id,
                    "name": name,
                    "class_value": class_value,
                    "level": level,
                    "attributes": dict(payload),
                    "sheet_data": dict(payload),
                    "image_path": image_path,
                }
            )
            self._add_card_to_hand(
                {
                    "card_id": character_id,
                    "name": name,
                    "class_value": class_value,
                    "character_id": character_id,
                    "token_id": token_id,
                    "card_frame": card_image or image_path or "card.png",
                    "tooltip_text": self._character_card_tooltip(payload),
                    "token_data": {
                        "token_id": token_id,
                        "character_id": character_id,
                        "owner_player_id": str(self._player_id or ""),
                        "name": name,
                        "class_value": class_value,
                        "level": level,
                        "base_level": level,
                        "level_up_each_round": level_up_each_round,
                        "image_path": image_path,
                        "card_crop": bool(card_image),
                        "size_cells": 1,
                        "stats": token_stats,
                        "combat_attr": str(payload.get("combat_attr", "") or ""),
                    },
                }
            )
            self._load_character_deck_notice(payload, class_value, level, name, character_id=character_id, owner_player_id=self._player_id)
            self._set_status_label(f"Estado: carta añadida a la mano ({name})")
            if popup is not None:
                popup.dismiss()
        except Exception as exc:
            self._show_info_popup("Partida", f"No se pudo cargar el personaje del DM.\n{exc}")

    def _load_player_character(self, entry, popup=None):
        if str(self._party_role or "").strip().lower() != "player":
            self._show_info_popup("Partida", "Solo los jugadores usan esta opción.")
            return
        payload = dict(entry.get("payload") or {})
        name = str(entry.get("nombre") or payload.get("nombre") or "Personaje").strip() or "Personaje"
        class_value = str(entry.get("clase") or payload.get("clase") or payload.get("custom_system_name") or "").strip()
        level = int(entry.get("nivel", payload.get("nivel", 1)) or 1)
        card_def = self._find_character_card_definition(entry)
        level_up_each_round = bool(card_def.get("level_up_each_round", False))
        request_id = f"rq_{self._player_id or 'player'}_{len(self._pending_character_entries)+1}_{random.randint(1000, 9999)}"
        self._pending_character_entries[request_id] = dict(entry)
        try:
            self._party_client.send(
                {
                    "type": "request_character_load",
                    "request_id": request_id,
                    "display_name": (self._players.get(self._player_id, {}) or {}).get("display_name", "Jugador"),
                    "character_name": name,
                    "class_value": class_value,
                    "level": level,
                    "level_up_each_round": level_up_each_round,
                    "entry": dict(entry),
                }
            )
            self._set_status_label(f"Estado: esperando aprobación del DM para {name}")
            if popup is not None:
                popup.dismiss()
        except Exception as exc:
            self._pending_character_entries.pop(request_id, None)
            self._show_info_popup("Partida", f"No se pudo enviar la solicitud al DM.\n{exc}")

    def _commit_player_character(self, entry, popup=None):
        payload = dict(entry.get("payload") or {})
        name = str(entry.get("nombre") or payload.get("nombre") or "Personaje").strip() or "Personaje"
        class_value = str(entry.get("clase") or payload.get("clase") or payload.get("custom_system_name") or "").strip()
        level = int(entry.get("nivel", payload.get("nivel", 1)) or 1)
        card_def = self._find_character_card_definition(entry)
        level_up_each_round = bool(card_def.get("level_up_each_round", False))
        image_path = str(entry.get("image_path") or "").strip()
        card_image = self._find_character_card_image(entry)
        if card_image:
            image_path = card_image
        image_path = self._to_fs_path(image_path)
        source_key = str(entry.get("path") or payload.get("nombre") or name).strip()
        unique_suffix = hashlib.md5(source_key.encode("utf-8", errors="ignore")).hexdigest()[:8]
        character_id = str(payload.get("character_id") or f"char_{self._player_id or 'player'}_{unique_suffix}").strip()
        token_id = f"player_{self._player_id or 'token'}_{character_id}"
        token_stats = {
            "AC": self._safe_int(payload.get("ac", payload.get("AC", 0)), 0),
            "HP": self._safe_int(payload.get("hp", payload.get("HP", 0)), 0),
            "Vel": self._safe_int(payload.get("velocidad", payload.get("Vel", 0)), 0),
            "Potencia": self._safe_int(payload.get("potencia", payload.get("competencia", 0)), 0),
        }
        try:
            self._party_client.send(
                {
                    "type": "character_sync",
                    "character_id": character_id,
                    "name": name,
                    "class_value": class_value,
                    "level": level,
                    "attributes": dict(payload),
                    "sheet_data": dict(payload),
                    "image_path": image_path,
                }
            )
            self._add_card_to_hand(
                {
                    "card_id": character_id,
                    "name": name,
                    "class_value": class_value,
                    "character_id": character_id,
                    "token_id": token_id,
                    "card_frame": card_image or image_path or "card.png",
                    "tooltip_text": self._character_card_tooltip(payload),
                    "token_data": {
                        "token_id": token_id,
                        "character_id": character_id,
                        "owner_player_id": str(self._player_id or ""),
                        "name": name,
                        "class_value": class_value,
                        "level": level,
                        "base_level": level,
                        "level_up_each_round": level_up_each_round,
                        "image_path": image_path,
                        "card_crop": bool(card_image),
                        "size_cells": 1,
                        "stats": token_stats,
                        "combat_attr": str(payload.get("combat_attr", "") or ""),
                    },
                }
            )
            self._load_character_deck_notice(payload, class_value, level, name, character_id=character_id, owner_player_id=self._player_id)
            self._set_status_label(f"Estado: carta añadida a la mano ({name})")
            if popup is not None:
                popup.dismiss()
        except Exception as exc:
            self._show_info_popup("Partida", f"No se pudo cargar tu personaje.\n{exc}")

    def _open_character_request_popup(self, request):
        request = dict(request or {})
        request_id = str(request.get("request_id", ""))
        if not request_id:
            return
        display_name = str(request.get("display_name") or "Jugador").strip() or "Jugador"
        character_name = str(request.get("character_name") or "Personaje").strip() or "Personaje"
        class_value = str(request.get("class_value") or "").strip()
        level = int(request.get("level", 1) or 1)
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        text = f"{display_name} quiere cargar:\n{character_name}\n{class_value or 'Sin clase'} | Lvl {level}"
        label = Label(text=text, font_name="MonSemiBold", halign="center", valign="middle")
        label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(label)
        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        btn_yes = GoldButton(text="Aprobar")
        btn_no = GoldButton(text="Rechazar")
        row.add_widget(btn_yes)
        row.add_widget(btn_no)
        content.add_widget(row)
        popup = Popup(title="Solicitud de personaje", content=content, size_hint=(None, None), size=(dp(420), dp(220)))

        def _resolve(decision):
            try:
                self._party_client.send(
                    {
                        "type": "resolve_character_load",
                        "request_id": request_id,
                        "decision": decision,
                    }
                )
                self._set_status_label(f"Estado: solicitud {'aprobada' if decision == 'approve' else 'rechazada'}")
            except Exception as exc:
                self._show_info_popup("Partida", f"No se pudo responder la solicitud.\n{exc}")
            finally:
                popup.dismiss()

        btn_yes.bind(on_release=lambda *_: _resolve("approve"))
        btn_no.bind(on_release=lambda *_: _resolve("reject"))
        popup.open()

    def _find_token_widget(self, token_id):
        for entry in self._session_tokens:
            widget = entry.get("widget")
            if widget is not None and getattr(widget, "token_id", "") == token_id:
                return widget
        return None

    def _find_token_entry(self, token_id):
        for entry in self._session_tokens:
            if str(entry.get("token_id", "")) == str(token_id or ""):
                return entry
            widget = entry.get("widget")
            if widget is not None and str(getattr(widget, "token_id", "")) == str(token_id or ""):
                return entry
        return None

    def _remove_token_local(self, token_id):
        entry = self._find_token_entry(token_id)
        if not entry:
            return
        widget = entry.get("widget")
        try:
            if widget is not None and widget.parent is not None:
                widget.parent.remove_widget(widget)
        except Exception:
            pass
        try:
            self._session_tokens.remove(entry)
        except Exception:
            pass
        self._render_players_panel()

    def _on_token_tap(self, token):
        if token is None:
            return
        role = str(self._party_role or "").strip().lower()
        if role != "dm":
            return
        entry = self._find_token_entry(getattr(token, "token_id", ""))
        if not entry:
            return
        name = str(entry.get("name", "Token") or "Token")
        character_id = str(entry.get("character_id", "") or "")
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        label = Label(
            text=f"{name}\n¿Qué quieres hacer?",
            font_name="MonSemiBold",
            halign="center",
            valign="middle",
        )
        label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(label)
        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        btn_remove_token = GoldButton(text="Quitar token")
        btn_close = GoldButton(text="Cerrar")
        row.add_widget(btn_remove_token)
        row.add_widget(btn_close)
        content.add_widget(row)
        btn_remove_character = None
        if character_id:
            btn_remove_character = GoldButton(text="Quitar pj + token", size_hint_y=None, height=dp(40))
            content.add_widget(btn_remove_character)
        popup = Popup(title="Gestionar token", content=content, size_hint=(None, None), size=(dp(420), dp(220 if not character_id else 270)))

        def _remove_token(*_args):
            try:
                self._party_client.send({"type": "remove_token", "token_id": entry.get("token_id", "")})
                self._set_status_label(f"Estado: token eliminado ({name})")
            except Exception as exc:
                self._show_info_popup("Partida", f"No se pudo quitar el token.\n{exc}")
            finally:
                popup.dismiss()

        def _remove_character(*_args):
            try:
                self._party_client.send({"type": "remove_character", "character_id": character_id})
                self._set_status_label(f"Estado: personaje removido ({name})")
            except Exception as exc:
                self._show_info_popup("Partida", f"No se pudo quitar el personaje.\n{exc}")
            finally:
                popup.dismiss()

        btn_remove_token.bind(on_release=_remove_token)
        btn_close.bind(on_release=popup.dismiss)
        if btn_remove_character is not None:
            btn_remove_character.bind(on_release=_remove_character)
        popup.open()

    def _upsert_remote_token(self, token_data):
        token_id = str(token_data.get("token_id", ""))
        existing = self._find_token_widget(token_id)
        if existing is not None:
            existing.owner_player_id = str(token_data.get("owner_player_id", getattr(existing, "owner_player_id", "")))
            existing.character_id = str(token_data.get("character_id", getattr(existing, "character_id", "")))
            existing.combat_attr = str(token_data.get("combat_attr", getattr(existing, "combat_attr", "")))
            existing.subclass = str(token_data.get("subclass", token_data.get("subclass_value", getattr(existing, "subclass", ""))) or "").strip()
            existing.stats = self._coerce_token_stats(token_data)
            existing.pos = (float(token_data.get("x", existing.x)), float(token_data.get("y", existing.y)))
            self._resize_remote_token(token_id, int(token_data.get("size_cells", getattr(existing, "size_cells", 1) or 1)))
            if hasattr(existing, "set_image"):
                existing.set_image(str(token_data.get("image_path", "")) or "", bool(token_data.get("card_crop", False)))
            for entry in self._session_tokens:
                widget = entry.get("widget")
                if widget is existing or str(entry.get("token_id", "")) == token_id:
                    entry["owner_player_id"] = str(token_data.get("owner_player_id", entry.get("owner_player_id", "")))
                    entry["character_id"] = str(token_data.get("character_id", entry.get("character_id", "")))
                    entry["name"] = token_data.get("name", entry.get("name", ""))
                    entry["class_value"] = token_data.get("class_value", entry.get("class_value", ""))
                    entry["subclass"] = str(token_data.get("subclass", token_data.get("subclass_value", entry.get("subclass", ""))) or "").strip()
                    entry["level"] = token_data.get("level", entry.get("level", "1"))
                    entry["stats"] = dict(existing.stats or {})
                    entry["combat_attr"] = str(token_data.get("combat_attr", entry.get("combat_attr", "")) or "")
                    entry["image_path"] = str(token_data.get("image_path", entry.get("image_path", "")) or "")
                    entry["card_crop"] = bool(token_data.get("card_crop", entry.get("card_crop", False)))
                    break
            self._set_card_deployed(token_id=token_id, deployed=True)
            self._render_players_panel()
            return
        self._add_token_to_map(token_data, broadcast=False)
        widget = self._find_token_widget(token_id)
        if widget is not None:
            widget.pos = (float(token_data.get("x", widget.x)), float(token_data.get("y", widget.y)))
        self._set_card_deployed(token_id=token_id, deployed=True)
        self._render_players_panel()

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
        btn_create = GoldButton(text="Crear token", size_hint_y=None, height=dp(42))
        btn_create.bind(on_release=lambda *_: self._open_create_token_popup())
        content.add_widget(btn_create)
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

    def _open_create_token_popup(self):
        if not self._room_id:
            self._show_info_popup("Tokens", "Primero crea o únete a una sala para crear fichas.")
            return
        bg_dir = resource_path(os.path.join("assets", "cards", "background"))
        dice_dir = resource_path(os.path.join("assets", "cards", "elements", "diceinfo"))
        bg_values = ["guerrero1.png"]
        dice_values = ["DiceInfo.png"]
        deck_values = ["General"]
        subdeck_map = {}
        try:
            decks = list_available_decks("DungeonCraft")
            for entry in decks:
                deck_name = str(entry.get("deck", "") or "").strip()
                subdeck_name = str(entry.get("subdeck", "") or "").strip()
                if not deck_name:
                    continue
                subdeck_map.setdefault(deck_name, set())
                if subdeck_name:
                    subdeck_map[deck_name].add(subdeck_name)
            if subdeck_map:
                deck_values = sorted(subdeck_map.keys(), key=lambda item: item.lower())
                for key in list(subdeck_map.keys()):
                    subdeck_map[key] = sorted(subdeck_map[key], key=lambda item: item.lower())
        except Exception:
            deck_values = ["General"]
            subdeck_map = {"General": []}
        if os.path.isdir(bg_dir):
            bg_values = sorted([f for f in os.listdir(bg_dir) if f.lower().endswith(".png")]) or bg_values
        if os.path.isdir(dice_dir):
            dice_values = sorted([f for f in os.listdir(dice_dir) if f.lower().endswith(".png")]) or dice_values
        container = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(4), size_hint_y=None)
        content.bind(minimum_height=content.setter("height"))

        def _label(text_value):
            lbl = Label(
                text=text_value,
                font_name="MonSemiBold",
                size_hint_y=None,
                height=dp(24),
                halign="left",
                valign="middle",
            )
            lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            return lbl
        name_input = TextInput(text="", hint_text="Nombre", multiline=False, font_name="MonSemiBold", size_hint_y=None, height=dp(38))
        self._style_session_input(name_input)
        class_spinner = Spinner(text=dice_values[0], values=dice_values, size_hint_y=None, height=dp(38))
        self._style_session_spinner(class_spinner)
        bg_spinner = Spinner(text=bg_values[0], values=bg_values, size_hint_y=None, height=dp(38))
        self._style_session_spinner(bg_spinner)
        content.add_widget(_label("Nombre"))
        content.add_widget(name_input)
        content.add_widget(_label("Clase (deck)"))
        class_spinner_text = Spinner(text=deck_values[0], values=deck_values, size_hint_y=None, height=dp(38))
        self._style_session_spinner(class_spinner_text)
        content.add_widget(class_spinner_text)
        content.add_widget(_label("Subclase (subdeck)"))
        subdeck_values = ["Sin subclase"]
        if deck_values:
            subdeck_values = ["Sin subclase"] + list(subdeck_map.get(deck_values[0], []))
        subclass_spinner = Spinner(text=subdeck_values[0], values=subdeck_values, size_hint_y=None, height=dp(38))
        self._style_session_spinner(subclass_spinner)
        content.add_widget(subclass_spinner)
        level_input = TextInput(text="", hint_text="Nivel", multiline=False, font_name="MonSemiBold", input_filter="int", size_hint_y=None, height=dp(36))
        self._style_session_input(level_input)
        content.add_widget(_label("Nivel"))
        content.add_widget(level_input)
        content.add_widget(_label("Clase (icono)"))
        content.add_widget(class_spinner)
        content.add_widget(_label("Imagen carta / icono"))
        content.add_widget(bg_spinner)
        attr_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        attr_inputs = {}
        for key in ("Fue", "Des", "Con", "Int", "Sab", "Car"):
            inp = TextInput(text="", hint_text=key, multiline=False, font_name="MonSemiBold", input_filter="int", size_hint_y=None, height=dp(36))
            self._style_session_input(inp)
            attr_inputs[key] = inp
            attr_row.add_widget(inp)
        content.add_widget(_label("Atributos"))
        content.add_widget(attr_row)
        stat_box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        stat_box.bind(minimum_height=stat_box.setter("height"))
        hp_input = TextInput(text="", hint_text="HP", multiline=False, font_name="MonSemiBold", input_filter="int", size_hint_y=None, height=dp(36))
        ac_input = TextInput(text="", hint_text="AC", multiline=False, font_name="MonSemiBold", input_filter="int", size_hint_y=None, height=dp(36))
        ini_input = TextInput(text="", hint_text="Ini", multiline=False, font_name="MonSemiBold", input_filter="int", size_hint_y=None, height=dp(36))
        vel_input = TextInput(text="", hint_text="Vel", multiline=False, font_name="MonSemiBold", input_filter="int", size_hint_y=None, height=dp(36))
        for inp in (hp_input, ac_input, ini_input, vel_input):
            self._style_session_input(inp)
            stat_box.add_widget(inp)
        content.add_widget(_label("HP / AC / Ini / Vel"))
        content.add_widget(stat_box)
        combat_input = TextInput(text="", hint_text="Atributo combate (ej. Fue)", multiline=False, font_name="MonSemiBold", size_hint_y=None, height=dp(38))
        self._style_session_input(combat_input)
        content.add_widget(_label("Atributo de combate"))
        content.add_widget(combat_input)
        armas_list, _grim, _props = self._load_inventory_reference_data()
        weapon_values = ["Sin arma"] + [str(a) for a in armas_list if str(a or "").strip()]
        weapon_filter = TextInput(text="", hint_text="Filtrar arma", multiline=False, font_name="MonSemiBold", size_hint_y=None, height=dp(36))
        self._style_session_input(weapon_filter)
        weapon_spinner = Spinner(text=weapon_values[0], values=weapon_values, size_hint_y=None, height=dp(38))
        self._style_session_spinner(weapon_spinner)
        content.add_widget(_label("Arma equipada"))
        content.add_widget(weapon_filter)
        content.add_widget(weapon_spinner)
        buttons = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        btn_ok = GoldButton(text="Crear")
        btn_cancel = GoldButton(text="Cancelar")
        buttons.add_widget(btn_ok)
        buttons.add_widget(btn_cancel)
        content.add_widget(buttons)
        scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        scroll.add_widget(content)
        container.add_widget(scroll)
        popup = Popup(title="Crear token/NPC", content=container, size_hint=(None, None), size=(dp(520), dp(620)))

        def _sync_subdecks(*_args):
            deck_name = str(class_spinner_text.text or "").strip()
            options = ["Sin subclase"] + list(subdeck_map.get(deck_name, []))
            subclass_spinner.values = options
            if subclass_spinner.text not in options:
                subclass_spinner.text = options[0]

        class_spinner_text.bind(text=_sync_subdecks)
        def _filter_weapons(*_args):
            query = str(weapon_filter.text or "").strip().lower()
            if not query:
                weapon_spinner.values = weapon_values
            else:
                weapon_spinner.values = ["Sin arma"] + [w for w in weapon_values[1:] if query in w.lower()]
            if weapon_spinner.text not in weapon_spinner.values:
                weapon_spinner.text = weapon_spinner.values[0] if weapon_spinner.values else "Sin arma"

        weapon_filter.bind(text=_filter_weapons)

        def _confirm(*_args):
            name = str(name_input.text or "Token").strip() or "Token"
            class_value = str(class_spinner_text.text or "").strip()
            subclass_value = str(subclass_spinner.text or "").strip()
            if subclass_value.lower() == "sin subclase":
                subclass_value = ""
            level_value = self._safe_int(level_input.text, 1)
            bg_path = os.path.join(bg_dir, bg_spinner.text) if os.path.isdir(bg_dir) else bg_spinner.text
            dice_icon = os.path.join(dice_dir, class_spinner.text) if os.path.isdir(dice_dir) else class_spinner.text
            stats = {
                "HP": self._safe_int(hp_input.text, 0),
                "AC": self._safe_int(ac_input.text, 0),
                "Ini": self._safe_int(ini_input.text, 0),
                "Vel": self._safe_int(vel_input.text, 0),
            }
            for key, inp in attr_inputs.items():
                stats[key] = self._safe_int(inp.text, 0)
            weapon_name = str(weapon_spinner.text or "").strip()
            if weapon_name and weapon_name.lower() != "sin arma":
                damage_val = self._lookup_weapon_damage_by_name(weapon_name) or ""
                weapon_item = {"nombre": weapon_name, "tipo": "arma", "daño": damage_val}
                stats["weapon_name"] = weapon_name
                stats["weapon_damage"] = str(damage_val or "")
                stats["weapon_equipped"] = dict(weapon_item)
                equipment = dict(stats.get("equipment") or {})
                equipment["Arma primaria"] = dict(weapon_item)
                stats["equipment"] = equipment
            token_id = f"dm_custom_{len(self._hand_cards)+1}_{random.randint(1000, 9999)}"
            self._add_card_to_hand(
                {
                    "card_id": token_id,
                    "name": name,
                    "class_value": class_value,
                    "subclass": subclass_value,
                    "token_id": token_id,
                    "card_kind": "token",
                    "card_frame": bg_path if os.path.exists(bg_path) else "card.png",
                    "token_class_icon": dice_icon,
                    "token_data": {
                        "token_id": token_id,
                        "owner_player_id": str(self._player_id or ""),
                        "name": name,
                        "class_value": class_value,
                        "subclass": subclass_value,
                        "level": max(1, int(level_value or 1)),
                        "image_path": bg_path if os.path.exists(bg_path) else "",
                        "size_cells": 1,
                        "stats": stats,
                        "combat_attr": str(combat_input.text or "").strip(),
                    },
                }
            )
            popup.dismiss()

        btn_ok.bind(on_release=_confirm)
        btn_cancel.bind(on_release=popup.dismiss)
        popup.open()

    def _render_empty_canvas(self):
        self.map_canvas.clear_widgets()
        self._session_tokens = []
        self.map_canvas.size = (dp(320), dp(240))
        self.map_canvas.canvas.after.clear()
        self.map_canvas.canvas.before.clear()
        with self.map_canvas.canvas.before:
            Color(0.22, 0.16, 0.18, 0.96)
            self._empty_canvas_fill = Rectangle(pos=self.map_canvas.pos, size=self.map_canvas.size)
            Color(0.92, 0.76, 0.66, 0.06)
            self._empty_canvas_glow = Rectangle(pos=self.map_canvas.pos, size=self.map_canvas.size)
        self.map_canvas.bind(
            pos=lambda *_: self._sync_empty_canvas_skin(),
            size=lambda *_: self._sync_empty_canvas_skin(),
        )
        self.map_name_label.text = "Sin mapa cargado"
        self._sync_empty_canvas_skin()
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
        if not self._can_control_token(token):
            return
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
        origin_x, origin_y = getattr(token, "_drag_origin", (token.x, token.y))
        origin_col = min(max(round((float(origin_x) - padding) / step), 0), max(0, cols - 1))
        origin_row = min(max(round((float(origin_y) - padding) / step), 0), max(0, rows - 1))
        moved_cells = max(abs(col - origin_col), abs(row_from_bottom - origin_row))
        active_entry = self._get_active_combat_entry()
        active_actor_id = str(active_entry.get("actor_id", "") or "")
        if self._movement_limit_enabled and bool((self._combat_state or {}).get("active")) and bool((self._combat_state or {}).get("ready")):
            if str(getattr(token, "token_id", "") or "") != active_actor_id:
                token.pos = (padding + origin_col * step, padding + origin_row * step)
                self._show_info_popup("Movimiento", "Solo la ficha activa puede moverse durante su turno.")
                return
            remaining = int(self._movement_remaining.get(active_actor_id, self._get_actor_speed(active_entry)) or 0)
            if moved_cells > remaining:
                token.pos = (padding + origin_col * step, padding + origin_row * step)
                self._show_info_popup("Movimiento", f"Movimiento excedido. Restante: {remaining} casillas.")
                return
            self._movement_remaining[active_actor_id] = max(0, remaining - moved_cells)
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
        self._last_map_payload = dict(payload or {})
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
                cell = SessionCell(size_hint=(None, None), size=(cell_px, cell_px), pos=(x, y), screen=self, grid_col=c, grid_row=(rows - 1 - r))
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

    def _show_room_code_popup(self, room_id):
        room_id = str(room_id or "").strip().upper()
        if not room_id:
            return
        content = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))
        title = Label(
            text="Sala creada",
            font_name="MonBold",
            size_hint_y=None,
            height=dp(32),
            halign="center",
            valign="middle",
        )
        title.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(title)
        code = Label(
            text=room_id,
            font_name="MonBold",
            font_size=sp(22),
            size_hint_y=None,
            height=dp(42),
            halign="center",
            valign="middle",
        )
        code.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(code)
        hint = Label(
            text="Comparte este código para que otros jugadores se unan.",
            font_name="MonSemiBold",
            size_hint_y=None,
            height=dp(40),
            halign="center",
            valign="middle",
        )
        hint.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(hint)
        feedback = Label(
            text="",
            font_name="MonSemiBold",
            size_hint_y=None,
            height=dp(24),
            halign="center",
            valign="middle",
        )
        feedback.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(feedback)
        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        btn_copy = GoldButton(text="Copiar código")
        btn = GoldButton(text="Cerrar")
        row.add_widget(btn_copy)
        row.add_widget(btn)
        content.add_widget(row)
        popup = Popup(title="Código de sala", content=content, size_hint=(None, None), size=(dp(420), dp(240)))
        def _copy_code(*_args):
            try:
                from kivy.core.clipboard import Clipboard
                Clipboard.copy(room_id)
                feedback.text = "Código copiado al portapapeles."
            except Exception:
                feedback.text = "No se pudo copiar el código."
        btn_copy.bind(on_release=_copy_code)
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
            size=(dp(230), dp(352)),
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
            height=dp(132),
            padding=dp(0),
        )
        result_grid = GridLayout(cols=1, spacing=dp(6), padding=dp(8), size_hint=(1, 1))
        result_label = Label(
            text="-",
            font_name="MonBold",
            font_size=sp(22),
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
                if self._party_client is not None and self._room_id:
                    try:
                        self._party_client.send(
                            {
                                "type": "load_map",
                                "map_data": payload,
                                "fog_enabled": bool(self._fog_visible),
                            }
                        )
                        self._set_status_label("Estado: mapa compartido")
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
