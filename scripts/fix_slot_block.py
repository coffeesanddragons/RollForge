import re
p = r'characterworkbench/screens/main_screen.py'
with open(p, 'r', encoding='utf-8') as f:
    s = f.read()
pat = re.compile(r"slot_box\s*=.*?self\.equipment_grid\.add_widget\(slot_box\)", re.DOTALL)
rep = (
    "slot_box = BoxLayout(size_hint=(1, None), height=dp(40))\n"
    "            with slot_box.canvas.before:\n"
    "                from kivy.graphics import Color, RoundedRectangle\n"
    "                Color(*SCROLL_BG)\n"
    "                slot_box._rect = RoundedRectangle(pos=slot_box.pos, size=slot_box.size, radius=[6])\n"
    "            slot_box.bind(pos=lambda inst, val: setattr(inst._rect, 'pos', inst.pos))\n"
    "            slot_box.bind(size=lambda inst, val: setattr(inst._rect, 'size', inst.size))\n"
    "            slot_btn = Button(text=\"\", background_normal=\"\", background_color=(0,0,0,0), color=(1,1,1,1))\n"
    "            slot_btn.equipped_data = None\n"
    "            slot_btn.parent_slot_name = name\n"
    "            slot_btn.bind(on_release=lambda b, nm=name: self._unequip_click(nm))\n"
    "            slot_box.add_widget(slot_btn)\n"
    "            self.equipment_grid.add_widget(slot_box)"
)
s2, n = pat.subn(rep, s, count=1)
with open(p, 'w', encoding='utf-8') as f:
    f.write(s2)
print('replaced', n)
