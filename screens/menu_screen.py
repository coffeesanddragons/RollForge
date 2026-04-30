from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from widgets.visual_widgets import SoundButton as Button
from kivy.uix.image import Image
from kivy.metrics import dp, sp
from kivy.app import App
from kivy.animation import Animation
from kivy.graphics import PushMatrix, PopMatrix, Scale
from kivy.utils import get_color_from_hex
from kivy.graphics import Color, RoundedRectangle, Rectangle, Line
from widgets.visual_widgets import StyledPopup as Popup
from kivy.uix.label import Label
from widgets.visual_widgets import StyledPopup
from kivy.core.window import Window
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.scrollview import ScrollView
from kivy.clock import Clock
import os
import json
import webbrowser
from kivy.resources import resource_find
from characterworkbench.ui.utils import saves_path


class MenuScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        # ðŸŽ¨ Color consistente con MainScreen
        self.button_color = get_color_from_hex("#6b3f36")
        self.button_pressed = get_color_from_hex("#875046")
        self.panel_border = (0.90, 0.76, 0.62, 0.20)
        self.panel_glow = (1.0, 0.90, 0.82, 0.05)
        self.title_color = (0.98, 0.93, 0.86, 1)

        # ====================================================
        # FONDO GENERAL DE LA PANTALLA
        # ====================================================

        with self.canvas.before:
            Color(1, 1, 1, 1)
            self.bg_rect = Rectangle(source=self._resolve_bg_source(), size=self.size, pos=self.pos)
            Color(0.08, 0.05, 0.05, 0.18)
            self.bg_overlay = Rectangle(size=self.size, pos=self.pos)

        self.bind(size=self._update_bg, pos=self._update_bg)

        # Layout principal
        self.root_layout = BoxLayout(
            orientation="vertical", spacing=dp(18), padding=[dp(40), dp(22), dp(40), dp(26)]
        )
        self.root_layout.add_widget(Label(size_hint_y=0.12, text=""))

        # ðŸ–¼ Imagen del tÃ­tulo
        self.logo = Image(
            source=self._resolve_logo_source(),
            size_hint=(None, None),
            width=dp(520),
            height=dp(250),
            pos_hint={"center_x": 0.5},
            allow_stretch=True,
            keep_ratio=True,
        )

        # ðŸ“¦ Contenedor centrado de botones
        self.button_container = BoxLayout(
            orientation="vertical",
            spacing=dp(10),
            size_hint=(None, None),
            width=dp(520),
            pos_hint={"center_x": 0.5},
        )

        # ðŸ”˜ Botones
        self.btn_inicio = self.create_button("Herramientas DM", "widget.png")
        self.btn_csheet = self.create_button("Hoja de personaje", "charactersheet.png")
        self.btn_custom_sheet = self.create_button("Tu hoja de personaje", "charactersheet.png")
        self.btn_map = self.create_button("Crear mapa", "mapmakericon.png")
        self.btn_system_maker = self.create_button("Constructor de hojas", "systemmaker.png")
        self.btn_card_forge = self.create_button("Forjador de cartas", "cardskill.png")
        self.btn_cargar = self.create_button("Herramienta de combate", "combat.png")
        self.btn_party = self.create_button("Partida en linea", "guerrero.png")
        self.btn_patreon = self.create_button("Apoya el proyecto", "goldcoin.png")
        self.btn_salir = self.create_button("Salir")

        # Bindings
        self.btn_inicio.bind(on_release=self.go_to_main)
        self.btn_csheet.bind(on_release=self.go_to_character_workbench)
        self.btn_custom_sheet.bind(on_release=self.go_to_custom_sheet)
        self.btn_map.bind(on_release=self.go_to_map_maker)
        self.btn_system_maker.bind(on_release=self.go_to_system_maker)
        self.btn_card_forge.bind(on_release=self.go_to_card_forge)
        self.btn_cargar.bind(on_release=self.go_to_combat_tool)
        self.btn_party.bind(on_release=self.go_to_online_party)
        self.btn_patreon.bind(on_release=self.confirm_open_patreon)
        self.btn_salir.bind(on_release=self.confirm_exit)

        # AÃ±adir botones
        self.button_container.add_widget(self.btn_inicio)
        self.button_container.add_widget(self.btn_csheet)
        self.button_container.add_widget(self.btn_custom_sheet)
        self.button_container.add_widget(self.btn_cargar)
        self.button_container.add_widget(self.btn_party)
        self.button_container.add_widget(self.btn_map)
        self.button_container.add_widget(self.btn_system_maker)
        self.button_container.add_widget(self.btn_card_forge)
        self.button_container.add_widget(self.btn_patreon)
        self.button_container.add_widget(self.btn_salir)

        # Ajustar altura dinÃ¡mica del contenedor
        self.button_container.bind(
            minimum_height=self.button_container.setter("height")
        )

        # AÃ±adir todo
        # Layout que centrarÃ¡ vertical y horizontalmente los botones
        button_anchor = AnchorLayout(anchor_x="center", anchor_y="center")
        self.button_scroll = ScrollView(
            size_hint=(None, None),
            width=dp(548),
            height=dp(380),
            do_scroll_x=False,
            do_scroll_y=True,
            bar_width=dp(5),
            scroll_type=["bars", "content"],
        )
        self.button_scroll.add_widget(self.button_container)

        button_anchor.add_widget(self.button_scroll)

        self.root_layout.add_widget(self.logo)
        self.root_layout.add_widget(button_anchor)
        self.root_layout.add_widget(Label(size_hint_y=0.08, text=""))

        self.add_widget(self.root_layout)
        self.bind(size=self._apply_responsive_layout)
        Clock.schedule_once(lambda *_: self._apply_responsive_layout(), 0)

    # --------------------------------------------------
    # ðŸŽ¨ MÃ©todo para crear botones consistentes
    # --------------------------------------------------

    def create_button(self, text, icon_name=None):

        btn = Button(
            text=text,
            size_hint=(None, None),
            width=dp(500),
            height=dp(56),
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0),
            color=self.title_color,
            font_size=sp(22),
            font_name="MonExtraBold",
        )

        with btn.canvas.before:
            btn.shadow_color = Color(0, 0, 0, 0.26)
            btn.shadow = RoundedRectangle(pos=btn.pos, size=btn.size, radius=[dp(12)])
            btn.fill_color = Color(*self.button_color)
            btn.bg = RoundedRectangle(pos=btn.pos, size=btn.size, radius=[dp(12)])
            btn.glow_color = Color(*self.panel_glow)
            btn.glow = RoundedRectangle(pos=btn.pos, size=btn.size, radius=[dp(10)])
        with btn.canvas.after:
            btn.border_color = Color(*self.panel_border)
            btn.border_line = Line(rounded_rectangle=(btn.x, btn.y, btn.width, btn.height, dp(12)), width=1.1)
            btn.inner_border_color = Color(0.45, 0.28, 0.22, 0.65)
            btn.inner_border = Line(rounded_rectangle=(btn.x + dp(5), btn.y + dp(5), max(0, btn.width - dp(10)), max(0, btn.height - dp(10)), dp(9)), width=1.0)

        def _update_btn(*_args):
            x, y = btn.pos
            w, h = btn.size
            pressed = btn.state == "down"
            btn.shadow.pos = (x, y - dp(2))
            btn.shadow.size = (w, h + dp(2))
            btn.bg.pos = (x, y - (dp(1) if pressed else 0))
            btn.bg.size = (w, h)
            btn.fill_color.rgba = self.button_pressed if pressed else self.button_color
            btn.glow.pos = (x + dp(4), y + h * 0.55)
            btn.glow.size = (max(0, w - dp(8)), max(0, h * 0.16))
            btn.border_line.rounded_rectangle = (x, y - (dp(1) if pressed else 0), w, h, dp(12))
            btn.inner_border.rounded_rectangle = (
                x + dp(5),
                y + dp(5) - (dp(1) if pressed else 0),
                max(0, w - dp(10)),
                max(0, h - dp(10)),
                dp(9),
            )

        btn.bind(pos=_update_btn, size=_update_btn, state=_update_btn)
        _update_btn()

        icon_source = self._resolve_asset_source(icon_name) if icon_name else ""
        if icon_source:
            btn_icon = Image(
                source=icon_source,
                size_hint=(None, None),
                allow_stretch=True,
                keep_ratio=True,
                opacity=0.96,
            )
            btn.add_widget(btn_icon)
            btn._menu_icon = btn_icon

            def _update_icon(*_args):
                icon_size = min(btn.height * 0.48, dp(24))
                btn_icon.size = (icon_size, icon_size)
                btn_icon.pos = (
                    btn.x + dp(20),
                    btn.y + (btn.height - icon_size) / 2.0 - (dp(1) if btn.state == "down" else 0),
                )

            btn.bind(pos=_update_icon, size=_update_icon, state=_update_icon)
            _update_icon()

        return btn

    def _apply_responsive_layout(self, *_args):
        width = max(1, self.width)
        height = max(1, self.height)

        content_w = min(dp(520), width * 0.34)
        logo_w = min(dp(620), width * 0.50)
        logo_h = min(dp(290), height * 0.27)
        btn_h = min(dp(56), max(dp(42), height * 0.075))
        btn_font = min(sp(22), max(sp(16), height * 0.027))
        top_gap = min(dp(18), max(dp(6), height * 0.02))
        side_pad = min(dp(40), max(dp(16), width * 0.03))
        top_pad = min(dp(22), max(dp(10), height * 0.018))
        bot_pad = min(dp(26), max(dp(12), height * 0.02))

        self.root_layout.spacing = top_gap
        self.root_layout.padding = [side_pad, top_pad, side_pad, bot_pad]
        self.logo.width = logo_w
        self.logo.height = logo_h
        self.button_container.width = content_w
        self.button_container.spacing = min(dp(10), max(dp(6), height * 0.012))

        for btn in (
            self.btn_inicio,
            self.btn_csheet,
            self.btn_custom_sheet,
            self.btn_map,
            self.btn_system_maker,
            self.btn_card_forge,
            self.btn_cargar,
            self.btn_party,
            self.btn_patreon,
            self.btn_salir,
        ):
            btn.width = content_w
            btn.height = btn_h
            btn.font_size = btn_font
        if hasattr(self, "button_scroll"):
            self.button_scroll.width = min(dp(548), content_w + dp(18))
            self.button_scroll.height = min(height * 0.58, self.button_container.height + dp(6))

    # --------------------------------------------------
    # ðŸ” NavegaciÃ³n
    # --------------------------------------------------

    def go_to_main(self, instance):
        if self.manager:
            self.manager.current = "main"

    def go_to_map_maker(self, _instance):
        if self.manager:
            self.manager.current = "map_maker"

    def go_to_system_maker(self, _instance):
        if self.manager:
            self.manager.current = "system_maker"

    def go_to_card_forge(self, _instance):
        if self.manager:
            self.manager.current = "card_forge"

    def go_to_online_party(self, _instance):
        if self.manager:
            self.manager.current = "map_session"

    # --------------------------------------------------
    # âœ¨ AnimaciÃ³n POP
    # --------------------------------------------------

    def on_enter(self):
        Window.bind(on_key_down=self._on_key_down)
        self.play_pop_animation()

    def on_leave(self):
        Window.unbind(on_key_down=self._on_key_down)

    def _on_key_down(self, _window, key, _scancode, _codepoint, _modifiers):
        if key == 27:
            app = App.get_running_app()
            if hasattr(app, "show_global_exit_popup"):
                app.show_global_exit_popup()
            else:
                self.confirm_exit(None)
            return True
        return False

    def play_pop_animation(self):

        if hasattr(self, "scale"):
            self.root_layout.canvas.before.clear()
            self.root_layout.canvas.after.clear()

        self.scale_value = 0.1

        with self.root_layout.canvas.before:
            PushMatrix()
            self.scale = Scale(self.scale_value, self.scale_value, 1)
            self.scale.origin = self.root_layout.center

        with self.root_layout.canvas.after:
            PopMatrix()

        anim = Animation(scale_value=1, duration=0.3, t="out_back")
        anim.bind(on_progress=self.update_scale)
        anim.start(self)

    def update_scale(self, animation, widget, progression):
        if hasattr(self, "scale"):
            self.scale.x = self.scale_value
            self.scale.y = self.scale_value
            self.scale.origin = self.root_layout.center

    def confirm_exit(self, instance):

        layout = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))
        layout.add_widget(
            Label(
                text="¿Seguro que deseas salir?",
                font_name="MonBold",
                font_size=dp(20),
                halign="center",
            )
        )

        buttons = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(10))

        btn_yes = Button(text="Sí")
        btn_no = Button(text="No")

        buttons.add_widget(btn_yes)
        buttons.add_widget(btn_no)

        layout.add_widget(buttons)

        popup = StyledPopup(
            title="Confirmar salida",
            content=layout,
            size_hint=(None, None),
            size=(dp(320), dp(200)),
            auto_dismiss=False,
        )

        btn_yes.bind(on_release=lambda x: App.get_running_app().stop())
        btn_no.bind(on_release=popup.dismiss)

        popup.open()

    def go_to_character_workbench(self, instance):
        if not self.manager:
            return
        try:
            cw = self.manager.get_screen("character_workbench")
            if hasattr(cw, 'main_screen'):
                cw.main_screen.show_entry_prompt_if_needed()
        except Exception:
            pass
        self.manager.current = "character_workbench"

    def go_to_custom_sheet(self, _instance):
        if not self.manager:
            return
        self.manager.current = "custom_sheet"

    def go_to_combat_tool(self, _instance):
        if not self.manager:
            return
        from screens.combat_screen import CombatScreen

        if "combat" not in self.manager.screen_names:
            self.manager.add_widget(CombatScreen(name="combat"))
        combat_screen = self.manager.get_screen("combat")
        if hasattr(combat_screen, "open_from_menu"):
            combat_screen.open_from_menu()
        else:
            combat_screen.return_screen_name = "menu"
        self.manager.current = "combat"

    def _update_bg(self, *args):
        self.bg_rect.size = self.size
        self.bg_rect.pos = self.pos
        self.bg_overlay.size = self.size
        self.bg_overlay.pos = self.pos

    def _resolve_bg_source(self):
        found = resource_find("background_dm.png")
        if found:
            return found
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        fallback = os.path.join(base_dir, "assets", "images", "background_dm.png")
        if os.path.exists(fallback):
            return fallback
        return ""

    def _resolve_logo_source(self):
        found = resource_find("tittle.png")
        if found:
            return found
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        fallback = os.path.join(base_dir, "assets", "images", "tittle.png")
        if os.path.exists(fallback):
            return fallback
        return ""

    def _resolve_asset_source(self, filename):
        if not filename:
            return ""
        found = resource_find(filename)
        if found:
            return found
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        fallback = os.path.join(base_dir, "assets", "images", filename)
        if os.path.exists(fallback):
            return fallback
        return ""

    def _list_character_saves(self):
        primary_saves = saves_path()
        saves_dirs = [primary_saves, os.path.join("characterworkbench", "saves"), "saves"]
        for path in saves_dirs:
            os.makedirs(path, exist_ok=True)

        def is_placeholder_character(data):
            return (
                str(data.get("nombre", "")).strip().lower() == "nuevo personaje"
                and str(data.get("raza", "")).strip().lower() == "humano"
                and int(data.get("nivel", 1) or 1) == 1
                and int(data.get("hp", 0) or 0) == 0
                and int(data.get("alma", 0) or 0) == 0
                and not str(data.get("clase", "")).strip()
                and not str(data.get("subclase", "")).strip()
            )

        by_slot = {}
        for saves_dir in saves_dirs:
            for filename in sorted(os.listdir(saves_dir)):
                if not filename.lower().endswith(".json"):
                    continue
                if filename.lower() == "autosave.json":
                    continue

                full_path = os.path.join(saves_dir, filename)
                if not os.path.isfile(full_path) or os.path.getsize(full_path) == 0:
                    continue

                try:
                    with open(full_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                except Exception:
                    continue
                if is_placeholder_character(data):
                    continue

                slot_key = filename.lower()
                current = by_slot.get(slot_key)
                current_mtime = os.path.getmtime(current["path"]) if current else -1
                this_mtime = os.path.getmtime(full_path)
                if current is None or this_mtime >= current_mtime:
                    raw_name = str(data.get("nombre", "")).strip()
                    display_name = raw_name or os.path.splitext(filename)[0]
                    by_slot[slot_key] = {
                        "name": display_name,
                        "path": full_path,
                        "data": data,
                    }

        return list(by_slot.values())

    def open_combat_character_selector(self, _instance):
        saves = self._list_character_saves()

        if not saves:
            content = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))
            content.add_widget(
                Label(
                    text="Primero crea un personaje.\n¿Ir a Hoja de personaje?",
                    font_name="MonBold",
                    halign="center",
                )
            )
            actions = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(10))
            btn_yes = Button(text="Si")
            btn_no = Button(text="No")
            actions.add_widget(btn_yes)
            actions.add_widget(btn_no)
            content.add_widget(actions)

            popup = StyledPopup(
                title="Sin personajes",
                content=content,
                size_hint=(None, None),
                size=(dp(360), dp(180)),
                auto_dismiss=False,
            )

            def _go_to_workbench(_btn):
                popup.dismiss()
                if self.manager:
                    self.manager.current = "character_workbench"

            btn_yes.bind(on_release=_go_to_workbench)
            btn_no.bind(on_release=popup.dismiss)
            popup.open()
            return

        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))

        title = Label(
            text="Selecciona personaje",
            font_name="MonBold",
            size_hint_y=None,
            height=dp(30),
        )
        content.add_widget(title)

        scroll = ScrollView(size_hint=(1, None), height=dp(5 * 44))
        list_box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        list_box.bind(minimum_height=list_box.setter("height"))

        popup = StyledPopup(
            title="Herramienta de combate",
            content=content,
            size_hint=(None, None),
            size=(dp(460), dp(360)),
            auto_dismiss=True,
        )

        for entry in saves:
            btn = Button(
                text=entry["name"],
                size_hint_y=None,
                height=dp(38),
                font_name="MonSemiBold",
                background_normal="",
                background_down="",
                background_color=self.button_color,
            )
            btn.bind(
                on_release=lambda _btn, e=entry: self._confirm_character_for_combat(
                    e, popup
                )
            )
            list_box.add_widget(btn)

        scroll.add_widget(list_box)
        content.add_widget(scroll)
        popup.open()

    def _confirm_character_for_combat(self, entry, parent_popup):
        parent_popup.dismiss()

        content = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))
        content.add_widget(
            Label(
                text=f"¿Usar a {entry['name']} en combate?",
                font_name="MonBold",
                halign="center",
            )
        )

        actions = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(10))
        btn_yes = Button(text="Si")
        btn_no = Button(text="No")
        actions.add_widget(btn_yes)
        actions.add_widget(btn_no)
        content.add_widget(actions)

        popup = StyledPopup(
            title="Confirmar personaje",
            content=content,
            size_hint=(None, None),
            size=(dp(420), dp(200)),
            auto_dismiss=False,
        )

        def _accept(_btn):
            popup.dismiss()
            if not self.manager:
                return
            combat_screen = self.manager.get_screen("combat")
            combat_screen.load_character_data(entry["data"], entry["path"])
            self.manager.current = "combat"

        def _reject(_btn):
            popup.dismiss()
            self.open_combat_character_selector(None)

        btn_yes.bind(on_release=_accept)
        btn_no.bind(on_release=_reject)
        popup.open()

    def confirm_open_patreon(self, _instance):
        content = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(10))
        content.add_widget(
            Label(
                text="¿Abrir Patreon en tu navegador?",
                font_name="MonBold",
                halign="center",
            )
        )

        actions = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(10))
        btn_yes = Button(text="Sí")
        btn_no = Button(text="No")
        actions.add_widget(btn_yes)
        actions.add_widget(btn_no)
        content.add_widget(actions)

        popup = StyledPopup(
            title="Apoya el proyecto",
            content=content,
            size_hint=(None, None),
            size=(dp(420), dp(200)),
            auto_dismiss=False,
        )

        def _open_link(_btn):
            popup.dismiss()
            webbrowser.open(
                "https://patreon.com/DungeoncraftRoll?utm_medium=unknown&utm_source=join_link&utm_campaign=creatorshare_creator&utm_content=copyLink"
            )

        btn_yes.bind(on_release=_open_link)
        btn_no.bind(on_release=popup.dismiss)
        popup.open()

