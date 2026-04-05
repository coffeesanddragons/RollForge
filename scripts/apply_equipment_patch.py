import re
from pathlib import Path

p = Path('characterworkbench/screens/main_screen.py')
src = p.read_text(encoding='utf-8')
orig = src

# 1) Normalize grid init to 4 cols, spacing 4, size_hint (1,None), padding 0
src = re.sub(r"self\.equipment_grid\s*=\s*GridLayout\([^\)]*\)",
             "self.equipment_grid = GridLayout(cols=4, spacing=4, size_hint=(1, None), padding=0)",
             src, count=1, flags=re.DOTALL)

# 2) Remove forced grid sizing lines
src = re.sub(r"^\s*self\.equipment_grid\.(col_default_width|col_force_default|row_default_height|row_force_default|size_hint_x|width).*\n",
             "", src, flags=re.MULTILINE)

# 3) Remove ScrollView wrapper, add grid directly
src = re.sub(r"^\s*self\.equipment_scroll\s*=\s*ScrollView\([^\)]*\)\s*\n\s*self\.equipment_scroll\.add_widget\(self\.equipment_grid\)\s*\n\s*left\.add_widget\(self\.equipment_scroll\)",
             "left.add_widget(self.equipment_grid)", src, flags=re.MULTILINE)

# 4) Ensure title_box uses size_hint=(1,None) and rounded bg remains
src = re.sub(r"title_box\s*=\s*BoxLayout\([^\)]*\)",
             "title_box = BoxLayout(size_hint=(1, None), height=dp(40))",
             src, count=1)

# 5) Replace slot_box block with BoxLayout + RoundedRectangle + improved Button
slot_block_pat = re.compile(r"slot_box\s*=.*?self\.equipment_grid\.add_widget\(slot_box\)", re.DOTALL)
slot_block_rep = (
    "slot_box = BoxLayout(size_hint=(1, None), height=dp(40))\n"
    "            with slot_box.canvas.before:\n"
    "                from kivy.graphics import Color, RoundedRectangle\n"
    "                Color(*SCROLL_BG)\n"
    "                slot_box._rect = RoundedRectangle(pos=slot_box.pos, size=slot_box.size, radius=[6])\n"
    "            slot_box.bind(pos=lambda inst, _v: setattr(inst._rect, 'pos', inst.pos))\n"
    "            slot_box.bind(size=lambda inst, _v: setattr(inst._rect, 'size', inst.size))\n"
    "            slot_btn = Button(text=\"\", background_normal=\"\", background_color=(0,0,0,0), color=(1,1,1,1), halign='left', valign='middle', shorten=True)\n"
    "            slot_btn.bind(size=lambda inst, _v: setattr(inst, 'text_size', (inst.width - dp(12), None)))\n"
    "            slot_btn.equipped_data = None\n"
    "            slot_btn.parent_slot_name = name\n"
    "            slot_btn.bind(on_release=lambda _b, nm=name: self._unequip_click(nm))\n"
    "            slot_box.add_widget(slot_btn)\n"
    "            self.equipment_grid.add_widget(slot_box)"
)
src, _ = slot_block_pat.subn(slot_block_rep, src, count=1)

# 6) Replace _equip_item_from_slot with mapping-aware version
func_pat = re.compile(r"def _equip_item_from_slot\(self, slot_button\):\n(?:.*?\n)*?\n\s*def _unequip_click", re.DOTALL)
func_rep = (
    "def _equip_item_from_slot(self, slot_button):\n"
    "        data = getattr(slot_button, 'slot_data', None)\n"
    "        if not data:\n            return\n"
    "        target_btn = None\n"
    "        # Mapeo preferido desde Excel o tipo genérico\n"
    "        slot_map = {\n            'casco':'Casco','pechera':'Pechera','leggins':'Leggins','botas':'Botas',\n            'brazalete':'Brazalete','collar':'Collar','pulsera':'Pulsera','pendientes':'Pendientes',\n            'arma primaria':'Arma primaria','arma secundaria':'Arma secundaria','arma':'Arma primaria'\n        }\n"
    "        key = str(data.get('slot_excel','')).strip().lower()\n"
    "        preferred = slot_map.get(key) if key else None\n"
    "        if preferred:\n            btn = self.equipment_slots.get(preferred)\n            if btn and not getattr(btn, 'text', ''):\n                target_btn = btn\n            elif preferred in ('Arma primaria','Arma secundaria'):\n                other = 'Arma secundaria' if preferred == 'Arma primaria' else 'Arma primaria'\n                btn2 = self.equipment_slots.get(other)\n                if btn2 and not getattr(btn2, 'text', ''):\n                    target_btn = btn2\n"
    "        if target_btn is None and data.get('tipo') == 'arma':\n            for candidate in ('Arma primaria','Arma secundaria'):\n                b = self.equipment_slots.get(candidate)\n                if b and not getattr(b, 'text', ''):\n                    target_btn = b\n                    break\n"
    "        if target_btn is None:\n            for name, b in self.equipment_slots.items():\n                if not getattr(b, 'text', ''):\n                    target_btn = b\n                    break\n"
    "        if target_btn is None:\n            self.show_message_popup('No hay espacio', 'Todos los slots de equipo están ocupados.')\n            return\n"
    "        target_btn.text = data.get('nombre','Objeto')\n"
    "        target_btn.equipped_data = data\n"
    "        slot_button.slot_data = None\n"
    "        slot_button.text = ''\n\n"
    "    def _unequip_click(self, slot_name):\n"
)
src = func_pat.sub(func_rep, src, count=1)

if src != orig:
    p.write_text(src, encoding='utf-8')
    print('patch applied')
else:
    print('no changes needed')
