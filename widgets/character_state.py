import os, json


def write_autosave(parent):
    try:
        payload = {
            'nombre': parent.char_fields.get('nombre').text if parent.char_fields.get('nombre') else '',
            'raza': parent.char_fields.get('raza').text if parent.char_fields.get('raza') else '',
            'clase': parent.char_fields.get('clase').text if parent.char_fields.get('clase') else '',
            'subclase': parent.char_fields.get('subclase').text if parent.char_fields.get('subclase') else '',
            'hp': parent.char_fields.get('hp').text if parent.char_fields.get('hp') else '',
            'alma': parent.char_fields.get('alma').text if parent.char_fields.get('alma') else '',
            'ac': parent.char_fields.get('ac').text if parent.char_fields.get('ac') else '',
        }
        base = parent.saves_path() if hasattr(parent, 'saves_path') else None
        if base is None:
            # fallback: from util function imported on parent
            from characterworkbench.ui.utils import saves_path as _sp
            base = _sp()
            path = _sp('autosave.json')
        else:
            path = parent.saves_path('autosave.json')
        os.makedirs(base, exist_ok=True)
        with open(path, 'w', encoding='utf-8') as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
    except Exception:
        pass


def apply_new_character_from_ctx(parent, ctx: dict):
    try:
        if 'nombre' in ctx and 'nombre' in parent.char_fields:
            parent.char_fields['nombre'].text = str(ctx.get('nombre',''))
        if 'raza' in ctx and 'raza' in parent.char_fields:
            parent.char_fields['raza'].text = str(ctx.get('raza',''))
        if 'oficio' in ctx and 'oficio' in parent.char_fields:
            parent.char_fields['oficio'].text = str(ctx.get('oficio',''))
        if 'clase' in ctx and 'clase' in parent.char_fields:
            parent.char_fields['clase'].text = str(ctx.get('clase',''))
        if 'subclase' in ctx and 'subclase' in parent.char_fields:
            parent.char_fields['subclase'].text = str(ctx.get('subclase',''))
    except Exception:
        pass
    try:
        parent._on_race_or_job_changed()
    except Exception:
        pass
    try:
        write_autosave(parent)
    except Exception:
        pass


def apply_character_dict(parent, data: dict):
    mapping = {
        'nombre':'nombre','raza':'raza','clase':'clase','subclase':'subclase','hp':'hp','alma':'alma','ac':'ac'
    }
    for ui_key, src_key in mapping.items():
        try:
            if ui_key in parent.char_fields:
                parent.char_fields[ui_key].text = str(data.get(src_key, ''))
        except Exception:
            pass
    try:
        parent._on_race_or_job_changed()
    except Exception:
        pass
    try:
        write_autosave(parent)
    except Exception:
        pass
