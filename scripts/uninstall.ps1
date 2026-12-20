# Removes everything that install.ps1 created. Your maps and places are only deleted if you agree.
# Usage, from the project folder:
#   powershell -ExecutionPolicy Bypass -File scripts\uninstall.ps1
# Add -DeleteData to delete them without being asked, or -KeepData to keep them.

param(
    [switch]$DeleteData,
    [switch]$KeepData
)

$ErrorActionPreference = "Stop"

$ProjectFolder = Split-Path -Parent $PSScriptRoot
$ShortcutFile = Join-Path ([Environment]::GetFolderPath("Programs")) "Menhir.lnk"

function Assert-AppIsClosed {
    $appFolders = @((Join-Path $ProjectFolder ".venv"), (Join-Path $ProjectFolder "tools"))
    foreach ($process in Get-Process) {
        foreach ($folder in $appFolders) {
            if ($process.Path -and $process.Path.StartsWith("$folder\", "OrdinalIgnoreCase")) {
                throw "Menhir is still open. Close it and run this again."
            }
        }
    }
}

function Remove-ProjectSubfolder([string]$Name) {
    $folder = Join-Path $ProjectFolder $Name
    if (-not (Test-Path -LiteralPath $folder)) { return }
    # Remove-Item fails on the folder links that uv creates. This deletes the links, not their targets.
    & cmd.exe /d /c rmdir /s /q "$folder"
    if (Test-Path -LiteralPath $folder) { throw "Could not delete $folder" }
}

function Confirm-DataDeletion {
    if ($KeepData -or -not (Test-Path -LiteralPath (Join-Path $ProjectFolder "data"))) { return $false }
    if ($DeleteData) { return $true }
    $answer = Read-Host "Also delete your maps and places? This cannot be undone. Type yes to delete"
    return $answer -eq "yes"
}

Assert-AppIsClosed
$shouldDeleteData = Confirm-DataDeletion
if (Test-Path -LiteralPath $ShortcutFile) { Remove-Item -LiteralPath $ShortcutFile }
Remove-ProjectSubfolder ".venv"
Remove-ProjectSubfolder "tools"
if ($shouldDeleteData) { Remove-ProjectSubfolder "data" }
Write-Host "Menhir was uninstalled. You can now delete the folder $ProjectFolder"
if (-not $shouldDeleteData -and (Test-Path -LiteralPath (Join-Path $ProjectFolder "data"))) {
    Write-Host "Your maps and places are still there, in the data folder."
}
