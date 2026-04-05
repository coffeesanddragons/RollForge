import os
import shutil
import sys


def app_base_path():
    """
    Ruta base de ejecucion:
    - En build (PyInstaller): carpeta del .exe
    - En desarrollo: raiz del proyecto
    """
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    this_file = os.path.abspath(__file__)
    return os.path.dirname(os.path.dirname(os.path.dirname(this_file)))


def user_base_path():
    """
    Ruta de datos persistentes del usuario.
    - En build: carpeta del .exe
    - En desarrollo: raiz del proyecto
    """
    return app_base_path()


def _seed_data_candidates():
    base = app_base_path()
    return [
        os.path.join(base, "assets", "seed_data"),
        os.path.join(base, "_internal", "assets", "seed_data"),
    ]


def _copy_missing_tree(src_dir, dst_dir):
    if not os.path.isdir(src_dir):
        return
    for root, _dirs, files in os.walk(src_dir):
        rel = os.path.relpath(root, src_dir)
        target_dir = dst_dir if rel == "." else os.path.join(dst_dir, rel)
        os.makedirs(target_dir, exist_ok=True)
        for filename in files:
            src_file = os.path.join(root, filename)
            dst_file = os.path.join(target_dir, filename)
            if not os.path.exists(dst_file):
                shutil.copy2(src_file, dst_file)


def _bootstrap_user_data():
    if not getattr(sys, "frozen", False):
        return
    user_root = user_base_path()
    user_data = os.path.join(user_root, "data")
    user_saves = os.path.join(user_root, "saves")
    os.makedirs(user_data, exist_ok=True)
    os.makedirs(user_saves, exist_ok=True)

    # Migra en caliente instalaciones antiguas que guardaban junto al .exe.
    legacy_data = os.path.join(app_base_path(), "data")
    legacy_saves = os.path.join(app_base_path(), "saves")
    _copy_missing_tree(legacy_data, user_data)
    _copy_missing_tree(legacy_saves, user_saves)

    for seed in _seed_data_candidates():
        _copy_missing_tree(seed, user_data)
        if os.path.isdir(seed):
            break


def resource_path(relative_path):
    """
    Devuelve una ruta robusta para recursos internos.
    Soporta desarrollo, build plana (onedir) y layouts con _internal/_MEIPASS.
    """
    candidates = []

    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(sys.executable)
        candidates.extend(
            [
                os.path.join(exe_dir, relative_path),
                os.path.join(exe_dir, "_internal", relative_path),
            ]
        )
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(os.path.join(meipass, relative_path))
    else:
        base_dir = app_base_path()
        candidates.extend(
            [
                os.path.join(base_dir, relative_path),
                os.path.join(os.path.abspath("."), relative_path),
            ]
        )

    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate

    return candidates[0] if candidates else relative_path


def data_path(relative_path):
    """
    Devuelve ruta absoluta para archivos EDITABLES por el usuario
    (Excel, JSON, etc.)
    Siempre apunta a la carpeta donde estÃ¡ el .exe
    """
    _bootstrap_user_data()
    base_path = user_base_path()
    return os.path.join(base_path, relative_path)


def saves_path(relative_path=""):
    """
    Devuelve ruta absoluta para guardados del personaje.
    Carpeta base: <raiz_ejecucion>/saves
    """
    _bootstrap_user_data()
    base = os.path.join(user_base_path(), "saves")
    os.makedirs(base, exist_ok=True)
    if relative_path:
        path = os.path.join(base, relative_path)
        if relative_path.endswith("/") or relative_path.endswith("\\"):
            os.makedirs(path, exist_ok=True)
        return path
    return base

