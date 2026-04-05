from pathlib import Path
import re
p=Path('characterworkbench/screens/main_screen.py')
s=p.read_text(encoding='utf-8')

# 0) Ensure Image import
if 'from kivy.uix.image import Image' not in s:
    s = s.replace('from kivy.uix.spinner import Spinner', 'from kivy.uix.spinner import Spinner\nfrom kivy.uix.image import Image')

# 1) Replace inv_opts block
start_pat = r"\n\s*# Opciones de inserción: Rareza, Tipo, Cantidad, Set\n"
end_pat = r"\n\s*right\.add_widget\(inv_opts\)"
start = re.search(start_pat, s)
end = re.search(end_pat, s)
if start and end and end.start() > start.end():
    head = s[:start.start()]
    tail = s[end.end():]
    inv_opts_block = (
        "\n        # Opciones de inserción: Rareza, Tipo (fila 1)\n"
        "        inv_opts = BoxLayout(orientation='horizontal', spacing=6, size_hint_y=None, height=dp(40))\n"
        "        # Rareza\n"
        "        rarity_box = ColoredBox(color=TITLE_BG, radius=6, size_hint_x=None, width=dp(180), size_hint_y=None, height=dp(40))\n"
        "        rarity_img = Image(source='assets/images/quality.png', size_hint_x=None, width=dp(50))\n"
        "        self.rarity_spinner = Spinner(text='comun', values=['comun','raro','epico','legendario'], background_normal='', background_color=(0,0,0,0), color=(1,1,1,1))\n"
        "        rarity_box.add_widget(rarity_img)\n"
        "        rarity_box.add_widget(self.rarity_spinner)\n"
        "        inv_opts.add_widget(rarity_box)\n"
        "        # Tipo\n"
        "        type_box = ColoredBox(color=TITLE_BG, radius=6, size_hint_x=None, width=dp(220), size_hint_y=None, height=dp(40))\n"
        "        type_img = Image(source='assets/images/equipment.png', size_hint_x=None, width=dp(50))\n"
        "        self.type_spinner = Spinner(text='Objeto', values=['Objeto','Casco','Pechera','Leggins','Botas','Brazalete','Collar','Pulsera','Pendientes'], background_normal='', background_color=(0,0,0,0), color=(1,1,1,1))\n"
        "        type_box.add_widget(type_img)\n"
        "        type_box.add_widget(self.type_spinner)\n"
        "        inv_opts.add_widget(type_box)\n"
        "        right.add_widget(inv_opts)\n"
        "        # Opciones fila 2: Cantidad y Set\n"
        "        inv_opts2 = BoxLayout(orientation='horizontal', spacing=6, size_hint_y=None, height=dp(40))\n"
        "        # Cantidad\n"
        "        qty_box = ColoredBox(color=TITLE_BG, radius=6, size_hint_x=None, width=dp(150), size_hint_y=None, height=dp(40))\n"
        "        qty_lbl = Label(text='Cant.', color=(1,1,1,1), font_name='MonBold', size_hint_x=None, width=dp(50))\n"
        "        self.qty_input = TextInput(text='1', multiline=False, input_filter='int', background_normal='', background_color=(0,0,0,0), foreground_color=(1,1,1,1), halign='center')\n"
        "        qty_box.add_widget(qty_lbl)\n"
        "        qty_box.add_widget(self.qty_input)\n"
        "        inv_opts2.add_widget(qty_box)\n"
        "        # Set\n"
        "        set_box = ColoredBox(color=TITLE_BG, radius=6, size_hint_x=None, width=dp(240), size_hint_y=None, height=dp(40))\n"
        "        set_img = Image(source='assets/images/set.png', size_hint_x=None, width=dp(50))\n"
        "        self.set_spinner = Spinner(text='Ninguno', values=['Ninguno'], background_normal='', background_color=(0,0,0,0), color=(1,1,1,1))\n"
        "        set_box.add_widget(set_img)\n"
        "        set_box.add_widget(self.set_spinner)\n"
        "        inv_opts2.add_widget(set_box)\n"
        "        right.add_widget(inv_opts2)"
    )
    s = head + inv_opts_block + tail

# 2) Change comparison '(auto)' to 'Objeto' in add logic
s = s.replace("tipo_slot and tipo_slot != '(auto)'", "tipo_slot and tipo_slot != 'Objeto'")

p.write_text(s, encoding='utf-8')
print('updated')
