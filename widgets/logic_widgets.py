import random
import json
import pandas as pd
import unicodedata


class ForgeSystem:

    def __init__(self):

        # Cargar rarezas
        with open("data/rarezas.json", "r", encoding="utf-8") as f:
            self.rarezas = json.load(f)

        # Cargar datos desde la fuente canónica
        df = pd.read_excel("data/Objetos.xlsx", sheet_name="Propiedades")

        # Limpiar espacios invisibles
        df.columns = df.columns.str.strip()

        column_map = {self._normalizar_texto(col): col for col in df.columns}
        self.columna_objeto = column_map.get("arma", "Arma")
        self.columna_propiedad = column_map.get("propiedad", "Propiedad")
        self.columna_rareza = column_map.get("rareza", "Rareza")
        self.columna_descripcion = (
            column_map.get("descripcion")
            or column_map.get("description")
            or "descripcion"
        )

        # Limpiar valores clave y evitar NaN
        for col in [
            self.columna_propiedad,
            self.columna_rareza,
            self.columna_objeto,
            self.columna_descripcion,
        ]:
            if col in df.columns:
                df[col] = df[col].fillna("").astype(str).str.strip()

        self.objetos_data = df.to_dict(orient="records")

        # Lista unica de armas (una celda puede traer varias armas)
        self.lista_objetos = []
        vistos = set()
        for obj in self.objetos_data:
            armas = str(obj.get(self.columna_objeto, "")).replace(";", ",").split(",")
            for arma in armas:
                arma = arma.strip().strip(".")
                if not arma:
                    continue
                arma_norm = self._normalizar_texto(arma)
                if arma_norm not in vistos:
                    vistos.add(arma_norm)
                    self.lista_objetos.append(arma)

        self.infoarmas_dano = {}
        try:
            info_df = pd.read_excel("data/Objetos.xlsx", sheet_name="InfoArmas")
            info_df.columns = info_df.columns.str.strip()
            for col in ["arma", "daño"]:
                if col in info_df.columns:
                    info_df[col] = info_df[col].fillna("").astype(str).str.strip()

            for _, row in info_df.iterrows():
                arma = str(row.get("arma", "")).strip()
                dano = str(row.get("daño", "")).strip()
                if arma and dano:
                    self.infoarmas_dano[self._normalizar_texto(arma)] = dano
        except Exception:
            self.infoarmas_dano = {}

    def _normalizar_texto(self, texto):
        texto = "" if texto is None else str(texto)
        texto = texto.strip().strip(".").lower()
        texto = " ".join(texto.split())
        texto = "".join(
            c for c in unicodedata.normalize("NFD", texto)
            if unicodedata.category(c) != "Mn"
        )
        return texto

    def _escapar_markup(self, texto):
        return (
            str(texto)
            .replace("&", "&amp;")
            .replace("[", "&bl;")
            .replace("]", "&br;")
        )

    # ==========================================================
    # FILTRAR OBJETOS
    # ==========================================================

    def filtrar_objetos(self, texto):

        if not texto:
            return self.lista_objetos

        return [obj for obj in self.lista_objetos if texto.lower() in str(obj).lower()]

    # ==========================================================
    # GENERAR ARMA
    # ==========================================================

    def generar_arma(self, nombre_objeto=None, rareza_seleccionada=None):

        # Elegir arma
        if nombre_objeto:
            objeto = str(nombre_objeto).strip().strip(".")
            objeto_norm = self._normalizar_texto(objeto)
            coincidencias = []
            for arma in self.lista_objetos:
                arma_norm = self._normalizar_texto(arma)
                if arma_norm == objeto_norm:
                    objeto = arma
                    coincidencias = []
                    break
                if objeto_norm in arma_norm:
                    coincidencias.append(arma)
            else:
                if coincidencias:
                    objeto = random.choice(coincidencias)
        else:
            objeto = random.choice(self.lista_objetos)

        # Elegir rareza
        if rareza_seleccionada:
            rareza_nombre = str(rareza_seleccionada).strip()
            rareza_objetivo = self._normalizar_texto(rareza_nombre)
            for rareza in self.rarezas.keys():
                if self._normalizar_texto(rareza) == rareza_objetivo:
                    rareza_nombre = rareza
                    break
        else:
            rareza_nombre = random.choice(list(self.rarezas.keys()))

        config = self.rarezas.get(rareza_nombre)

        if not config:
            return "Rareza no valida."

        min_prop = int(config["min_propiedades"])
        max_prop = int(config["max_propiedades"])

        if max_prop < min_prop:
            max_prop = min_prop

        cantidad_prop = random.randint(min_prop, max_prop)

        # Filtrar propiedades por arma y rareza
        propiedades_validas = []
        rareza_objetivo = self._normalizar_texto(rareza_nombre)
        objeto_objetivo = self._normalizar_texto(objeto)

        for obj in self.objetos_data:
            rarezas_excel = [
                self._normalizar_texto(r)
                for r in str(obj.get(self.columna_rareza, "")).replace(";", ",").split(",")
                if str(r).strip()
            ]
            if rareza_objetivo not in rarezas_excel:
                continue

            armas_excel = [
                self._normalizar_texto(a)
                for a in str(obj.get(self.columna_objeto, "")).replace(";", ",").split(",")
                if str(a).strip()
            ]
            if objeto_objetivo in armas_excel:
                propiedades_validas.append(obj)

        rareza_colores = {
            "comun": "C7D2FE",
            "raro": "22C55E",
            "epico": "C084FC",
            "legendario": "FBBF24",
        }
        color_rareza = rareza_colores.get(self._normalizar_texto(rareza_nombre), "FFFFFF")
        color_propiedad = "93C5FD"
        color_dano = "FCA5A5"

        dano = self.infoarmas_dano.get(objeto_objetivo, "")
        encabezado = (
            f"[font=MonExtraBold]{self._escapar_markup(objeto)}[/font] - "
            f"[font=MonExtraBold][color={color_rareza}]"
            f"{self._escapar_markup(rareza_nombre)}[/color][/font]"
        )
        if dano:
            encabezado += (
                f" [font=MonBold][color={color_dano}]"
                f"Daño: {self._escapar_markup(dano)}[/color][/font]"
            )

        if not propiedades_validas:
            return (
                f"{encabezado}\n\n"
                "[font=MonSemiBold]Sin propiedades disponibles.[/font]"
            )

        # Evitar repetir propiedad si el Excel trae duplicados
        propiedades_unicas = []
        vistos = set()
        for obj in propiedades_validas:
            prop = str(obj.get(self.columna_propiedad, "")).strip()
            prop_norm = self._normalizar_texto(prop)
            if prop and prop_norm and prop_norm not in vistos:
                vistos.add(prop_norm)
                propiedades_unicas.append(obj)

        if not propiedades_unicas:
            return (
                f"{encabezado}\n\n"
                "[font=MonSemiBold]Sin propiedades disponibles.[/font]"
            )

        propiedades = random.sample(
            propiedades_unicas, min(cantidad_prop, len(propiedades_unicas))
        )

        resultado = []
        resultado.append(encabezado)
        resultado.append("")

        for prop in propiedades:
            resultado.append(
                f"[font=MonBold][color={color_propiedad}]* "
                f"{self._escapar_markup(prop.get(self.columna_propiedad, ''))}[/color][/font]"
            )
            descripcion = str(prop.get(self.columna_descripcion, "")).strip()
            if descripcion:
                resultado.append(
                    f"[font=MonSemiBold]  {self._escapar_markup(descripcion)}[/font]"
                )
            resultado.append("")

        return "\n".join(resultado)


class LootSystem:

    def __init__(self):
        df = pd.read_excel("data/loot_enemigos.xlsx", sheet_name="Loot")
        df.columns = df.columns.str.strip()

        for col in ["enemigo", "Tipo", "min", "max", "objetos", "cantidad"]:
            if col in df.columns:
                df[col] = df[col].fillna("").astype(str).str.strip()

        self.loot_data = df.to_dict(orient="records")
        armas_df = pd.read_excel("data/loot_enemigos.xlsx", sheet_name="Armas")
        armas_df.columns = armas_df.columns.str.strip()
        for col in ["crafteables", "especiales"]:
            if col in armas_df.columns:
                armas_df[col] = armas_df[col].fillna("").astype(str).str.strip()

        self.loot_crafteables = [
            x for x in armas_df.get("crafteables", pd.Series(dtype=str)).tolist() if x
        ]
        self.loot_especiales = [
            x for x in armas_df.get("especiales", pd.Series(dtype=str)).tolist() if x
        ]
        self.lista_criaturas = []
        vistos = set()
        for row in self.loot_data:
            enemigo = str(row.get("enemigo", "")).strip()
            if not enemigo:
                continue
            enemigo_norm = self._normalizar_texto(enemigo)
            if enemigo_norm not in vistos:
                vistos.add(enemigo_norm)
                self.lista_criaturas.append(enemigo)

    def _normalizar_texto(self, texto):
        texto = "" if texto is None else str(texto)
        texto = texto.strip().strip(".").lower()
        texto = " ".join(texto.split())
        texto = "".join(
            c for c in unicodedata.normalize("NFD", texto)
            if unicodedata.category(c) != "Mn"
        )
        return texto

    def _escapar_markup(self, texto):
        return (
            str(texto)
            .replace("&", "&amp;")
            .replace("[", "&bl;")
            .replace("]", "&br;")
        )

    def filtrar_criaturas(self, texto):
        if not texto:
            return self.lista_criaturas
        texto_norm = self._normalizar_texto(texto)
        return [
            c for c in self.lista_criaturas if texto_norm in self._normalizar_texto(c)
        ]

    def generar_loot(self, enemigo, porcentual):
        enemigo_norm = self._normalizar_texto(enemigo)
        filas_enemigo = [
            row
            for row in self.loot_data
            if self._normalizar_texto(row.get("enemigo", "")) == enemigo_norm
        ]

        if not filas_enemigo:
            return (
                f"[font=MonExtraBold]{self._escapar_markup(enemigo)}[/font]\n\n"
                "[font=MonSemiBold]Sin botin disponible para este enemigo.[/font]"
            )

        posibles = []
        for row in filas_enemigo:
            try:
                minimo = int(float(row.get("min", "0")))
                maximo = int(float(row.get("max", "0")))
            except ValueError:
                continue

            if minimo <= porcentual <= maximo:
                posibles.append(row)

        if not posibles:
            return (
                f"[font=MonExtraBold]{self._escapar_markup(enemigo)}[/font]\n\n"
                "[font=MonSemiBold]No hay objetos para ese porcentual.[/font]"
            )

        max_objetos = len(posibles)
        cantidad_objetos = 1
        if max_objetos > 1:
            pesos = []
            for k in range(1, max_objetos + 1):
                # porcentual bajo favorece 1 objeto, porcentual alto favorece más objetos
                peso = ((101 - porcentual) * (max_objetos - k + 1)) + (porcentual * k)
                pesos.append(max(1, peso))
            cantidad_objetos = random.choices(
                population=list(range(1, max_objetos + 1)),
                weights=pesos,
                k=1,
            )[0]

        seleccionados = random.sample(posibles, cantidad_objetos)
        tipo = str(seleccionados[0].get("Tipo", "")).strip()

        resultado = []
        resultado.append(f"[font=MonExtraBold]{self._escapar_markup(enemigo)}[/font]")
        if tipo:
            resultado.append(f"[font=MonSemiBold]{self._escapar_markup(tipo)}[/font]")
        resultado.append("")
        for elegido in seleccionados:
            objeto = str(elegido.get("objetos", "")).strip()
            cantidad = str(elegido.get("cantidad", "")).strip()

            objeto_norm = self._normalizar_texto(objeto)
            if objeto_norm == "especial" and self.loot_especiales:
                objeto = random.choice(self.loot_especiales)
            elif objeto_norm == "crafteable" and self.loot_crafteables:
                objeto = random.choice(self.loot_crafteables)

            resultado.append(
                f"[font=MonBold][color=FCA5A5]* {self._escapar_markup(objeto)}[/color][/font]"
            )
            if cantidad:
                resultado.append(
                    f"[font=MonSemiBold]  Cantidad: {self._escapar_markup(cantidad)}[/font]"
                )
            resultado.append("")
        resultado.append(
            f"[font=MonSemiBold]  Porcentual: {self._escapar_markup(str(porcentual))}[/font]"
        )

        return "\n".join(resultado)
