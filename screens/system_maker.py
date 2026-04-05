import ast
import copy
import json
import math
import os
import re
import uuid
try:
    from tkinter import Tk
    from tkinter.filedialog import askopenfilename
except Exception:
    Tk = None
    askopenfilename = None

from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, RoundedRectangle, Line
from kivy.metrics import dp, sp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.dropdown import DropDown
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from widgets.visual_widgets import GoldButton, RoundedButton, RoundedTextInput, StyledPopup
from characterworkbench.ui.components import InventorySlotButton
from characterworkbench.ui.utils import resource_path
from widgets.inventory_sprites import map_icon
from . import system_maker_backup_20260326 as _b

rgba_to_hex = _b.rgba_to_hex
hex_to_rgba = _b.hex_to_rgba
FixedScrollView = _b.FixedScrollView
HSVColorEditor = _b.HSVColorEditor
SheetPreview = _b.SheetPreview
StyledPreviewInput = _b.StyledPreviewInput
SystemTextWidget = _b.SystemTextWidget
SystemFieldWidget = _b.SystemFieldWidget
RuntimePreviewController = _b.RuntimePreviewController
DESIGN_W = _b.DESIGN_W
DESIGN_H = _b.DESIGN_H
Popup = StyledPopup
SYSTEM_LOGIC_ENABLED = True


def _normalize_bg_image_path(path):
    raw = str(path or "").strip()
    if not raw:
        return ""
    candidates = [raw]
    if not os.path.isabs(raw):
        candidates.append(os.path.abspath(raw))
    for candidate in candidates:
        if candidate and os.path.exists(candidate):
            return os.path.abspath(candidate).replace("\\", "/")
    return ""


def _sheetpreview_set_bg_color(self, rgba):
    self.bg_rgba = rgba
    image_path = getattr(self, "_bg_image_path", "")
    if image_path:
        self.bg.source = image_path
        self.bg_color_instr.rgba = (1, 1, 1, 1)
    else:
        self.bg.source = ""
        self.bg_color_instr.rgba = rgba


def _sheetpreview_set_bg_image(self, path):
    self._bg_image_path = _normalize_bg_image_path(path)
    _sheetpreview_set_bg_color(self, getattr(self, "bg_rgba", (0.18, 0.19, 0.24, 1)))
    self.canvas.ask_update()


SheetPreview.set_bg_color = _sheetpreview_set_bg_color
SheetPreview.set_bg_image = _sheetpreview_set_bg_image

if not any(key == "inventory" for key, _label in _b.CONTENT_TYPES):
    _b.CONTENT_TYPES.append(("inventory", "Inventario"))
if not any(key == "equipment" for key, _label in _b.CONTENT_TYPES):
    _b.CONTENT_TYPES.append(("equipment", "Equipo"))


def _parse_icon_map(raw_value):
    if isinstance(raw_value, dict):
        return {str(k).strip().lower(): str(v).strip() for k, v in raw_value.items() if str(k).strip() and str(v).strip()}
    text = str(raw_value or "").strip()
    if not text:
        return {}
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return {str(k).strip().lower(): str(v).strip() for k, v in data.items() if str(k).strip() and str(v).strip()}
    except Exception:
        return {}
    return {}


def _parse_option_dict(raw_value):
    if isinstance(raw_value, dict):
        return {str(k).strip(): str(v).strip() for k, v in raw_value.items() if str(k).strip()}
    text = str(raw_value or "").strip()
    if not text:
        return {}
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return {str(k).strip(): str(v).strip() for k, v in data.items() if str(k).strip()}
    except Exception:
        pass
    cleaned = text.strip()
    if cleaned.startswith("{") and cleaned.endswith("}"):
        cleaned = cleaned[1:-1]
    result = {}
    for part in [chunk.strip() for chunk in cleaned.replace("\n", ",").split(",")]:
        if not part:
            continue
        if ":" in part:
            key, value = part.split(":", 1)
            key = str(key).strip().strip("'\"")
            value = str(value).strip().strip("'\"")
            if key:
                result[key] = value
        else:
            key = str(part).strip().strip("'\"")
            if key:
                result[key] = key
    return result


def _parse_logic_dictionary(raw_value):
    if isinstance(raw_value, dict):
        parsed = {}
        for key, value in raw_value.items():
            key_text = str(key).strip()
            if key_text:
                parsed[key_text] = value
        return parsed
    text = str(raw_value or "").strip()
    if not text:
        return {}
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            parsed = {}
            for key, value in data.items():
                key_text = str(key).strip()
                if key_text:
                    parsed[key_text] = value
            return parsed
    except Exception:
        pass
    cleaned = text.strip()
    if cleaned.startswith("{") and cleaned.endswith("}"):
        cleaned = cleaned[1:-1]
    result = {}
    for part in [chunk.strip() for chunk in cleaned.replace("\n", ",").split(",")]:
        if not part or ":" not in part:
            continue
        key, value = part.split(":", 1)
        key = str(key).strip().strip("'\"")
        value = str(value).strip().strip("'\"")
        if not key:
            continue
        lowered = value.lower()
        if lowered in {"true", "false"}:
            result[key] = lowered == "true"
            continue
        try:
            result[key] = float(value) if "." in value else int(value)
            continue
        except Exception:
            result[key] = value
    return result


def _resolve_inventory_icon(source_text):
    source_text = str(source_text or "").strip()
    if not source_text:
        return ""
    if os.path.isabs(source_text) and os.path.exists(source_text):
        return source_text
    project_candidate = os.path.abspath(source_text)
    if os.path.exists(project_candidate):
        return project_candidate
    resolved = resource_path(source_text)
    if resolved and os.path.exists(resolved):
        return resolved
    return ""


class SystemColorButton(Button):
    def __init__(self, fill_rgba=(0.28, 0.18, 0.16, 0.96), text_rgba=(0.98, 0.94, 0.88, 1), **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.color = text_rgba
        self.font_name = kwargs.get("font_name", "MonSemiBold")
        self._fill_rgba = fill_rgba
        with self.canvas.before:
            self._shadow_color = Color(0, 0, 0, 0.18)
            self._shadow = RoundedRectangle(radius=[dp(10)])
            self._fill_color = Color(*fill_rgba)
            self._fill = RoundedRectangle(radius=[dp(10)])
            self._glow_color = Color(1.0, 0.94, 0.84, 0.05)
            self._glow = RoundedRectangle(radius=[dp(8)])
        with self.canvas.after:
            self._border_color = Color(0.95, 0.80, 0.70, 0.18)
            self._border = Line(rounded_rectangle=(0, 0, 0, 0, dp(10)), width=1.0)
        self.bind(pos=self._update_skin, size=self._update_skin, state=self._update_skin)
        self._update_skin()

    def set_fill_color(self, rgba):
        self._fill_rgba = tuple(rgba)
        self._update_skin()

    def _update_skin(self, *_):
        x, y = self.pos
        w, h = self.size
        pressed = getattr(self, "state", "normal") == "down"
        base = self._fill_rgba
        pressed_fill = tuple(max(0, c * 0.82) if idx < 3 else c for idx, c in enumerate(base))
        self._shadow.pos = (x, y - dp(2))
        self._shadow.size = (w, h + dp(2))
        self._fill.pos = (x, y)
        self._fill.size = (w, h)
        self._fill_color.rgba = pressed_fill if pressed else base
        self._glow.pos = (x + dp(3), y + h * 0.52)
        self._glow.size = (max(0, w - dp(6)), max(0, h * 0.22))
        self._border.rounded_rectangle = (x, y, w, h, dp(10))


class SystemInventorySlotButton(InventorySlotButton):
    def __init__(self, owner_panel, slot_height=40, **kwargs):
        self.owner_panel = owner_panel
        super().__init__(**kwargs)
        self.height = dp(max(28, slot_height))
        self.bind(slot_data=self._sync_rarity_glow)
        self._sync_name_visibility()
        self._sync_rarity_glow()

    def _sync_name_visibility(self):
        show_names = bool(getattr(self.owner_panel, "effective_show_names", getattr(self.owner_panel, "show_names", True)))
        self.label.opacity = 1 if show_names else 0
        self.label.size_hint_x = 1 if show_names else 0
        if not show_names:
            self.label.text = ""

    def _sync_text(self, *_):
        show_names = bool(getattr(self.owner_panel, "effective_show_names", getattr(self.owner_panel, "show_names", True)))
        self.label.text = (self.text or "") if show_names else ""

    def _sync_rarity_glow(self, *_):
        data = self.slot_data or {}
        target_enabled = bool(getattr(self.owner_panel, "quality_glow_enabled", False))
        target_value = str(getattr(self.owner_panel, "quality_glow_value", "") or "").strip().lower()
        current_rarity = str(data.get("rareza", "") or "").strip().lower()
        is_glow = target_enabled and target_value and current_rarity == target_value
        if is_glow:
            self.border_color.rgba = (0.96, 0.82, 0.28, 0.95)
            self.glow_color.rgba = (1.0, 0.86, 0.24, 0.28)
        else:
            self.border_color.rgba = self._slot_border
            self.glow_color.rgba = self._slot_glow

    def _sync_icon(self, *_):
        show_icons = bool(getattr(self.owner_panel, "effective_show_icons", getattr(self.owner_panel, "show_icons", True)))
        data = self.slot_data or {}
        if not show_icons:
            self.icon.opacity = 0
            self.icon.width = 0
            return
        self.icon.opacity = 1
        self.icon.width = dp(26)
        custom_map = getattr(self.owner_panel, "custom_icon_map", {}) or {}
        item_name = str(data.get("nombre", "") or "").strip().lower()
        item_type = str(data.get("tipo", "objeto") or "objeto").strip().lower()
        custom_source = custom_map.get(item_name) or custom_map.get(item_type)
        if custom_source:
            resolved = _resolve_inventory_icon(custom_source)
            if resolved:
                self.icon.source = resolved
                return
        if item_type == "bundle":
            self.icon.source = resource_path(os.path.join("assets", "images", "bundle_inventory.png"))
        else:
            self.icon.source = resource_path(map_icon(item_type))


class SystemInventoryGrid(BoxLayout):
    def __init__(self, owner_panel, slot_limit=12, **kwargs):
        super().__init__(orientation="vertical", spacing=dp(6), padding=dp(4), **kwargs)
        self.owner_panel = owner_panel
        self.size_hint_y = 1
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
        self.grid = GridLayout(cols=max(1, int(getattr(self.owner_panel, "columns", 2) or 2)), spacing=dp(6), size_hint_y=None, padding=dp(4))
        self.grid.bind(minimum_height=self.grid.setter("height"))
        self.scroll.add_widget(self.grid)
        self.set_slot_limit(slot_limit)

    def _update_bg(self, *_):
        x, y = self.pos
        w, h = self.size
        self.shadow_rect.pos = (x, y - dp(2))
        self.shadow_rect.size = (w, h + dp(2))
        self.bg_rect.pos = (x, y)
        self.bg_rect.size = (w, h)
        self.inner_glow_rect.pos = (x + dp(3), y + dp(3))
        self.inner_glow_rect.size = (max(0, w - dp(6)), max(0, h - dp(6)))
        self.border_line.rounded_rectangle = (x, y, w, h, dp(12))

    def set_slot_limit(self, slot_limit, source_items=None):
        if source_items is None:
            current_items = []
            for btn in reversed(list(self.grid.children)):
                data = getattr(btn, "slot_data", None)
                txt = str(getattr(btn, "text", "") or "").strip()
                if data and txt:
                    current_items.append(dict(data))
        else:
            current_items = [dict(item) for item in list(source_items or []) if isinstance(item, dict)]
        self.grid.clear_widgets()
        self.grid.cols = max(1, int(getattr(self.owner_panel, "columns", 2) or 2))
        self.owner_panel.slots_data = []
        for _ in range(max(1, int(slot_limit or 1))):
            btn = SystemInventorySlotButton(self.owner_panel, slot_height=getattr(self.owner_panel, "slot_height", 40))
            btn.bind(on_release=lambda inst: self.owner_panel.on_slot_pressed(inst))
            self.grid.add_widget(btn)
            self.owner_panel.slots_data.append(None)
        for index, item in enumerate(current_items[: max(1, int(slot_limit or 1))]):
            btn = list(reversed(self.grid.children))[index]
            btn.slot_data = item
            qty = int(item.get("cantidad", 1) or 1)
            btn.text = f"{item.get('nombre', 'Objeto')} x{_format_compact_value(qty)}"
        self.owner_panel._sync_items_to_field()

    def first_empty_slot(self):
        for btn in reversed(list(self.grid.children)):
            if not str(btn.text or "").strip():
                return btn
        return None

    def add_object(self, obj):
        incoming = dict(obj or {})
        qty = max(1, int(incoming.get("cantidad", 1) or 1))
        key = (
            str(incoming.get("nombre", "")).strip().lower(),
            str(incoming.get("tipo", "objeto")).strip().lower(),
        )
        for btn in self.grid.children:
            data = getattr(btn, "slot_data", None)
            if not isinstance(data, dict):
                continue
            btn_key = (
                str(data.get("nombre", "")).strip().lower(),
                str(data.get("tipo", "objeto")).strip().lower(),
            )
            if btn_key == key:
                current = int(data.get("cantidad", 1) or 1)
                data["cantidad"] = current + qty
                btn.text = f"{data.get('nombre', 'Objeto')} x{_format_compact_value(data['cantidad'])}"
                btn.slot_data = data
                self.owner_panel._sync_items_to_field()
                return True
        empty = self.first_empty_slot()
        if not empty:
            return False
        incoming["cantidad"] = qty
        empty.slot_data = incoming
        empty.text = f"{incoming.get('nombre', 'Objeto')} x{_format_compact_value(qty)}"
        self.owner_panel._sync_items_to_field()
        return True

    def remove_slot(self, slot_button):
        slot_button.text = ""
        slot_button.slot_data = None
        self.owner_panel._sync_items_to_field()
        self.owner_panel._refresh_dynamic_slots()


class SystemInventoryPanel(BoxLayout):
    def __init__(self, field_data, owner=None, runtime=False, bundle_mode=False, **kwargs):
        super().__init__(orientation="vertical", spacing=dp(6), padding=dp(6), **kwargs)
        self.field_data = field_data
        self.owner = owner
        self.runtime = runtime
        self.bundle_mode = bundle_mode
        self.show_icons = bool(field_data.get("inventory_show_icons", True))
        self.show_names = bool(field_data.get("inventory_show_names", True))
        self.effective_show_icons = self.show_icons
        self.effective_show_names = self.show_names
        self.columns = max(1, int(field_data.get("inventory_columns", 2) or 2))
        self.slot_height = max(28, int(field_data.get("inventory_slot_height", 40) or 40))
        self.base_slot_limit = max(1, int(field_data.get("inventory_slot_limit", 12) or 12))
        self.use_bundle = bool(field_data.get("inventory_use_bundle", False))
        self.bundle_tiers = max(0, int(field_data.get("inventory_bundle_tiers", 0) or 0))
        self.bundle_slots_per_tier = max(0, int(field_data.get("inventory_bundle_slots_per_tier", 0) or 0))
        self.current_bundle_tier = max(0, min(self.bundle_tiers, int(field_data.get("inventory_bundle_current_tier", 0) or 0)))
        self.use_weight = bool(field_data.get("inventory_use_weight", False))
        self.weight_limit = max(0.0, float(field_data.get("inventory_weight_limit", 0) or 0))
        self.bundle_weight_per_tier = max(0.0, float(field_data.get("inventory_bundle_weight_per_tier", 0) or 0))
        self.custom_icon_map = _parse_icon_map(field_data.get("inventory_icon_map", {})) if str(field_data.get("inventory_icon_mode", "default")) == "custom" else {}
        self.use_quality = bool(field_data.get("inventory_use_quality", True))
        self.use_type = bool(field_data.get("inventory_use_type", True))
        self.use_set = bool(field_data.get("inventory_use_set", True))
        self.use_quantity = bool(field_data.get("inventory_use_quantity", True))
        self.quality_options = self._build_option_list(
            default_values=["comun", "raro", "epico", "legendario"],
            mode=field_data.get("inventory_quality_mode", "default"),
            raw_dict=field_data.get("inventory_quality_dict", {}),
        )
        self.type_options = self._build_option_list(
            default_values=["Objeto", "Arma", "Grimorio", "Casco", "Pechera", "Leggins", "Botas", "Brazalete", "Collar", "Pulsera", "Pendientes"],
            mode=field_data.get("inventory_type_mode", "default"),
            raw_dict=field_data.get("inventory_type_dict", {}),
        )
        self.set_options = self._build_option_list(
            default_values=["Ninguno"],
            mode=field_data.get("inventory_set_mode", "default"),
            raw_dict=field_data.get("inventory_set_dict", {}),
        )
        self.quality_glow_enabled = bool(field_data.get("inventory_quality_glow_enabled", False))
        self.quality_glow_value = str(field_data.get("inventory_quality_glow_value", "") or "").strip() or (self.quality_options[-1] if self.quality_options else "")
        self.items_key = "bundle_items" if bundle_mode else "inventory_items"
        self.slots_data = []
        self.size_hint = (None, None)
        self._build()

    def _build_option_list(self, default_values, mode, raw_dict):
        if str(mode or "default") == "custom":
            parsed = _parse_option_dict(raw_dict)
            values = list(parsed.keys()) if parsed else []
            return values or list(default_values)
        return list(default_values)

    def _bind_choice_popup(self, button, values, title_text):
        values = list(values or [])
        if not values:
            return
        dropdown = DropDown(auto_width=False, max_height=dp(120))

        def _populate():
            dropdown.clear_widgets()
            dropdown.width = max(button.width, dp(180))
            for option in values:
                item = RoundedButton(text=str(option), size_hint_y=None, height=dp(36))
                item.bind(on_release=lambda _btn, opt=option: dropdown.select(str(opt)))
                dropdown.add_widget(item)

        def _open(*_args):
            _populate()
            dropdown.open(button)

        dropdown.bind(on_select=lambda _dd, value: setattr(button, "text", str(value)))
        button.bind(on_release=_open)

    def _computed_slot_limit(self):
        extra = self.current_bundle_tier * self.bundle_slots_per_tier if self.use_bundle else 0
        return max(1, self.base_slot_limit + extra)

    def _computed_weight_limit(self):
        extra = self.current_bundle_tier * self.bundle_weight_per_tier if self.use_bundle else 0.0
        return max(0.0, self.weight_limit + extra)

    def _current_weight(self):
        total = 0.0
        for item in list(self.field_data.get(self.items_key, []) or []):
            try:
                weight = float(item.get("peso", 0) or 0)
            except Exception:
                weight = 0.0
            try:
                qty = max(1, int(item.get("cantidad", 1) or 1))
            except Exception:
                qty = 1
            total += weight * qty
        return total

    def _can_fit_item(self, item_data):
        if not self.use_weight:
            return True
        try:
            weight = float(item_data.get("peso", 0) or 0)
        except Exception:
            weight = 0.0
        try:
            qty = max(1, int(item_data.get("cantidad", 1) or 1))
        except Exception:
            qty = 1
        next_total = self._current_weight() + (weight * qty)
        limit = self._computed_weight_limit()
        return limit <= 0 or next_total <= limit + 1e-9

    def _refresh_dynamic_slots(self):
        if not hasattr(self, "slot_grid"):
            return
        if self.use_weight:
            current_items = len(list(self.field_data.get(self.items_key, []) or []))
            slot_limit = max(self.base_slot_limit, current_items + 6, 12)
        else:
            slot_limit = self._computed_slot_limit()
        self.slot_grid.set_slot_limit(slot_limit)
        self._update_bundle_icon()
        self._update_capacity_label()

    def _update_bundle_icon(self):
        if not hasattr(self, "bundle_btn"):
            return
        tier_index = max(0, min(int(self.current_bundle_tier or 0), int(self.bundle_tiers or 0)))
        icon_path = _resolve_inventory_icon(os.path.join("assets", "images", f"tier{tier_index}.png"))
        if not icon_path:
            icon_path = _resolve_inventory_icon(os.path.join("assets", "images", "tier1.png"))
        self.bundle_btn.background_normal = icon_path or ""
        self.bundle_btn.background_down = icon_path or ""
        self.bundle_btn.background_disabled_normal = icon_path or ""

    def _update_capacity_label(self):
        if not hasattr(self, "capacity_label"):
            return
        if self.use_weight:
            current = self._current_weight()
            limit = self._computed_weight_limit()
            self.capacity_label.text = f"Peso: {_format_compact_value(current)}/{_format_compact_value(limit)}"
            ratio = (current / limit) if limit > 0 else 0
        else:
            current = len(list(self.field_data.get(self.items_key, []) or []))
            limit = self._computed_slot_limit()
            self.capacity_label.text = f"Slots: {_format_compact_value(current)}/{_format_compact_value(limit)}"
            ratio = (current / limit) if limit > 0 else 0
        if ratio >= 1:
            self.capacity_label.color = (0.98, 0.46, 0.40, 1)
        elif ratio >= 0.8:
            self.capacity_label.color = (0.98, 0.80, 0.34, 1)
        else:
            self.capacity_label.color = (0.70, 0.95, 0.72, 1)

    def _apply_runtime_compact_layout(self, bounds=None):
        if not self.runtime:
            return
        width, height = bounds or self.size
        try:
            width = float(width or 0)
        except Exception:
            width = 0
        try:
            height = float(height or 0)
        except Exception:
            height = 0
        compact_h = max(0.60, min(1.0, height / 220.0)) if height > 0 else 1.0
        compact_w = max(0.62, min(1.0, width / 320.0)) if width > 0 else 1.0
        compact = min(compact_h, compact_w)
        self.spacing = dp(6) * compact
        self.padding = [dp(6) * compact] * 4
        row_h = max(dp(28), dp(40) * compact)
        input_h = max(dp(26), dp(36) * compact)
        for row_name in ("top_row", "options_row", "weight_row"):
            row = getattr(self, row_name, None)
            if row is not None:
                row.height = row_h
        for box_name in ("name_box", "qty_box", "weight_box"):
            box = getattr(self, box_name, None)
            if box is not None:
                box.height = input_h
        if hasattr(self, "add_btn"):
            self.add_btn.width = max(dp(78), dp(110) * compact_w)
        if hasattr(self, "bundle_btn"):
            self.bundle_btn.width = max(dp(32), dp(44) * compact_w)
        self.effective_show_names = bool(self.show_names and width >= dp(250) and height >= dp(150))
        self.effective_show_icons = bool(self.show_icons)
        if hasattr(self, "slot_grid") and getattr(self.slot_grid, "grid", None) is not None:
            self.slot_grid.spacing = dp(6) * compact
            self.slot_grid.padding = [dp(4) * compact] * 4
            self.slot_grid.grid.spacing = dp(6) * compact
            self.slot_grid.grid.padding = [dp(4) * compact] * 4
            slot_limit = max(1, len(self.slot_grid.grid.children))
            rows = max(1, math.ceil(slot_limit / max(1, self.slot_grid.grid.cols)))
            reserved = 0
            for row_name in ("top_row", "options_row", "weight_row"):
                row = getattr(self, row_name, None)
                if row is not None and row.parent is self:
                    reserved += row.height + self.spacing
            reserved += sum(self.padding[1::2]) + dp(10)
            available_slots_h = max(dp(40), height - reserved) if height > 0 else dp(self.slot_height)
            grid_spacing = getattr(self.slot_grid.grid, "spacing", 0)
            if isinstance(grid_spacing, (list, tuple)):
                try:
                    spacing_y = float(grid_spacing[1] if len(grid_spacing) > 1 else grid_spacing[0])
                except Exception:
                    spacing_y = 0.0
            else:
                try:
                    spacing_y = float(grid_spacing or 0)
                except Exception:
                    spacing_y = 0.0
            target_slot_height = max(dp(22), min(dp(self.slot_height), (available_slots_h / rows) - spacing_y))
            for btn in self.slot_grid.grid.children:
                btn.height = target_slot_height
                btn.padding = [dp(6) * compact, dp(4) * compact, dp(6) * compact, dp(4) * compact]
                btn._sync_name_visibility()
                btn._sync_text()
                btn._sync_icon()

    def _cycle_bundle_tier(self, *_args):
        if not self.use_bundle or self.bundle_tiers <= 0:
            return
        self.current_bundle_tier = (self.current_bundle_tier + 1) % (self.bundle_tiers + 1)
        self.field_data["inventory_bundle_current_tier"] = self.current_bundle_tier
        self._refresh_dynamic_slots()

    def _build(self):
        if not self.bundle_mode:
            top = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
            self.top_row = top
            self.name_box = RoundedTextInput(hint_text="Nombre del objeto")
            self.name_box.height = dp(38)
            top.add_widget(self.name_box)
            self.add_btn = GoldButton(text="+ Añadir", size_hint=(None, 1), width=dp(110))
            top.add_widget(self.add_btn)
            if self.use_bundle:
                tier_icon = _resolve_inventory_icon(os.path.join("assets", "images", f"tier{max(0, min(int(self.current_bundle_tier or 0), int(self.bundle_tiers or 0)))}.png"))
                if not tier_icon:
                    tier_icon = _resolve_inventory_icon(os.path.join("assets", "images", "tier1.png"))
                self.bundle_btn = Button(text="", size_hint=(None, 1), width=dp(44), background_normal=tier_icon or "", background_down=tier_icon or "", border=(0, 0, 0, 0), background_color=(1, 1, 1, 1))
                top.add_widget(self.bundle_btn)
                self.bundle_btn.bind(on_release=self._cycle_bundle_tier)
            self.add_widget(top)
            self.add_btn.bind(on_release=lambda *_: self.add_named_item())
            self.name_box.text_input.bind(on_text_validate=lambda *_: self.add_named_item())
            if any((self.use_quality, self.use_type, self.use_set, self.use_quantity)):
                options_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
                self.options_row = options_row
                if self.use_quality:
                    self.quality_btn = RoundedButton(text=self.quality_options[0] if self.quality_options else "comun")
                    self._bind_choice_popup(self.quality_btn, self.quality_options, "Elegir calidad")
                    options_row.add_widget(self.quality_btn)
                if self.use_type:
                    self.type_btn = RoundedButton(text=self.type_options[0] if self.type_options else "Objeto")
                    self._bind_choice_popup(self.type_btn, self.type_options, "Elegir tipo")
                    options_row.add_widget(self.type_btn)
                if self.use_set:
                    self.set_btn = RoundedButton(text=self.set_options[0] if self.set_options else "Ninguno")
                    self._bind_choice_popup(self.set_btn, self.set_options, "Elegir set")
                    options_row.add_widget(self.set_btn)
                if self.use_quantity:
                    self.qty_box = RoundedTextInput(hint_text="Cantidad")
                    self.qty_box.height = dp(36)
                    self.qty_box.text_input.text = "1"
                    self.qty_box.text_input.input_filter = "int"
                    options_row.add_widget(self.qty_box)
                self.add_widget(options_row)
            if self.use_weight:
                weight_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
                self.weight_row = weight_row
                weight_row.add_widget(Label(text="Peso", size_hint_x=0.22, font_name="MonSemiBold"))
                self.weight_box = RoundedTextInput(hint_text="Peso")
                self.weight_box.height = dp(36)
                self.weight_box.text_input.text = "0"
                weight_row.add_widget(self.weight_box)
                self.capacity_label = Label(text="", size_hint_x=0.44, font_name="MonSemiBold", color=(0.98, 0.92, 0.84, 1), halign="right", valign="middle")
                self.capacity_label.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
                weight_row.add_widget(self.capacity_label)
                self.add_widget(weight_row)
        initial_limit = max(self.base_slot_limit, len(list(self.field_data.get(self.items_key, []) or [])) + 6, 12) if self.use_weight else self._computed_slot_limit()
        self.slot_grid = SystemInventoryGrid(self, slot_limit=initial_limit)
        self.add_widget(self.slot_grid)
        self._load_saved_items()
        self._update_capacity_label()
        self._apply_runtime_compact_layout()

    def _load_saved_items(self):
        items = list(self.field_data.get(self.items_key, []) or [])
        for item in items:
            self.slot_grid.add_object(item)

    def _sync_items_to_field(self):
        if not hasattr(self, "slot_grid") or getattr(self, "slot_grid", None) is None:
            return
        if not hasattr(self.slot_grid, "grid") or getattr(self.slot_grid, "grid", None) is None:
            return
        items = []
        for btn in reversed(list(self.slot_grid.grid.children)):
            data = getattr(btn, "slot_data", None)
            if isinstance(data, dict) and str(btn.text or "").strip():
                items.append(dict(data))
        self.field_data[self.items_key] = items
        self._update_capacity_label()

    def refresh_from_field(self):
        if not hasattr(self, "slot_grid") or getattr(self, "slot_grid", None) is None:
            return
        items = list(self.field_data.get(self.items_key, []) or [])
        if self.use_weight:
            slot_limit = max(self.base_slot_limit, len(items) + 6, 12)
        else:
            slot_limit = self._computed_slot_limit()
        self.slot_grid.set_slot_limit(slot_limit, source_items=items)
        ordered_buttons = list(reversed(self.slot_grid.grid.children))
        for index, btn in enumerate(ordered_buttons):
            if index < len(items):
                item = dict(items[index] or {})
                qty = int(item.get("cantidad", 1) or 1)
                btn.slot_data = item
                btn.text = f"{item.get('nombre', 'Objeto')} x{qty}"
            else:
                btn.slot_data = None
                btn.text = ""
            btn._sync_text()
            btn._sync_icon()
            btn._sync_rarity_glow()
        self._update_capacity_label()
        self._apply_runtime_compact_layout()

    def add_named_item(self):
        raw = str(self.name_box.text_input.text or "").strip()
        if not raw:
            return
        icon_map = self.custom_icon_map
        item_type = str(getattr(getattr(self, "type_btn", None), "text", "Objeto") or "Objeto")
        lowered = raw.lower()
        if lowered in icon_map:
            item_type = lowered
        item_data = {"nombre": raw, "tipo": item_type.lower(), "cantidad": 1}
        if self.use_quality:
            item_data["rareza"] = str(getattr(getattr(self, "quality_btn", None), "text", self.quality_options[0] if self.quality_options else "comun") or "comun")
        if self.use_set:
            item_data["set"] = str(getattr(getattr(self, "set_btn", None), "text", self.set_options[0] if self.set_options else "Ninguno") or "Ninguno")
        if self.use_quantity:
            try:
                item_data["cantidad"] = max(1, int(self.qty_box.text_input.text or "1"))
            except Exception:
                item_data["cantidad"] = 1
        if self.use_weight:
            try:
                item_data["peso"] = max(0.0, float(self.weight_box.text_input.text or "0"))
            except Exception:
                item_data["peso"] = 0.0
        if not self._can_fit_item(item_data):
            if hasattr(self.owner, "info_bar"):
                self.owner.info_bar.text = "Ese objeto excede el límite de peso."
            return
        added = self.slot_grid.add_object(item_data)
        if added:
            self.name_box.text_input.text = ""
            if self.use_quantity:
                self.qty_box.text_input.text = "1"
            if self.use_weight:
                self.weight_box.text_input.text = "0"
            self._refresh_dynamic_slots()

    def on_slot_pressed(self, slot_button):
        data = getattr(slot_button, "slot_data", None)
        if not data:
            return
        layout = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10), size_hint_y=None)
        layout.bind(minimum_height=layout.setter("height"))
        title = Label(text="Editar objeto", font_name="MonBold", size_hint_y=None, height=dp(28), color=(0.98, 0.93, 0.86, 1))
        layout.add_widget(title)
        name_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        name_row.add_widget(Label(text="Nombre", size_hint_x=0.28, font_name="MonSemiBold"))
        name_box = RoundedTextInput(hint_text="Nombre del objeto")
        name_box.height = dp(36)
        name_box.text_input.text = str(data.get("nombre", "") or "")
        name_row.add_widget(name_box)
        layout.add_widget(name_row)

        if self.use_quality:
            quality_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
            quality_row.add_widget(Label(text="Rareza", size_hint_x=0.28, font_name="MonSemiBold"))
            quality_btn = RoundedButton(text=str(data.get("rareza", self.quality_options[0] if self.quality_options else "comun") or "comun"))
            self._bind_choice_popup(quality_btn, self.quality_options, "Elegir calidad")
            quality_row.add_widget(quality_btn)
            layout.add_widget(quality_row)
        else:
            quality_btn = None

        if self.use_type:
            type_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
            type_row.add_widget(Label(text="Tipo", size_hint_x=0.28, font_name="MonSemiBold"))
            type_btn = RoundedButton(text=str(data.get("tipo", self.type_options[0] if self.type_options else "Objeto") or "Objeto"))
            self._bind_choice_popup(type_btn, self.type_options, "Elegir tipo")
            type_row.add_widget(type_btn)
            layout.add_widget(type_row)
        else:
            type_btn = None

        if self.use_set:
            set_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
            set_row.add_widget(Label(text="Set", size_hint_x=0.28, font_name="MonSemiBold"))
            set_btn = RoundedButton(text=str(data.get("set", self.set_options[0] if self.set_options else "Ninguno") or "Ninguno"))
            self._bind_choice_popup(set_btn, self.set_options, "Elegir set")
            set_row.add_widget(set_btn)
            layout.add_widget(set_row)
        else:
            set_btn = None

        if self.use_quantity:
            qty_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
            qty_row.add_widget(Label(text="Cantidad", size_hint_x=0.28, font_name="MonSemiBold"))
            qty_box = RoundedTextInput(hint_text="Cantidad")
            qty_box.height = dp(36)
            qty_box.text_input.text = _format_compact_value(max(1, int(data.get("cantidad", 1) or 1)))
            qty_box.text_input.input_filter = "int"
            qty_row.add_widget(qty_box)
            layout.add_widget(qty_row)
        else:
            qty_box = None
        if self.use_weight:
            weight_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
            weight_row.add_widget(Label(text="Peso", size_hint_x=0.28, font_name="MonSemiBold"))
            weight_box = RoundedTextInput(hint_text="Peso")
            weight_box.height = dp(36)
            weight_box.text_input.text = _format_compact_value(float(data.get("peso", 0) or 0))
            weight_row.add_widget(weight_box)
            layout.add_widget(weight_row)
        else:
            weight_box = None

        actions = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        btn_cancel = RoundedButton(text="Cerrar")
        btn_save = RoundedButton(text="Guardar")
        btn_remove = GoldButton(text="Quitar")
        actions.add_widget(btn_cancel)
        actions.add_widget(btn_save)
        actions.add_widget(btn_remove)
        layout.add_widget(actions)
        popup_scroll = FixedScrollView(scroll_y=1, bar_width=dp(8), scroll_type=["bars", "content"])
        popup_scroll.add_widget(layout)
        popup = StyledPopup(title="Objeto", content=popup_scroll, size_hint=(None, None), size=(dp(420), dp(420)), auto_dismiss=False)

        def _save(*_args):
            new_name = str(name_box.text_input.text or "").strip()
            if not new_name:
                return
            new_data = dict(data)
            new_data["nombre"] = new_name
            if type_btn is not None:
                new_data["tipo"] = str(type_btn.text or "Objeto").strip().lower()
            if quality_btn is not None:
                new_data["rareza"] = str(quality_btn.text or "").strip()
            if set_btn is not None:
                new_data["set"] = str(set_btn.text or "").strip()
            if qty_box is not None:
                try:
                    new_data["cantidad"] = max(1, int(qty_box.text_input.text or "1"))
                except Exception:
                    new_data["cantidad"] = max(1, int(data.get("cantidad", 1) or 1))
            if weight_box is not None:
                try:
                    new_data["peso"] = max(0.0, float(weight_box.text_input.text or "0"))
                except Exception:
                    new_data["peso"] = float(data.get("peso", 0) or 0)
            if self.use_weight:
                try:
                    old_weight = float(data.get("peso", 0) or 0) * max(1, int(data.get("cantidad", 1) or 1))
                except Exception:
                    old_weight = 0.0
                try:
                    new_weight = float(new_data.get("peso", 0) or 0) * max(1, int(new_data.get("cantidad", 1) or 1))
                except Exception:
                    new_weight = 0.0
                if self._computed_weight_limit() > 0 and ((self._current_weight() - old_weight + new_weight) > self._computed_weight_limit() + 1e-9):
                    if hasattr(self.owner, "info_bar"):
                        self.owner.info_bar.text = "Ese cambio excede el límite de peso."
                    return
            slot_button.slot_data = new_data
            qty_value = int(new_data.get("cantidad", 1) or 1)
            slot_button.text = f"{new_data.get('nombre', 'Objeto')} x{_format_compact_value(qty_value)}"
            self._sync_items_to_field()
            self._refresh_dynamic_slots()
            popup.dismiss()

        btn_cancel.bind(on_release=lambda *_: popup.dismiss())
        btn_save.bind(on_release=_save)
        btn_remove.bind(on_release=lambda *_: (self.slot_grid.remove_slot(slot_button), popup.dismiss()))
        popup.open()

    def open_bundle_popup(self):
        return


class SystemEquipmentPanel(BoxLayout):
    def __init__(self, field_data, owner=None, runtime=False, **kwargs):
        super().__init__(orientation="vertical", spacing=0, padding=dp(4), **kwargs)
        self.field_data = field_data
        self.owner = owner
        self.runtime = runtime
        self.allowed_type = str(field_data.get("equipment_allowed_type", "") or "").strip().lower()
        self.source_inventory_id = str(field_data.get("equipment_source_field_id", "") or "").strip()
        self.size_hint = (None, None)
        self.slot = SystemInventorySlotButton(self, slot_height=max(36, int(field_data.get("height", 72) or 72) - 12))
        self.slot.size_hint = (1, 1)
        self.slot.bind(on_release=lambda *_: self.on_slot_pressed())
        self.add_widget(self.slot)
        self.bind(size=self._update_slot_layout, pos=self._update_slot_layout)
        self._refresh_slot()
        self._update_slot_layout()

    show_icons = True
    show_names = True
    effective_show_icons = True
    effective_show_names = True
    custom_icon_map = {}
    quality_glow_enabled = False
    quality_glow_value = ""

    def _refresh_slot(self):
        item = self.field_data.get("equipped_item")
        if isinstance(item, dict) and item.get("nombre"):
            self.slot.slot_data = dict(item)
            qty = int(item.get("cantidad", 1) or 1)
            self.slot.text = f"{item.get('nombre', 'Objeto')} x{qty}"
        else:
            self.slot.slot_data = None
            self.slot.text = ""
        self.slot._sync_text()
        self.slot._sync_icon()
        self.slot._sync_rarity_glow()
        self._update_slot_layout()

    def _update_slot_layout(self, *_):
        base_pad_x = max(dp(2), min(dp(4), self.width * 0.03))
        pad_y = max(dp(2), min(dp(4), self.height * 0.06))
        available_w = max(dp(40), self.width - (base_pad_x * 2))
        inner_h = max(dp(22), self.height - (pad_y * 2))
        preferred_w = min(available_w, max(dp(72), inner_h * 5.2))
        extra_side = max(0, (available_w - preferred_w) / 2.0)
        pad_x = base_pad_x + extra_side
        self.padding = [pad_x, pad_y, pad_x, pad_y]
        inner_w = max(dp(40), self.width - self.padding[0] - self.padding[2])
        inner_h = max(dp(22), self.height - self.padding[1] - self.padding[3])
        self.slot.width = inner_w
        self.slot.height = inner_h
        icon_size = max(dp(18), min(dp(40), inner_h * 0.55, inner_w * 0.30))
        self.slot.icon.width = icon_size if self.slot.icon.opacity > 0 else 0
        self.slot.padding = [max(dp(4), inner_w * 0.04), max(dp(3), inner_h * 0.10), max(dp(4), inner_w * 0.04), max(dp(3), inner_h * 0.10)]
        self.slot.spacing = max(dp(4), inner_w * 0.03)
        self.slot.label.font_size = max(dp(11), min(dp(16), inner_h * 0.24))
        self.slot._sync_name_visibility()
        self.slot._sync_text()
        self.slot._sync_icon()

    def _compatible(self, item):
        allowed_type = str(self.allowed_type or "").strip().lower()
        if not allowed_type or allowed_type in ("cualquiera", "any", "*"):
            return True
        item_type = str(item.get("tipo", "") or "").strip().lower()
        return item_type == allowed_type

    def _inventory_fields(self):
        fields = [data for data in getattr(self.owner, "fields_data", []) if data.get("content_type") == "inventory"]
        if not self.source_inventory_id:
            return fields
        filtered = [data for data in fields if str(data.get("id", "") or "").strip() == self.source_inventory_id]
        return filtered or fields

    def _equip_candidates(self):
        entries = []
        unrestricted = str(self.allowed_type or "").strip().lower() in ("", "cualquiera", "any", "*")
        for field in self._inventory_fields():
            for items_key in ("inventory_items", "bundle_items"):
                for index, item in enumerate(list(field.get(items_key, []) or [])):
                    if isinstance(item, dict) and item.get("nombre") and (unrestricted or self._compatible(item)):
                        entries.append((field, items_key, index, dict(item)))
        return entries

    def _refresh_runtime(self):
        if hasattr(self.owner, "recompute_logic"):
            self.owner.recompute_logic()
        self._refresh_slot()
        try:
            if hasattr(self.owner, "attach_preview") and getattr(self.owner, "preview", None) is not None:
                for widget in getattr(self.owner.preview, "children", []):
                    if hasattr(widget, "field_data") and widget.field_data is self.field_data:
                        widget.refresh_geometry()
                    elif hasattr(widget, "field_data") and isinstance(getattr(widget, "field_data", None), dict):
                        widget.refresh_geometry()
        except Exception:
            pass

    def _return_to_inventory(self, item):
        if not isinstance(item, dict) or not item.get("nombre"):
            return
        source_id = str(item.get("_source_field_id", "") or "").strip()
        source_items_key = str(item.get("_source_items_key", "") or "inventory_items").strip() or "inventory_items"
        target = None
        for field in self._inventory_fields():
            if source_id and str(field.get("id", "") or "").strip() == source_id:
                target = field
                break
        if target is None:
            inventories = self._inventory_fields()
            target = inventories[0] if inventories else None
        if target is None:
            return
        items = list(target.get(source_items_key, []) or [])
        key_name = str(item.get("nombre", "")).strip().lower()
        key_type = str(item.get("tipo", "")).strip().lower()
        for existing in items:
            if str(existing.get("nombre", "")).strip().lower() == key_name and str(existing.get("tipo", "")).strip().lower() == key_type:
                existing["cantidad"] = int(existing.get("cantidad", 1) or 1) + int(item.get("cantidad", 1) or 1)
                target[source_items_key] = items
                return
        returned = dict(item)
        returned.pop("_source_field_id", None)
        returned.pop("_source_items_key", None)
        items.append(returned)
        target[source_items_key] = items

    def _equip_from_inventory(self, source_field, items_key, item_index):
        items = list(source_field.get(items_key, []) or [])
        if item_index < 0 or item_index >= len(items):
            return
        item = dict(items[item_index] or {})
        qty = max(1, int(item.get("cantidad", 1) or 1))
        equipped = dict(item)
        equipped["cantidad"] = 1
        equipped["_source_field_id"] = source_field.get("id")
        equipped["_source_items_key"] = items_key
        if qty > 1:
            items[item_index]["cantidad"] = qty - 1
        else:
            items.pop(item_index)
        source_field[items_key] = items
        old_item = self.field_data.get("equipped_item")
        if isinstance(old_item, dict) and old_item.get("nombre"):
            self._return_to_inventory(old_item)
        self.field_data["equipped_item"] = equipped
        self._refresh_runtime()

    def _unequip(self):
        old_item = self.field_data.get("equipped_item")
        if isinstance(old_item, dict) and old_item.get("nombre"):
            self._return_to_inventory(old_item)
        self.field_data["equipped_item"] = None
        self._refresh_runtime()

    def on_slot_pressed(self):
        layout = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10), size_hint_y=None)
        layout.bind(minimum_height=layout.setter("height"))
        title = Label(text="Equipo", font_name="MonBold", size_hint_y=None, height=dp(28), color=(0.98, 0.93, 0.86, 1))
        layout.add_widget(title)
        current = self.field_data.get("equipped_item")
        if isinstance(current, dict) and current.get("nombre"):
            current_lbl = Label(text=f"Equipado: {current.get('nombre')}", size_hint_y=None, height=dp(28), font_name="MonSemiBold", halign="left", valign="middle", color=(0.95, 0.90, 0.82, 1))
            current_lbl.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
            layout.add_widget(current_lbl)
            btn_unequip = GoldButton(text="Quitar", size_hint_y=None, height=dp(38))
            layout.add_widget(btn_unequip)
        else:
            btn_unequip = None
        candidates = self._equip_candidates()
        if not candidates:
            empty = Label(text="No hay objetos compatibles en el inventario.", size_hint_y=None, height=dp(56), font_name="MonSemiBold", halign="left", valign="middle", color=(0.92, 0.86, 0.78, 1))
            empty.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
            layout.add_widget(empty)
        else:
            for field, items_key, index, item in candidates:
                btn = RoundedButton(text=str(item.get("nombre", "Objeto")), size_hint_y=None, height=dp(38))
                layout.add_widget(btn)
                btn.bind(on_release=lambda _btn, f=field, k=items_key, i=index: (self._equip_from_inventory(f, k, i), popup.dismiss()))
        actions = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        btn_close = RoundedButton(text="Cerrar")
        actions.add_widget(Label())
        actions.add_widget(btn_close)
        layout.add_widget(actions)
        scroll = FixedScrollView(scroll_y=1, bar_width=dp(8), scroll_type=["bars", "content"])
        scroll.add_widget(layout)
        popup = StyledPopup(title="Equipo", content=scroll, size_hint=(None, None), size=(dp(380), dp(360)), auto_dismiss=False)
        btn_close.bind(on_release=lambda *_: popup.dismiss())
        if btn_unequip is not None:
            btn_unequip.bind(on_release=lambda *_: (self._unequip(), popup.dismiss()))
        popup.open()


class RuntimeTextWidget(FloatLayout):
    def __init__(self, controller, text_data, **kwargs):
        super().__init__(**kwargs)
        self.controller = controller
        self.text_data = dict(text_data)
        self.size_hint = (None, None)
        self.label = Label(halign="center", valign="middle")
        self.label.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
        self.add_widget(self.label)
        self.refresh_geometry()

    def refresh_geometry(self):
        scale = self.controller.preview.scale_factor
        preview = self.controller.preview
        font_px = float(self.text_data.get("font_size", 28))
        font_name = self.text_data.get("font_name", "MonSemiBold")
        linked_id = self.text_data.get("linked_field_id")
        linked_prop = self.text_data.get("linked_field_prop", "manual")
        condition_expr = (self.text_data.get("condition_expr") or "").strip()
        if condition_expr:
            result = self.controller.evaluate_logic_condition(condition_expr)
            true_text = self.text_data.get("condition_true_text", "")
            false_text = self.text_data.get("condition_false_text", "")
            if result is True:
                display_text = self.controller.render_text_template(true_text or self.text_data.get("text_template") or self.text_data.get("text", ""))
            elif result is False:
                display_text = self.controller.render_text_template(false_text or self.text_data.get("text_template") or self.text_data.get("text", ""))
            else:
                display_text = self.controller.render_text_template(self.text_data.get("text_template") or self.text_data.get("text", ""))
        elif linked_id and linked_prop != "manual":
            display_text = self.controller.get_field_property_value(linked_id, linked_prop) or self.text_data.get("text", "")
        else:
            display_text = self.controller.render_text_template(self.text_data.get("text_template") or self.text_data.get("text", ""))
        probe = CoreLabel(text=display_text or " ", font_name=font_name, font_size=sp(max(10, font_px)))
        probe.refresh()
        width = max(24, probe.texture.size[0] + 8 if probe.texture is not None else 24)
        height = max(24, font_px * 1.18)
        self.size = (width * scale, height * scale)
        self.pos = (
            preview.x + self.text_data.get("x", 0) * scale,
            preview.y + self.text_data.get("y", 0) * scale,
        )
        self.label.pos = self.pos
        self.label.size = self.size
        self.label.text = display_text
        self.label.font_name = font_name
        self.label.color = hex_to_rgba(self.text_data.get("text_color"), (1, 1, 1, 1))
        self.label.halign = self.text_data.get("align", "center")
        self.label.font_size = max(sp(10), font_px * scale)

    def on_touch_down(self, touch):
        return False

    def on_touch_move(self, touch):
        return False

    def on_touch_up(self, touch):
        return False


class RuntimeFieldWidget(FloatLayout):
    def __init__(self, controller, field_data, **kwargs):
        super().__init__(**kwargs)
        self.controller = controller
        self.field_data = field_data
        self.size_hint = (None, None)
        self._content = None
        self._attr_pressed = None
        with self.canvas.before:
            self._bg_color = Color(1, 1, 1, 1)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(12)])
        self.bind(pos=self._update_canvas, size=self._update_canvas)
        self._build()

    def _attribute_hit(self, touch):
        if self.field_data.get("content_type") != "attribute":
            return None
        btn_minus = getattr(self, "_attr_minus_btn", None)
        btn_plus = getattr(self, "_attr_plus_btn", None)
        if btn_minus is not None and btn_minus.collide_point(*touch.pos):
            return "minus"
        if btn_plus is not None and btn_plus.collide_point(*touch.pos):
            return "plus"
        if not self.collide_point(*touch.pos):
            return None
        return None

    def _build(self):
        if self._content is not None and self._content.parent is self:
            self.remove_widget(self._content)
        content_type = self.field_data.get("content_type", "text")
        font_name = self.field_data.get("font_name", "MonSemiBold")
        font_size = max(8, float(self.field_data.get("font_size", 14)))
        bg_rgba = self.controller.field_bg_rgba(self.field_data)
        text_rgba = hex_to_rgba(self.field_data.get("text_color"), (0.94, 0.95, 0.98, 1))
        self._bg_color.rgba = bg_rgba
        value = self.field_data.get("current_value", self.field_data.get("default_value", ""))
        if content_type == "title":
            widget = Label(text=(self.field_data.get("logical_id") or self.field_data.get("text") or "Título"), font_name=font_name, color=text_rgba, halign="center", valign="middle")
            widget.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
            widget.font_size = sp(font_size)
        elif content_type == "button":
            widget = RoundedButton(text=(self.field_data.get("logical_id") or self.field_data.get("text") or "Botón"), size_hint=(None, None))
            widget.bind(on_release=lambda *_: self.controller.execute_button_action(self.field_data))
        elif content_type == "attribute":
            row = BoxLayout(orientation="horizontal", spacing=dp(6), padding=dp(6))
            name = Label(text=(self.field_data.get("logical_id") or ""), font_name=font_name, color=text_rgba, size_hint_x=0.55, halign="left", valign="middle")
            name.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
            row.add_widget(name)
            box = StyledPreviewInput(text=_format_compact_value(value if value != "" else 0), multiline=False, readonly=self.controller.field_is_readonly(self.field_data), halign="center", size_hint_x=0.45, bg_rgba=bg_rgba, text_rgba=text_rgba)
            box.text_input.font_name = font_name
            box.text_input.font_size = sp(font_size)
            box.text_input.bind(text=lambda inst, val: self.controller.update_field_input(self.field_data, val))
            row.add_widget(box)
            widget = row
        elif content_type == "container":
            widget = BoxLayout()
        else:
            widget = StyledPreviewInput(text=_format_compact_value(value), hint_text="Campo de texto", multiline=bool(self.field_data.get("multiline", False)), readonly=self.controller.field_is_readonly(self.field_data), bg_rgba=bg_rgba, text_rgba=text_rgba)
            widget.text_input.font_name = font_name
            widget.text_input.font_size = sp(font_size)
            widget.text_input.bind(text=lambda inst, val: self.controller.update_field_input(self.field_data, val))
        self._content = widget
        self._content.size_hint = (None, None)
        self.add_widget(self._content)
        self.refresh_geometry()

    def _update_canvas(self, *_args):
        self._bg.pos = self.pos
        self._bg.size = self.size
        if self._content is not None:
            self._content.pos = self.pos
            self._content.size = self.size
            if hasattr(self._content, "do_layout"):
                self._content.do_layout()

    def refresh_geometry(self):
        scale = self.controller.preview.scale_factor
        preview = self.controller.preview
        self.opacity = 1 if self.controller.field_is_visible(self.field_data) else 0
        self.disabled = not bool(self.opacity)
        self._bg_color.rgba = self.controller.field_bg_rgba(self.field_data)
        self.pos = (
            preview.x + self.field_data.get("x", 0) * scale,
            preview.y + self.field_data.get("y", 0) * scale,
        )
        self.size = (self.field_data.get("width", 200) * scale, self.field_data.get("height", 60) * scale)
        display_text = (self.field_data.get("text") or "").strip()
        if isinstance(self._content, TextInput):
            self._content.text = _format_compact_value(self.field_data.get("current_value", self.field_data.get("default_value", "")))
            self._content.readonly = self.controller.field_is_readonly(self.field_data)
            if hasattr(self._content, "cursor"):
                self._content.cursor = (len(self._content.text), 0)
            self._content.canvas.ask_update()
        elif hasattr(self._content, "text_input"):
            self._content.text_input.text = _format_compact_value(self.field_data.get("current_value", self.field_data.get("default_value", "")))
            self._content.text_input.readonly = self.controller.field_is_readonly(self.field_data)
            if hasattr(self._content.text_input, "cursor"):
                self._content.text_input.cursor = (len(self._content.text_input.text), 0)
            self._content.text_input.canvas.ask_update()
        elif self.field_data.get("content_type") == "attribute" and getattr(self._content, "children", None):
            try:
                btn_plus = self._content.children[0]
                value_box = self._content.children[1]
                btn_minus = self._content.children[2]
                name_lbl = self._content.children[3]
                raw_current = self.field_data.get("current_value", self.field_data.get("default_value", "0"))
                current_text = _format_compact_value(raw_current if raw_current != "" else 0)
                if isinstance(value_box, TextInput):
                    value_box.text = current_text
                    value_box.readonly = self.controller.field_is_readonly(self.field_data)
                    if hasattr(value_box, "cursor"):
                        value_box.cursor = (len(value_box.text), 0)
                    value_box.canvas.ask_update()
                elif hasattr(value_box, "text_input"):
                    value_box.text_input.text = current_text
                    value_box.text_input.readonly = self.controller.field_is_readonly(self.field_data)
                    if hasattr(value_box.text_input, "cursor"):
                        value_box.text_input.cursor = (len(value_box.text_input.text), 0)
                    value_box.text_input.canvas.ask_update()
                if isinstance(name_lbl, Label):
                    name_lbl.text = display_text
                    name_lbl.texture_update()
                for btn in (btn_minus, btn_plus):
                    if isinstance(btn, SystemColorButton):
                        btn.set_fill_color((0.28, 0.18, 0.16, 0.96))
                        btn.color = hex_to_rgba(self.field_data.get("text_color"), (0.94, 0.95, 0.98, 1))
            except Exception:
                pass
        elif isinstance(self._content, Label):
            self._content.text = display_text or ""
            self._content.texture_update()
        elif isinstance(self._content, (RoundedButton, SystemColorButton)):
            self._content.text = display_text or ""
            if isinstance(self._content, SystemColorButton):
                self._content.set_fill_color(self.controller.field_bg_rgba(self.field_data))
                self._content.color = hex_to_rgba(self.field_data.get("text_color"), (0.94, 0.95, 0.98, 1))
            if hasattr(self._content, "texture_update"):
                self._content.texture_update()
        elif isinstance(self._content, SystemInventoryPanel):
            self._content.refresh_from_field()
            self._content._apply_runtime_compact_layout(self.size)
        elif isinstance(self._content, SystemEquipmentPanel):
            self._content.allowed_type = str(self.field_data.get("equipment_allowed_type", "") or "").strip().lower()
            self._content.source_inventory_id = str(self.field_data.get("equipment_source_field_id", "") or "").strip()
            self._content._refresh_slot()
            self._content._update_slot_layout()
        self._update_canvas()

    def on_touch_down(self, touch):
        hit = self._attribute_hit(touch)
        if hit:
            self._attr_pressed = hit
            btn = self._attr_minus_btn if hit == "minus" else self._attr_plus_btn
            if btn is not None:
                btn.state = "down"
                btn._update_skin()
            return True
        if getattr(self, "_content", None) is not None:
            for child in _iter_child_widgets(self._content):
                if isinstance(child, Button) and child.collide_point(*touch.pos):
                    self._runtime_touch_target = child
                    return child.on_touch_down(touch)
        self._runtime_touch_target = None
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        target = getattr(self, "_runtime_touch_target", None)
        if target is not None:
            return target.on_touch_move(touch)
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if self._attr_pressed is not None:
            hit = self._attr_pressed
            self._attr_pressed = None
            btn = self._attr_minus_btn if hit == "minus" else self._attr_plus_btn
            if btn is not None:
                btn.state = "normal"
                btn._update_skin()
            bump = getattr(self, "_attr_bump", None)
            if bump is not None and self._attribute_hit(touch) == hit:
                if hit == "minus":
                    bump(getattr(self, "_attr_minus_step", -1))
                else:
                    bump(getattr(self, "_attr_plus_step", 1))
            return True
        target = getattr(self, "_runtime_touch_target", None)
        if target is not None:
            self._runtime_touch_target = None
            return target.on_touch_up(touch)
        return super().on_touch_up(touch)


def _runtime_get_field_by_id(self, field_id):
    for data in self.fields_data:
        if data.get("id") == field_id:
            return data
    return None


def _runtime_get_field_by_logical_id(self, logical_id):
    logical_id = (logical_id or "").strip()
    for data in self.fields_data:
        if (data.get("logical_id") or "").strip() == logical_id:
            return data
        if (data.get("text") or "").strip() == logical_id:
            return data
        if (data.get("id") or "").strip() == logical_id:
            return data
    return None


def _field_logic_key(data):
    return (data.get("logical_id") or "").strip() or (data.get("text") or "").strip() or (data.get("id") or "").strip()


def _field_logic_aliases(data):
    aliases = []
    for raw in (data.get("logical_id"), data.get("text"), data.get("id")):
        key = str(raw or "").strip()
        if key and key not in aliases:
            aliases.append(key)
    return aliases


def _format_compact_value(value):
    try:
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
    except Exception:
        pass
    return str(value)


def _runtime_get_field_label(self, field_id):
    field = self.get_field_by_id(field_id)
    if not field:
        return ""
    return (field.get("logical_id") or "").strip() or field.get("content_type", "campo")


def _runtime_get_field_property_value(self, field_id, prop_key):
    field = self.get_field_by_id(field_id)
    if not field:
        return ""
    if prop_key == "current_value":
        return _format_compact_value(field.get("current_value", field.get("default_value", "")))
    if prop_key == "default_value":
        return str(field.get("default_value", ""))
    if prop_key == "type":
        return field.get("content_type", "")
    if prop_key == "size":
        return f"{int(field.get('width', 0))}x{int(field.get('height', 0))}"
    if prop_key == "position":
        return f"{int(field.get('x', 0))},{int(field.get('y', 0))}"
    return ""


def _runtime_render_text_template(self, template):
    text = str(template or "")
    for key, value in self._logic_context.items():
        text = text.replace("{" + str(key) + "}", str(value))
    return text


def _runtime_evaluate_logic_condition(self, expression):
    expr = (expression or "").strip()
    if not expr:
        return None
    try:
        return bool(self._safe_eval_formula(expr, self._logic_context, self.logic_dictionaries))
    except Exception:
        return None


def _runtime_recompute_logic(self):
    context = {}
    for data in self.fields_data:
        logical_id = _field_logic_key(data)
        aliases = _field_logic_aliases(data)
        base_value = data.get("logic_initial", data.get("default_value", ""))
        formula = (data.get("logic_formula") or "").strip()
        current = data.get("current_value", base_value)
        runtime_override = None
        for alias in aliases:
            if alias in self.runtime_values:
                runtime_override = self.runtime_values.get(alias)
                break
        if logical_id and (not formula or (formula and not data.get("lock_formula_field", True) and runtime_override is not None)):
            if runtime_override is None:
                runtime_override = current
                for alias in aliases:
                    self.runtime_values[alias] = runtime_override
            data["current_value"] = runtime_override
            value = self._coerce_logic_value(data["current_value"])
            for alias in aliases:
                context[alias] = value
        else:
            data["current_value"] = current if not formula else base_value
    if not SYSTEM_LOGIC_ENABLED:
        self._logic_context = dict(context)
        for widget in getattr(self, "field_widgets", []):
            widget.refresh_geometry()
        for widget in getattr(self, "text_widgets", []):
            widget.refresh_geometry()
        return
    for _ in range(6):
        changed = False
        for data in self.fields_data:
            logical_id = _field_logic_key(data)
            formula = (data.get("logic_formula") or "").strip()
            if not formula or not logical_id:
                continue
            try:
                result = self._safe_eval_formula(formula, context, self.logic_dictionaries)
            except Exception:
                continue
            old = data.get("current_value")
            data["current_value"] = result
            for alias in _field_logic_aliases(data):
                self.runtime_values[alias] = result
                context[alias] = result
            changed = changed or old != result
        if not changed:
            break
    self._logic_context = dict(context)
    for widget in getattr(self, "field_widgets", []):
        widget.refresh_geometry()
    for widget in getattr(self, "text_widgets", []):
        widget.refresh_geometry()


def _runtime_update_field_input(self, field_data, raw_value):
    field_data["current_value"] = raw_value
    if (field_data.get("logic_formula") or "").strip() and field_data.get("lock_formula_field", True):
        return
    for alias in _field_logic_aliases(field_data):
        self.runtime_values[alias] = raw_value
    self.recompute_logic()


def _runtime_execute_button_action(self, field_data):
    if not SYSTEM_LOGIC_ENABLED:
        return
    actions = field_data.get("button_actions") or [{
        "action": field_data.get("button_action", "restore_default"),
        "target": field_data.get("button_target_logical_id", ""),
        "value": str(field_data.get("button_action_value", "0")),
    }]
    for action_data in actions:
        target_id = (action_data.get("target") or action_data.get("button_target_logical_id") or "").strip()
        target = self.get_field_by_logical_id(target_id)
        if not target:
            continue
        action = action_data.get("action") or action_data.get("button_action", "")
        current = self._coerce_logic_value(self.runtime_values.get(target_id, target.get("logic_initial", target.get("default_value", 0))))
        if action == "restore_default":
            self.runtime_values[target_id] = target.get("logic_initial", target.get("default_value", ""))
        elif action == "set_value":
            self.runtime_values[target_id] = action_data.get("value", action_data.get("button_action_value", "0"))
        elif action == "add_value":
            self.runtime_values[target_id] = current + self._coerce_logic_value(action_data.get("value", action_data.get("button_action_value", 0)))
        elif action == "subtract_value":
            self.runtime_values[target_id] = current - self._coerce_logic_value(action_data.get("value", action_data.get("button_action_value", 0)))
        elif action == "multiply_value":
            self.runtime_values[target_id] = current * self._coerce_logic_value(action_data.get("value", action_data.get("button_action_value", 1)))
        elif action == "divide_value":
            amount = self._coerce_logic_value(action_data.get("value", action_data.get("button_action_value", 1)))
            if amount not in (0, 0.0):
                self.runtime_values[target_id] = current / amount
        elif action == "copy_field":
            source = self.get_field_by_logical_id((action_data.get("value") or action_data.get("button_action_value") or "").strip())
            if source:
                self.runtime_values[target_id] = source.get("current_value", source.get("default_value", ""))
    self.recompute_logic()


def _runtime_field_is_visible(self, field_data):
    expr = (field_data.get("condition_visible_expr") or "").strip()
    if not expr:
        return True
    result = self.evaluate_logic_condition(expr)
    return True if result is None else bool(result)


def _runtime_field_is_readonly(self, field_data):
    base = bool(field_data.get("logic_readonly", False))
    formula_locked = bool((field_data.get("logic_formula") or "").strip() and field_data.get("lock_formula_field", True))
    expr = (field_data.get("condition_readonly_expr") or "").strip()
    cond = self.evaluate_logic_condition(expr) if expr else False
    return base or formula_locked or bool(cond)


def _runtime_field_bg_rgba(self, field_data):
    base = hex_to_rgba(field_data.get("bg_color"), (0.2, 0.22, 0.29, 1))
    expr = (field_data.get("condition_color_expr") or "").strip()
    if expr and self.evaluate_logic_condition(expr) is True:
        return hex_to_rgba(field_data.get("condition_bg_color"), base)
    return base


_b.RuntimeTextWidget = RuntimeTextWidget
_b.RuntimeFieldWidget = RuntimeFieldWidget
RuntimePreviewController.get_field_by_id = _runtime_get_field_by_id
RuntimePreviewController.get_field_by_logical_id = _runtime_get_field_by_logical_id
RuntimePreviewController.get_field_label = _runtime_get_field_label
RuntimePreviewController.get_field_property_value = _runtime_get_field_property_value
RuntimePreviewController.render_text_template = _runtime_render_text_template
RuntimePreviewController.evaluate_logic_condition = _runtime_evaluate_logic_condition
RuntimePreviewController.recompute_logic = _runtime_recompute_logic
RuntimePreviewController.update_field_input = _runtime_update_field_input
RuntimePreviewController.execute_button_action = _runtime_execute_button_action
RuntimePreviewController.field_is_visible = _runtime_field_is_visible
RuntimePreviewController.field_is_readonly = _runtime_field_is_readonly
RuntimePreviewController.field_bg_rgba = _runtime_field_bg_rgba

_orig_editor_text_refresh_geometry = _b.SystemTextWidget.refresh_geometry
_orig_editor_text_set_selected = _b.SystemTextWidget.set_selected
_orig_editor_field_refresh_geometry = _b.SystemFieldWidget.refresh_geometry
_orig_editor_field_set_selected = _b.SystemFieldWidget.set_selected
_orig_editor_field_update_handles = _b.SystemFieldWidget._update_handles
_orig_editor_field_build_content = _b.SystemFieldWidget._build_content
_orig_editor_field_on_touch_down = _b.SystemFieldWidget.on_touch_down
_orig_editor_field_on_touch_move = _b.SystemFieldWidget.on_touch_move
_orig_editor_field_on_touch_up = _b.SystemFieldWidget.on_touch_up


def _iter_child_widgets(widget):
    for child in getattr(widget, "children", []):
        yield child
        yield from _iter_child_widgets(child)


def _editor_field_on_touch_down(self, touch):
    if getattr(self, "_content", None) is not None and self.field_data.get("content_type") == "attribute":
        for child in _iter_child_widgets(self._content):
            if isinstance(child, Button) and child.collide_point(*touch.pos):
                self._child_touch_target = child
                return child.on_touch_down(touch)
    self._child_touch_target = None
    return _orig_editor_field_on_touch_down(self, touch)


def _editor_field_on_touch_move(self, touch):
    target = getattr(self, "_child_touch_target", None)
    if target is not None:
        return target.on_touch_move(touch)
    return _orig_editor_field_on_touch_move(self, touch)


def _editor_field_on_touch_up(self, touch):
    target = getattr(self, "_child_touch_target", None)
    if target is not None:
        self._child_touch_target = None
        return target.on_touch_up(touch)
    return _orig_editor_field_on_touch_up(self, touch)


def _editor_text_refresh_geometry(self):
    _orig_editor_text_refresh_geometry(self)
    try:
        self.label.color = hex_to_rgba(self.text_data.get("text_color"), (0.98, 0.94, 0.88, 1))
        self._bg_color.rgba = hex_to_rgba(self.text_data.get("bg_color"), (0, 0, 0, 0))
        self._selection_color.rgba = (0.92, 0.72, 0.22, 1) if getattr(self, "selected", False) else (0, 0, 0, 0)
    except Exception:
        pass


def _editor_text_set_selected(self, selected):
    _orig_editor_text_set_selected(self, selected)
    try:
        self._selection_color.rgba = (0.92, 0.72, 0.22, 1) if selected else (0, 0, 0, 0)
    except Exception:
        pass


def _editor_field_refresh_geometry(self):
    _orig_editor_field_refresh_geometry(self)
    try:
        content_type = self.field_data.get("content_type", "text")
        palette = {
            "title": (0.28, 0.18, 0.14, 0.96),
            "button": (0.32, 0.18, 0.16, 0.96),
            "attribute": (0.20, 0.14, 0.13, 0.96),
            "container": (0.16, 0.11, 0.10, 0.90),
            "inventory": (0.16, 0.12, 0.10, 0.96),
            "text": (0.18, 0.13, 0.12, 0.96),
        }
        self._shadow_color.rgba = (0, 0, 0, 0.22)
        self._bg_color.rgba = hex_to_rgba(self.field_data.get("bg_color"), palette.get(content_type, palette["text"]))
        if isinstance(getattr(self, "_content", None), SystemColorButton):
            self._content.set_fill_color(hex_to_rgba(self.field_data.get("bg_color"), palette.get(content_type, palette["text"])))
            self._content.color = hex_to_rgba(self.field_data.get("text_color"), (0.98, 0.94, 0.88, 1))
        if self._text_overlay is not None:
            self._text_overlay.color = hex_to_rgba(self.field_data.get("text_color"), (0.98, 0.94, 0.88, 1))
    except Exception:
        pass


def _editor_field_set_selected(self, selected):
    _orig_editor_field_set_selected(self, selected)
    try:
        self._selection_color.rgba = (0.92, 0.72, 0.22, 1) if selected else (0, 0, 0, 0)
        self._handle_fill.rgba = (0.92, 0.72, 0.22, 1) if selected else (0, 0, 0, 0)
    except Exception:
        pass


def _editor_field_update_handles(self):
    _orig_editor_field_update_handles(self)
    try:
        selected = getattr(self, "selected", False)
        self._handle_fill.rgba = (0.92, 0.72, 0.22, 1) if selected else (0, 0, 0, 0)
        for rect in getattr(self, "_handles", []):
            rect.radius = [dp(5)]
    except Exception:
        pass


def _editor_field_build_content(self):
    if self.field_data.get("content_type") == "button":
        btn = SystemColorButton(
            text=(self.field_data.get("text") or "").strip(),
            size_hint=(None, None),
            font_name=self.field_data.get("font_name", "MonSemiBold"),
        )
        btn.disable_btn_sound = True
        btn.set_fill_color(hex_to_rgba(self.field_data.get("bg_color"), (0.32, 0.18, 0.16, 0.96)))
        btn.color = hex_to_rgba(self.field_data.get("text_color"), (0.98, 0.94, 0.88, 1))
        return btn
    if self.field_data.get("content_type") == "attribute":
        row = BoxLayout(orientation="horizontal", spacing=dp(4), padding=dp(4))
        name = Label(
            text=(self.field_data.get("text") or self.field_data.get("logical_id") or "Atributo").strip(),
            font_name=self.field_data.get("font_name", "MonSemiBold"),
            color=hex_to_rgba(self.field_data.get("text_color"), (0.98, 0.94, 0.88, 1)),
            size_hint_x=0.42,
            halign="center",
            valign="middle",
        )
        name.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
        minus_btn = SystemColorButton(text="-", size_hint_x=0.18)
        minus_btn.set_fill_color((0.28, 0.18, 0.16, 0.96))
        value_box = StyledPreviewInput(
            text=str(self.field_data.get("current_value", self.field_data.get("default_value", "0")) or "0"),
            multiline=False,
            readonly=True,
            halign="center",
            size_hint_x=0.22,
            bg_rgba=hex_to_rgba(self.field_data.get("bg_color"), (0.20, 0.14, 0.13, 0.96)),
            text_rgba=hex_to_rgba(self.field_data.get("text_color"), (0.98, 0.94, 0.88, 1)),
        )
        plus_btn = SystemColorButton(text="+", size_hint_x=0.18)
        plus_btn.set_fill_color((0.28, 0.18, 0.16, 0.96))
        def _bump_editor_attribute(delta):
            current_value = self.screen._coerce_logic_value(self.field_data.get("current_value", self.field_data.get("default_value", 0)))
            try:
                next_value = current_value + delta
            except Exception:
                next_value = delta
            self.field_data["current_value"] = next_value
            self.screen.recompute_logic()
            self.refresh_geometry()
        minus_step = self.screen._coerce_logic_value(self.field_data.get("attribute_step_minus", 1))
        plus_step = self.screen._coerce_logic_value(self.field_data.get("attribute_step_plus", 1))
        minus_btn.bind(on_release=lambda *_: _bump_editor_attribute(-minus_step))
        plus_btn.bind(on_release=lambda *_: _bump_editor_attribute(plus_step))
        row.add_widget(name)
        row.add_widget(minus_btn)
        row.add_widget(value_box)
        row.add_widget(plus_btn)
        return row
    if self.field_data.get("content_type") == "inventory":
        box = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(8))
        title = Label(text="Inventario", font_name="MonBold", size_hint_y=None, height=dp(24), color=(0.98, 0.93, 0.86, 1), halign="left", valign="middle")
        title.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
        info = Label(
            text=f"Slots: {int(self.field_data.get('inventory_slot_limit', 12) or 12)} | Peso: {'Sí' if self.field_data.get('inventory_use_weight', False) else 'No'} | Mochila: {'Sí' if self.field_data.get('inventory_use_bundle', False) else 'No'} | Tiers: {int(self.field_data.get('inventory_bundle_tiers', 3) or 0)}",
            font_name="MonSemiBold",
            color=(0.90, 0.86, 0.80, 0.92),
            halign="left",
            valign="middle",
        )
        info.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
        box.add_widget(title)
        box.add_widget(info)
        return box
    if self.field_data.get("content_type") == "equipment":
        box = BoxLayout(orientation="vertical", spacing=0, padding=dp(8))
        box.add_widget(Widget())
        return box
    return _orig_editor_field_build_content(self)


_b.SystemTextWidget.refresh_geometry = _editor_text_refresh_geometry
_b.SystemTextWidget.set_selected = _editor_text_set_selected
_b.SystemFieldWidget.refresh_geometry = _editor_field_refresh_geometry
_b.SystemFieldWidget.set_selected = _editor_field_set_selected
_b.SystemFieldWidget.on_touch_down = _editor_field_on_touch_down
_b.SystemFieldWidget.on_touch_move = _editor_field_on_touch_move
_b.SystemFieldWidget.on_touch_up = _editor_field_on_touch_up
_b.SystemFieldWidget._update_handles = _editor_field_update_handles
_b.SystemFieldWidget._build_content = _editor_field_build_content


class SystemMakerScreen(Screen):
    _MIXIN_NAMES = [
        "_coerce_logic_value", "_safe_eval_formula", "recompute_logic", "render_text_template", "evaluate_logic_condition",
        "_on_key_down", "select_item", "delete_selected_item", "edit_selected_item", "open_logic_popup",
        "_collect_occupied_rects", "_rects_overlap", "_find_duplicate_position", "duplicate_selected_item", "copy_selected_item", "paste_copied_item",
        "_duplicate_text", "_duplicate_field_with_linked_texts", "bring_selected_to_front", "activate_eyedropper", "_update_eyedropper_button_state",
        "_copy_colors_between_items", "apply_eyedropper_from", "send_selected_to_back", "get_field_label", "get_field_choices", "get_logic_field_choices",
        "get_field_by_id", "get_field_property_value", "move_linked_texts_with_field", "move_field_with_linked_text", "_open_font_picker",
        "open_dictionaries_popup", "open_sheet_background_popup", "open_field_popup", "open_text_popup", "_serialize_system",
        "_generate_unique_system_path", "_write_system_file", "_clear_current_system", "_load_system_payload", "load_system_popup",
        "_ask_overwrite_system", "save_system_popup",
    ]

    def _style_panel(self, widget, fill=(0.15, 0.10, 0.09, 0.92), border=(0.90, 0.76, 0.62, 0.20), radius=dp(14), padding=None):
        if padding is not None and hasattr(widget, "padding"):
            widget.padding = padding
        with widget.canvas.before:
            widget._rf_shadow_color = Color(0, 0, 0, 0.22)
            widget._rf_shadow = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[radius])
            widget._rf_fill_color = Color(*fill)
            widget._rf_fill = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[radius])
        with widget.canvas.after:
            widget._rf_border_color = Color(*border)
            widget._rf_border = Line(rounded_rectangle=(widget.x, widget.y, widget.width, widget.height, radius), width=1.1)
            widget._rf_inner_color = Color(0.46, 0.32, 0.26, 0.22)
            widget._rf_inner = Line(rounded_rectangle=(widget.x + dp(4), widget.y + dp(4), max(0, widget.width - dp(8)), max(0, widget.height - dp(8)), max(dp(8), radius - dp(2))), width=0.9)
        widget.bind(
            pos=lambda inst, _v: (
                setattr(inst._rf_shadow, "pos", (inst.x, inst.y - dp(2))),
                setattr(inst._rf_fill, "pos", inst.pos),
                setattr(inst._rf_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, radius)),
                setattr(inst._rf_inner, "rounded_rectangle", (inst.x + dp(4), inst.y + dp(4), max(0, inst.width - dp(8)), max(0, inst.height - dp(8)), max(dp(8), radius - dp(2)))),
            ),
            size=lambda inst, _v: (
                setattr(inst._rf_shadow, "size", (inst.width, inst.height + dp(2))),
                setattr(inst._rf_fill, "size", inst.size),
                setattr(inst._rf_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, radius)),
                setattr(inst._rf_inner, "rounded_rectangle", (inst.x + dp(4), inst.y + dp(4), max(0, inst.width - dp(8)), max(0, inst.height - dp(8)), max(dp(8), radius - dp(2)))),
            ),
        )

    def _style_button(self, button, fill=(0.31, 0.18, 0.14, 0.96), radius=dp(12)):
        with button.canvas.before:
            button._rf_btn_shadow_color = Color(0, 0, 0, 0.18)
            button._rf_btn_shadow = RoundedRectangle(pos=button.pos, size=button.size, radius=[radius])
            button._rf_btn_fill_color = Color(*fill)
            button._rf_btn_fill = RoundedRectangle(pos=button.pos, size=button.size, radius=[radius])
        with button.canvas.after:
            button._rf_btn_border_color = Color(0.95, 0.80, 0.70, 0.18)
            button._rf_btn_border = Line(rounded_rectangle=(button.x, button.y, button.width, button.height, radius), width=1.0)
            button._rf_btn_top_color = Color(0.98, 0.92, 0.84, 0.05)
            button._rf_btn_top = Line(points=[button.x + dp(8), button.y + button.height - dp(6), button.x + button.width - dp(8), button.y + button.height - dp(6)], width=1.0)
        button.color = (0.98, 0.93, 0.86, 1)
        button.bind(
            pos=lambda inst, _v: (
                setattr(inst._rf_btn_shadow, "pos", (inst.x, inst.y - dp(2))),
                setattr(inst._rf_btn_fill, "pos", inst.pos),
                setattr(inst._rf_btn_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, radius)),
                setattr(inst._rf_btn_top, "points", [inst.x + dp(8), inst.y + inst.height - dp(6), inst.x + inst.width - dp(8), inst.y + inst.height - dp(6)]),
            ),
            size=lambda inst, _v: (
                setattr(inst._rf_btn_shadow, "size", (inst.width, inst.height + dp(2))),
                setattr(inst._rf_btn_fill, "size", inst.size),
                setattr(inst._rf_btn_border, "rounded_rectangle", (inst.x, inst.y, inst.width, inst.height, radius)),
                setattr(inst._rf_btn_top, "points", [inst.x + dp(8), inst.y + inst.height - dp(6), inst.x + inst.width - dp(8), inst.y + inst.height - dp(6)]),
            ),
            state=lambda inst, _v: self._refresh_button_skin(inst, fill),
        )
        self._refresh_button_skin(button, fill)

    def _refresh_button_skin(self, button, fill):
        pressed = getattr(button, "state", "normal") == "down"
        if hasattr(button, "_rf_btn_fill_color"):
            button._rf_btn_fill_color.rgba = (fill[0] - 0.05, fill[1] - 0.04, fill[2] - 0.04, fill[3]) if pressed else fill
        if hasattr(button, "_rf_btn_shadow"):
            button._rf_btn_shadow.pos = (button.x, button.y - (dp(1) if pressed else dp(2)))

    def _style_popup_layout(self, layout):
        self._style_panel(layout, fill=(0.14, 0.10, 0.09, 0.96), border=(0.90, 0.76, 0.62, 0.18), radius=dp(16), padding=dp(10))

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._fields = []
        self._texts = []
        self._selected_item = None
        self._systems_dir = os.path.join("saves", "systems")
        self._active_popup = None
        self._sheet_bg_color = rgba_to_hex((0.10, 0.11, 0.15, 1))
        self._inspector_updating = False
        self._current_system_path = None
        self._current_system_name = "Nuevo sistema"
        self._logic_context = {}
        self._logic_dictionaries = {}
        self._undo_stack = []
        self._redo_stack = []
        self._pending_visual_state = None
        self._clipboard_item = None
        self._eyedropper_target = None
        self._sheet_bg_image = ""
        self._bg_image_path = os.path.abspath(os.path.join("assets", "images", "background_dm.png")).replace("\\", "/")
        os.makedirs(self._systems_dir, exist_ok=True)

        root = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(12))
        with root.canvas.before:
            Color(1, 1, 1, 1)
            self._bg = Rectangle(pos=root.pos, size=root.size, source=self._bg_image_path if os.path.exists(self._bg_image_path) else "")
            Color(0.05, 0.04, 0.04, 0.28)
            self._bg_tint = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=self._update_bg, size=self._update_bg)

        top = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        self._style_panel(top, fill=(0.15, 0.10, 0.09, 0.92), border=(0.90, 0.76, 0.62, 0.20), radius=dp(14), padding=dp(10))
        title = Label(text="System Maker", font_name="MonExtraBold", font_size=sp(22), halign="left", valign="middle")
        title.color = (0.98, 0.93, 0.86, 1)
        title.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
        top.add_widget(title)
        menu_btn = GoldButton(text="Menu", size_hint=(None, None), size=(dp(110), dp(40)))
        self._style_button(menu_btn, fill=(0.36, 0.18, 0.18, 0.96))
        menu_btn.bind(on_release=lambda *_: self._go_menu())
        top.add_widget(menu_btn)
        root.add_widget(top)

        body = BoxLayout(orientation="horizontal", spacing=dp(10))
        self.sidebar = BoxLayout(orientation="vertical", size_hint=(None, 1), width=dp(164), spacing=dp(8))
        self._style_panel(self.sidebar, fill=(0.13, 0.09, 0.09, 0.94), border=(0.90, 0.76, 0.62, 0.18), radius=dp(16), padding=dp(8))
        self.toolbar = BoxLayout(orientation="vertical", size_hint_y=None, width=dp(150), spacing=dp(8), padding=(0, 0, dp(4), 0))
        self.toolbar.bind(minimum_height=self.toolbar.setter("height"))
        self.toolbar.add_widget(self._make_toolbar_title("Campos"))
        self.btn_add_field = self._make_tool_button("Campo", lambda *_: self.open_field_popup())
        self.btn_add_text = self._make_tool_button("Texto", lambda *_: self.open_text_popup())
        self.btn_sheet_bg = self._make_tool_button("Fondo hoja", lambda *_: self.open_sheet_background_popup())
        self.btn_dictionaries = self._make_tool_button("Diccionarios", lambda *_: self.open_dictionaries_popup())
        self.btn_edit = self._make_tool_button("Editar", lambda *_: self.edit_selected_item())
        self.btn_configure = self._make_tool_button("Configurar", lambda *_: self.open_logic_popup())
        self.btn_duplicate = self._make_tool_button("Duplicar", lambda *_: self.duplicate_selected_item())
        self.btn_eyedropper = self._make_tool_button("Gotero color", lambda *_: self.activate_eyedropper())
        self.btn_front = self._make_tool_button("Al frente", lambda *_: self.bring_selected_to_front())
        self.btn_back = self._make_tool_button("Al fondo", lambda *_: self.send_selected_to_back())
        self.btn_delete = self._make_tool_button("Eliminar", lambda *_: self.delete_selected_item())
        self.btn_load = self._make_tool_button("Cargar", lambda *_: self.load_system_popup())
        self.btn_delete_system = self._make_tool_button("Borrar sistema", lambda *_: self.delete_system_popup())
        self.btn_save = self._make_tool_button("Guardar", lambda *_: self.save_system_popup())
        self.btn_preview = self._make_tool_button("Previsualizar", lambda *_: self.open_preview_popup())
        for btn in (self.btn_add_field, self.btn_add_text, self.btn_sheet_bg, self.btn_dictionaries, self.btn_edit, self.btn_configure, self.btn_duplicate, self.btn_eyedropper, self.btn_front, self.btn_back, self.btn_delete, self.btn_load, self.btn_delete_system, self.btn_save, self.btn_preview):
            self._style_button(btn)
            self.toolbar.add_widget(btn)
        self.toolbar.add_widget(Widget(size_hint_y=None, height=dp(8)))
        self._update_eyedropper_button_state()
        self.toolbar_scroll = ScrollView(size_hint=(None, 1), width=dp(164), do_scroll_x=False, bar_width=dp(8), scroll_type=["bars", "content"])
        self.toolbar_scroll.add_widget(self.toolbar)
        self.sidebar.add_widget(self.toolbar_scroll)
        self.inspector_panel = self._build_geometry_inspector()
        self.sidebar.add_widget(self.inspector_panel)
        body.add_widget(self.sidebar)

        canvas_holder = BoxLayout(orientation="vertical", spacing=dp(8))
        self._style_panel(canvas_holder, fill=(0.12, 0.09, 0.08, 0.74), border=(0.90, 0.76, 0.62, 0.14), radius=dp(16), padding=dp(10))
        self.info_bar = Label(text="La hoja usa base 900x600. Puedes mover y redimensionar elementos dentro del área.", size_hint_y=None, height=dp(30), font_name="MonSemiBold", color=(0.85, 0.87, 0.91, 0.92), halign="left", valign="middle")
        self.info_bar.text = "La hoja usa base 900x600. Puedes mover y redimensionar elementos dentro del área."
        self.info_bar.color = (0.95, 0.92, 0.86, 0.96)
        self.info_bar.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
        canvas_holder.add_widget(self.info_bar)
        self.preview_anchor = AnchorLayout(anchor_x="center", anchor_y="center")
        self._style_panel(self.preview_anchor, fill=(0.18, 0.13, 0.11, 0.60), border=(0.90, 0.76, 0.62, 0.16), radius=dp(18), padding=dp(18))
        self.preview = SheetPreview(self, size_hint=(None, None), size=(DESIGN_W, DESIGN_H))
        self.preview.set_bg_color(hex_to_rgba(self._sheet_bg_color, (0.10, 0.11, 0.15, 1)))
        self.preview.set_bg_image(self._sheet_bg_image)
        self.preview_anchor.add_widget(self.preview)
        canvas_holder.add_widget(self.preview_anchor)
        canvas_holder.bind(size=self._fit_preview)
        self.preview_anchor.bind(size=self._fit_preview)
        body.add_widget(canvas_holder)
        root.add_widget(body)
        self.add_widget(root)
        self.refresh_geometry_inspector()

    def _update_bg(self, instance, _value):
        self._bg.pos = instance.pos
        self._bg.size = instance.size

    def _fit_preview(self, instance, _value):
        target = self.preview_anchor if hasattr(self, "preview_anchor") else instance
        available_w = max(100, target.width - dp(40))
        available_h = max(100, target.height - dp(40))
        self.preview.update_scale(available_w, available_h)
        self.preview._update_canvas()

    def _make_toolbar_title(self, text):
        box = BoxLayout(size_hint_y=None, height=dp(36))
        box.add_widget(Label(text=text, font_name="MonBold", font_size=sp(16), color=(0.98, 0.93, 0.86, 1)))
        return box

    def _make_tool_button(self, text, callback):
        btn = RoundedButton(text=text, size_hint_y=None, height=dp(42))
        btn.bind(on_release=callback)
        return btn

    def _popup_size(self, desired_w, desired_h, margin_w=dp(36), margin_h=dp(36)):
        max_w = max(dp(280), Window.width - margin_w)
        max_h = max(dp(220), Window.height - margin_h)
        return (min(desired_w, max_w), min(desired_h, max_h))

    def _bind_enter_apply(self, inputs, callback):
        for widget in inputs:
            if widget is not None:
                widget.bind(on_text_validate=callback)

    def _make_inspector_input(self):
        box = RoundedTextInput()
        box.height = dp(34)
        try:
            box.bg_color.rgba = (0.18, 0.12, 0.11, 0.96)
            box.text_input.foreground_color = (0.98, 0.94, 0.88, 1)
            box.text_input.hint_text_color = (0.82, 0.74, 0.68, 0.88)
        except Exception:
            pass
        ti = box.text_input
        ti.input_filter = "int"
        ti.multiline = False
        ti.bind(on_text_validate=lambda *_: self._apply_geometry_from_inspector())
        ti.bind(focus=lambda _inst, focused: self._apply_geometry_from_inspector() if not focused else None)
        return box

    def _build_geometry_inspector(self):
        panel = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6), padding=(0, dp(2), 0, 0))
        self._style_panel(panel, fill=(0.14, 0.10, 0.09, 0.90), border=(0.90, 0.76, 0.62, 0.16), radius=dp(14), padding=dp(8))
        panel.bind(minimum_height=panel.setter("height"))
        self.inspector_hint = Label(text="Selecciona un campo para editar su posición y tamaño.", size_hint_y=None, height=dp(42), font_name="MonSemiBold", color=(0.82, 0.84, 0.89, 0.9), halign="left", valign="middle")
        self.inspector_hint.text = "Selecciona un campo para editar su posición y tamaño."
        self.inspector_hint.color = (0.95, 0.92, 0.86, 0.92)
        self.inspector_hint.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
        panel.add_widget(self.inspector_hint)
        row_pos = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        self.inspector_x_box = self._make_inspector_input()
        self.inspector_y_box = self._make_inspector_input()
        row_pos.add_widget(Label(text="X", size_hint_x=0.12, font_name="MonBold"))
        row_pos.add_widget(self.inspector_x_box)
        row_pos.add_widget(Label(text="Y", size_hint_x=0.12, font_name="MonBold"))
        row_pos.add_widget(self.inspector_y_box)
        panel.add_widget(row_pos)
        row_size = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        self.inspector_w_box = self._make_inspector_input()
        self.inspector_h_box = self._make_inspector_input()
        row_size.add_widget(Label(text="Ancho", size_hint_x=0.22, font_name="MonBold"))
        row_size.add_widget(self.inspector_w_box)
        row_size.add_widget(Label(text="Alto", size_hint_x=0.18, font_name="MonBold"))
        row_size.add_widget(self.inspector_h_box)
        panel.add_widget(row_size)
        return panel

    def _get_selected_payload(self):
        if self._selected_item is None:
            return None
        if hasattr(self._selected_item, "field_data"):
            return self._selected_item.field_data
        if hasattr(self._selected_item, "text_data"):
            return self._selected_item.text_data
        return None

    def refresh_geometry_inspector(self):
        self._inspector_updating = True
        data = self._get_selected_payload()
        is_field = self._selected_item is not None and hasattr(self._selected_item, "field_data")
        boxes = (self.inspector_x_box.text_input, self.inspector_y_box.text_input, self.inspector_w_box.text_input, self.inspector_h_box.text_input)
        if data is None:
            self.inspector_hint.text = "Selecciona un campo para editar su posición y tamaño."
            for ti in boxes:
                ti.text = ""
                ti.readonly = True
        else:
            self.inspector_hint.text = f"Inspector: {data.get('content_type', 'texto') if is_field else 'texto'}"
            self.inspector_x_box.text_input.text = str(int(round(float(data.get('x', 0)))))
            self.inspector_y_box.text_input.text = str(int(round(float(data.get('y', 0)))))
            self.inspector_w_box.text_input.text = str(int(round(float(data.get('width', 0)))))
            self.inspector_h_box.text_input.text = str(int(round(float(data.get('height', 0)))))
            self.inspector_x_box.text_input.readonly = False
            self.inspector_y_box.text_input.readonly = False
            self.inspector_w_box.text_input.readonly = not is_field
            self.inspector_h_box.text_input.readonly = not is_field
        self._inspector_updating = False

    def _apply_geometry_from_inspector(self):
        if self._inspector_updating or self._selected_item is None:
            return
        data = self._get_selected_payload()
        if data is None:
            return
        try:
            new_x = float(self.inspector_x_box.text_input.text or data.get("x", 0))
            new_y = float(self.inspector_y_box.text_input.text or data.get("y", 0))
            if hasattr(self._selected_item, "field_data"):
                new_w = max(20, float(self.inspector_w_box.text_input.text or data.get("width", 200)))
                new_h = max(30, float(self.inspector_h_box.text_input.text or data.get("height", 60)))
            else:
                new_w = data.get("width", 120)
                new_h = data.get("height", 36)
        except ValueError:
            self.refresh_geometry_inspector()
            return
        new_x = max(0, min(DESIGN_W - new_w, new_x))
        new_y = max(0, min(DESIGN_H - new_h, new_y))
        if hasattr(self._selected_item, "field_data"):
            self._begin_visual_change()
            old_x = data.get("x", 0)
            old_y = data.get("y", 0)
            data.update({"x": new_x, "y": new_y, "width": new_w, "height": new_h})
            self._selected_item.refresh_geometry()
            self.move_linked_texts_with_field(data.get("id"), new_x - old_x, new_y - old_y)
            self._finish_visual_change()
        else:
            self._begin_visual_change()
            old_x = data.get("x", 0)
            old_y = data.get("y", 0)
            data.update({"x": new_x, "y": new_y})
            self._selected_item.refresh_geometry()
            linked_id = data.get("linked_field_id")
            if linked_id and data.get("follow_field", False):
                self.move_field_with_linked_text(linked_id, new_x - old_x, new_y - old_y)
            self._finish_visual_change()
        self.refresh_geometry_inspector()

    def _go_menu(self):
        if self.manager:
            self.manager.current = "menu"

    def open_preview_popup(self):
        self.recompute_logic()
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        self._style_popup_layout(content)
        notice = Label(text="Esta versión aún no implementa cálculos reales al cargar el sistema.", size_hint_y=None, height=dp(28), font_name="MonSemiBold", color=(0.88, 0.82, 0.52, 0.95), halign="left", valign="middle")
        notice.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
        content.add_widget(notice)
        anchor = AnchorLayout(anchor_x="center", anchor_y="center", size_hint=(1, 1))
        self._style_panel(anchor, fill=(0.17, 0.12, 0.11, 0.72), border=(0.90, 0.76, 0.62, 0.14), radius=dp(14), padding=dp(12))
        runtime_controller = RuntimePreviewController(self)
        preview = SheetPreview(runtime_controller, size_hint=(None, None), size=(DESIGN_W, DESIGN_H))
        runtime_controller.preview = preview
        preview.set_bg_color(hex_to_rgba(runtime_controller.sheet_bg_color, (0.10, 0.11, 0.15, 1)))
        preview.set_bg_image(getattr(self, "_sheet_bg_image", ""))
        runtime_controller.attach_preview(preview)
        anchor.add_widget(preview)
        content.add_widget(anchor)
        actions = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        btn_close = GoldButton(text="Cerrar")
        self._style_button(btn_close, fill=(0.31, 0.18, 0.14, 0.96))
        actions.add_widget(Label())
        actions.add_widget(btn_close)
        content.add_widget(actions)
        popup = Popup(title="Previsualizar hoja", content=content, size_hint=(None, None), size=self._popup_size(dp(960), dp(700), margin_w=dp(24), margin_h=dp(24)), auto_dismiss=False)
        self._popup_opened(popup)
        def _fit_popup_preview(*_args):
            available_w = max(120, anchor.width - dp(24))
            available_h = max(120, anchor.height - dp(24))
            preview.update_scale(available_w, available_h)
            preview._update_canvas()
        popup.bind(on_open=_fit_popup_preview, size=_fit_popup_preview)
        anchor.bind(size=_fit_popup_preview, pos=lambda *_: preview._update_canvas())
        btn_close.bind(on_release=lambda *_: popup.dismiss())
        popup.open()

    def load_system_popup(self):
        files = sorted(
            [name for name in os.listdir(self._systems_dir) if name.lower().endswith(".json")],
            key=lambda item: item.lower(),
        )
        layout = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        self._style_popup_layout(layout)
        if not files:
            msg = Label(
                text="No hay sistemas guardados todavía.",
                font_name="MonSemiBold",
                halign="left",
                valign="middle",
            )
            msg.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
            layout.add_widget(msg)
            btn_close = GoldButton(text="Cerrar", size_hint_y=None, height=dp(42))
            self._style_button(btn_close, fill=(0.31, 0.18, 0.14, 0.96))
            layout.add_widget(btn_close)
            popup = Popup(title="Cargar sistema", content=layout, size_hint=(None, None), size=self._popup_size(dp(420), dp(180)), auto_dismiss=False)
            self._popup_opened(popup)
            btn_close.bind(on_release=lambda *_: popup.dismiss())
            popup.open()
            return

        scroll = FixedScrollView(scroll_y=1, bar_width=dp(8), scroll_type=["bars", "content"])
        content = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(4), size_hint_y=None)
        content.bind(minimum_height=content.setter("height"))
        scroll.add_widget(content)
        layout.add_widget(scroll)
        actions = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        btn_cancel = RoundedButton(text="Cancelar")
        btn_manage = RoundedButton(text="Borrar sistema")
        self._style_button(btn_cancel, fill=(0.30, 0.17, 0.14, 0.96))
        self._style_button(btn_manage, fill=(0.36, 0.18, 0.18, 0.96))
        actions.add_widget(btn_manage)
        actions.add_widget(btn_cancel)
        layout.add_widget(actions)
        popup = Popup(title="Cargar sistema", content=layout, size_hint=(None, None), size=self._popup_size(dp(500), dp(520)), auto_dismiss=False)
        self._popup_opened(popup)

        def _load_file(filename):
            target = os.path.join(self._systems_dir, filename)
            try:
                with open(target, "r", encoding="utf-8") as fh:
                    payload = json.load(fh)
                self._load_system_payload(payload, target)
            except Exception as exc:
                self.info_bar.text = f"No se pudo cargar {filename}: {exc}"
                return
            popup.dismiss()

        for filename in files:
            row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
            btn = RoundedButton(text=os.path.splitext(filename)[0])
            self._style_button(btn, fill=(0.28, 0.17, 0.14, 0.96))
            btn.bind(on_release=lambda _btn, name=filename: _load_file(name))
            row.add_widget(btn)
            content.add_widget(row)

        btn_manage.bind(on_release=lambda *_: (popup.dismiss(), self.delete_system_popup()))
        btn_cancel.bind(on_release=lambda *_: popup.dismiss())
        popup.open()

    def delete_system_popup(self):
        files = sorted(
            [name for name in os.listdir(self._systems_dir) if name.lower().endswith(".json")],
            key=lambda item: item.lower(),
        )
        layout = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        if not files:
            msg = Label(
                text="No hay sistemas guardados para borrar.",
                font_name="MonSemiBold",
                halign="left",
                valign="middle",
            )
            msg.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
            layout.add_widget(msg)
            btn_close = GoldButton(text="Cerrar", size_hint_y=None, height=dp(42))
            layout.add_widget(btn_close)
            popup = Popup(title="Borrar sistema", content=layout, size_hint=(None, None), size=self._popup_size(dp(420), dp(180)), auto_dismiss=False)
            self._popup_opened(popup)
            btn_close.bind(on_release=lambda *_: popup.dismiss())
            popup.open()
            return

        scroll = FixedScrollView(scroll_y=1, bar_width=dp(8), scroll_type=["bars", "content"])
        content = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(4), size_hint_y=None)
        content.bind(minimum_height=content.setter("height"))
        scroll.add_widget(content)
        layout.add_widget(scroll)
        actions = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        btn_close = RoundedButton(text="Cerrar")
        actions.add_widget(btn_close)
        layout.add_widget(actions)
        popup = Popup(title="Borrar sistema", content=layout, size_hint=(None, None), size=self._popup_size(dp(560), dp(520)), auto_dismiss=False)
        self._popup_opened(popup)

        def _confirm_delete(filename):
            confirm_layout = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
            msg = Label(
                text=f"¿Borrar `{os.path.splitext(filename)[0]}`?\nEsta acción no se puede deshacer.",
                font_name="MonSemiBold",
                halign="left",
                valign="middle",
            )
            msg.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
            confirm_layout.add_widget(msg)
            confirm_actions = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
            btn_cancel_confirm = RoundedButton(text="Cancelar")
            btn_delete_confirm = GoldButton(text="Borrar")
            confirm_actions.add_widget(btn_cancel_confirm)
            confirm_actions.add_widget(btn_delete_confirm)
            confirm_layout.add_widget(confirm_actions)
            confirm_popup = Popup(title="Confirmar borrado", content=confirm_layout, size_hint=(None, None), size=self._popup_size(dp(430), dp(180)), auto_dismiss=False)
            self._popup_opened(confirm_popup)

            def _do_delete(*_args):
                target = os.path.join(self._systems_dir, filename)
                try:
                    if self._current_system_path and os.path.normcase(os.path.abspath(self._current_system_path)) == os.path.normcase(os.path.abspath(target)):
                        self._current_system_path = None
                        self._current_system_name = "Nuevo sistema"
                    os.remove(target)
                    self.info_bar.text = f"Sistema borrado: {os.path.splitext(filename)[0]}"
                    confirm_popup.dismiss()
                    popup.dismiss()
                    Clock.schedule_once(lambda *_: self.delete_system_popup(), 0)
                except Exception as exc:
                    self.info_bar.text = f"No se pudo borrar {filename}: {exc}"
                    confirm_popup.dismiss()

            btn_cancel_confirm.bind(on_release=lambda *_: confirm_popup.dismiss())
            btn_delete_confirm.bind(on_release=_do_delete)
            confirm_popup.open()

        for filename in files:
            row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
            name_label = Label(
                text=os.path.splitext(filename)[0],
                font_name="MonSemiBold",
                halign="left",
                valign="middle",
            )
            name_label.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
            btn_delete = RoundedButton(text="Borrar", size_hint=(None, 1), width=dp(110))
            btn_delete.bind(on_release=lambda _btn, name=filename: _confirm_delete(name))
            row.add_widget(name_label)
            row.add_widget(btn_delete)
            content.add_widget(row)

        btn_close.bind(on_release=lambda *_: popup.dismiss())
        popup.open()

    def _textinput_has_focus(self, widget):
        if isinstance(widget, TextInput) and widget.focus:
            return True
        if hasattr(widget, "text_input") and getattr(widget.text_input, "focus", False):
            return True
        for child in getattr(widget, "children", []):
            if self._textinput_has_focus(child):
                return True
        return False

    def on_enter(self):
        Window.bind(on_key_down=self._on_key_down)

    def on_leave(self):
        Window.unbind(on_key_down=self._on_key_down)

    def _popup_opened(self, popup):
        self._active_popup = popup
        Window.unbind(on_key_down=self._on_key_down)
        popup.bind(on_dismiss=lambda *_: self._popup_dismissed(popup))

    def _popup_dismissed(self, popup):
        if self._active_popup is popup:
            self._active_popup = None
        Window.unbind(on_key_down=self._on_key_down)
        Window.bind(on_key_down=self._on_key_down)

    def _capture_visual_state(self):
        order = []
        for widget in reversed(self.preview.children):
            if hasattr(widget, "field_data"):
                order.append(("field", widget.field_data.get("id")))
            elif hasattr(widget, "text_data"):
                order.append(("text", widget.text_data.get("id")))
        return {
            "fields": {field.field_data.get("id"): {"x": field.field_data.get("x", 0), "y": field.field_data.get("y", 0), "width": field.field_data.get("width", 200), "height": field.field_data.get("height", 60)} for field in self._fields},
            "texts": {text.text_data.get("id"): {"x": text.text_data.get("x", 0), "y": text.text_data.get("y", 0)} for text in self._texts},
            "order": order,
        }

    def _begin_visual_change(self):
        if self._pending_visual_state is None:
            self._pending_visual_state = self._capture_visual_state()

    def _finish_visual_change(self):
        if self._pending_visual_state is None:
            return
        after = self._capture_visual_state()
        if after != self._pending_visual_state:
            self._undo_stack.append(copy.deepcopy(self._pending_visual_state))
            self._redo_stack.clear()
        self._pending_visual_state = None

    def _apply_visual_state(self, state):
        field_map = {field.field_data.get("id"): field for field in self._fields}
        text_map = {text.text_data.get("id"): text for text in self._texts}
        for field_id, values in state.get("fields", {}).items():
            if field_id in field_map:
                field_map[field_id].field_data.update(values)
                field_map[field_id].refresh_geometry()
        for text_id, values in state.get("texts", {}).items():
            if text_id in text_map:
                text_map[text_id].text_data.update(values)
                text_map[text_id].refresh_geometry()
        self.refresh_geometry_inspector()

    def undo_visual_change(self):
        if not self._undo_stack:
            return
        current = self._capture_visual_state()
        state = self._undo_stack.pop()
        self._redo_stack.append(copy.deepcopy(current))
        self._apply_visual_state(state)

    def redo_visual_change(self):
        if not self._redo_stack:
            return
        current = self._capture_visual_state()
        state = self._redo_stack.pop()
        self._undo_stack.append(copy.deepcopy(current))
        self._apply_visual_state(state)


for _name in SystemMakerScreen._MIXIN_NAMES:
    setattr(SystemMakerScreen, _name, getattr(_b.RuntimePreviewController, _name))


def _editor_get_field_by_id(self, field_id):
    for field in self._fields:
        if field.field_data.get("id") == field_id:
            return field
    return None


def _editor_get_field_label(self, field_id):
    field = self.get_field_by_id(field_id)
    if field is None:
        return ""
    data = field.field_data
    return (data.get("logical_id") or "").strip() or data.get("content_type", "campo")


def _editor_get_field_property_value(self, field_id, prop_key):
    field = self.get_field_by_id(field_id)
    if field is None:
        return ""
    data = field.field_data
    if prop_key == "type":
        return data.get("content_type", "")
    if prop_key == "default_value":
        return str(data.get("default_value", ""))
    if prop_key == "current_value":
        return _format_compact_value(data.get("current_value", data.get("default_value", "")))
    if prop_key == "size":
        return f"{int(data.get('width', 0))}x{int(data.get('height', 0))}"
    if prop_key == "position":
        return f"{int(data.get('x', 0))},{int(data.get('y', 0))}"
    return ""


def _editor_get_field_choices(self):
    items = [("", "Ninguno")]
    for field in self._fields:
        field_id = field.field_data.get("id")
        label = (field.field_data.get("logical_id") or "").strip() or f"{field.field_data.get('content_type', 'campo')} [{field_id}]"
        items.append((field_id, label))
    return items


def _editor_get_inventory_field_choices(self, include_empty=True):
    items = [("", "Cualquier inventario")] if include_empty else []
    for field in self._fields:
        if field.field_data.get("content_type") != "inventory":
            continue
        field_id = field.field_data.get("id")
        label = (field.field_data.get("logical_id") or "").strip() or (field.field_data.get("text") or "").strip() or f"Inventario [{field_id}]"
        items.append((field_id, label))
    return items


def _editor_get_logic_field_choices(self, include_empty=True):
    items = [("", "Ninguno")] if include_empty else []
    for field in self._fields:
        logical_id = (field.field_data.get("logical_id") or "").strip()
        if logical_id:
            items.append((logical_id, logical_id))
    return items


def _editor_coerce_logic_value(self, value):
    if isinstance(value, bool):
        return value
    if value is None:
        return 0
    if isinstance(value, (int, float)):
        return value
    text = str(value).strip()
    if text == "":
        return 0
    if text.lower() in {"true", "false"}:
        return text.lower() == "true"
    try:
        if "." in text:
            return float(text)
        return int(text)
    except Exception:
        return text


def _editor_safe_eval_formula(self, expression, context, dictionaries=None):
    dictionaries = dictionaries or getattr(self, "_logic_dictionaries", {}) or {}
    expression = str(expression or "").strip()
    assign_match = re.match(r"^\s*[A-Za-z_][A-Za-z0-9_]*\s*=\s*(?![=])(.+)$", expression)
    if assign_match:
        expression = assign_match.group(1).strip()
    sugar_match = re.match(r"(?is)^\s*if\s+(.+?)\s+lookup\s+(.+?)(?:\s+else\s+(.+?))?\s*$", expression)
    if sugar_match:
        cond_expr = sugar_match.group(1).strip()
        true_expr = sugar_match.group(2).strip()
        false_expr = (sugar_match.group(3) or '""').strip() or '""'
        expression = f"IF({cond_expr}, {true_expr}, {false_expr})"
    allowed_binops = {
        ast.Add: lambda a, b: a + b,
        ast.Sub: lambda a, b: a - b,
        ast.Mult: lambda a, b: a * b,
        ast.Div: lambda a, b: a / b,
        ast.FloorDiv: lambda a, b: a // b,
        ast.Mod: lambda a, b: a % b,
    }
    allowed_unary = {
        ast.UAdd: lambda a: +a,
        ast.USub: lambda a: -a,
    }
    allowed_compare = {
        ast.Eq: lambda a, b: a == b,
        ast.NotEq: lambda a, b: a != b,
        ast.Gt: lambda a, b: a > b,
        ast.GtE: lambda a, b: a >= b,
        ast.Lt: lambda a, b: a < b,
        ast.LtE: lambda a, b: a <= b,
    }

    def _eval(node):
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Name):
            if node.id in context:
                return context.get(node.id, 0)
            if node.id in {"True", "False"}:
                return node.id == "True"
            return node.id
        if isinstance(node, ast.BoolOp):
            if isinstance(node.op, ast.And):
                result = True
                for value in node.values:
                    result = result and bool(_eval(value))
                return result
            if isinstance(node.op, ast.Or):
                result = False
                for value in node.values:
                    result = result or bool(_eval(value))
                return result
            raise ValueError("Operador no permitido")
        if isinstance(node, ast.BinOp) and type(node.op) in allowed_binops:
            return allowed_binops[type(node.op)](_eval(node.left), _eval(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in allowed_unary:
            return allowed_unary[type(node.op)](_eval(node.operand))
        if isinstance(node, ast.Compare):
            left = _eval(node.left)
            for op, comparator in zip(node.ops, node.comparators):
                if type(op) not in allowed_compare:
                    raise ValueError("Comparación no permitida")
                right = _eval(comparator)
                if not allowed_compare[type(op)](left, right):
                    return False
                left = right
            return True
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            func_name = node.func.id.upper()
            args = [_eval(arg) for arg in node.args]
            if func_name == "IF":
                if len(args) == 2:
                    return args[1] if bool(args[0]) else 0
                if len(args) == 3:
                    return args[1] if bool(args[0]) else args[2]
                raise ValueError("IF requiere 2 o 3 argumentos")
            if func_name == "LOOKUP":
                if len(args) < 2:
                    raise ValueError("LOOKUP requiere al menos 2 argumentos")
                dict_name = str(args[0])
                key = str(args[1])
                default = args[2] if len(args) > 2 else 0
                return dictionaries.get(dict_name, {}).get(key, default)
            raise ValueError("Función no permitida")
        raise ValueError("Expresión no permitida")

    tree = ast.parse(expression, mode="eval")
    return _eval(tree)


def _editor_recompute_logic(self):
    context = {}
    ordered = list(self._fields)
    dictionaries = getattr(self, "_logic_dictionaries", {}) or {}
    for field in ordered:
        data = field.field_data
        logical_id = _field_logic_key(data)
        base_value = data.get("logic_initial", data.get("default_value", ""))
        if data.get("logic_formula"):
            data.setdefault("current_value", base_value)
        else:
            data["current_value"] = base_value
        if logical_id:
            value = self._coerce_logic_value(data.get("current_value", base_value))
            for alias in _field_logic_aliases(data):
                context[alias] = value
    if not SYSTEM_LOGIC_ENABLED:
        self._logic_context = dict(context)
        for field in ordered:
            field.refresh_geometry()
        for text in self._texts:
            text.refresh_geometry()
        return

    for _ in range(6):
        changed = False
        for field in ordered:
            data = field.field_data
            formula = (data.get("logic_formula") or "").strip()
            logical_id = _field_logic_key(data)
            if not formula:
                continue
            try:
                result = self._safe_eval_formula(formula, context, dictionaries)
            except Exception:
                continue
            old = data.get("current_value")
            data["current_value"] = result
            if logical_id:
                for alias in _field_logic_aliases(data):
                    context[alias] = result
            if old != result:
                changed = True
        if not changed:
            break

    self._logic_context = dict(context)

    for field in ordered:
        field.refresh_geometry()
    for text in self._texts:
        text.refresh_geometry()


def _editor_render_text_template(self, template):
    text = str(template or "")
    for key, value in self._logic_context.items():
        text = text.replace("{" + str(key) + "}", str(value))
    return text


def _editor_evaluate_logic_condition(self, expression):
    expr = (expression or "").strip()
    if not expr:
        return None
    try:
        return bool(self._safe_eval_formula(expr, self._logic_context, getattr(self, "_logic_dictionaries", {}) or {}))
    except Exception:
        return None


SystemMakerScreen.get_field_by_id = _editor_get_field_by_id
SystemMakerScreen.get_field_label = _editor_get_field_label
SystemMakerScreen.get_field_property_value = _editor_get_field_property_value
SystemMakerScreen.get_field_choices = _editor_get_field_choices
SystemMakerScreen.get_inventory_field_choices = _editor_get_inventory_field_choices
SystemMakerScreen.get_logic_field_choices = _editor_get_logic_field_choices
SystemMakerScreen._coerce_logic_value = _editor_coerce_logic_value
SystemMakerScreen._safe_eval_formula = _editor_safe_eval_formula
SystemMakerScreen.recompute_logic = _editor_recompute_logic
SystemMakerScreen.render_text_template = _editor_render_text_template
SystemMakerScreen.evaluate_logic_condition = _editor_evaluate_logic_condition


def _screen_load_system_popup(self):
    files = sorted(
        [name for name in os.listdir(self._systems_dir) if name.lower().endswith(".json")],
        key=lambda item: item.lower(),
    )
    layout = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
    self._style_popup_layout(layout)
    if not files:
        msg = Label(text="No hay sistemas guardados todavía.", font_name="MonSemiBold", halign="left", valign="middle", color=(0.95, 0.92, 0.86, 1))
        msg.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
        layout.add_widget(msg)
        btn_close = GoldButton(text="Cerrar", size_hint_y=None, height=dp(42))
        self._style_button(btn_close, fill=(0.42, 0.30, 0.16, 0.98))
        layout.add_widget(btn_close)
        popup = Popup(title="Cargar sistema", content=layout, size_hint=(None, None), size=self._popup_size(dp(420), dp(180)), auto_dismiss=False)
        self._popup_opened(popup)
        btn_close.bind(on_release=lambda *_: popup.dismiss())
        popup.open()
        return

    scroll = FixedScrollView(scroll_y=1, bar_width=dp(8), scroll_type=["bars", "content"])
    content = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(4), size_hint_y=None)
    content.bind(minimum_height=content.setter("height"))
    scroll.add_widget(content)
    layout.add_widget(scroll)
    actions = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
    btn_manage = RoundedButton(text="Borrar sistema")
    btn_cancel = RoundedButton(text="Cancelar")
    self._style_button(btn_manage, fill=(0.42, 0.18, 0.16, 0.98))
    self._style_button(btn_cancel, fill=(0.26, 0.20, 0.18, 0.98))
    actions.add_widget(btn_manage)
    actions.add_widget(btn_cancel)
    layout.add_widget(actions)
    popup = Popup(title="Cargar sistema", content=layout, size_hint=(None, None), size=self._popup_size(dp(500), dp(520)), auto_dismiss=False)
    self._popup_opened(popup)

    def _load_file(filename):
        target = os.path.join(self._systems_dir, filename)
        try:
            with open(target, "r", encoding="utf-8") as fh:
                payload = json.load(fh)
            self._load_system_payload(payload, target)
        except Exception as exc:
            self.info_bar.text = f"No se pudo cargar {filename}: {exc}"
            return
        popup.dismiss()

    for filename in files:
        btn = RoundedButton(text=os.path.splitext(filename)[0], size_hint_y=None, height=dp(42))
        self._style_button(btn, fill=(0.28, 0.20, 0.18, 0.98))
        btn.bind(on_release=lambda _btn, name=filename: _load_file(name))
        content.add_widget(btn)

    btn_manage.bind(on_release=lambda *_: (popup.dismiss(), self.delete_system_popup()))
    btn_cancel.bind(on_release=lambda *_: popup.dismiss())
    popup.open()


def _screen_delete_system_popup(self):
    files = sorted(
        [name for name in os.listdir(self._systems_dir) if name.lower().endswith(".json")],
        key=lambda item: item.lower(),
    )
    layout = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
    self._style_popup_layout(layout)
    if not files:
        msg = Label(text="No hay sistemas guardados para borrar.", font_name="MonSemiBold", halign="left", valign="middle", color=(0.95, 0.92, 0.86, 1))
        msg.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
        layout.add_widget(msg)
        btn_close = GoldButton(text="Cerrar", size_hint_y=None, height=dp(42))
        self._style_button(btn_close, fill=(0.42, 0.30, 0.16, 0.98))
        layout.add_widget(btn_close)
        popup = Popup(title="Borrar sistema", content=layout, size_hint=(None, None), size=self._popup_size(dp(420), dp(180)), auto_dismiss=False)
        self._popup_opened(popup)
        btn_close.bind(on_release=lambda *_: popup.dismiss())
        popup.open()
        return

    scroll = FixedScrollView(scroll_y=1, bar_width=dp(8), scroll_type=["bars", "content"])
    content = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(4), size_hint_y=None)
    content.bind(minimum_height=content.setter("height"))
    scroll.add_widget(content)
    layout.add_widget(scroll)
    actions = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
    btn_close = RoundedButton(text="Cerrar")
    self._style_button(btn_close, fill=(0.26, 0.20, 0.18, 0.98))
    actions.add_widget(btn_close)
    layout.add_widget(actions)
    popup = Popup(title="Borrar sistema", content=layout, size_hint=(None, None), size=self._popup_size(dp(560), dp(520)), auto_dismiss=False)
    self._popup_opened(popup)

    def _confirm_delete(filename):
        confirm_layout = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        self._style_popup_layout(confirm_layout)
        msg = Label(text=f"¿Borrar `{os.path.splitext(filename)[0]}`?\\nEsta acción no se puede deshacer.", font_name="MonSemiBold", halign="left", valign="middle", color=(0.95, 0.92, 0.86, 1))
        msg.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
        confirm_layout.add_widget(msg)
        confirm_actions = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        btn_cancel_confirm = RoundedButton(text="Cancelar")
        btn_delete_confirm = GoldButton(text="Borrar")
        self._style_button(btn_cancel_confirm, fill=(0.26, 0.20, 0.18, 0.98))
        self._style_button(btn_delete_confirm, fill=(0.46, 0.18, 0.16, 0.98))
        confirm_actions.add_widget(btn_cancel_confirm)
        confirm_actions.add_widget(btn_delete_confirm)
        confirm_layout.add_widget(confirm_actions)
        confirm_popup = Popup(title="Confirmar borrado", content=confirm_layout, size_hint=(None, None), size=self._popup_size(dp(430), dp(180)), auto_dismiss=False)
        self._popup_opened(confirm_popup)

        def _do_delete(*_args):
            target = os.path.join(self._systems_dir, filename)
            try:
                if self._current_system_path and os.path.normcase(os.path.abspath(self._current_system_path)) == os.path.normcase(os.path.abspath(target)):
                    self._current_system_path = None
                    self._current_system_name = "Nuevo sistema"
                os.remove(target)
                self.info_bar.text = f"Sistema borrado: {os.path.splitext(filename)[0]}"
                confirm_popup.dismiss()
                popup.dismiss()
                Clock.schedule_once(lambda *_: self.delete_system_popup(), 0)
            except Exception as exc:
                self.info_bar.text = f"No se pudo borrar {filename}: {exc}"
                confirm_popup.dismiss()

        btn_cancel_confirm.bind(on_release=lambda *_: confirm_popup.dismiss())
        btn_delete_confirm.bind(on_release=_do_delete)
        confirm_popup.open()

    for filename in files:
        row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        name_label = Label(text=os.path.splitext(filename)[0], font_name="MonSemiBold", halign="left", valign="middle", color=(0.95, 0.92, 0.86, 1))
        name_label.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
        btn_delete = RoundedButton(text="Borrar", size_hint=(None, 1), width=dp(110))
        self._style_button(btn_delete, fill=(0.46, 0.18, 0.16, 0.98))
        btn_delete.bind(on_release=lambda _btn, name=filename: _confirm_delete(name))
        row.add_widget(name_label)
        row.add_widget(btn_delete)
        content.add_widget(row)

    btn_close.bind(on_release=lambda *_: popup.dismiss())
    popup.open()


def _editor_on_key_down(self, _window, key, _scancode, _codepoint, modifiers):
    if key == 27 and self._active_popup is not None:
        self._active_popup.dismiss()
        return True
    return _b.RuntimePreviewController._on_key_down(self, _window, key, _scancode, _codepoint, modifiers)


def _logic_popup_with_notice(self):
    self.info_bar.text = "Esta versión aún no implementa cálculos reales al cargar el sistema."
    return _b.RuntimePreviewController.open_logic_popup(self)


def _screen_open_dictionaries_popup_guided(self):
    layout = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
    self._style_popup_layout(layout)

    name_box = RoundedTextInput()
    name_box.height = dp(36)
    txt_name = name_box.text_input
    txt_name.hint_text = "Nombre del diccionario"

    body_box = RoundedTextInput()
    body_box.height = dp(220)
    txt_body = body_box.text_input
    txt_body.multiline = True
    txt_body.hint_text = '{Humano:100, Elfo:120}'

    help_lbl = Label(
        text='Puedes usar JSON o formato simple, por ejemplo: {Humano:100, Elfo:120}. Luego: LOOKUP(RazasVida, ClaseTexto, 0)',
        size_hint_y=None,
        height=dp(56),
        font_name="MonSemiBold",
        color=(0.82, 0.84, 0.89, 0.9),
        halign="left",
        valign="middle",
    )
    help_lbl.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))

    existing_scroll = FixedScrollView(size_hint_y=None, height=dp(180), bar_width=dp(8), scroll_type=["bars", "content"])
    existing_box = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(4), size_hint_y=None)
    existing_box.bind(minimum_height=existing_box.setter("height"))
    existing_scroll.add_widget(existing_box)

    def _reload_existing():
        existing_box.clear_widgets()
        if not self._logic_dictionaries:
            empty = Label(text="No hay diccionarios todavía.", size_hint_y=None, height=dp(32), font_name="MonSemiBold")
            existing_box.add_widget(empty)
            return
        for dict_name, dict_values in sorted(self._logic_dictionaries.items()):
            btn = RoundedButton(text=dict_name, size_hint_y=None, height=dp(38))
            self._style_button(btn, fill=(0.28, 0.20, 0.18, 0.98))
            btn.bind(on_release=lambda _btn, name=dict_name, values=dict_values: (
                setattr(txt_name, "text", name),
                setattr(txt_body, "text", json.dumps(values, ensure_ascii=False, indent=2))
            ))
            existing_box.add_widget(btn)

    actions_top = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
    btn_save_dict = GoldButton(text="Guardar diccionario")
    btn_delete_dict = RoundedButton(text="Eliminar")
    self._style_button(btn_save_dict, fill=(0.42, 0.30, 0.16, 0.98))
    self._style_button(btn_delete_dict, fill=(0.46, 0.18, 0.16, 0.98))
    actions_top.add_widget(btn_save_dict)
    actions_top.add_widget(btn_delete_dict)

    actions_bottom = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
    btn_close = RoundedButton(text="Cerrar")
    self._style_button(btn_close, fill=(0.26, 0.20, 0.18, 0.98))
    actions_bottom.add_widget(Label())
    actions_bottom.add_widget(btn_close)

    layout.add_widget(Label(text="Nombre", size_hint_y=None, height=dp(24), font_name="MonBold", halign="left", valign="middle"))
    layout.add_widget(name_box)
    layout.add_widget(Label(text="Contenido", size_hint_y=None, height=dp(24), font_name="MonBold", halign="left", valign="middle"))
    layout.add_widget(body_box)
    layout.add_widget(help_lbl)
    layout.add_widget(actions_top)
    layout.add_widget(Label(text="Diccionarios guardados", size_hint_y=None, height=dp(24), font_name="MonBold", halign="left", valign="middle"))
    layout.add_widget(existing_scroll)
    layout.add_widget(actions_bottom)

    popup = Popup(title="Diccionarios", content=layout, size_hint=(None, None), size=self._popup_size(dp(560), dp(760)), auto_dismiss=False)
    self._popup_opened(popup)

    def _save_dict(*_args):
        name = (txt_name.text or "").strip()
        raw = (txt_body.text or "").strip()
        if not name:
            self.info_bar.text = "Escribe un nombre para el diccionario."
            return
        try:
            data = _parse_logic_dictionary(raw or "{}")
            if not isinstance(data, dict) or not data:
                raise ValueError("El diccionario está vacío o es inválido.")
        except Exception as exc:
            self.info_bar.text = f"Diccionario inválido: {exc}"
            return
        self._logic_dictionaries[name] = data
        _reload_existing()
        self.info_bar.text = f"Diccionario guardado: {name}"

    def _delete_dict(*_args):
        name = (txt_name.text or "").strip()
        if not name or name not in self._logic_dictionaries:
            self.info_bar.text = "Elige un diccionario existente para eliminar."
            return
        self._logic_dictionaries.pop(name, None)
        txt_name.text = ""
        txt_body.text = ""
        _reload_existing()
        self.info_bar.text = f"Diccionario eliminado: {name}"

    _reload_existing()
    btn_save_dict.bind(on_release=_save_dict)
    btn_delete_dict.bind(on_release=_delete_dict)
    btn_close.bind(on_release=lambda *_: popup.dismiss())
    popup.open()


def _screen_open_logic_popup_guided(self):
    if self._selected_item is None:
        self.info_bar.text = "Primero selecciona un elemento para configurarle lógica."
        return
    is_field = hasattr(self._selected_item, "field_data")
    data = self._selected_item.field_data if is_field else self._selected_item.text_data
    title = "Configurar lógica del campo" if is_field else "Configurar lógica del texto"

    content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10), size_hint_y=None)
    self._style_popup_layout(content)
    content.bind(minimum_height=content.setter("height"))

    logical_id_box = RoundedTextInput()
    logical_id_box.height = dp(36)
    logical_id = logical_id_box.text_input
    logical_id.text = str(data.get("logical_id", ""))
    row_id = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
    row_id.add_widget(Label(text="ID lógico", size_hint_x=0.28, font_name="MonSemiBold"))
    row_id.add_widget(logical_id_box)
    content.add_widget(row_id)

    def _open_choice_popup(title_text, choices, target_btn, key_attr):
        chooser = Popup(title=title_text, size_hint=(None, None), size=self._popup_size(dp(320), dp(320)))
        chooser_box = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(8), size_hint_y=None)
        chooser_box.bind(minimum_height=chooser_box.setter("height"))
        self._style_popup_layout(chooser_box)
        scroll = FixedScrollView(scroll_y=1, bar_width=dp(8), scroll_type=["bars", "content"])
        scroll.add_widget(chooser_box)
        for choice_key, choice_label in choices:
            b = RoundedButton(text=str(choice_label), size_hint_y=None, height=dp(38))
            self._style_button(b, fill=(0.28, 0.20, 0.18, 0.98))
            b.bind(on_release=lambda _btn, ck=choice_key, cl=choice_label: (setattr(target_btn, key_attr, ck), setattr(target_btn, "text", str(cl)), chooser.dismiss()))
            chooser_box.add_widget(b)
        chooser.content = scroll
        chooser.open()

    if is_field:
        field_choices = self.get_logic_field_choices(include_empty=False)
        compare_choices = [
            ("==", "="),
            ("!=", "≠"),
            (">", ">"),
            (">=", "≥"),
            ("<", "<"),
            ("<=", "≤"),
        ]
        dict_choices = [(name, name) for name in sorted((getattr(self, "_logic_dictionaries", {}) or {}).keys())]

        initial_box = RoundedTextInput()
        initial_box.height = dp(36)
        initial_value = initial_box.text_input
        initial_value.text = str(data.get("logic_initial", data.get("default_value", "")))
        row_initial = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row_initial.add_widget(Label(text="Valor inicial", size_hint_x=0.28, font_name="MonSemiBold"))
        row_initial.add_widget(initial_box)
        content.add_widget(row_initial)

        formula_box = RoundedTextInput()
        formula_box.height = dp(36)
        formula = formula_box.text_input
        formula.text = str(data.get("logic_formula", ""))
        row_formula = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row_formula.add_widget(Label(text="Fórmula", size_hint_x=0.28, font_name="MonSemiBold"))
        row_formula.add_widget(formula_box)
        content.add_widget(row_formula)

        helper_formula = Label(
            text="Puedes escribir fórmula manual o usar los constructores guiados de abajo.",
            size_hint_y=None,
            height=dp(46),
            font_name="MonSemiBold",
            color=(0.82, 0.84, 0.89, 0.9),
            halign="left",
            valign="middle",
        )
        helper_formula.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
        content.add_widget(helper_formula)

        if_title = Label(text="IF guiado", size_hint_y=None, height=dp(26), font_name="MonBold", halign="left", valign="middle")
        if_title.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
        content.add_widget(if_title)

        row_if_field = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row_if_field.add_widget(Label(text="Campo", size_hint_x=0.28, font_name="MonSemiBold"))
        btn_if_field = RoundedButton(text=(field_choices[0][1] if field_choices else "Sin campos"))
        btn_if_field._logic_key = field_choices[0][0] if field_choices else ""
        row_if_field.add_widget(btn_if_field)
        content.add_widget(row_if_field)

        row_if_cmp = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row_if_cmp.add_widget(Label(text="Condición", size_hint_x=0.28, font_name="MonSemiBold"))
        btn_if_cmp = RoundedButton(text="=")
        btn_if_cmp._cmp_key = "=="
        row_if_cmp.add_widget(btn_if_cmp)
        content.add_widget(row_if_cmp)

        txt_if_value = _input = RoundedTextInput()
        txt_if_value.height = dp(36)
        ti_if_value = txt_if_value.text_input
        row_if_value = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row_if_value.add_widget(Label(text="Valor esperado", size_hint_x=0.28, font_name="MonSemiBold"))
        row_if_value.add_widget(txt_if_value)
        content.add_widget(row_if_value)

        txt_if_exec_box = RoundedTextInput()
        txt_if_exec_box.height = dp(36)
        ti_if_exec = txt_if_exec_box.text_input
        row_if_exec = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row_if_exec.add_widget(Label(text="Ejecuta", size_hint_x=0.28, font_name="MonSemiBold"))
        row_if_exec.add_widget(txt_if_exec_box)
        content.add_widget(row_if_exec)

        txt_if_else_box = RoundedTextInput()
        txt_if_else_box.height = dp(36)
        ti_if_else = txt_if_else_box.text_input
        ti_if_else.text = "0"
        row_if_else = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row_if_else.add_widget(Label(text="Si no", size_hint_x=0.28, font_name="MonSemiBold"))
        row_if_else.add_widget(txt_if_else_box)
        content.add_widget(row_if_else)

        btn_if_build = GoldButton(text="Usar IF guiado", size_hint_y=None, height=dp(40))
        self._style_button(btn_if_build, fill=(0.42, 0.30, 0.16, 0.98))
        content.add_widget(btn_if_build)

        lookup_title = Label(text="LOOKUP guiado", size_hint_y=None, height=dp(26), font_name="MonBold", halign="left", valign="middle")
        lookup_title.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
        content.add_widget(lookup_title)

        row_lookup_dict = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row_lookup_dict.add_widget(Label(text="Diccionario", size_hint_x=0.28, font_name="MonSemiBold"))
        btn_lookup_dict = RoundedButton(text=(dict_choices[0][1] if dict_choices else "Sin diccionarios"))
        btn_lookup_dict._dict_key = dict_choices[0][0] if dict_choices else ""
        row_lookup_dict.add_widget(btn_lookup_dict)
        content.add_widget(row_lookup_dict)

        row_lookup_field = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row_lookup_field.add_widget(Label(text="Campo clave", size_hint_x=0.28, font_name="MonSemiBold"))
        btn_lookup_field = RoundedButton(text=(field_choices[0][1] if field_choices else "Sin campos"))
        btn_lookup_field._logic_key = field_choices[0][0] if field_choices else ""
        row_lookup_field.add_widget(btn_lookup_field)
        content.add_widget(row_lookup_field)

        txt_lookup_default_box = RoundedTextInput()
        txt_lookup_default_box.height = dp(36)
        ti_lookup_default = txt_lookup_default_box.text_input
        ti_lookup_default.text = "0"
        row_lookup_default = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row_lookup_default.add_widget(Label(text="Si no encuentra", size_hint_x=0.28, font_name="MonSemiBold"))
        row_lookup_default.add_widget(txt_lookup_default_box)
        content.add_widget(row_lookup_default)

        btn_lookup_build = GoldButton(text="Usar LOOKUP guiado", size_hint_y=None, height=dp(40))
        self._style_button(btn_lookup_build, fill=(0.42, 0.30, 0.16, 0.98))
        content.add_widget(btn_lookup_build)

        btn_if_field.bind(on_release=lambda *_: _open_choice_popup("Elegir campo", field_choices or [("", "Sin campos")], btn_if_field, "_logic_key"))
        btn_if_cmp.bind(on_release=lambda *_: _open_choice_popup("Elegir condición", compare_choices, btn_if_cmp, "_cmp_key"))
        btn_lookup_dict.bind(on_release=lambda *_: _open_choice_popup("Elegir diccionario", dict_choices or [("", "Sin diccionarios")], btn_lookup_dict, "_dict_key"))
        btn_lookup_field.bind(on_release=lambda *_: _open_choice_popup("Elegir campo clave", field_choices or [("", "Sin campos")], btn_lookup_field, "_logic_key"))

        def _build_if(*_args):
            left = getattr(btn_if_field, "_logic_key", "") or ""
            cmp_key = getattr(btn_if_cmp, "_cmp_key", "==") or "=="
            right = (ti_if_value.text or "").strip()
            on_true = (ti_if_exec.text or "").strip()
            on_false = (ti_if_else.text or "").strip() or "0"
            if not left or not right or not on_true:
                self.info_bar.text = "Completa Campo, Valor esperado y Ejecuta."
                return
            formula.text = f"IF({left} {cmp_key} {right}, {on_true}, {on_false})"

        def _build_lookup(*_args):
            dict_name = getattr(btn_lookup_dict, "_dict_key", "") or ""
            field_key = getattr(btn_lookup_field, "_logic_key", "") or ""
            default_value = (ti_lookup_default.text or "").strip() or "0"
            if not dict_name or not field_key:
                self.info_bar.text = "Elige un diccionario y un campo clave."
                return
            formula.text = f"LOOKUP({dict_name}, {field_key}, {default_value})"

        btn_if_build.bind(on_release=_build_if)
        btn_lookup_build.bind(on_release=_build_lookup)

        readonly_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        readonly_row.add_widget(Label(text="Solo lectura", size_hint_x=0.28, font_name="MonSemiBold"))
        btn_readonly = RoundedButton(text="Sí" if data.get("logic_readonly", False) else "No")
        btn_readonly._state = bool(data.get("logic_readonly", False))
        btn_readonly.bind(on_release=lambda *_: (setattr(btn_readonly, "_state", not btn_readonly._state), setattr(btn_readonly, "text", "Sí" if btn_readonly._state else "No")))
        readonly_row.add_widget(btn_readonly)
        content.add_widget(readonly_row)

        lock_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        lock_row.add_widget(Label(text="Bloquear cálculo", size_hint_x=0.28, font_name="MonSemiBold"))
        btn_lock_formula = RoundedButton(text="Sí" if data.get("lock_formula_field", True) else "No")
        btn_lock_formula._state = bool(data.get("lock_formula_field", True))
        btn_lock_formula.bind(on_release=lambda *_: (setattr(btn_lock_formula, "_state", not btn_lock_formula._state), setattr(btn_lock_formula, "text", "Sí" if btn_lock_formula._state else "No")))
        lock_row.add_widget(btn_lock_formula)
        content.add_widget(lock_row)

        visible_box = RoundedTextInput()
        visible_box.height = dp(36)
        visible_expr = visible_box.text_input
        visible_expr.text = str(data.get("condition_visible_expr", ""))
        row_visible = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row_visible.add_widget(Label(text="Mostrar si", size_hint_x=0.28, font_name="MonSemiBold"))
        row_visible.add_widget(visible_box)
        content.add_widget(row_visible)

        readonly_cond_box = RoundedTextInput()
        readonly_cond_box.height = dp(36)
        readonly_cond_expr = readonly_cond_box.text_input
        readonly_cond_expr.text = str(data.get("condition_readonly_expr", ""))
        row_readonly_cond = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row_readonly_cond.add_widget(Label(text="Bloquear si", size_hint_x=0.28, font_name="MonSemiBold"))
        row_readonly_cond.add_widget(readonly_cond_box)
        content.add_widget(row_readonly_cond)

        color_cond_box = RoundedTextInput()
        color_cond_box.height = dp(36)
        color_cond_expr = color_cond_box.text_input
        color_cond_expr.text = str(data.get("condition_color_expr", ""))
        row_color_cond = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row_color_cond.add_widget(Label(text="Color si", size_hint_x=0.28, font_name="MonSemiBold"))
        row_color_cond.add_widget(color_cond_box)
        content.add_widget(row_color_cond)

        lbl_cond_color = Label(text="Color condicional", size_hint_y=None, height=dp(28), font_name="MonBold", halign="left", valign="middle")
        lbl_cond_color.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
        content.add_widget(lbl_cond_color)
        cond_color_picker = HSVColorEditor(
            initial_color=hex_to_rgba(data.get("condition_bg_color"), hex_to_rgba(data.get("bg_color"), (0.18, 0.2, 0.27, 1))),
            size_hint_y=None,
            height=dp(220),
        )
        content.add_widget(cond_color_picker)
    else:
        template_box = RoundedTextInput()
        template_box.height = dp(36)
        template = template_box.text_input
        template.text = str(data.get("text_template", data.get("text", "")))
        row_template = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row_template.add_widget(Label(text="Plantilla", size_hint_x=0.28, font_name="MonSemiBold"))
        row_template.add_widget(template_box)
        content.add_widget(row_template)

        cond_box = RoundedTextInput()
        cond_box.height = dp(36)
        cond_expr = cond_box.text_input
        cond_expr.text = str(data.get("condition_expr", ""))
        row_cond = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row_cond.add_widget(Label(text="Condición", size_hint_x=0.28, font_name="MonSemiBold"))
        row_cond.add_widget(cond_box)
        content.add_widget(row_cond)

        true_box = RoundedTextInput()
        true_box.height = dp(36)
        true_text = true_box.text_input
        true_text.text = str(data.get("condition_true_text", ""))
        row_true = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row_true.add_widget(Label(text="Si se cumple", size_hint_x=0.28, font_name="MonSemiBold"))
        row_true.add_widget(true_box)
        content.add_widget(row_true)

        false_box = RoundedTextInput()
        false_box.height = dp(36)
        false_text = false_box.text_input
        false_text.text = str(data.get("condition_false_text", ""))
        row_false = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row_false.add_widget(Label(text="Si no se cumple", size_hint_x=0.28, font_name="MonSemiBold"))
        row_false.add_widget(false_box)
        content.add_widget(row_false)

    actions = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
    btn_cancel = RoundedButton(text="Cancelar")
    btn_accept = GoldButton(text="Aplicar")
    self._style_button(btn_cancel, fill=(0.26, 0.20, 0.18, 0.98))
    self._style_button(btn_accept, fill=(0.42, 0.30, 0.16, 0.98))
    actions.add_widget(btn_cancel)
    actions.add_widget(btn_accept)
    content.add_widget(actions)

    popup_scroll = FixedScrollView(scroll_y=1, bar_width=dp(8), scroll_type=["bars", "content"])
    popup = Popup(title=title, content=popup_scroll, size_hint=(None, None), size=self._popup_size(dp(540), dp(620)), auto_dismiss=False)
    self._popup_opened(popup)
    popup_scroll.add_widget(content)

    def _apply(*_args):
        data["logical_id"] = (logical_id.text or "").strip()
        if is_field:
            data["logic_initial"] = initial_value.text
            data["logic_formula"] = (formula.text or "").strip()
            data["logic_readonly"] = bool(btn_readonly._state)
            data["lock_formula_field"] = bool(btn_lock_formula._state)
            data["condition_visible_expr"] = (visible_expr.text or "").strip()
            data["condition_readonly_expr"] = (readonly_cond_expr.text or "").strip()
            data["condition_color_expr"] = (color_cond_expr.text or "").strip()
            data["condition_bg_color"] = rgba_to_hex(cond_color_picker.color)
            if data.get("content_type") in {"text", "attribute"} and data["logic_initial"] != "":
                data["default_value"] = data["logic_initial"]
            self.recompute_logic()
        else:
            data["text_template"] = template.text
            data["condition_expr"] = (cond_expr.text or "").strip()
            data["condition_true_text"] = true_text.text
            data["condition_false_text"] = false_text.text
            self.recompute_logic()
        self.info_bar.text = "Lógica actualizada."
        popup.dismiss()

    btn_cancel.bind(on_release=lambda *_: popup.dismiss())
    btn_accept.bind(on_release=_apply)
    inputs = [logical_id]
    if is_field:
        inputs.extend([initial_value, formula, visible_expr, readonly_cond_expr, color_cond_expr])
    else:
        inputs.extend([template, cond_expr, true_text, false_text])
    self._bind_enter_apply(tuple(inputs), _apply)
    popup.open()


def _screen_open_sheet_background_popup(self):
    content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
    self._style_popup_layout(content)
    lbl = Label(text="Color de fondo de la hoja", size_hint_y=None, height=dp(24), font_name="MonBold", halign="left", valign="middle", color=(0.95, 0.92, 0.86, 1))
    lbl.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
    content.add_widget(lbl)
    bg_picker = HSVColorEditor(initial_color=hex_to_rgba(self._sheet_bg_color, (0.18, 0.19, 0.24, 1)), size_hint_y=None, height=dp(220))
    content.add_widget(bg_picker)
    img_lbl = Label(text="Imagen de fondo opcional", size_hint_y=None, height=dp(24), font_name="MonBold", halign="left", valign="middle", color=(0.95, 0.92, 0.86, 1))
    img_lbl.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
    content.add_widget(img_lbl)
    img_box = RoundedTextInput(hint_text="Ruta de imagen. Se ajusta automáticamente a la hoja.")
    img_box.height = dp(38)
    img_box.text_input.text = str(getattr(self, "_sheet_bg_image", "") or "")
    img_box.text_input.multiline = False
    img_row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
    img_row.add_widget(img_box)
    btn_browse = RoundedButton(text="Examinar...", size_hint=(None, 1), width=dp(130))
    self._style_button(btn_browse, fill=(0.28, 0.20, 0.18, 0.98))
    img_row.add_widget(btn_browse)
    content.add_widget(img_row)
    hint = Label(text="Usa una ruta absoluta o relativa al proyecto. Si la dejas vacía, se usa solo color.", size_hint_y=None, height=dp(34), font_name="MonSemiBold", halign="left", valign="middle", color=(0.84, 0.82, 0.78, 0.92))
    hint.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
    content.add_widget(hint)
    actions = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
    btn_clear = RoundedButton(text="Quitar imagen")
    btn_cancel = RoundedButton(text="Cancelar")
    btn_apply = GoldButton(text="Aplicar")
    self._style_button(btn_clear, fill=(0.34, 0.18, 0.15, 0.98))
    self._style_button(btn_cancel, fill=(0.26, 0.20, 0.18, 0.98))
    self._style_button(btn_apply, fill=(0.42, 0.30, 0.16, 0.98))
    actions.add_widget(btn_clear)
    actions.add_widget(btn_cancel)
    actions.add_widget(btn_apply)
    content.add_widget(actions)
    popup = Popup(title="Fondo de hoja", content=content, size_hint=(None, None), size=self._popup_size(dp(520), dp(470)), auto_dismiss=False)
    self._popup_opened(popup)

    def _apply(*_args):
        raw_path = img_box.text_input.text
        normalized = _normalize_bg_image_path(raw_path)
        if raw_path.strip() and not normalized:
            self.info_bar.text = "No se encontró la imagen de fondo. Se mantiene el color de la hoja."
        self._sheet_bg_color = rgba_to_hex(bg_picker.color)
        self._sheet_bg_image = normalized
        self.preview.set_bg_color(bg_picker.color)
        self.preview.set_bg_image(self._sheet_bg_image)
        self.info_bar.text = "Fondo de hoja actualizado."
        popup.dismiss()

    def _clear(*_args):
        img_box.text_input.text = ""
        self._sheet_bg_image = ""
        self.preview.set_bg_image("")
        self.preview.set_bg_color(bg_picker.color)
        self.info_bar.text = "Imagen de fondo eliminada."

    def _browse(*_args):
        if not (Tk and askopenfilename):
            self.info_bar.text = "El selector nativo no está disponible en este entorno."
            return
        root = None
        try:
            root = Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            path = askopenfilename(
                title="Seleccionar imagen de fondo",
                filetypes=[
                    ("Imágenes", "*.png;*.jpg;*.jpeg;*.webp;*.bmp"),
                    ("PNG", "*.png"),
                    ("JPG", "*.jpg;*.jpeg"),
                    ("WEBP", "*.webp"),
                    ("BMP", "*.bmp"),
                    ("Todos", "*.*"),
                ],
            )
            if path:
                img_box.text_input.text = path
        except Exception as exc:
            self.info_bar.text = f"No se pudo abrir el selector de archivos: {exc}"
        finally:
            try:
                if root is not None:
                    root.destroy()
            except Exception:
                pass

    btn_clear.bind(on_release=_clear)
    btn_browse.bind(on_release=_browse)
    btn_cancel.bind(on_release=lambda *_: popup.dismiss())
    btn_apply.bind(on_release=_apply)
    popup.open()


def _screen_open_field_popup(self, field_widget=None):
    data = field_widget.serialize() if field_widget is not None else {
        "id": f"field_{uuid.uuid4().hex[:8]}",
        "content_type": "text",
        "x": 40,
        "y": 420,
        "width": 260,
        "height": 70,
        "bg_color": rgba_to_hex((0.18, 0.2, 0.27, 1)),
        "text_color": rgba_to_hex((0.95, 0.96, 0.97, 1)),
        "font_size": 14,
        "rounded": True,
        "multiline": True,
        "default_value": "0",
        "inventory_slot_limit": 12,
        "inventory_columns": 2,
        "inventory_slot_height": 40,
        "inventory_use_bundle": False,
        "inventory_bundle_tiers": 3,
        "inventory_bundle_slots_per_tier": 4,
        "inventory_use_weight": False,
        "inventory_weight_limit": 0,
        "inventory_bundle_weight_per_tier": 0,
        "inventory_bundle_current_tier": 0,
        "inventory_show_icons": True,
        "inventory_show_names": True,
        "inventory_icon_mode": "default",
        "inventory_icon_map": {},
        "inventory_use_quality": True,
        "inventory_quality_mode": "default",
        "inventory_quality_dict": {},
        "inventory_quality_glow_enabled": False,
        "inventory_quality_glow_value": "legendario",
        "inventory_use_type": True,
        "inventory_type_mode": "default",
        "inventory_type_dict": {},
        "inventory_use_set": True,
        "inventory_set_mode": "default",
        "inventory_set_dict": {},
        "inventory_use_quantity": True,
        "inventory_items": [],
        "bundle_items": [],
        "equipped_item": None,
        "equipment_allowed_type": "",
        "equipment_source_field_id": "",
        "attribute_step_minus": 1,
        "attribute_step_plus": 1,
    }
    content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10), size_hint_y=None)
    self._style_popup_layout(content)
    content.bind(minimum_height=content.setter("height"))
    content.add_widget(Label(text="Configurar campo", size_hint_y=None, height=dp(28), font_name="MonBold"))

    type_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
    type_row.add_widget(Label(text="Tipo", size_hint_x=0.28, font_name="MonSemiBold"))
    current_type = data.get("content_type", "text")
    btn_type = RoundedButton(text=next((label for key, label in _b.CONTENT_TYPES if key == current_type), "Texto"), size_hint_x=0.72)
    btn_type._type_key = current_type
    type_row.add_widget(btn_type)
    content.add_widget(type_row)

    type_popup_layout = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(8))
    self._style_popup_layout(type_popup_layout)
    type_popup = Popup(title="Elegir tipo", content=type_popup_layout, size_hint=(None, None), size=self._popup_size(dp(320), dp(340)), auto_dismiss=True)
    for type_key, type_label in _b.CONTENT_TYPES:
        b = RoundedButton(text=type_label, size_hint_y=None, height=dp(38))
        self._style_button(b, fill=(0.28, 0.20, 0.18, 0.98))
        b.bind(on_release=lambda _btn, tk=type_key, tl=type_label: (setattr(btn_type, "_type_key", tk), setattr(btn_type, "text", tl), _refresh_type_sections(), type_popup.dismiss()))
        type_popup_layout.add_widget(b)
    btn_type.bind(on_release=lambda *_: type_popup.open())

    def _input_row(label_text, initial, numeric=True, parent=None):
        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row.add_widget(Label(text=label_text, size_hint_x=0.28, font_name="MonSemiBold"))
        box = RoundedTextInput()
        box.height = dp(36)
        ti = box.text_input
        ti.text = str(initial)
        if numeric:
            ti.input_filter = "int"
        row.add_widget(box)
        (parent or content).add_widget(row)
        return ti

    def _toggle_row(label_text, initial=False, parent=None):
        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        row.add_widget(Label(text=label_text, size_hint_x=0.28, font_name="MonSemiBold"))
        btn = RoundedButton(text="Sí" if initial else "No")
        btn._state = bool(initial)
        btn.bind(on_release=lambda *_: (setattr(btn, "_state", not btn._state), setattr(btn, "text", "Sí" if btn._state else "No")))
        row.add_widget(btn)
        (parent or content).add_widget(row)
        return btn

    txt_width = _input_row("Ancho", int(data.get("width", 260)))
    txt_height = _input_row("Alto", int(data.get("height", 70)))
    txt_label = _input_row("Nombre / texto", data.get("text", ""), numeric=False)
    txt_font_size = _input_row("Tamaño fuente", int(data.get("font_size", 14)))
    txt_default = _input_row("Valor inicial", data.get("default_value", "0"), numeric=False)
    btn_shape = _toggle_row("Esquinas", bool(data.get("rounded", True)))
    btn_multiline = _toggle_row("Multilínea", bool(data.get("multiline", False)))

    inv_section = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None, opacity=1)
    inv_section.bind(minimum_height=inv_section.setter("height"))
    content.add_widget(inv_section)
    attr_section = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None, opacity=1)
    attr_section.bind(minimum_height=attr_section.setter("height"))
    content.add_widget(attr_section)
    equip_section = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None, opacity=1)
    equip_section.bind(minimum_height=equip_section.setter("height"))
    content.add_widget(equip_section)

    attr_title = Label(text="Opciones de atributo", size_hint_y=None, height=dp(28), font_name="MonBold", halign="left", valign="middle")
    attr_title.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
    attr_section.add_widget(attr_title)
    txt_attr_step_minus = _input_row("Valor -", data.get("attribute_step_minus", 1), numeric=False, parent=attr_section)
    txt_attr_step_plus = _input_row("Valor +", data.get("attribute_step_plus", 1), numeric=False, parent=attr_section)

    inv_title = Label(text="Opciones de inventario", size_hint_y=None, height=dp(28), font_name="MonBold", halign="left", valign="middle")
    inv_title.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
    inv_section.add_widget(inv_title)
    txt_slots = _input_row("Límite slots", int(data.get("inventory_slot_limit", 12)), parent=inv_section)
    txt_columns = _input_row("Columnas", int(data.get("inventory_columns", 2)), parent=inv_section)
    txt_slot_height = _input_row("Alto slot", int(data.get("inventory_slot_height", 40)), parent=inv_section)
    btn_bundle = _toggle_row("Usa mochila", bool(data.get("inventory_use_bundle", False)), parent=inv_section)
    txt_bundle_tiers = _input_row("Tiers mochila", int(data.get("inventory_bundle_tiers", 3)), parent=inv_section)
    txt_bundle_slots = _input_row("Slots por tier", int(data.get("inventory_bundle_slots_per_tier", 4)), parent=inv_section)
    btn_use_weight = _toggle_row("Usa peso", bool(data.get("inventory_use_weight", False)), parent=inv_section)
    txt_weight_limit = _input_row("Límite peso", data.get("inventory_weight_limit", 0), numeric=False, parent=inv_section)
    txt_bundle_weight = _input_row("Peso por tier", data.get("inventory_bundle_weight_per_tier", 0), numeric=False, parent=inv_section)
    btn_show_icons = _toggle_row("Mostrar iconos", bool(data.get("inventory_show_icons", True)), parent=inv_section)
    btn_show_names = _toggle_row("Mostrar nombres", bool(data.get("inventory_show_names", True)), parent=inv_section)
    row_icon_mode = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
    row_icon_mode.add_widget(Label(text="Iconos", size_hint_x=0.28, font_name="MonSemiBold"))
    btn_icon_mode = RoundedButton(text="Predeterminados" if str(data.get("inventory_icon_mode", "default")) != "custom" else "Diccionario")
    btn_icon_mode._mode = "custom" if str(data.get("inventory_icon_mode", "default")) == "custom" else "default"
    btn_icon_mode.bind(on_release=lambda *_: (setattr(btn_icon_mode, "_mode", "default" if btn_icon_mode._mode == "custom" else "custom"), setattr(btn_icon_mode, "text", "Predeterminados" if btn_icon_mode._mode == "default" else "Diccionario")))
    row_icon_mode.add_widget(btn_icon_mode)
    inv_section.add_widget(row_icon_mode)
    icon_map_label = Label(text="Diccionario de iconos", size_hint_y=None, height=dp(28), font_name="MonSemiBold", halign="left", valign="middle")
    icon_map_label.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
    inv_section.add_widget(icon_map_label)
    icon_help = Label(text="Es recomendable meter tus imágenes en la carpeta assets/images.", size_hint_y=None, height=dp(40), font_name="MonSemiBold", color=(0.94, 0.88, 0.76, 0.92), halign="left", valign="middle")
    icon_help.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
    inv_section.add_widget(icon_help)
    icon_entries = []
    existing_icon_pairs = list((_parse_icon_map(data.get("inventory_icon_map", {})) or {}).items())
    while len(existing_icon_pairs) < 5:
        existing_icon_pairs.append(("", ""))

    def _browse_icon_file(path_input):
        if not (Tk and askopenfilename):
            self.info_bar.text = "El selector nativo no está disponible en este entorno."
            return
        root = None
        try:
            root = Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            path = askopenfilename(
                title="Seleccionar icono de inventario",
                filetypes=[
                    ("Imágenes", "*.png;*.jpg;*.jpeg;*.webp;*.bmp"),
                    ("PNG", "*.png"),
                    ("JPG", "*.jpg;*.jpeg"),
                    ("WEBP", "*.webp"),
                    ("BMP", "*.bmp"),
                    ("Todos", "*.*"),
                ],
            )
            if path:
                path_input.text = path
        except Exception as exc:
            self.info_bar.text = f"No se pudo abrir el selector de archivos: {exc}"
        finally:
            try:
                if root is not None:
                    root.destroy()
            except Exception:
                pass

    for icon_key, icon_path in existing_icon_pairs[:5]:
        icon_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        browse_btn = RoundedButton(text="Examinar...", size_hint=(None, 1), width=dp(120))
        key_box = RoundedTextInput(hint_text="Tipo o nombre")
        key_box.height = dp(36)
        key_box.text_input.text = str(icon_key or "")
        path_box = RoundedTextInput(hint_text="Ruta de imagen")
        path_box.height = dp(36)
        path_box.text_input.text = str(icon_path or "")
        browse_btn.bind(on_release=lambda *_args, target=path_box.text_input: _browse_icon_file(target))
        icon_row.add_widget(browse_btn)
        icon_row.add_widget(key_box)
        icon_row.add_widget(path_box)
        inv_section.add_widget(icon_row)
        icon_entries.append((key_box.text_input, path_box.text_input))

    btn_use_quality = _toggle_row("Usa calidad", bool(data.get("inventory_use_quality", True)), parent=inv_section)
    row_quality_mode = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
    row_quality_mode.add_widget(Label(text="Calidad", size_hint_x=0.28, font_name="MonSemiBold"))
    btn_quality_mode = RoundedButton(text="Predeterminadas" if str(data.get("inventory_quality_mode", "default")) != "custom" else "Diccionario")
    btn_quality_mode._mode = "custom" if str(data.get("inventory_quality_mode", "default")) == "custom" else "default"
    btn_quality_mode.bind(on_release=lambda *_: (setattr(btn_quality_mode, "_mode", "default" if btn_quality_mode._mode == "custom" else "custom"), setattr(btn_quality_mode, "text", "Predeterminadas" if btn_quality_mode._mode == "default" else "Diccionario")))
    row_quality_mode.add_widget(btn_quality_mode)
    inv_section.add_widget(row_quality_mode)
    quality_label = Label(text="Ejemplo calidad: {Común, Raro, Épico, Legendario}", size_hint_y=None, height=dp(32), font_name="MonSemiBold", halign="left", valign="middle")
    quality_label.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
    inv_section.add_widget(quality_label)
    quality_input = TextInput(text=(json.dumps(data.get("inventory_quality_dict", {}) or {}, ensure_ascii=False, indent=2) if data.get("inventory_quality_dict") else "{Común, Raro, Épico, Legendario}"), multiline=True, size_hint_y=None, height=dp(100), background_normal="", background_active="", background_color=(0.10, 0.08, 0.08, 0.92), foreground_color=(0.98, 0.94, 0.88, 1), cursor_color=(0.98, 0.94, 0.88, 1), font_name="MonSemiBold")
    inv_section.add_widget(quality_input)
    btn_quality_glow = _toggle_row("Brillo dorado", bool(data.get("inventory_quality_glow_enabled", False)), parent=inv_section)
    txt_quality_glow = _input_row("Rareza brillante", data.get("inventory_quality_glow_value", "legendario"), numeric=False, parent=inv_section)

    btn_use_type = _toggle_row("Usa tipo", bool(data.get("inventory_use_type", True)), parent=inv_section)
    row_type_mode = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
    row_type_mode.add_widget(Label(text="Tipo", size_hint_x=0.28, font_name="MonSemiBold"))
    btn_type_mode = RoundedButton(text="Predeterminados" if str(data.get("inventory_type_mode", "default")) != "custom" else "Diccionario")
    btn_type_mode._mode = "custom" if str(data.get("inventory_type_mode", "default")) == "custom" else "default"
    btn_type_mode.bind(on_release=lambda *_: (setattr(btn_type_mode, "_mode", "default" if btn_type_mode._mode == "custom" else "custom"), setattr(btn_type_mode, "text", "Predeterminados" if btn_type_mode._mode == "default" else "Diccionario")))
    row_type_mode.add_widget(btn_type_mode)
    inv_section.add_widget(row_type_mode)
    type_dict_label = Label(text="Ejemplo tipo: {Armadura, Melee, Distancia}", size_hint_y=None, height=dp(32), font_name="MonSemiBold", halign="left", valign="middle")
    type_dict_label.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
    inv_section.add_widget(type_dict_label)
    type_dict_input = TextInput(text=(json.dumps(data.get("inventory_type_dict", {}) or {}, ensure_ascii=False, indent=2) if data.get("inventory_type_dict") else "{Armadura, Melee, Distancia}"), multiline=True, size_hint_y=None, height=dp(100), background_normal="", background_active="", background_color=(0.10, 0.08, 0.08, 0.92), foreground_color=(0.98, 0.94, 0.88, 1), cursor_color=(0.98, 0.94, 0.88, 1), font_name="MonSemiBold")
    inv_section.add_widget(type_dict_input)

    btn_use_set = _toggle_row("Usa set", bool(data.get("inventory_use_set", True)), parent=inv_section)
    row_set_mode = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
    row_set_mode.add_widget(Label(text="Set", size_hint_x=0.28, font_name="MonSemiBold"))
    btn_set_mode = RoundedButton(text="Predeterminados" if str(data.get("inventory_set_mode", "default")) != "custom" else "Diccionario")
    btn_set_mode._mode = "custom" if str(data.get("inventory_set_mode", "default")) == "custom" else "default"
    btn_set_mode.bind(on_release=lambda *_: (setattr(btn_set_mode, "_mode", "default" if btn_set_mode._mode == "custom" else "custom"), setattr(btn_set_mode, "text", "Predeterminados" if btn_set_mode._mode == "default" else "Diccionario")))
    row_set_mode.add_widget(btn_set_mode)
    inv_section.add_widget(row_set_mode)
    set_dict_label = Label(text="Ejemplo set: {Diamante:2, Hierro:1}", size_hint_y=None, height=dp(32), font_name="MonSemiBold", halign="left", valign="middle")
    set_dict_label.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
    inv_section.add_widget(set_dict_label)
    set_dict_input = TextInput(text=(json.dumps(data.get("inventory_set_dict", {}) or {}, ensure_ascii=False, indent=2) if data.get("inventory_set_dict") else "{Diamante:2, Hierro:1}"), multiline=True, size_hint_y=None, height=dp(100), background_normal="", background_active="", background_color=(0.10, 0.08, 0.08, 0.92), foreground_color=(0.98, 0.94, 0.88, 1), cursor_color=(0.98, 0.94, 0.88, 1), font_name="MonSemiBold")
    inv_section.add_widget(set_dict_input)

    btn_use_quantity = _toggle_row("Cantidad", bool(data.get("inventory_use_quantity", True)), parent=inv_section)

    equip_title = Label(text="Opciones de equipo", size_hint_y=None, height=dp(28), font_name="MonBold", halign="left", valign="middle")
    equip_title.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
    equip_section.add_widget(equip_title)
    txt_equipment_allowed = _input_row("Tipo equipable", data.get("equipment_allowed_type", ""), numeric=False, parent=equip_section)
    inventory_choices = self.get_inventory_field_choices()
    selected_source_id = str(data.get("equipment_source_field_id", "") or "").strip()
    selected_source_label = next((label for value, label in inventory_choices if value == selected_source_id), "Cualquier inventario")
    equipment_source_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
    equipment_source_row.add_widget(Label(text="Inventario fuente", size_hint_x=0.28, font_name="MonSemiBold"))
    btn_equipment_source = RoundedButton(text=selected_source_label)
    btn_equipment_source._source_id = selected_source_id
    equipment_source_row.add_widget(btn_equipment_source)
    equip_section.add_widget(equipment_source_row)
    source_dropdown = DropDown(auto_width=False, max_height=dp(180))

    def _open_equipment_source(*_args):
        source_dropdown.clear_widgets()
        source_dropdown.width = max(btn_equipment_source.width, dp(220))
        for value, label in self.get_inventory_field_choices():
            opt = RoundedButton(text=label, size_hint_y=None, height=dp(36))
            opt.bind(on_release=lambda _btn, v=value, l=label: (setattr(btn_equipment_source, "_source_id", v), setattr(btn_equipment_source, "text", l), source_dropdown.dismiss()))
            source_dropdown.add_widget(opt)
        source_dropdown.open(btn_equipment_source)

    btn_equipment_source.bind(on_release=_open_equipment_source)
    equipment_allowed_row = txt_equipment_allowed.parent.parent

    def _set_children_interactive(widget, interactive):
        for child in getattr(widget, "children", []):
            try:
                child.disabled = not interactive
            except Exception:
                pass
            try:
                child.opacity = 1 if interactive else 0
            except Exception:
                pass
            if hasattr(child, "height") and child.size_hint_y is None:
                if not hasattr(child, "_rf_saved_height"):
                    child._rf_saved_height = child.height
                child.height = child._rf_saved_height if interactive else 0
            _set_children_interactive(child, interactive)

    def _set_section_visible(section, visible):
        section.opacity = 1 if visible else 0
        section.height = section.minimum_height if visible else 0
        try:
            section.disabled = not visible
        except Exception:
            pass
        _set_children_interactive(section, visible)

    def _refresh_type_sections(*_args):
        current_key = getattr(btn_type, "_type_key", "text")
        previous_key = getattr(btn_type, "_last_type_key", current_key)
        if current_key == "attribute" and previous_key != "attribute":
            if not str(txt_label.text or "").strip():
                txt_label.text = "Atributo"
            txt_width.text = "140"
            txt_height.text = "40"
            txt_default.text = "0"
            btn_multiline._state = False
            btn_multiline.text = "No"
            txt_attr_step_minus.text = str(data.get("attribute_step_minus", 1) or 1)
            txt_attr_step_plus.text = str(data.get("attribute_step_plus", 1) or 1)
        _set_section_visible(attr_section, current_key == "attribute")
        _set_section_visible(inv_section, current_key == "inventory")
        _set_section_visible(equip_section, current_key == "equipment")
        if current_key == "equipment":
            equip_section.opacity = 1
            equip_section.height = equip_section.minimum_height
            equipment_allowed_row.height = getattr(equipment_allowed_row, "_rf_saved_height", dp(40))
            equipment_allowed_row.opacity = 1
            equipment_allowed_row.disabled = False
        btn_type._last_type_key = current_key

    _refresh_type_sections()

    lbl_bg = Label(text="Color de fondo", size_hint_y=None, height=dp(28), font_name="MonBold", halign="left", valign="middle")
    lbl_bg.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
    content.add_widget(lbl_bg)
    bg_picker = HSVColorEditor(initial_color=hex_to_rgba(data.get("bg_color"), (0.18, 0.2, 0.27, 1)), size_hint_y=None, height=dp(220))
    content.add_widget(bg_picker)
    lbl_text_color = Label(text="Color de texto", size_hint_y=None, height=dp(28), font_name="MonBold", halign="left", valign="middle")
    lbl_text_color.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
    content.add_widget(lbl_text_color)
    text_picker = HSVColorEditor(initial_color=hex_to_rgba(data.get("text_color"), (0.95, 0.96, 0.97, 1)), size_hint_y=None, height=dp(220))
    content.add_widget(text_picker)

    actions = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
    btn_cancel = RoundedButton(text="Cancelar")
    btn_accept = GoldButton(text="Aplicar")
    self._style_button(btn_cancel, fill=(0.26, 0.20, 0.18, 0.98))
    self._style_button(btn_accept, fill=(0.42, 0.30, 0.16, 0.98))
    actions.add_widget(btn_cancel)
    actions.add_widget(btn_accept)
    content.add_widget(actions)

    popup_scroll = FixedScrollView(scroll_y=1, bar_width=dp(8), scroll_type=["bars", "content"])
    popup = Popup(title="Propiedades del campo", content=popup_scroll, size_hint=(None, None), size=self._popup_size(dp(560), dp(860)), auto_dismiss=False)
    self._popup_opened(popup)
    popup_scroll.add_widget(content)

    def _apply(*_args):
        new_data = dict(data)
        new_data["content_type"] = getattr(btn_type, "_type_key", "text")
        new_data["width"] = max(20, float(txt_width.text or 0))
        new_data["height"] = max(30, float(txt_height.text or 0))
        new_data["text"] = str(txt_label.text or "").strip()
        new_data["font_size"] = max(8, float(txt_font_size.text or 14))
        try:
            new_data["attribute_step_minus"] = float(str(txt_attr_step_minus.text or data.get("attribute_step_minus", 1) or 1).replace(",", "."))
        except Exception:
            new_data["attribute_step_minus"] = 1
        try:
            new_data["attribute_step_plus"] = float(str(txt_attr_step_plus.text or data.get("attribute_step_plus", 1) or 1).replace(",", "."))
        except Exception:
            new_data["attribute_step_plus"] = 1
        new_data["bg_color"] = rgba_to_hex(bg_picker.color)
        new_data["text_color"] = rgba_to_hex(text_picker.color)
        new_data["rounded"] = bool(btn_shape._state)
        new_data["multiline"] = bool(btn_multiline._state)
        new_data["default_value"] = txt_default.text or "0"
        new_data["inventory_slot_limit"] = max(1, int(txt_slots.text or data.get("inventory_slot_limit", 12) or 12))
        new_data["inventory_columns"] = max(1, int(txt_columns.text or data.get("inventory_columns", 2) or 2))
        new_data["inventory_slot_height"] = max(28, int(txt_slot_height.text or data.get("inventory_slot_height", 40) or 40))
        new_data["inventory_use_bundle"] = bool(btn_bundle._state)
        new_data["inventory_bundle_tiers"] = max(0, int(txt_bundle_tiers.text or data.get("inventory_bundle_tiers", 3) or 3))
        new_data["inventory_bundle_slots_per_tier"] = max(0, int(txt_bundle_slots.text or data.get("inventory_bundle_slots_per_tier", 4) or 4))
        new_data["inventory_use_weight"] = bool(btn_use_weight._state)
        try:
            new_data["inventory_weight_limit"] = max(0.0, float(str(txt_weight_limit.text or data.get("inventory_weight_limit", 0) or 0).replace(",", ".")))
        except Exception:
            new_data["inventory_weight_limit"] = 0.0
        try:
            new_data["inventory_bundle_weight_per_tier"] = max(0.0, float(str(txt_bundle_weight.text or data.get("inventory_bundle_weight_per_tier", 0) or 0).replace(",", ".")))
        except Exception:
            new_data["inventory_bundle_weight_per_tier"] = 0.0
        new_data["inventory_bundle_current_tier"] = max(0, min(new_data["inventory_bundle_tiers"], int(data.get("inventory_bundle_current_tier", 0) or 0)))
        new_data["inventory_show_icons"] = bool(btn_show_icons._state)
        new_data["inventory_show_names"] = bool(btn_show_names._state)
        new_data["inventory_icon_mode"] = getattr(btn_icon_mode, "_mode", "default")
        parsed_icon_map = {}
        for key_input, path_input in icon_entries:
            key_text = str(key_input.text or "").strip()
            path_text = str(path_input.text or "").strip()
            if key_text and path_text:
                parsed_icon_map[key_text] = path_text
        new_data["inventory_icon_map"] = parsed_icon_map
        new_data["inventory_use_quality"] = bool(btn_use_quality._state)
        new_data["inventory_quality_mode"] = getattr(btn_quality_mode, "_mode", "default")
        new_data["inventory_quality_glow_enabled"] = bool(btn_quality_glow._state)
        new_data["inventory_quality_glow_value"] = str(txt_quality_glow.text or data.get("inventory_quality_glow_value", "legendario") or "").strip()
        new_data["inventory_use_type"] = bool(btn_use_type._state)
        new_data["inventory_type_mode"] = getattr(btn_type_mode, "_mode", "default")
        new_data["inventory_use_set"] = bool(btn_use_set._state)
        new_data["inventory_set_mode"] = getattr(btn_set_mode, "_mode", "default")
        new_data["inventory_use_quantity"] = bool(btn_use_quantity._state)
        new_data["equipment_allowed_type"] = str(txt_equipment_allowed.text or "").strip()
        new_data["equipment_source_field_id"] = str(getattr(btn_equipment_source, "_source_id", "") or "").strip()
        try:
            parsed_quality = json.loads(quality_input.text or "{}")
            new_data["inventory_quality_dict"] = parsed_quality if isinstance(parsed_quality, dict) else {}
        except Exception:
            new_data["inventory_quality_dict"] = {}
        try:
            parsed_type = json.loads(type_dict_input.text or "{}")
            new_data["inventory_type_dict"] = parsed_type if isinstance(parsed_type, dict) else {}
        except Exception:
            new_data["inventory_type_dict"] = {}
        try:
            parsed_set = json.loads(set_dict_input.text or "{}")
            new_data["inventory_set_dict"] = parsed_set if isinstance(parsed_set, dict) else {}
        except Exception:
            new_data["inventory_set_dict"] = {}
        new_data.setdefault("inventory_items", data.get("inventory_items", []))
        new_data.setdefault("bundle_items", data.get("bundle_items", []))
        new_data.setdefault("equipped_item", data.get("equipped_item"))
        if new_data["content_type"] == "inventory":
            new_data["width"] = max(220, new_data["width"])
            new_data["height"] = max(180, new_data["height"])
        if new_data["content_type"] == "equipment":
            new_data["width"] = max(20, new_data["width"])
            new_data["height"] = max(30, new_data["height"])
        if field_widget is None:
            widget = SystemFieldWidget(self, new_data)
            self._fields.append(widget)
            self.preview.add_widget(widget)
            self.select_item(widget)
            self.recompute_logic()
            self.info_bar.text = f"Campo añadido: {new_data['content_type']}"
        else:
            field_widget.apply_field_data(new_data)
            field_widget.refresh_geometry()
            field_widget.canvas.ask_update()
            if getattr(field_widget, "_content", None) is not None and hasattr(field_widget._content, "do_layout"):
                field_widget._content.do_layout()
            self.select_item(field_widget)
            self.recompute_logic()
            self.info_bar.text = f"Campo actualizado: {new_data['content_type']}"
        popup.dismiss()

    btn_cancel.bind(on_release=lambda *_: popup.dismiss())
    btn_accept.bind(on_release=_apply)
    self._bind_enter_apply((txt_width, txt_height, txt_label, txt_font_size, txt_default, txt_attr_step_minus, txt_attr_step_plus, txt_slots, txt_columns, txt_slot_height, txt_bundle_tiers, txt_bundle_slots, txt_weight_limit, txt_bundle_weight, txt_quality_glow, txt_equipment_allowed), _apply)
    popup.open()


def _screen_serialize_system(self):
    return {
        "name": self._current_system_name or "Nuevo sistema",
        "sheet_bg_color": self._sheet_bg_color,
        "sheet_bg_image": getattr(self, "_sheet_bg_image", ""),
        "logic_dictionaries": self._logic_dictionaries,
        "fields": [field.serialize() for field in self._fields],
        "texts": [item.serialize() for item in self._texts],
    }


def _screen_load_system_payload(self, payload, source_path=None):
    self._clear_current_system()
    self._sheet_bg_color = payload.get("sheet_bg_color", rgba_to_hex((0.18, 0.19, 0.24, 1)))
    self._sheet_bg_image = _normalize_bg_image_path(payload.get("sheet_bg_image", ""))
    self._logic_dictionaries = dict(payload.get("logic_dictionaries", {}) or {})
    self.preview.set_bg_color(hex_to_rgba(self._sheet_bg_color, (0.18, 0.19, 0.24, 1)))
    self.preview.set_bg_image(self._sheet_bg_image)
    self._current_system_name = payload.get("name", "Nuevo sistema")
    self._current_system_path = source_path

    for field_data in payload.get("fields", []):
        widget = SystemFieldWidget(self, dict(field_data))
        self._fields.append(widget)
        self.preview.add_widget(widget)

    for text_data in payload.get("texts", []):
        widget = SystemTextWidget(self, dict(text_data))
        self._texts.append(widget)
        self.preview.add_widget(widget)

    self.recompute_logic()


def _runtime_coerce_logic_value_local(self, value):
    return _editor_coerce_logic_value(self, value)


def _runtime_safe_eval_formula_local(self, expression, context, dictionaries=None):
    return _editor_safe_eval_formula(self, expression, context, dictionaries)


def _runtime_fieldwidget_build(self):
    if self._content is not None and self._content.parent is self:
        self.remove_widget(self._content)
    self._attr_minus_btn = None
    self._attr_plus_btn = None
    self._attr_bump = None
    self._attr_minus_step = -1
    self._attr_plus_step = 1
    content_type = self.field_data.get("content_type", "text")
    font_name = self.field_data.get("font_name", "MonSemiBold")
    font_size = max(8, float(self.field_data.get("font_size", 14)))
    bg_rgba = self.controller.field_bg_rgba(self.field_data)
    text_rgba = hex_to_rgba(self.field_data.get("text_color"), (0.94, 0.95, 0.98, 1))
    self._bg_color.rgba = bg_rgba
    value = self.field_data.get("current_value", self.field_data.get("default_value", ""))
    display_text = (self.field_data.get("text") or "").strip()
    display_name = display_text or (self.field_data.get("logical_id") or "").strip()
    if content_type == "title":
        widget = Label(text=(display_text or ""), font_name=font_name, color=text_rgba, halign="center", valign="middle")
        widget.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
        widget.font_size = sp(font_size)
    elif content_type == "button":
        widget = SystemColorButton(text=(display_text or ""), size_hint=(None, None), font_name=font_name)
        widget.set_fill_color(bg_rgba)
        widget.color = text_rgba
        widget.bind(on_release=lambda *_: self.controller.execute_button_action(self.field_data))
    elif content_type == "attribute":
        row = BoxLayout(orientation="horizontal", spacing=dp(4), padding=dp(4))
        name = Label(text=display_text, font_name=font_name, color=text_rgba, size_hint_x=0.40, halign="center", valign="middle")
        name.bind(size=lambda inst, _val: setattr(inst, "text_size", inst.size))
        row.add_widget(name)
        btn_minus = SystemColorButton(text="-", size_hint_x=0.18, font_name=font_name)
        btn_minus.set_fill_color((0.28, 0.18, 0.16, 0.96))
        row.add_widget(btn_minus)
        box = TextInput(
            text=_format_compact_value(value if value != "" else 0),
            multiline=False,
            readonly=self.controller.field_is_readonly(self.field_data),
            halign="center",
            size_hint_x=0.24,
            background_color=(0, 0, 0, 0),
            foreground_color=text_rgba,
            cursor_color=(0.94, 0.95, 0.98, 1),
            font_name=font_name,
            font_size=sp(font_size),
        )
        box.bind(text=lambda inst, val: self.controller.update_field_input(self.field_data, val))
        row.add_widget(box)
        btn_plus = SystemColorButton(text="+", size_hint_x=0.18, font_name=font_name)
        btn_plus.set_fill_color((0.28, 0.18, 0.16, 0.96))
        row.add_widget(btn_plus)
        def _bump_attribute(delta):
            if self.controller.field_is_readonly(self.field_data):
                return
            current_value = self.controller._coerce_logic_value(self.field_data.get("current_value", self.field_data.get("default_value", 0)))
            try:
                next_value = current_value + delta
            except Exception:
                next_value = delta
            self.field_data["current_value"] = next_value
            for alias in _field_logic_aliases(self.field_data):
                self.controller.runtime_values[alias] = next_value
            self.controller.recompute_logic()
            self.refresh_geometry()
        minus_step = self.controller._coerce_logic_value(self.field_data.get("attribute_step_minus", 1))
        plus_step = self.controller._coerce_logic_value(self.field_data.get("attribute_step_plus", 1))
        btn_minus.bind(on_release=lambda *_: _bump_attribute(-minus_step))
        btn_plus.bind(on_release=lambda *_: _bump_attribute(plus_step))
        self._attr_minus_btn = btn_minus
        self._attr_plus_btn = btn_plus
        self._attr_bump = _bump_attribute
        self._attr_minus_step = -minus_step
        self._attr_plus_step = plus_step
        widget = row
    elif content_type == "container":
        widget = BoxLayout()
    elif content_type == "inventory":
        widget = SystemInventoryPanel(self.field_data, owner=self.controller, runtime=True)
    elif content_type == "equipment":
        widget = SystemEquipmentPanel(self.field_data, owner=self.controller, runtime=True)
    else:
        widget = TextInput(
            text=_format_compact_value(value),
            hint_text="Campo de texto",
            multiline=bool(self.field_data.get("multiline", False)),
            readonly=self.controller.field_is_readonly(self.field_data),
            background_color=(0, 0, 0, 0),
            foreground_color=text_rgba,
            cursor_color=(0.94, 0.95, 0.98, 1),
            font_name=font_name,
            font_size=sp(font_size),
        )
        widget.bind(text=lambda inst, val: self.controller.update_field_input(self.field_data, val))
    self._content = widget
    self._content.size_hint = (None, None)
    self.add_widget(self._content)
    self.refresh_geometry()


def _screen_open_preview_redirect(self):
    self.recompute_logic()
    payload = self._serialize_system()
    if self.manager and self.manager.has_screen("custom_sheet"):
        screen = self.manager.get_screen("custom_sheet")
        screen.open_preview_payload(payload, return_screen=self.name)
    else:
        self.info_bar.text = "No se encontró la pantalla 'Tu hoja de personaje'."


RuntimePreviewController._coerce_logic_value = _runtime_coerce_logic_value_local
RuntimePreviewController._safe_eval_formula = _runtime_safe_eval_formula_local
RuntimeFieldWidget._build = _runtime_fieldwidget_build
SystemMakerScreen._editor_on_key_down = _editor_on_key_down
SystemMakerScreen._on_key_down = _editor_on_key_down
SystemMakerScreen.open_logic_popup = _screen_open_logic_popup_guided
SystemMakerScreen.open_sheet_background_popup = _screen_open_sheet_background_popup
SystemMakerScreen.open_dictionaries_popup = _screen_open_dictionaries_popup_guided
SystemMakerScreen.open_field_popup = _screen_open_field_popup
SystemMakerScreen.open_preview_popup = _screen_open_preview_redirect
SystemMakerScreen._serialize_system = _screen_serialize_system
SystemMakerScreen._load_system_payload = _screen_load_system_payload
SystemMakerScreen.load_system_popup = _screen_load_system_popup
SystemMakerScreen.delete_system_popup = _screen_delete_system_popup
