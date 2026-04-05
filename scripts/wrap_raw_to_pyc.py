import marshal, importlib.util, sys
from pathlib import Path

raw = Path('recovered_pyc/cw_main_screen.pyc').read_bytes()
co = marshal.loads(raw)  # raw marshalled code object from PYZ

magic = importlib.util.MAGIC_NUMBER  # correct for current interpreter
flags = (0).to_bytes(4, 'little')    # timestamp-based pyc
mtime = (0).to_bytes(4, 'little')
size  = (0).to_bytes(4, 'little')

wrapped = magic + flags + mtime + size + marshal.dumps(co)
Path('recovered_pyc/cw_main_screen_wrapped.pyc').write_bytes(wrapped)
print('Wrote recovered_pyc/cw_main_screen_wrapped.pyc', len(wrapped))
