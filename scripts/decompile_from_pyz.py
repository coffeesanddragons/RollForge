import sys
import zlib
import marshal
from pathlib import Path

def load_code_object(raw: bytes):
    try:
        return marshal.loads(raw)
    except Exception:
        try:
            data = zlib.decompress(raw)
            return marshal.loads(data)
        except Exception as e:
            raise RuntimeError(f"Cannot parse code object: {e}")

def main():
    if len(sys.argv) < 3:
        print("Usage: python scripts/decompile_from_pyz.py <input_raw_pyc> <output_py>")
        sys.exit(2)
    inp = Path(sys.argv[1])
    outp = Path(sys.argv[2])
    code_bytes = inp.read_bytes()
    co = load_code_object(code_bytes)
    if co is None or not hasattr(co, 'co_consts'):
        raise SystemExit('Failed to load code object')

    from io import StringIO
    from decompyle3.main import decompile as decompile_main

    buf = StringIO()
    # Adjust the patch/minor if needed
    decompile_main(co, bytecode_version=(3, 11, 9), out=buf)
    src = buf.getvalue()

    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(src, encoding='utf-8')
    print(f'Wrote: {outp} ({len(src)} bytes)')

if __name__ == '__main__':
    main()
