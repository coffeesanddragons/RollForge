import copy
import json
import os

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.graphics import Color, Rectangle, RoundedRectangle, Line
from kivy.metrics import dp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from widgets.visual_widgets import GoldButton, StyledPopup as Popup, RoundedTextInput
from characterworkbench.ui.utils import saves_path, resource_path
from screens.system_maker import SheetPreview, RuntimePreviewController, DESIGN_W, DESIGN_H, hex_to_rgba


def _normalize_system_list(value):
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value or "").strip()
    return [text] if text else []


class _PayloadItem:
    def __init__(self, data):
        self._data = copy.deepcopy(data)

    def serialize(self):
        return copy.deepcopy(self._data)


class _RuntimeSource:
    def __init__(self, payload):
        self._sheet_bg_color = payload.get("sheet_bg_color", "#1a1b24ff")
        self._sheet_bg_image = payload.get("sheet_bg_image", "")
        self._logic_dictionaries = copy.deepcopy(payload.get("logic_dictionaries", {}) or {})
        self._fields = [_PayloadItem(item) for item in payload.get("fields", [])]
        self._texts = [_PayloadItem(item) for item in payload.get("texts", [])]


class CustomSheetScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._systems_dir = os.path.join("saves", "systems")
        os.makedirs(self._systems_dir, exist_ok=True)
        self._loaded_character_path = None
        self._current_system_name = None
        self._current_system_path = None
        self._current_payload = None
        self._controller = None
        self.preview = None
        self._preview_mode = False
        self._preview_return_screen = "system_maker"

        bg_path = resource_path(os.path.join("assets", "images", "background_dm.png"))
        with self.canvas.before:
            Color(1, 1, 1, 1)
            self._bg = Rectangle(source=bg_path if os.path.exists(bg_path) else "", pos=self.pos, size=self.size)
            Color(0.08, 0.05, 0.05, 0.50)
            self._bg_overlay = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._update_bg, size=self._update_bg)

        self.root = AnchorLayout(anchor_x="center", anchor_y="center", padding=0)
        self.add_widget(self.root)
        self._preview_host = AnchorLayout(anchor_x="center", anchor_y="center", padding=0)
        self.root.add_widget(self._preview_host)

        self._build_side_menu()

    def _update_bg(self, *_args):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._bg_overlay.pos = self.pos
        self._bg_overlay.size = self.size

    def _style_panel(self, widget, fill=(0.15, 0.10, 0.09, 0.92), border=(0.90, 0.76, 0.62, 0.16), radius=dp(12)):
        with widget.canvas.before:
            widget._fill_color = Color(*fill)
            widget._fill = RoundedRectangle(radius=[radius])
        with widget.canvas.after:
            widget._border_color = Color(*border)
            widget._border = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, radius))

        def _update(*_):
            widget._fill.pos = widget.pos
            widget._fill.size = widget.size
            widget._border.rounded_rectangle = (widget.x, widget.y, widget.width, widget.height, radius)

        widget.bind(pos=_update, size=_update)

    def _style_button(self, button):
        try:
            button.font_name = "MonSemiBold"
            button.color = (0.98, 0.93, 0.86, 1)
        except Exception:
            pass
        with button.canvas.before:
            button._rf_shadow_c = Color(0, 0, 0, 0.18)
            button._rf_shadow = RoundedRectangle(radius=[dp(10)])
            button._rf_fill_c = Color(0.30, 0.20, 0.17, 0.98)
            button._rf_fill = RoundedRectangle(radius=[dp(10)])
        with button.canvas.after:
            button._rf_border_c = Color(0.94, 0.80, 0.70, 0.14)
            button._rf_border = Line(width=1.0, rounded_rectangle=(0, 0, 0, 0, dp(10)))

        def _update(*_):
            button._rf_shadow.pos = (button.x, button.y - dp(2))
            button._rf_shadow.size = (button.width, button.height + dp(2))
            button._rf_fill.pos = button.pos
            button._rf_fill.size = button.size
            button._rf_border.rounded_rectangle = (button.x, button.y, button.width, button.height, dp(10))

        button.bind(pos=_update, size=_update)

    def _build_side_menu(self):
        self._side_menu_layer = FloatLayout(size_hint=(1, 1))
        self.add_widget(self._side_menu_layer)

        panel = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8), size_hint=(None, None), width=dp(230))
        panel.height = dp(318)
        self._style_panel(panel, fill=(0.14, 0.10, 0.09, 0.95), border=(0.90, 0.76, 0.62, 0.18), radius=dp(14))

        btn_menu = GoldButton(text="Menú", size_hint=(1, None), height=dp(40))
        btn_back = GoldButton(text="Regresar", size_hint=(1, None), height=0, opacity=0, disabled=True)
        btn_systems = GoldButton(text="Sistemas", size_hint=(1, None), height=dp(40))
        btn_load = GoldButton(text="Cargar personaje", size_hint=(1, None), height=dp(40))
        btn_save = GoldButton(text="Guardar personaje", size_hint=(1, None), height=dp(40))
        btn_session = GoldButton(text="Partida", size_hint=(1, None), height=dp(40))
        for btn in (btn_back, btn_menu, btn_systems, btn_load, btn_save, btn_session):
            self._style_button(btn)
            panel.add_widget(btn)

        self._side_panel = panel
        self._side_menu_layer.add_widget(panel)
        panel.pos = (-panel.width, dp(0))
        self._btn_preview_back = btn_back
        self._btn_menu = btn_menu
        self._btn_systems = btn_systems
        self._btn_load = btn_load
        self._btn_save = btn_save
        self._btn_session = btn_session

        toggle = GoldButton(text="≡", size_hint=(None, None), width=dp(44), height=dp(120))
        self._style_button(toggle)
        self._side_toggle = toggle
        self.add_widget(toggle)
        self.bind(size=self._layout_side_menu, pos=self._layout_side_menu)
        Clock.schedule_once(lambda *_: self._layout_side_menu(), 0)

        self._side_menu_open = False
        toggle.bind(on_release=lambda *_: self._toggle_side_menu())
        btn_back.bind(on_release=lambda *_: self._return_from_preview())
        btn_menu.bind(on_release=lambda *_: self._go_menu())
        btn_systems.bind(on_release=lambda *_: self.open_system_popup())
        btn_load.bind(on_release=lambda *_: self.open_character_popup())
        btn_save.bind(on_release=lambda *_: self.save_character_popup())
        btn_session.bind(on_release=lambda *_: self._go_session())
        self._sync_side_buttons()

    def _layout_side_menu(self, *_args):
        panel_y = max(dp(12), (self.height - self._side_panel.height) / 2.0)
        toggle_y = max(dp(12), (self.height - self._side_toggle.height) / 2.0)
        panel_x = 0 if self._side_menu_open else -self._side_panel.width
        self._side_panel.pos = (panel_x, panel_y)
        self._side_toggle.pos = (panel_x + self._side_panel.width, toggle_y)

    def _sync_side_buttons(self):
        if not hasattr(self, "_btn_preview_back"):
            return
        back_visible = bool(self._preview_mode)
        self._btn_preview_back.disabled = not back_visible
        self._btn_preview_back.opacity = 1 if back_visible else 0
        self._btn_preview_back.height = dp(40) if back_visible else 0
        buttons = [btn for btn in (self._btn_preview_back, self._btn_menu, self._btn_systems, self._btn_load, self._btn_save, self._btn_session) if getattr(btn, "height", 0) > 0]
        self._side_panel.height = dp(16) + len(buttons) * dp(40) + max(0, len(buttons) - 1) * dp(8)
        self._layout_side_menu()

    def _toggle_side_menu(self):
        self._side_menu_open = not self._side_menu_open
        target_x = 0 if self._side_menu_open else -self._side_panel.width
        Animation.cancel_all(self._side_panel, "x")
        Animation.cancel_all(self._side_toggle, "x")
        Animation(x=target_x, d=0.18).start(self._side_panel)
        Animation(x=target_x + self._side_panel.width, d=0.18).start(self._side_toggle)

    def _fit_preview(self, *_args):
        if self.preview is None:
            return
        available_w = max(dp(200), self._preview_host.width)
        available_h = max(dp(200), self._preview_host.height)
        self.preview.update_scale(available_w, available_h)
        self.preview._update_canvas()

    def _go_menu(self):
        if self.manager:
            self.manager.current = "menu"

    def _go_session(self):
        if self.manager and "map_session" in self.manager.screen_names:
            self.manager.current = "map_session"

    def _return_from_preview(self):
        self._preview_mode = False
        self._sync_side_buttons()
        if self.manager:
            self.manager.current = self._preview_return_screen or "system_maker"

    def _list_systems(self):
        items = []
        for filename in sorted(os.listdir(self._systems_dir), key=lambda item: item.lower()):
            if not filename.lower().endswith(".json"):
                continue
            path = os.path.join(self._systems_dir, filename)
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    payload = json.load(fh)
            except Exception:
                continue
            if not isinstance(payload, dict) or not isinstance(payload.get("fields"), list):
                continue
            items.append({
                "name": str(payload.get("name") or os.path.splitext(filename)[0]).strip() or os.path.splitext(filename)[0],
                "path": path,
                "payload": payload,
            })
        return items

    def load_system_payload(self, payload, system_name=None, system_path=None):
        self._preview_host.clear_widgets()
        self._current_payload = copy.deepcopy(payload)
        self._current_system_name = str(system_name or payload.get("name") or "Sistema personalizado").strip() or "Sistema personalizado"
        self._current_system_path = system_path
        source = _RuntimeSource(payload)
        controller = RuntimePreviewController(source)
        preview = SheetPreview(controller, size_hint=(None, None), size=(DESIGN_W, DESIGN_H))
        preview.is_runtime = True
        preview.set_bg_color(hex_to_rgba(payload.get("sheet_bg_color"), (0.10, 0.11, 0.15, 1)))
        preview.set_bg_image(payload.get("sheet_bg_image", ""))
        controller.preview = preview
        self._preview_host.add_widget(preview)
        controller.attach_preview(preview)
        self.preview = preview
        self._controller = controller
        self._preview_host.bind(size=self._fit_preview, pos=lambda *_: self.preview._update_canvas() if self.preview else None)
        Clock.schedule_once(lambda *_: self._fit_preview(), 0)

    def open_preview_payload(self, payload, return_screen="system_maker"):
        self._preview_mode = True
        self._preview_return_screen = return_screen or "system_maker"
        self._loaded_character_path = None
        self._sync_side_buttons()
        self.load_system_payload(copy.deepcopy(payload), system_name=payload.get("name"), system_path=None)
        if self.manager:
            self.manager.current = self.name

    def open_system_popup(self):
        entries = self._list_systems()
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        self._style_panel(box, fill=(0.15, 0.10, 0.09, 0.96), border=(0.90, 0.76, 0.62, 0.16), radius=dp(14))
        if not entries:
            box.add_widget(Label(text="No hay sistemas creados todavía.", color=(0.98, 0.93, 0.86, 1), font_name="MonSemiBold"))
        else:
            scroll = ScrollView()
            grid = GridLayout(cols=1, spacing=dp(6), size_hint_y=None)
            grid.bind(minimum_height=grid.setter("height"))
            scroll.add_widget(grid)
            box.add_widget(scroll)
            for entry in entries:
                btn = GoldButton(text=entry["name"], size_hint_y=None, height=dp(40))
                self._style_button(btn)
                btn.bind(on_release=lambda *_args, e=entry: (self.load_system_payload(e["payload"], e["name"], e["path"]), popup.dismiss()))
                grid.add_widget(btn)
        btn_close = GoldButton(text="Cerrar", size_hint_y=None, height=dp(40))
        self._style_button(btn_close)
        box.add_widget(btn_close)
        popup = Popup(title="Sistemas", content=box, size_hint=(None, None), size=(dp(420), dp(440)), auto_dismiss=False)
        btn_close.bind(on_release=lambda *_: popup.dismiss())
        popup.open()

    def _build_character_payload(self):
        controller = self._controller
        if controller is None or self._current_payload is None:
            return None
        system_name = self._current_system_name or "Sistema personalizado"
        payload = {
            "nombre": "",
            "sistema": [system_name],
            "custom_system": True,
            "custom_system_name": system_name,
            "custom_system_path": self._current_system_path,
            "custom_sheet": {
                "name": system_name,
                "sheet_bg_color": getattr(controller, "sheet_bg_color", self._current_payload.get("sheet_bg_color", "#1a1b24ff")),
                "sheet_bg_image": self._current_payload.get("sheet_bg_image", ""),
                "logic_dictionaries": copy.deepcopy(getattr(controller, "logic_dictionaries", {}) or {}),
                "fields": copy.deepcopy(getattr(controller, "fields_data", []) or []),
                "texts": copy.deepcopy(getattr(controller, "texts_data", []) or []),
            },
        }
        for field in payload["custom_sheet"]["fields"]:
            key = str(field.get("logical_id") or field.get("text") or "").strip().lower()
            if key == "nombre":
                payload["nombre"] = str(field.get("current_value", field.get("default_value", "")) or "")
                break
        if not payload["nombre"]:
            payload["nombre"] = f"{system_name}_Personaje"
        return payload

    def save_character_popup(self):
        payload = self._build_character_payload()
        if payload is None:
            return
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        self._style_panel(box, fill=(0.15, 0.10, 0.09, 0.96), border=(0.90, 0.76, 0.62, 0.16), radius=dp(14))
        box.add_widget(Label(text="Nombre del personaje", color=(0.98, 0.93, 0.86, 1), font_name="MonBold", size_hint_y=None, height=dp(24)))
        name_box = RoundedTextInput()
        name_box.height = dp(38)
        name_input = name_box.text_input
        name_input.text = str(payload.get("nombre", ""))
        box.add_widget(name_box)
        actions = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        btn_cancel = GoldButton(text="Cancelar")
        btn_save = GoldButton(text="Guardar")
        self._style_button(btn_cancel)
        self._style_button(btn_save)
        actions.add_widget(btn_cancel)
        actions.add_widget(btn_save)
        box.add_widget(actions)
        popup = Popup(title="Guardar personaje", content=box, size_hint=(None, None), size=(dp(420), dp(200)), auto_dismiss=False)

        def _save(*_args):
            payload["nombre"] = str(name_input.text or "").strip() or payload["nombre"]
            filename_base = "".join(ch for ch in payload["nombre"] if ch.isalnum() or ch in ("_", "-")).strip() or "Personaje"
            path = self._loaded_character_path or os.path.join(saves_path(), f"{filename_base}.json")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
            self._loaded_character_path = path
            popup.dismiss()

        btn_cancel.bind(on_release=lambda *_: popup.dismiss())
        btn_save.bind(on_release=_save)
        popup.open()

    def _list_character_saves(self):
        current_system = str(self._current_system_name or "").strip()
        if not current_system:
            return []
        base = saves_path()
        os.makedirs(base, exist_ok=True)
        items = []
        for filename in sorted(os.listdir(base), key=lambda item: item.lower()):
            if not filename.lower().endswith(".json") or filename.lower() in ("autosave.json", "ui_prefs.json"):
                continue
            path = os.path.join(base, filename)
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
            except Exception:
                continue
            systems = _normalize_system_list(data.get("sistema", data.get("system", [])))
            if current_system not in systems:
                continue
            items.append({"name": str(data.get("nombre") or os.path.splitext(filename)[0]), "path": path, "data": data})
        return items

    def open_character_popup(self):
        saves = self._list_character_saves()
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        self._style_panel(box, fill=(0.15, 0.10, 0.09, 0.96), border=(0.90, 0.76, 0.62, 0.16), radius=dp(14))
        if not self._current_system_name:
            box.add_widget(Label(text="Primero carga un sistema.", color=(0.98, 0.93, 0.86, 1), font_name="MonSemiBold"))
        elif not saves:
            box.add_widget(Label(text=f"No hay personajes guardados para {self._current_system_name}.", color=(0.98, 0.93, 0.86, 1), font_name="MonSemiBold"))
        else:
            scroll = ScrollView()
            grid = GridLayout(cols=1, spacing=dp(6), size_hint_y=None)
            grid.bind(minimum_height=grid.setter("height"))
            scroll.add_widget(grid)
            box.add_widget(scroll)
            for entry in saves:
                btn = GoldButton(text=entry["name"], size_hint_y=None, height=dp(40))
                self._style_button(btn)
                btn.bind(on_release=lambda *_args, e=entry: (self._apply_character_payload(e["data"], e["path"]), popup.dismiss()))
                grid.add_widget(btn)
        btn_close = GoldButton(text="Cerrar", size_hint_y=None, height=dp(40))
        self._style_button(btn_close)
        box.add_widget(btn_close)
        popup = Popup(title="Cargar personaje", content=box, size_hint=(None, None), size=(dp(420), dp(440)), auto_dismiss=False)
        btn_close.bind(on_release=lambda *_: popup.dismiss())
        popup.open()

    def _apply_character_payload(self, data, path):
        payload = data.get("custom_sheet") if isinstance(data, dict) else None
        if isinstance(payload, dict):
            self.load_system_payload(payload, system_name=str(data.get("custom_system_name") or payload.get("name") or self._current_system_name or "Sistema personalizado"), system_path=data.get("custom_system_path"))
            self._loaded_character_path = path
