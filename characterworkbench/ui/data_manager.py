import json
import os
from openpyxl import load_workbook
from characterworkbench.ui.utils import data_path, saves_path


DATA_DIR = data_path("data")


# =========================================================
# CLASE PERSONAJE (datos reales)
# =========================================================
class Character:
    def __init__(self):
        self.nombre = "Nuevo personaje"
        self.nivel = 1
        self.xp_actual = 0
        self.xp_necesaria = 300
        self.puntos_atributo = 0
        self.oro = 0
        self.esmeraldas = 0
        self.municion_tipo = ""
        self.municion_cantidad = 0
        # Atributos principales
        self.Fue = 0
        self.Des = 0
        self.Con = 0
        self.Int = 0
        self.Sab = 0
        self.Car = 0
        self.attributes_include_racial_bonus = False

        # Raza
        self.raza = "Humano"
        self.raza_especial = ""

        # Stats derivados
        self.hp = 0
        self.alma = 0
        self.combat_hp = 0
        self.combat_alma = 0
        self.ac = 0
        self.special_race_ac_bonus_applied = 0
        self.special_race_hp_bonus_applied = 0
        self.race_data = {}
        self.load_races()
        self.clase = ""
        self.subclase = ""
        self.mecanicas_estado = {}
        self.mecanicas_estado["invocaciones_vinculadas"] = []
        self.sombras = []
        self.inventory = []
        self.equipment = {}

    def load_races(self):
        from openpyxl import load_workbook

        wb = load_workbook(os.path.join(DATA_DIR, "characters.xlsx"), data_only=True)
        ws = wb["Razas"]

        for row in ws.iter_rows(min_row=2, values_only=True):
            raza = row[0]
            hp = row[2]  # columna B
            ac = row[1]  # columna C

            if not raza:
                continue

            self.race_data[raza.strip()] = {"hp": int(hp), "ac": int(ac)}

    # -------------------------------------------------
    # Guardar y cargar
    # -------------------------------------------------
    def to_dict(self):
        return {
            # ───────── DATOS BÁSICOS ─────────
            "nombre": self.nombre,
            "nivel": self.nivel,
            "xp_actual": self.xp_actual,
            "xp_necesaria": self.xp_necesaria,
            "puntos_atributo": self.puntos_atributo,
            # Recursos#
            "oro": self.oro,
            "esmeraldas": self.esmeraldas,
            "municion_tipo": self.municion_tipo,
            "municion_cantidad": self.municion_cantidad,
            # ───────── ATRIBUTOS ─────────
            "Fue": self.Fue,
            "Des": self.Des,
            "Con": self.Con,
            "Int": self.Int,
            "Sab": self.Sab,
            "Car": self.Car,
            "attributes_include_racial_bonus": getattr(
                self, "attributes_include_racial_bonus", False
            ),
            # ───────── IDENTIDAD ─────────
            "raza": self.raza,
            "raza_especial": getattr(self, "raza_especial", ""),
            "clase": self.clase,
            "subclase": self.subclase,
            # ───────── ESTADÍSTICAS ─────────
            "hp": getattr(self, "hp", 0),
            "ac": getattr(self, "ac", 0),
            "alma": getattr(self, "alma", 0),
            "special_race_ac_bonus_applied": getattr(
                self, "special_race_ac_bonus_applied", 0
            ),
            "special_race_hp_bonus_applied": getattr(
                self, "special_race_hp_bonus_applied", 0
            ),
            "combat_hp": getattr(self, "combat_hp", getattr(self, "hp", 0)),
            "combat_alma": getattr(self, "combat_alma", getattr(self, "alma", 0)),
            # ───────── ESTRUCTURAS COMPLEJAS (YA SON DICTS/LISTS) ─────────
            "inventory": getattr(self, "inventory", []),
            "equipment": getattr(self, "equipment", {}),
            "sombras": getattr(self, "sombras", []),
            "invocaciones": getattr(self, "invocaciones", []),
            "entidades_pactadas": getattr(self, "entidades_pactadas", []),
            "familiares": getattr(self, "familiares", []),
            "mecanicas_estado": getattr(self, "mecanicas_estado", {}),
        }

    @staticmethod
    def from_dict(data):
        c = Character()

        # ───────── DATOS BÁSICOS ─────────
        c.nombre = data.get("nombre", "")
        c.nivel = data.get("nivel", 1)
        c.xp_actual = data.get("xp_actual", 0)
        c.xp_necesaria = data.get("xp_necesaria", 300)
        c.puntos_atributo = data.get("puntos_atributo", 0)
        c.oro = data.get("oro", 0)
        c.esmeraldas = data.get("esmeraldas", 0)
        c.municion_tipo = data.get("municion_tipo", "")
        c.municion_cantidad = data.get("municion_cantidad", 0)

        # ───────── ATRIBUTOS ─────────
        c.Fue = data.get("Fue", 0)
        c.Des = data.get("Des", 0)
        c.Con = data.get("Con", 0)
        c.Int = data.get("Int", 0)
        c.Sab = data.get("Sab", 0)
        c.Car = data.get("Car", 0)
        c.attributes_include_racial_bonus = bool(
            data.get("attributes_include_racial_bonus", False)
        )

        # ───────── IDENTIDAD ─────────
        c.raza = data.get("raza", "")
        c.raza_especial = data.get("raza_especial", "")
        c.clase = data.get("clase", "")
        c.subclase = data.get("subclase", "")

        # ───────── ESTADÍSTICAS ─────────
        c.hp = data.get("hp", 0)
        c.ac = data.get("ac", 0)
        c.alma = data.get("alma", 0)
        c.special_race_ac_bonus_applied = data.get("special_race_ac_bonus_applied", 0)
        c.special_race_hp_bonus_applied = data.get("special_race_hp_bonus_applied", 0)
        c.combat_hp = data.get("combat_hp", c.hp)
        c.combat_alma = data.get("combat_alma", c.alma)

        # ───────── INVENTARIO ─────────
        c.inventory = data.get("inventory", [])

        # ───────── EQUIPO ─────────
        c.equipment = data.get("equipment", {})

        # ───────── SOMBRAS ─────────
        c.sombras = data.get("sombras", [])

        # ───────── INVOCACIONES ─────────
        c.invocaciones = data.get("invocaciones", [])

        # ───────── ENTIDADES PACTADAS ─────────
        c.entidades_pactadas = data.get("entidades_pactadas", [])

        # ───────── FAMILIARES ─────────
        c.familiares = data.get("familiares", [])

        # ───────── MECÁNICAS DE ESTADO ─────────
        c.mecanicas_estado = data.get("mecanicas_estado", {})

        return c

    # -------------------------------------------------
    # Recalcular stats derivados
    # -------------------------------------------------
    def recalc_stats(self, data_manager):
        con = self.Con
        ac_base, vida_base = 10, 50

        try:
            wb = load_workbook(
                os.path.join(DATA_DIR, "characters.xlsx"), data_only=True
            )
            ws = wb["Razas"]

            for row in ws.iter_rows(min_row=2, values_only=True):
                raza_name, ac_val, vida_val = row
                if raza_name.strip().lower() == self.raza.strip().lower():
                    ac_base = ac_val
                    vida_base = vida_val
                    break
        except Exception as e:
            print(f"Error leyendo stats de raza: {e}")

        self.hp = vida_base + (con * 10)
        self.alma = self.hp / 2
        self.ac = ac_base

    def get_race_stats(self):
        """
        Lee la hoja de Razas con formato:
        Raza | AC | HP
        """
        self.race_data = {}

        wb = load_workbook(os.path.join(DATA_DIR, "characters.xlsx"), data_only=True)
        ws = wb["Razas"]

        for row in ws.iter_rows(min_row=2, values_only=True):
            raza = row[0]
            ac = row[1]
            hp = row[2]

            if not raza:
                continue

            self.race_data[raza.strip()] = {"hp": int(hp), "ac": int(ac)}


# =========================================================
# DATA MANAGER (gestiona archivos)
# =========================================================
class CharacterModel:
    def __init__(self):
        self.save_folder = saves_path()
        os.makedirs(self.save_folder, exist_ok=True)
        self.active_character = None
        # ==============================
        # MECANICAS DE CLASE
        # ==============================
        self.class_mechanics_path = os.path.join(DATA_DIR, "Mecanicas_Clase.xlsx")
        self.class_mechanics = {}
        self.load_class_mechanics()

        self.race_file_path = os.path.join(DATA_DIR, "characters.xlsx")
        self.race_data = {}  # diccionario {raza: (AC_Base, Vida_Base)}
        self.load_race_data()

        # diccionario para guardar datos de razas
        self.race_data = {}
        self.load_race_data()
        self.skills_file_path = os.path.join(DATA_DIR, "characters.xlsx")
        self.skills_list = []  # Lista de todas las habilidades
        self.load_skills_data()
        self.entidades_data = {}
        self.entidades_path = os.path.join(
            DATA_DIR, "Mecanicas_Clase.xlsx"
        )  # usa tu ruta real
        self.load_entidades()

    # -----------------------------------------------------
    # PERSONAJE ACTIVO (si no existe lo crea)
    # -----------------------------------------------------
    def get_or_create_active_character(self):
        self.active_character = Character()
        return self.active_character

    # -----------------------------------------------------
    # Guardar personaje activo
    # -----------------------------------------------------
    def save_active_character(self):
        if not self.active_character:
            return

        path = os.path.join(self.save_folder, "autosave.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.active_character.to_dict(), f, indent=4)

        return []

    def parse_fixed_bonus(self, text):
        if not text:
            return {}

        result = {}
        parts = str(text).split(",")

        for part in parts:
            atributo, cantidad = part.split(":")
            result[atributo.strip()] = int(cantidad)

        return result

    def choose_optional_attribute(self, text):
        if not text:
            return None

        opciones = str(text).split(":")
        return opciones[0].strip()

    def get_race_attribute_bonus(self, raza, oficio=None):

        if raza not in self.race_data:
            return None

        data = self.race_data[raza]

        result = {
            "fixed": {},
            "optional": None,
            "optional_points": 0,
        }

        # =================================================
        # 🟢 CASO NORMAL (no villager)
        # =================================================
        if not data["Depende_Oficio"]:

            # Bonus fijo
            result["fixed"] = self.parse_fixed_bonus(data["Bonus_Fijo"])

            # Bonus opcional
            if data["Bonus_Opcional"]:
                result["optional"] = self.choose_optional_attribute(
                    data["Bonus_Opcional"]
                )
                result["optional_points"] = int(data["Bonus_Puntos"] or 1)

            return result

        # =================================================
        # 🔵 CASO VILLAGER
        # =================================================
        if data["Depende_Oficio"]:

            if not oficio:
                return None

            if oficio not in self.villager_bonus:
                return None

            atributos = self.villager_bonus[oficio]

            # elegimos el primero automáticamente
            atributo = atributos[0]

            result["optional"] = atributo
            result["optional_points"] = int(data["Bonus_Puntos"] or 1)

            return result

    # ======================================================
    # CARGAR EXCEL DE RAZAS
    # ======================================================
    def load_race_data(self):

        self.race_data = {}
        self.villager_bonus = {}

        wb = load_workbook(self.race_file_path, data_only=True)

        # ---------------- RAZAS ----------------
        ws = wb["Razas"]

        for row in ws.iter_rows(min_row=2, values_only=True):
            raza = row[0]
            if not raza:
                continue
            especial_raw = row[7] if len(row) > 7 else None

            self.race_data[raza] = {
                "AC_Base": row[1],
                "Vida_Base": row[2],
                "Bonus_Fijo": row[3],
                "Bonus_Opcional": row[4],
                "Bonus_Puntos": row[5],
                "Depende_Oficio": bool(row[6]),
                "Especial": bool(str(especial_raw).strip()) if especial_raw is not None else False,
            }

        # ---------------- VILLAGER BONUS ----------------
        if "Villager_Bonus" in wb.sheetnames:
            ws = wb["Villager_Bonus"]

            for row in ws.iter_rows(min_row=2, values_only=True):
                oficio, atributos = row
                if oficio and atributos:
                    self.villager_bonus[oficio] = atributos.split(":")

    def get_race_stats(self, raza_name):

        if raza_name in self.race_data:
            row = self.race_data[raza_name]
            return int(row["AC_Base"]), int(row["Vida_Base"])

        return 10, 50

    # =========================================================
    # BONUS DE RAZA + OFICIO (NUEVO SISTEMA)
    # =========================================================
    def get_race_bonus(self, raza, oficio):
        """
        Devuelve TODOS los bonus de atributos combinados
        de raza y oficio.
        """

        bonus_total = {
            "fixed": {},
            "optional": None,
            "optional_points": 0,
        }

        # 🔹 BONUS DE RAZA (AQUÍ estaba el error)
        race_bonus = self.get_race_attribute_bonus(raza, oficio)
        if race_bonus:
            self._merge_bonus(bonus_total, race_bonus)

        # 🔹 BONUS DE OFICIO (aún no existe → lo creamos después)
        oficio_bonus = self.get_oficio_bonus(oficio)
        if oficio_bonus:
            self._merge_bonus(bonus_total, oficio_bonus)

        return bonus_total

    def _normalize_bonus_format(self, raw_bonus):
        """
        Convierte el formato antiguo (tupla) al formato nuevo (dict).
        Permite compatibilidad con el Excel actual.
        """

        if not raw_bonus:
            return None

        # ✅ Si ya viene en formato nuevo → lo devolvemos tal cual
        if isinstance(raw_bonus, dict):
            return raw_bonus

        # 🔴 Si viene como tupla (formato antiguo)
        # Esperamos algo tipo:
        # (bonus_fijo_dict, bonus_opcional, puntos_opcional)

        try:
            fixed, optional, optional_points = raw_bonus
        except:
            return None

        return {
            "fixed": fixed if fixed else {},
            "optional": optional,
            "optional_points": optional_points if optional_points else 0,
        }

    def _merge_bonus(self, base_bonus, new_bonus):
        """Mezcla bonus de distintas fuentes sin perder datos"""

        if not new_bonus:
            return

        # 1️⃣ Bonus fijos (Fue:1, Con:1)
        for atributo, puntos in new_bonus.get("fixed", {}).items():
            if atributo not in base_bonus["fixed"]:
                base_bonus["fixed"][atributo] = 0
            base_bonus["fixed"][atributo] += puntos

        # 2️⃣ Bonus opcional (solo puede existir uno)
        if new_bonus.get("optional"):
            base_bonus["optional"] = new_bonus["optional"]
            base_bonus["optional_points"] = new_bonus.get("optional_points", 1)

    # =========================================================
    # BONUS DE OFICIO (temporal)
    # =========================================================
    def get_oficio_bonus(self, oficio):
        """
        Por ahora los oficios no dan bonus directo.
        Esta función evita que la app crashee.
        Más adelante la conectaremos al Excel de oficios.
        """
        return None

    def load_skills_data(self):
        """Carga todas las habilidades desde la hoja 'Clases' con las columnas correctas"""
        self.skills_list = []
        wb = load_workbook(self.skills_file_path, data_only=True)

        if "Clases" not in wb.sheetnames:
            print("La hoja 'Habilidades' no existe en el Excel")
            return

        ws = wb["Clases"]

        for idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            # columnas: Clase, Subclase, NivelRequerido, Tiene_Mecanicas, Nombre, Descripcion
            if len(row) < 6:
                print(f"Fila {idx} incompleta: {row}")
                continue

            clase, subclase, nivel, tiene_mecanicas, nombre, descripcion = row

            clase = str(clase or "").strip().capitalize()
            subclase = str(subclase or "").strip().capitalize()
            try:
                nivel = int(nivel or 1)
            except Exception:
                nivel = 1

            nombre = str(nombre or "").strip()
            descripcion = str(descripcion or "").strip()

            # ignoramos filas sin clase o nombre
            if not clase or not nombre:
                continue

            self.skills_list.append(
                {
                    "Clase": clase,
                    "Subclase": subclase,
                    "NivelRequerido": nivel,
                    "Nombre": nombre,
                    "Descripcion": descripcion,
                }
            )

    def load_class_mechanics(self):

        self.class_mechanics = {}

        try:
            wb = load_workbook(self.class_mechanics_path, data_only=True)

            # 🔥 Asegúrate de que el nombre de la hoja sea EXACTO
            ws = wb["Druida del Pantano"]

            headers = [cell.value for cell in ws[1]]

            for row in ws.iter_rows(min_row=2, values_only=True):

                data = dict(zip(headers, row))

                if not data.get("Tipo"):
                    continue

                tipo = str(data.get("Tipo")).strip()

                # 🔥 Normalizamos claves a minúsculas
                registro = {
                    "nombre": data.get("Nombre", ""),
                    "subclase": data.get("Subclase", ""),
                    "alimento": data.get("Alimento", ""),
                    "ac": data.get("AC", ""),
                    "habilidades": data.get("Habilidades", ""),
                    "adiestramiento": data.get("Adiestramiento", ""),
                    "fusion_habilidades": data.get("Fusion_Habilidades", ""),
                }

                if tipo not in self.class_mechanics:
                    self.class_mechanics[tipo] = []

                self.class_mechanics[tipo].append(registro)

        except Exception as e:
            print("Error cargando mecánicas:", e)

    def get_class_mechanics(self, clase, nivel):

        if not clase:
            return []

        clase_normalizada = clase.strip().lower()

        for hoja, datos in self.class_mechanics.items():

            hoja_normalizada = str(hoja).strip().lower()

            if hoja_normalizada == clase_normalizada:

                resultado = []

                for fila in datos:

                    nivel_min = fila.get("Nivel_Minimo")

                    if nivel_min:
                        try:
                            if int(nivel_min) <= int(nivel):
                                resultado.append(fila)
                        except:
                            resultado.append(fila)
                    else:
                        resultado.append(fila)

                return resultado

        return []

    def get_sombras(self, character):
        if not hasattr(character, "sombras"):
            character.sombras = []
        return character.sombras

    def add_sombra(self, character, nombre, raza, clase, subclase):

        sombra = Shadow(nombre, raza, clase, subclase)

        if not hasattr(character, "sombras"):
            character.sombras = []

        character.sombras.append(sombra)

        self.save_active_character()

    def remove_sombra(self, character, nombre_sombra):

        if not hasattr(character, "sombras"):
            return

        character.sombras = [s for s in character.sombras if s != nombre_sombra]

        self.save_active_character()

    # -----------------------------------------------------
    # INVOCACIONES - Invocador
    # -----------------------------------------------------
    def get_invocaciones_invocador(self):
        from openpyxl import load_workbook

        wb = load_workbook(self.class_mechanics_path, data_only=True)
        ws = wb["Invocador"]

        invocaciones = []

        for row in ws.iter_rows(min_row=2, values_only=True):
            subclase = row[0]
            nombre = row[1]
            elemento = row[2]
            dano = row[3]
            velocidad = row[4]
            habilidad = row[5]
            ritual = row[6]

            if not nombre:
                continue

            invocaciones.append(
                {
                    "subclase": str(subclase).strip() if subclase else "",
                    "nombre": str(nombre).strip(),
                    "elemento": elemento,
                    "daño": dano,
                    "velocidad": velocidad,
                    "habilidad": habilidad,
                    "ritual": ritual,
                }
            )

        return invocaciones

    def load_entidades(self):

        self.entidades_data = {}

        try:
            wb = load_workbook(self.entidades_path, data_only=True)
            ws = wb["Entidades"]

            headers = [cell.value for cell in ws[1]]

            for row in ws.iter_rows(min_row=2, values_only=True):

                data = dict(zip(headers, row))

                nombre = str(data.get("Entidad")).strip()

                if not nombre:
                    continue

                registro = {
                    "elemento": data.get("Elemento", ""),
                    "habilidad": data.get("Habilidad", ""),
                    "descripcion": data.get("Descripcion_Habilidad", ""),
                    "nivel": data.get("Nivel", 1),
                }

                if nombre not in self.entidades_data:
                    self.entidades_data[nombre] = []

                self.entidades_data[nombre].append(registro)

        except Exception as e:
            print("Error cargando entidades:", e)


class Shadow:

    def __init__(self, nombre, raza, clase, subclase):

        self.nombre = nombre
        self.raza = raza
        self.clase = clase
        self.subclase = subclase

        self.arma = None
        self.grimorio = None

    def to_dict(self):
        return {
            "nombre": self.nombre,
            "raza": self.raza,
            "clase": self.clase,
            "subclase": self.subclase,
            "arma": self.arma,
            "grimorio": self.grimorio,
        }

    # 🔥 ESTO ES LO IMPORTANTE
    def __iter__(self):
        return iter(self.to_dict().items())

    def __getitem__(self, key):
        return self.to_dict()[key]

    def __repr__(self):
        return str(self.to_dict())

    @classmethod
    def from_dict(cls, data):
        sombra = cls(data["nombre"], data["raza"], data["clase"], data["subclase"])
        sombra.arma = data.get("arma")
        sombra.grimorio = data.get("grimorio")
        return sombra
