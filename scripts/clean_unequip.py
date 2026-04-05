from pathlib import Path
p=Path('characterworkbench/screens/main_screen.py')
s=p.read_text(encoding='utf-8').splitlines()
for i,line in enumerate(s):
    if line.strip().startswith('def _unequip_click('):
        j=i+1
        if j < len(s) and s[j].strip()=="(self, slot_name):":
            del s[j]
        break
p.write_text('\n'.join(s), encoding='utf-8')
print('unequip fixed')
