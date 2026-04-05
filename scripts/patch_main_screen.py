import re
from pathlib import Path
p = Path('characterworkbench/screens/main_screen.py')
s = p.read_text(encoding='utf-8')

# Remove forced grid sizing lines
s = re.sub(r"^\s*self\.equipment_grid\.(col_default_width|col_force_default|row_default_height|row_force_default|size_hint_x|width).*\n", "", s, flags=re.MULTILINE)

# Replace equipment scroll wrapper with direct add
s = re.sub(r"^\s*self\.equipment_scroll\s*=\s*ScrollView\([^\)]*\)\s*\n\s*self\.equipment_scroll\.add_widget\(self\.equipment_grid\)\s*\n\s*left\.add_widget\(self\.equipment_scroll\)",
           "left.add_widget(self.equipment_grid)", s, flags=re.MULTILINE)

# Normalize grid init
s = re.sub(r"self\.equipment_grid\s*=\s*GridLayout\([^\)]*\)",
           "self.equipment_grid = GridLayout(cols=4, spacing=4, size_hint=(1, None), padding=0)", s, count=1)

# Ensure title_box has size_hint=(1,None)
s = re.sub(r"title_box\s*=\s*BoxLayout\([^\)]*\)",
           "title_box = BoxLayout(size_hint=(1, None), height=dp(40))", s, count=1)

# Replace slot_box block to BoxLayout with RoundedRectangle and add button with halign/shorten
slot_pat = re.compile(r"slot_box\s*=.*?self\.equipment_grid\.add_widget\(slot_box\)", re.DOTALL)
slot_rep = (
    "slot_box = BoxLayout(size_hint=(1, None), height=dp(40))\n"
    "            with slot_box.canvas.before:\n"
    "                from kivy.graphics import Color, RoundedRectangle\n"
    "                Color(*SCROLL_BG)\n"
    "                slot_box._rect = RoundedRectangle(pos=slot_box.pos, size=slot_box.size, radius=[6])\n"
    "            slot_box.bind(pos=lambda inst, val: setattr(inst._rect, 'pos', inst.pos))\n"
    "            slot_box.bind(size=lambda inst, val: setattr(inst._rect, 'size', inst.size))\n"
    "            slot_btn = Button(text=\"\", background_normal=\"\", background_color=(0,0,0,0), color=(1,1,1,1), halign='left', valign='middle', shorten=True)\n"
    "            slot_btn.bind(size=lambda inst, val: setattr(inst, 'text_size', (inst.width - dp(12), None)))\n"
    "            slot_btn.equipped_data = None\n"
    "            slot_btn.parent_slot_name = name\n"
    "            slot_btn.bind(on_release=lambda b, nm=name: self._unequip_click(nm))\n"
    "            slot_box.add_widget(slot_btn)\n"
    "            self.equipment_grid.add_widget(slot_box)"
)
s, _ = slot_pat.subn(slot_rep, s, count=1)

# Replace _equip_item_from_slot body with mapping-aware version
func_pat = re.compile(r"def _equip_item_from_slot\(self, slot_button\):\n(?:.*?\n){1,120}?\n\s*def _unequip_click", re.DOTALL)
body = (
    "def _equip_item_from_slot(self, slot_button):\n"
    "        data = getattr(slot_button, 'slot_data', None)\n"
    "        if not data:\n            return\n"
    "        target_btn = None\n"
    "        # Preferred mapping from Excel or type\n"
    "        slot_map = {\n            'casco':'Casco','pechera':'Pechera','leggins':'Leggins','botas':'Botas',\n            'brazalete':'Brazalete','collar':'Collar','pulsera':'Pulsera','pendientes':'Pendientes',\n            'arma primaria':'Arma primaria','arma secundaria':'Arma secundaria',\n            'arma':'Arma primaria'\n        }\n"
    "        key = str(data.get('slot_excel','')).strip().lower()\n"
    "        preferred = slot_map.get(key) if key else None\n"
    "        # Try preferred slot first\n"
    "        if preferred:\n            btn = self.equipment_slots.get(preferred)\n            if btn and not getattr(btn, 'text', ''):\n                target_btn = btn\n            elif preferred in ('Arma primaria','Arma secundaria'):\n                other = 'Arma secundaria' if preferred == 'Arma primaria' else 'Arma primaria'\n                btn2 = self.equipment_slots.get(other)\n                if btn2 and not getattr(btn2, 'text', ''):\n                    target_btn = btn2\n"
    "        # If still none and it's a weapon, place in primary/secondary\n"
    "        if target_btn is None and data.get('tipo') == 'arma':\n            for candidate in ('Arma primaria','Arma secundaria'):\n                b = self.equipment_slots.get(candidate)\n                if b and not getattr(b, 'text', ''):\n                    target_btn = b\n                    break\n"
    "        # Fallback: first empty slot\n"
    "        if target_btn is None:\n            for name, b in self.equipment_slots.items():\n                if not getattr(b, 'text', ''):\n                    target_btn = b\n                    break\n"
    "        if target_btn is None:\n            self.show_message_popup('No hay espacio', 'Todos los slots de equipo están ocupados.')\n            return\n"
    "        target_btn.text = data.get('nombre','Objeto')\n"
    "        target_btn.equipped_data = data\n"
    "        slot_button.slot_data = None\n"
    "        slot_button.text = ''\n\n"
    "    def _unequip_click(self, slot_name):\n"
)
s = func_pat.sub(body, s, count=1)

p.write_text(s, encoding='utf-8')
print('patched')
