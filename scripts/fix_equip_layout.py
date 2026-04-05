import re
from pathlib import Path
p = Path('characterworkbench/screens/main_screen.py')
s = p.read_text(encoding='utf-8')

# 1) Grid: ensure cols=4, spacing=4, size_hint=(1,None), padding=0
s = re.sub(r"self\.equipment_grid\s*=\s*GridLayout\([^\)]*\)",
           "self.equipment_grid = GridLayout(cols=4, spacing=4, size_hint=(1, None), padding=0)",
           s, count=1, flags=re.DOTALL)

# 2) Remove forced widths/heights on grid
s = re.sub(r"^\s*self\.equipment_grid\.(col_default_width|col_force_default|row_default_height|row_force_default|size_hint_x|width).*\n",
           "", s, flags=re.MULTILINE)

# 3) Title cell: size_hint=(1,None), keep canvas + label
s = re.sub(r"title_box\s*=\s*BoxLayout\([^\)]*\)",
           "title_box = BoxLayout(size_hint=(1, None), height=dp(40))",
           s, count=1)

# 4) Slot cell: replace with BoxLayout + canvas before RoundedRectangle
slot_pat = re.compile(r"slot_box\s*=.*?self\.equipment_grid\.add_widget\(slot_box\)", re.DOTALL)
slot_rep = (
    "slot_box = BoxLayout(size_hint=(1, None), height=dp(40))\n"
    "            with slot_box.canvas.before:\n"
    "                from kivy.graphics import Color, RoundedRectangle\n"
    "                Color(*SCROLL_BG)\n"
    "                slot_box._rect = RoundedRectangle(pos=slot_box.pos, size=slot_box.size, radius=[6])\n"
    "            slot_box.bind(pos=lambda inst, val: setattr(inst._rect, 'pos', inst.pos))\n"
    "            slot_box.bind(size=lambda inst, val: setattr(inst._rect, 'size', inst.size))\n"
    "            slot_btn = Button(text=\"\", background_normal=\"\", background_color=(0,0,0,0), color=(1,1,1,1),\n"
    "                              halign='left', valign='middle', shorten=True)\n"
    "            slot_btn.bind(size=lambda inst, val: setattr(inst, 'text_size', (inst.width - dp(12), None)))\n"
    "            slot_btn.equipped_data = None\n"
    "            slot_btn.parent_slot_name = name\n"
    "            slot_btn.bind(on_release=lambda b, nm=name: self._unequip_click(nm))\n"
    "            slot_box.add_widget(slot_btn)\n"
    "            self.equipment_grid.add_widget(slot_box)"
)
s, _ = slot_pat.subn(slot_rep, s, count=1)

# 5) Remove equipment_scroll and add grid directly
s = re.sub(r"^\s*self\.equipment_scroll\s*=\s*ScrollView\([^\)]*\)\s*\n\s*self\.equipment_scroll\.add_widget\(self\.equipment_grid\)\s*\n\s*left\.add_widget\(self\.equipment_scroll\)",
           "left.add_widget(self.equipment_grid)", s, flags=re.MULTILINE)

p.write_text(s, encoding='utf-8')
print('patched')
