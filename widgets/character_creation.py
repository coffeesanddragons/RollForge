from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.metrics import dp
from kivy.clock import Clock
from widgets.visual_widgets import StyledPopup as Popup, GoldButton


def open_entry_prompt(parent):
    # Muestra popup con Crear / Cargar y delega en funciones del parent o de este módulo
    box = BoxLayout(orientation='vertical', spacing=6, padding=8)
    box.add_widget(Label(text='¿Quieres cargar tu personaje guardado o crear uno nuevo?', color=(1,1,1,1), font_name='MonSemiBold'))
    actions = BoxLayout(orientation='horizontal', spacing=6, size_hint_y=None, height=dp(40))
    btn_new = GoldButton(text='Crear personaje', size_hint=(1,None), height=dp(40))
    btn_load = GoldButton(text='Cargar personaje', size_hint=(1,None), height=dp(40))
    actions.add_widget(btn_new); actions.add_widget(btn_load)
    box.add_widget(actions)
    p = Popup(title='Personaje', content=box, size_hint=(None, None), size=(dp(460), dp(220)))

    def _new(*_):
        try:
            p.dismiss()
        except Exception:
            pass
        # Preferir función del módulo si existe, si no, la del parent
        try:
            Clock.schedule_once(lambda _dt: open_character_creator(parent), 0)
        except Exception:
            Clock.schedule_once(lambda _dt: getattr(parent, '_open_character_creator_wizard')(), 0)

    def _load(*_):
        try:
            p.dismiss()
        except Exception:
            pass
        try:
            Clock.schedule_once(lambda _dt: open_character_loader(parent), 0)
        except Exception:
            Clock.schedule_once(lambda _dt: getattr(parent, '_open_character_loader')(), 0)

    btn_new.bind(on_release=_new)
    btn_load.bind(on_release=_load)
    p.open()
    return p


def open_character_creator(parent):
    # Por ahora delega al método existente hasta migración completa del wizard
    return getattr(parent, '_open_character_creator_wizard')()


def open_character_loader(parent):
    return getattr(parent, '_open_character_loader')()
