import os
import os
import json
import math
import unicodedata
from typing import List, Dict

try:
    from openpyxl import load_workbook
except Exception:  # openpyxl might not be present at compile time
    load_workbook = None


class ShadowMechanics:
    def __init__(self, data_dir: str, save_dir: str = 'saves') -> None:
        self.data_dir = data_dir
        # Nueva ubicación: saves/shadows/shadows.json
        try:
            from characterworkbench.ui.utils import saves_path
            base_saves = saves_path()
        except Exception:
            base_saves = os.path.join(os.path.abspath('.'), 'saves')
            os.makedirs(base_saves, exist_ok=True)
        new_dir = os.path.join(base_saves, 'shadows')
        try:
            os.makedirs(new_dir, exist_ok=True)
        except Exception:
            pass
        self.save_dir = new_dir
        self.save_path = os.path.join(new_dir, 'shadows.json')
        # Migración desde archivo antiguo: saves/sombras.json
        try:
            old_path = os.path.join(base_saves, 'sombras.json')
            if os.path.exists(old_path) and not os.path.exists(self.save_path):
                with open(old_path, 'r', encoding='utf-8') as fh:
                    data = json.load(fh) or []
                if isinstance(data, list):
                    self._write(data)
                try:
                    os.remove(old_path)
                except Exception:
                    pass
        except Exception:
            pass
        if not os.path.exists(self.save_path):
            self._write([])

        # Entidades: estado en memoria (por personaje; lo gestiona MainScreen)
        self._entities_state = {'pacted': [], 'second_prompt_shown': False}

    # ---- Persistence ----
    def _read(self) -> List[Dict]:
        try:
            with open(self.save_path, 'r', encoding='utf-8') as fh:
                return json.load(fh) or []
        except Exception:
            return []

    def _write(self, data: List[Dict]) -> None:
        try:
            with open(self.save_path, 'w', encoding='utf-8') as fh:
                json.dump(data, fh, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def save_shadow(self, data: Dict) -> None:
        lst = self._read()
        lst.append({
            'nombre': data.get('nombre', ''),
            'clase': data.get('clase', ''),
            'subclase': data.get('subclase', ''),
            'raza': data.get('raza', ''),
        })
        self._write(lst)

    def list_shadows(self) -> List[Dict]:
        return self._read()

    # ---- Update helpers ----
    def set_shadow_weapon(self, shadow_name: str, weapon: Dict | None) -> None:
        lst = self._read()
        changed = False
        for rec in lst:
            try:
                if str(rec.get('nombre','')).strip().lower() == str(shadow_name or '').strip().lower():
                    if weapon is None:
                        rec.pop('arma', None)
                    else:
                        # Guardar una copia mínima del arma
                        minimal = {
                            'nombre': weapon.get('nombre','Objeto'),
                            'tipo': weapon.get('tipo',''),
                            'rareza': weapon.get('rareza','comun'),
                            'daño': weapon.get('daño', weapon.get('da\u00f1o')),
                            'propiedades': weapon.get('propiedades', []),
                        }
                        rec['arma'] = minimal
                    changed = True
                    break
            except Exception:
                pass
        if changed:
            self._write(lst)

    # ---- Mechanics logic ----
    @staticmethod
    def compute_shadow_attributes(char_attrs: Dict[str, int]) -> Dict[str, int]:
        out = {}
        for key in ('fue', 'des', 'con', 'int', 'sab', 'car'):
            try:
                v = int(char_attrs.get(key, 0) or 0)
            except Exception:
                v = 0
            out[key] = int(math.ceil(v / 2.0))
        return out

    @staticmethod
    def _norm(value: str) -> str:
        text = str(value or "").strip().lower()
        try:
            text = unicodedata.normalize("NFKD", text)
            text = "".join(ch for ch in text if not unicodedata.combining(ch))
        except Exception:
            pass
        return text

    def get_class_skills(self, clase: str, subclase: str, level: int) -> List[Dict]:
        if load_workbook is None:
            return []
        try:
            wb = load_workbook(os.path.join(self.data_dir, 'characters.xlsx'), data_only=True)
            # Hoja real en el Excel es 'Clases'
            ws = wb['Clases']
        except Exception:
            return []
        headers = [str(c.value or '').strip().lower() for c in next(ws.iter_rows(min_row=1, max_row=1))]
        def idx(name: str):
            name = name.lower()
            for i, h in enumerate(headers):
                if h.replace(' ', '_') == name.replace(' ', '_'):
                    return i
            return None
        i_clase = idx('clase') or 0
        i_sub = idx('subclase')
        i_lvl = idx('nivelrequerido')
        i_nom = idx('nombre')
        i_desc = idx('descripcion')
        rows: List[Dict] = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            r = list(row)
            c = str((r[i_clase] if i_clase is not None and i_clase < len(r) else '') or '').strip()
            sc = str((r[i_sub] if i_sub is not None and i_sub < len(r) else '') or '').strip() if i_sub is not None else ''
            lvl = int((r[i_lvl] if i_lvl is not None and i_lvl < len(r) and str(r[i_lvl]).strip() != '' else 0) or 0)
            if not c or self._norm(c) != self._norm(clase):
                continue
            # Regla: si Subclase == Clase, tratar como 'sin subclase'
            row_has_real_sub = bool(sc) and self._norm(sc) != self._norm(c)
            user_sub = self._norm(subclase)
            if row_has_real_sub:
                if not user_sub or self._norm(sc) != user_sub:
                    continue
            if lvl > int(level or 0):
                continue
            rows.append({
                'nivel': lvl,
                'nombre': str((r[i_nom] if i_nom is not None and i_nom < len(r) else '') or '').strip(),
                'descripcion': str((r[i_desc] if i_desc is not None and i_desc < len(r) else '') or '').strip(),
            })
        rows.sort(key=lambda d: (d.get('nivel', 0), d.get('nombre', '')))
        return rows

    def get_mechanic_name_for(self, clase: str, subclase: str) -> str:
        if load_workbook is None:
            return 'No'
        try:
            wb = load_workbook(os.path.join(self.data_dir, 'characters.xlsx'), data_only=True)
            ws = wb['Clases']
        except Exception:
            return 'No'
        headers = [str(c.value or '').strip().lower() for c in next(ws.iter_rows(min_row=1, max_row=1))]
        def idx(name: str):
            name = name.lower()
            for i, h in enumerate(headers):
                if h.replace(' ', '_') == name.replace(' ', '_'):
                    return i
            return None
        i_clase = idx('clase') or 0
        i_sub = idx('subclase')
        i_mech = idx('tiene_mecanicas')
        if i_mech is None:
            i_mech = idx('tiene_mecanica') or idx('mecanica')
        mech = 'No'
        for row in ws.iter_rows(min_row=2, values_only=True):
            r = list(row)
            c = str((r[i_clase] if i_clase is not None and i_clase < len(r) else '') or '').strip()
            sc = str((r[i_sub] if i_sub is not None and i_sub < len(r) else '') or '').strip() if i_sub is not None else ''
            if not c or self._norm(c) != self._norm(clase):
                continue
            row_has_real_sub = bool(sc) and self._norm(sc) != self._norm(c)
            user_sub = self._norm(subclase)
            if row_has_real_sub:
                if not user_sub or self._norm(sc) != user_sub:
                    continue
            val = str((r[i_mech] if i_mech is not None and i_mech < len(r) else '') or '').strip()
            if val:
                mech = val
                if self._norm(val) != 'no':
                    break
        return mech or 'No'

    # ===== Invocaciones (lógica) =====
    def _inv_key(self, rec: Dict) -> str:
        return f"{str(rec.get('elemento','')).strip()}|{str(rec.get('nombre','')).strip()}"

    def get_invocations(self, data_dir: str, subclase: str) -> List[Dict]:
        if load_workbook is None:
            return []
        try:
            from openpyxl import load_workbook as _lw
            wb = _lw(os.path.join(data_dir, 'Mecanicas_Clase.xlsx'), data_only=True)
            ws = wb['Invocador']
        except Exception:
            return []
        headers = [str(c.value or '').strip().lower() for c in next(ws.iter_rows(min_row=1, max_row=1))]
        def idx(name: str):
            name = name.lower()
            for i,h in enumerate(headers):
                if h.replace(' ','_') == name.replace(' ','_'):
                    return i
            return None
        i_sub = idx('subclase')
        if i_sub is None:
            return []
        i_ele = idx('elemento'); i_nom = idx('nombre')
        i_dmg = idx('daño') or idx('dano') or idx('danio')
        i_vel = idx('velocidad'); i_hab = idx('habilidad'); i_rit = idx('ritual')
        out: List[Dict] = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            r = list(row)
            sc = str((r[i_sub] if i_sub is not None and i_sub < len(r) else '') or '').strip()
            # Mostrar SOLO las invocaciones correspondientes a la subclase del personaje
            if not subclase:
                # Sin subclase del personaje, no mostrar ninguna
                continue
            if not sc:
                # Filas sin subclase explícita no aplican
                continue
            if self._norm(sc) != self._norm(subclase):
                continue
            rec = {
                'subclase': sc,
                'elemento': str((r[i_ele] if i_ele is not None and i_ele < len(r) else '') or '').strip(),
                'nombre': str((r[i_nom] if i_nom is not None and i_nom < len(r) else '') or '').strip(),
                'daño': (r[i_dmg] if i_dmg is not None and i_dmg < len(r) else None),
                'velocidad': str((r[i_vel] if i_vel is not None and i_vel < len(r) else '') or '').strip(),
                'habilidad': str((r[i_hab] if i_hab is not None and i_hab < len(r) else '') or '').strip(),
                'ritual': str((r[i_rit] if i_rit is not None and i_rit < len(r) else '') or '').strip(),
            }
            if rec['nombre']:
                rec['key'] = self._inv_key(rec)
                out.append(rec)
        return out

    def _ensure_inv_state(self):
        if not hasattr(self, '_inv_linked'):
            self._inv_linked = set()

    def link_invocation(self, rec: Dict) -> None:
        self._ensure_inv_state()
        k = rec.get('key') or self._inv_key(rec)
        self._inv_linked.add(k)

    def unlink_invocation(self, rec: Dict) -> None:
        self._ensure_inv_state()
        k = rec.get('key') or self._inv_key(rec)
        if k in self._inv_linked:
            self._inv_linked.remove(k)

    def get_linked_invocations(self) -> List[str]:
        self._ensure_inv_state()
        return list(self._inv_linked)

    # ---- Invocations weapons (for foxes) ----
    def _ensure_inv_weapons(self):
        if not hasattr(self, '_inv_weapons'):
            self._inv_weapons = {}

    def set_invocation_weapon(self, inv_key: str, weapon: Dict | None) -> None:
        self._ensure_inv_weapons()
        if not inv_key:
            return
        if weapon is None:
            if inv_key in self._inv_weapons:
                del self._inv_weapons[inv_key]
            return
        minimal = {
            'nombre': weapon.get('nombre', 'Objeto'),
            'tipo': weapon.get('tipo', ''),
            'rareza': weapon.get('rareza', 'comun'),
            'daño': weapon.get('daño', weapon.get('da\u00f1o')),
            'propiedades': weapon.get('propiedades', []),
        }
        self._inv_weapons[inv_key] = minimal

    def get_invocation_weapon(self, inv_key: str) -> Dict | None:
        self._ensure_inv_weapons()
        return dict(self._inv_weapons.get(inv_key)) if inv_key in self._inv_weapons else None

    # ===== Familiares (lógica) =====
    def get_familiars(self, data_dir: str, subclase: str) -> List[Dict]:
        if load_workbook is None:
            return []
        try:
            wb = load_workbook(os.path.join(data_dir, 'Mecanicas_Clase.xlsx'), data_only=True)
            # Buscar la hoja de forma case-insensitive
            target = None
            for sh in wb.sheetnames:
                if str(sh).strip().lower() == 'druida del pantano':
                    target = sh
                    break
            if not target:
                return []
            ws = wb[target]
        except Exception:
            return []
        headers = [str(c.value or '').strip().lower() for c in next(ws.iter_rows(min_row=1, max_row=1))]
        def idx(name: str):
            name = name.lower()
            for i,h in enumerate(headers):
                if h.replace(' ','_') == name.replace(' ','_'):
                    return i
            return None
        i_sub = idx('subclase')
        i_nom = idx('nombre') or 0
        i_ac = idx('ac')
        i_hab = idx('habilidades') or idx('habilidad')
        i_ad = idx('adiestramiento')
        out: List[Dict] = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            r = list(row)
            sc = str((r[i_sub] if i_sub is not None and i_sub < len(r) else '') or '').strip()
            if not subclase or not sc or self._norm(sc) != self._norm(subclase):
                continue
            rec = {
                'subclase': sc,
                'nombre': str((r[i_nom] if i_nom < len(r) else '') or '').strip(),
                'ac': str((r[i_ac] if i_ac is not None and i_ac < len(r) else '') or '').strip(),
                'habilidades': str((r[i_hab] if i_hab is not None and i_hab < len(r) else '') or '').strip(),
                'adiestramiento': str((r[i_ad] if i_ad is not None and i_ad < len(r) else '') or '').strip(),
            }
            if rec['nombre']:
                out.append(rec)
        return out

    def get_fusion_skills(self, data_dir: str, nombre: str) -> str:
        """Devuelve el texto de habilidades de fusión para un familiar por nombre.
        Primero intenta una hoja dedicada 'Fusion_Habilidades'. Si no existe,
        usa la columna 'Fusion_Habilidades' dentro de 'Druida del Pantano'."""
        if load_workbook is None or not nombre:
            return ''
        try:
            wb = load_workbook(os.path.join(data_dir, 'Mecanicas_Clase.xlsx'), data_only=True)
        except Exception:
            return ''

        # 1) Intentar hoja dedicada (case-insensitive)
        target = None
        for sh in getattr(wb, 'sheetnames', []):
            if str(sh).strip().lower() == 'fusion_habilidades':
                target = sh
                break
        if target:
            try:
                ws = wb[target]
                headers = [str(c.value or '').strip().lower() for c in next(ws.iter_rows(min_row=1, max_row=1))]
                def idx(name: str):
                    name = name.lower()
                    for i,h in enumerate(headers):
                        if h.replace(' ','_') == name.replace(' ','_'):
                            return i
                    return None
                i_nom = idx('nombre') or 0
                i_desc = idx('habilidades') or idx('fusion_habilidades')
                for row in ws.iter_rows(min_row=2, values_only=True):
                    r = list(row)
                    nm = str((r[i_nom] if i_nom < len(r) else '') or '').strip()
                    if nm.lower() == nombre.strip().lower():
                        return str((r[i_desc] if i_desc is not None and i_desc < len(r) else '') or '').strip()
            except Exception:
                pass

        # 2) Fallback: leer de la misma hoja 'Druida del Pantano'
        try:
            druid_sheet = None
            for sh in getattr(wb, 'sheetnames', []):
                if str(sh).strip().lower() == 'druida del pantano':
                    druid_sheet = sh
                    break
            if not druid_sheet:
                return ''
            ws = wb[druid_sheet]
            headers = [str(c.value or '').strip().lower() for c in next(ws.iter_rows(min_row=1, max_row=1))]
            def idx(name: str):
                name = name.lower()
                for i,h in enumerate(headers):
                    if h.replace(' ','_') == name.replace(' ','_'):
                        return i
                return None
            i_nom = idx('nombre') or 0
            i_fus = idx('fusion_habilidades')
            if i_fus is None:
                return ''
            for row in ws.iter_rows(min_row=2, values_only=True):
                r = list(row)
                nm = str((r[i_nom] if i_nom < len(r) else '') or '').strip()
                if nm.lower() == nombre.strip().lower():
                    return str((r[i_fus] if i_fus < len(r) else '') or '').strip()
        except Exception:
            return ''
        return ''

    def _ensure_fam_state(self):
        if not hasattr(self, '_fam_linked'):
            self._fam_linked = set()

    def fam_key(self, rec: Dict) -> str:
        return str(rec.get('nombre','')).strip()

    def link_familiar(self, rec: Dict) -> None:
        self._ensure_fam_state()
        self._fam_linked.add(self.fam_key(rec))

    def unlink_familiar(self, rec: Dict) -> None:
        self._ensure_fam_state()
        k = self.fam_key(rec)
        if k in self._fam_linked:
            self._fam_linked.remove(k)

    def get_linked_familiars(self) -> List[str]:
        self._ensure_fam_state()
        return list(self._fam_linked)

    # ---- Familiar weapons (for fox mechanic) ----
    def _ensure_fam_weapons(self):
        if not hasattr(self, '_fam_weapons'):
            self._fam_weapons = {}

    def set_familiar_weapon(self, fam_key: str, weapon: Dict | None) -> None:
        self._ensure_fam_weapons()
        if not fam_key:
            return
        if weapon is None:
            if fam_key in self._fam_weapons:
                del self._fam_weapons[fam_key]
            return
        minimal = {
            'nombre': weapon.get('nombre', 'Objeto'),
            'tipo': weapon.get('tipo', ''),
            'rareza': weapon.get('rareza', 'comun'),
            'daño': weapon.get('daño', weapon.get('da\u00f1o')),
            'propiedades': weapon.get('propiedades', []),
        }
        self._fam_weapons[fam_key] = minimal

    def get_familiar_weapon(self, fam_key: str) -> Dict | None:
        self._ensure_fam_weapons()
        return dict(self._fam_weapons.get(fam_key)) if fam_key in self._fam_weapons else None

    # ===== Entidades (lógica y persistencia) =====
    def _read_entities(self) -> Dict:
        # Devuelve una copia del estado actual en memoria
        try:
            st = dict(self._entities_state or {})
            st.setdefault('pacted', [])
            st.setdefault('second_prompt_shown', False)
            return st
        except Exception:
            return {'pacted': [], 'second_prompt_shown': False}

    def _write_entities(self, data: Dict) -> None:
        # Actualiza el estado en memoria
        try:
            self._entities_state = {
                'pacted': list((data or {}).get('pacted', [])),
                'second_prompt_shown': bool((data or {}).get('second_prompt_shown', False)),
            }
        except Exception:
            self._entities_state = {'pacted': [], 'second_prompt_shown': False}

    # API para que MainScreen cargue/guarde por personaje
    def reset_entities_state(self) -> None:
        self._entities_state = {'pacted': [], 'second_prompt_shown': False}

    def load_entities_state(self, state: Dict | None) -> None:
        if not isinstance(state, dict):
            self.reset_entities_state(); return
        self._entities_state = {
            'pacted': list(state.get('pacted', [])),
            'second_prompt_shown': bool(state.get('second_prompt_shown', False)),
        }

    def export_entities_state(self) -> Dict:
        return dict(self._read_entities())

    def get_pacted_entities(self) -> List[str]:
        return list(self._read_entities().get('pacted', []))

    def record_pact(self, entity_name: str) -> None:
        st = self._read_entities()
        p = set(st.get('pacted', []))
        if entity_name and entity_name not in p:
            p.add(entity_name)
            st['pacted'] = list(p)
            self._write_entities(st)

    def should_prompt_second(self, level: int) -> bool:
        st = self._read_entities()
        return (level >= 6) and (len(st.get('pacted', [])) == 1) and (not st.get('second_prompt_shown', False))

    def mark_second_prompt_shown(self) -> None:
        st = self._read_entities()
        if not st.get('second_prompt_shown', False):
            st['second_prompt_shown'] = True
            self._write_entities(st)

    def get_entities(self, data_dir: str) -> List[Dict]:
        if load_workbook is None:
            return []
        try:
            wb = load_workbook(os.path.join(data_dir, 'Mecanicas_Clase.xlsx'), data_only=True)
            ws = wb['Entidades']
        except Exception:
            return []
        headers = [str(c.value or '').strip().lower() for c in next(ws.iter_rows(min_row=1, max_row=1))]
        def idx(name: str):
            name = name.lower()
            for i,h in enumerate(headers):
                if h.replace(' ','_') == name.replace(' ','_'):
                    return i
            return None
        i_ent = idx('entidad') or 0
        i_ele = idx('elemento') or 1
        seen = set()
        out: List[Dict] = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            r = list(row)
            ent = str((r[i_ent] if i_ent < len(r) else '') or '').strip()
            ele = str((r[i_ele] if i_ele < len(r) else '') or '').strip()
            if not ent:
                continue
            key = (ent.lower(), ele.lower())
            if key in seen:
                continue
            seen.add(key)
            out.append({'entidad': ent, 'elemento': ele})
        return out

    def get_entity_skills(self, data_dir: str, entidad: str, level: int) -> List[Dict]:
        if load_workbook is None or not entidad:
            return []
        try:
            wb = load_workbook(os.path.join(data_dir, 'Mecanicas_Clase.xlsx'), data_only=True)
            ws = wb['Entidades']
        except Exception:
            return []
        headers = [str(c.value or '').strip().lower() for c in next(ws.iter_rows(min_row=1, max_row=1))]
        def idx(name: str):
            name = name.lower()
            for i,h in enumerate(headers):
                if h.replace(' ','_') == name.replace(' ','_'):
                    return i
            return None
        i_ent = idx('entidad') or 0
        i_hab = idx('habilidad')
        i_desc = idx('descripcion_habilidad') or idx('descripcion')
        i_lvl = idx('nivel')
        out: List[Dict] = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            r = list(row)
            ent = str((r[i_ent] if i_ent < len(r) else '') or '').strip()
            if ent.lower() != entidad.strip().lower():
                continue
            try:
                lvl = int((r[i_lvl] if i_lvl is not None and i_lvl < len(r) and str(r[i_lvl]).strip() != '' else 0) or 0)
            except Exception:
                lvl = 0
            if level is not None and lvl > int(level or 0):
                continue
            out.append({
                'habilidad': str((r[i_hab] if i_hab is not None and i_hab < len(r) else '') or '').strip(),
                'descripcion': str((r[i_desc] if i_desc is not None and i_desc < len(r) else '') or '').strip(),
                'nivel': lvl,
            })
        return out
