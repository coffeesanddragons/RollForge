import re
from pathlib import Path
p=Path('characterworkbench/screens/main_screen.py')
s=p.read_text(encoding='utf-8')
pat = re.compile(r"inv_opts\s*=\s*BoxLayout\([\s\S]*?right\.add_widget\(inv_opts\)", re.MULTILINE)
rep = (
    "inv_opts = BoxLayout(orientation='horizontal', spacing=6, size_hint_y=None, height=dp(40))\n"
    "        # Rareza (título dentro del botón)\n"
    "        rarity_box = ColoredBox(color=TITLE_BG, radius=6, size_hint_x=None, width=dp(180), size_hint_y=None, height=dp(40))\n"
    "        rarity_lbl = Label(text='Rareza', color=(1,1,1,1), font_name='MonBold', size_hint_x=None, width=dp(70))\n"
    "        self.rarity_spinner = Spinner(text='comun', values=['comun','raro','epico','legendario'], background_normal='', background_color=(0,0,0,0), color=(1,1,1,1))\n"
    "        rarity_box.add_widget(rarity_lbl)\n"
    "        rarity_box.add_widget(self.rarity_spinner)\n"
    "        inv_opts.add_widget(rarity_box)\n"
    "        # Tipo\n"
    "        type_box = ColoredBox(color=TITLE_BG, radius=6, size_hint_x=None, width=dp(200), size_hint_y=None, height=dp(40))\n"
    "        type_lbl = Label(text='Tipo', color=(1,1,1,1), font_name='MonBold', size_hint_x=None, width=dp(60))\n"
    "        self.type_spinner = Spinner(text='(auto)', values=['(auto)','Casco','Pechera','Leggins','Botas','Brazalete','Collar','Pulsera','Pendientes'], background_normal='', background_color=(0,0,0,0), color=(1,1,1,1))\n"
    "        type_box.add_widget(type_lbl)\n"
    "        type_box.add_widget(self.type_spinner)\n"
    "        inv_opts.add_widget(type_box)\n"
    "        # Cantidad\n"
    "        qty_box = ColoredBox(color=TITLE_BG, radius=6, size_hint_x=None, width=dp(110), size_hint_y=None, height=dp(40))\n"
    "        qty_lbl = Label(text='Cant.', color=(1,1,1,1), font_name='MonBold', size_hint_x=None, width=dp(50))\n"
    "        self.qty_input = TextInput(text='1', multiline=False, input_filter='int', background_normal='', background_color=(0,0,0,0), foreground_color=(1,1,1,1), halign='center')\n"
    "        qty_box.add_widget(qty_lbl)\n"
    "        qty_box.add_widget(self.qty_input)\n"
    "        inv_opts.add_widget(qty_box)\n"
    "        # Set\n"
    "        set_box = ColoredBox(color=TITLE_BG, radius=6, size_hint_x=None, width=dp(220), size_hint_y=None, height=dp(40))\n"
    "        set_lbl = Label(text='Set', color=(1,1,1,1), font_name='MonBold', size_hint_x=None, width=dp(50))\n"
    "        self.set_spinner = Spinner(text='Ninguno', values=['Ninguno'], background_normal='', background_color=(0,0,0,0), color=(1,1,1,1))\n"
    "        set_box.add_widget(set_lbl)\n"
    "        set_box.add_widget(self.set_spinner)\n"
    "        inv_opts.add_widget(set_box)\n"
    "        right.add_widget(inv_opts)"
)
s2, n = pat.subn(rep, s, count=1)
if n:
    p.write_text(s2, encoding='utf-8')
    print('restyled')
else:
    print('pattern not found')
