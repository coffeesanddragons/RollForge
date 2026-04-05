from pathlib import Path
import re
p=Path('characterworkbench/screens/main_screen.py')
s=p.read_text(encoding='utf-8')
# 1) Insert options row below inventory_input
pat = r"right\.add_widget\(self\.inventory_input\)\r?\n"
ins = (
    "right.add_widget(self.inventory_input)\n"
    "        # Opciones de inserción: Rareza, Tipo, Cantidad, Set\n"
    "        inv_opts = BoxLayout(orientation='horizontal', spacing=6, size_hint_y=None, height=dp(40))\n"
    "        # Rareza\n"
    "        inv_opts.add_widget(Label(text='Rareza', size_hint_x=None, width=dp(70)))\n"
    "        self.rarity_spinner = Spinner(text='comun', values=['comun','raro','epico','legendario'], size_hint_x=None, width=dp(130))\n"
    "        inv_opts.add_widget(self.rarity_spinner)\n"
    "        # Tipo (slots de equipo)\n"
    "        inv_opts.add_widget(Label(text='Tipo', size_hint_x=None, width=dp(60)))\n"
    "        self.type_spinner = Spinner(text='(auto)', values=['(auto)','Casco','Pechera','Leggins','Botas','Brazalete','Collar','Pulsera','Pendientes'], size_hint_x=None, width=dp(150))\n"
    "        inv_opts.add_widget(self.type_spinner)\n"
    "        # Cantidad\n"
    "        inv_opts.add_widget(Label(text='Cant.', size_hint_x=None, width=dp(50)))\n"
    "        self.qty_input = TextInput(text='1', multiline=False, input_filter='int', size_hint_x=None, width=dp(70), halign='center')\n"
    "        inv_opts.add_widget(self.qty_input)\n"
    "        # Set\n"
    "        inv_opts.add_widget(Label(text='Set', size_hint_x=None, width=dp(40)))\n"
    "        self.set_spinner = Spinner(text='Ninguno', values=['Ninguno'], size_hint_x=None, width=dp(180))\n"
    "        inv_opts.add_widget(self.set_spinner)\n"
    "        right.add_widget(inv_opts)\n"
)
s = re.sub(pat, ins, s, count=1)
# 2) Add set loader method if not exists
if 'def _load_sets_from_excel' not in s:
    s += "\n    def _load_sets_from_excel(self):\n        try:\n            wb = load_workbook(os.path.join(DATA_DIR, 'Objetos.xlsx'), data_only=True)\n            if 'Bonus_AC' not in wb.sheetnames:\n                return []\n            ws = wb['Bonus_AC']\n            sets = []\n            for row in ws.iter_rows(min_row=2, values_only=True):\n                name = str(row[0] or '').strip()\n                if name and name not in sets:\n                    sets.append(name)\n            return sets\n        except Exception as e:\n            print('No se pudo leer Bonus_AC:', e)\n            return []\n"
# 3) After creating set_spinner, populate values at end of __init__ root assembly
s = s.replace("root.add_widget(left)\n        root.add_widget(right)",
             "root.add_widget(left)\n        root.add_widget(right)\n\n        # Poblar lista de sets\n        try:\n            sets = self._load_sets_from_excel()\n            if sets:\n                self.set_spinner.values = ['Ninguno'] + sets\n        except Exception:\n            pass\n")
# 4) Update on_add_inventory_item to include rareza, cantidad, slot_excel and set
s = s.replace(
    "obj = {\"nombre\": name, \"cantidad\": 1, \"tipo\": tipo}",
    "# Construir objeto con metadatos\n        try:\n            cantidad = int(self.qty_input.text or '1')\n            if cantidad <= 0: cantidad = 1\n        except Exception:\n            cantidad = 1\n        rareza = str(getattr(self, 'rarity_spinner', None).text if getattr(self, 'rarity_spinner', None) else 'comun')\n        set_name = str(getattr(self, 'set_spinner', None).text if getattr(self, 'set_spinner', None) else 'Ninguno')\n        tipo_slot = str(getattr(self, 'type_spinner', None).text if getattr(self, 'type_spinner', None) else '(auto)')\n        obj = {\"nombre\": name, \"cantidad\": cantidad, \"tipo\": tipo, \"rareza\": rareza}\n        if tipo not in ('arma','grimorio') and tipo_slot and tipo_slot != '(auto)':\n            obj['slot_excel'] = tipo_slot.lower()\n        if set_name and set_name != 'Ninguno' and tipo not in ('arma','grimorio'):\n            obj['set'] = set_name\n"
)

p.write_text(s, encoding='utf-8')
print('patched')
