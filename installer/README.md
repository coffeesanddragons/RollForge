# Instalador de RollForge

Este instalador usa **Inno Setup** y está pensado para actualizar la aplicación sin tocar los datos del usuario.

## Qué actualiza

- `RollForge.exe`
- `_internal/`
- `assets/`

## Qué preserva

- `data/`
- `saves/`

Regla aplicada:

- Si `data` o `saves` ya existen en la instalación del usuario, **no se sobrescriben** sus archivos.
- Si faltan archivos base dentro de `data` o `saves`, el instalador puede crearlos sin borrar los existentes.

## Comportamiento del instalador

- Pregunta la ruta de instalación al usuario.
- Si detecta una instalación previa de RollForge, reutiliza esa misma ruta por defecto.
- Si instalas sobre una carpeta donde ya existe RollForge:
  - actualiza binarios y recursos
  - conserva `data` y `saves`

## Cómo generar el instalador

1. Instala **Inno Setup**.
2. Abre `installer/RollForge.iss`.
3. Verifica que exista esta carpeta:
   - `release_final/RollForge`
4. Compila el script desde Inno Setup o con:
   - `ISCC installer\\RollForge.iss`
5. Alternativa rápida:
   - doble clic en `installer\\build_installer.bat`

## Resultado esperado

Se genera un archivo similar a:

- `installer\\RollForge_Installer.exe`

## Nota

La versión del instalador está definida aquí:

- `installer/RollForge.iss:2`

Si quieres cambiarla, edita:

- `#define MyAppVersion "1.0.0"`
