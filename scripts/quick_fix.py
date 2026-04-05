from pathlib import Path
p=Path('characterworkbench/screens/main_screen.py')
s=p.read_text(encoding='utf-8')
s=s.replace('GridLayout(cols=4, spacing=4, size_hint=(1, None), padding=0), padding=0)',
           'GridLayout(cols=4, spacing=4, size_hint=(1, None), padding=0)')
p.write_text(s, encoding='utf-8')
print('fixed')
