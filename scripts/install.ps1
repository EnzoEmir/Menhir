# Installs Menhir inside its own folder and adds a Start Menu shortcut. No administrator needed.
# Usage, from the project folder:
#   powershell -ExecutionPolicy Bypass -File scripts\install.ps1

$ErrorActionPreference = "Stop"
# The progress bar of Windows PowerShell makes downloads many times slower.
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$UvVersion = "0.14.0"
$UvUrl = "https://github.com/astral-sh/uv/releases/download/$UvVersion/uv-x86_64-pc-windows-msvc.zip"
$UvSha256 = "4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f"

$ProjectFolder = Split-Path -Parent $PSScriptRoot
$ToolsFolder = Join-Path $ProjectFolder "tools"
$UvFolder = Join-Path $ToolsFolder "uv-$UvVersion"
$UvProgram = Join-Path $UvFolder "uv.exe"
$ShortcutFile = Join-Path ([Environment]::GetFolderPath("Programs")) "Menhir.lnk"

function Install-Uv {
    if (Test-Path -LiteralPath $UvProgram) { return }
    Write-Host "Downloading the installation tool (uv)..."
    New-Item -ItemType Directory -Force -Path $ToolsFolder | Out-Null
    $archiveFile = Join-Path $ToolsFolder "uv.zip"
    try {
        Invoke-WebRequest -UseBasicParsing -Uri $UvUrl -OutFile $archiveFile
        $actualSha256 = (Get-FileHash -LiteralPath $archiveFile -Algorithm SHA256).Hash
        if ($actualSha256 -ne $UvSha256) {
            throw "The downloaded file is not the expected one. Nothing was installed."
        }
        Expand-Archive -LiteralPath $archiveFile -DestinationPath $UvFolder -Force
    }
    finally {
        Remove-Item -LiteralPath $archiveFile -Force -ErrorAction SilentlyContinue
    }
}

function Install-App {
    Write-Host "Installing Python and the app libraries..."
    $env:UV_PYTHON_INSTALL_DIR = Join-Path $ToolsFolder "python"
    $env:UV_PYTHON_INSTALL_BIN = "0"
    $env:UV_PYTHON_INSTALL_REGISTRY = "0"
    # --inexact keeps the development tools of people who also work on the code.
    & $UvProgram sync --project $ProjectFolder --directory $ProjectFolder --managed-python --locked --no-dev --inexact
    if ($LASTEXITCODE -ne 0) { throw "The app libraries could not be installed." }
}

function Add-StartMenuShortcut {
    $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($ShortcutFile)
    $shortcut.TargetPath = Join-Path $ProjectFolder ".venv\Scripts\menhir.exe"
    $shortcut.WorkingDirectory = $ProjectFolder
    $shortcut.IconLocation = Join-Path $ProjectFolder "src\menhir\web\static\icons\menhir.ico"
    $shortcut.Description = "Personal offline city maps"
    $shortcut.Save()
}

Install-Uv
Install-App
Add-StartMenuShortcut
Write-Host "Menhir is installed. Open it from the Start Menu."
