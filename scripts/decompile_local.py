import sys, marshal
from pathlib import Path
from io import StringIO

INP = Path('recovered_pyc/cw_main_screen_wrapped.pyc')
OUT = Path('characterworkbench/screens/main_screen.recovered.py')
LOG = Path('recovered_pyc/decompile.log')

h = INP.read_bytes()
if len(h) < 16:
    raise SystemExit('Input is too small to be a .pyc with header')

header = h[:16]
code_bytes = h[16:]

try:
    co = marshal.loads(code_bytes)
except Exception as e:
    LOG.write_text(f'marshal.loads failed: {e}', encoding='utf-8')
    raise

try:
    from decompyle3.main import decompile
    versions = [(3,11,9),(3,11,8),(3,11,7),(3,11,6),(3,11,5),(3,11,4),(3,11,3),(3,11,2),(3,11,1),(3,11,0)]
    last_exc = None
    for ver in versions:
        try:
            buf = StringIO()
            decompile(co, bytecode_version=ver, out=buf)
            src = buf.getvalue()
            OUT.parent.mkdir(parents=True, exist_ok=True)
            OUT.write_text(src, encoding='utf-8')
            LOG.write_text(f'Success with {ver}. Wrote {OUT} ({len(src)} bytes)', encoding='utf-8')
            print(f'OK with {ver}. Output -> {OUT}')
            break
        except Exception as e:
            last_exc = e
    else:
        LOG.write_text(f'Failed for all versions. Last error: {last_exc}', encoding='utf-8')
        raise SystemExit(f'Decompile failed: {last_exc}')
except Exception as e:
    LOG.write_text(f'Unexpected error: {e}', encoding='utf-8')
    raise
