import marshal, importlib.util, sys
from pathlib import Path
from io import StringIO

pyc_path = Path('recovered_pyc/cw_main_screen_wrapped.pyc')
out_path = Path('characterworkbench/screens/main_screen.recovered.py')

data = pyc_path.read_bytes()
# Skip 16-byte header (py311 timestamp-based)
co = marshal.loads(data[16:])

from decompyle3.main import decompile
buf = StringIO()
# Use detected version from magic
ver = (3, 11, 0)
try:
    decompile(co, bytecode_version=(3,11,9), out=buf)
except Exception:
    decompile(co, bytecode_version=ver, out=buf)

src = buf.getvalue()
out_path.write_text(src, encoding='utf-8')
print('Wrote', out_path, len(src))
