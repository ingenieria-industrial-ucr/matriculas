# Genera dist\Matricula.exe con PyInstaller y luego el instalador con Inno Setup.
# Uso (desde cualquier carpeta):  powershell -ExecutionPolicy Bypass -File installer\build.ps1
$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz

# Versión tomada de src\matricula\config.py (APP_VERSION)
$config = Get-Content "src\matricula\config.py" -Raw -Encoding UTF8
$version = [regex]::Match($config, 'APP_VERSION\s*=\s*"([^"]+)"').Groups[1].Value
Write-Host "Matrícula $version" -ForegroundColor Cyan

# Python del entorno virtual del proyecto, si existe
$python = "python"
if (Test-Path ".venv\Scripts\python.exe") { $python = ".venv\Scripts\python.exe" }

Write-Host "1/3 Pruebas..." -ForegroundColor Cyan
& $python -m unittest discover -s tests
if ($LASTEXITCODE -ne 0) { throw "Las pruebas fallaron; no se genera el instalador." }

Write-Host "2/3 Ejecutable con PyInstaller..." -ForegroundColor Cyan
# Nombre de producto y versión incrustados en el .exe (requisito para firmarlo con SignPath)
& $python installer\version_info.py build\version_info.txt
if ($LASTEXITCODE -ne 0) { throw "No se pudo generar build\version_info.txt." }
& $python -m PyInstaller --noconfirm --clean --onefile --windowed --name Matricula --paths src --version-file build\version_info.txt matricula_launcher.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller falló." }

Write-Host "3/3 Instalador con Inno Setup..." -ForegroundColor Cyan
$iscc = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "No se encontró Inno Setup 6 (ISCC.exe). Descárguelo de https://jrsoftware.org/isdl.php" }
& $iscc "/DAppVersion=$version" "installer\Matricula.iss"
if ($LASTEXITCODE -ne 0) { throw "Inno Setup falló." }

Write-Host "Listo: installer\Output\Matricula-$version-setup.exe" -ForegroundColor Green
