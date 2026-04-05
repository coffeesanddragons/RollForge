@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
set "ISS_FILE=%SCRIPT_DIR%RollForge.iss"

set "ISCC_EXE="

for %%P in (
    "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
    "%ProgramFiles%\Inno Setup 6\ISCC.exe"
    "%ProgramFiles(x86)%\Inno Setup 5\ISCC.exe"
    "%ProgramFiles%\Inno Setup 5\ISCC.exe"
) do (
    if exist %%~P (
        set "ISCC_EXE=%%~P"
        goto :found
    )
)

for /f "delims=" %%P in ('where ISCC 2^>nul') do (
    set "ISCC_EXE=%%P"
    goto :found
)

echo No se encontro ISCC.exe de Inno Setup.
echo Instala Inno Setup 6 y vuelve a ejecutar este archivo.
exit /b 1

:found
echo Usando: %ISCC_EXE%
"%ISCC_EXE%" "%ISS_FILE%"
if errorlevel 1 (
    echo Error al compilar el instalador.
    exit /b 1
)

echo Instalador generado correctamente.
exit /b 0

