# Deploy sicuro dell'add-on NVDA stellaris con backup preventivo e verifica SHA-256 dinamica
[CmdletBinding()]
param(
    [string]$TargetAddonDir = (Join-Path $env:APPDATA "nvda\addons\stellaris"),
    [string]$BackupRoot = (Join-Path $env:OneDrive "progetti dei frati\accessible games\stellaris-access manager\archivi\backups")
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
$SourceAddonDir = (Resolve-Path -LiteralPath (Join-Path $ProjectRoot "addon")).Path.TrimEnd('\')

if (-not (Test-Path -LiteralPath $SourceAddonDir)) {
    throw "Sorgente add-on non trovato: $SourceAddonDir"
}

Write-Host "1. Verifica compilazione Python preventiva..."
$PyFiles = Get-ChildItem -LiteralPath $SourceAddonDir -Recurse -Filter "*.py" -File
foreach ($f in $PyFiles) {
    & python -B -m py_compile $f.FullName
    if ($LASTEXITCODE -ne 0) {
        throw "Errore di sintassi Python in $($f.FullName)"
    }
}
Write-Host "   OK: $($PyFiles.Count) file .py compilabili senza errori."

$PoCompiler = Join-Path $ProjectRoot "tools\compile_po.py"
if (Test-Path -LiteralPath $PoCompiler) {
    Write-Host "1b. Compilazione cataloghi gettext (.po -> .mo)..."
    & python -B $PoCompiler
    if ($LASTEXITCODE -ne 0) {
        throw "Errore compilazione cataloghi gettext con $PoCompiler"
    }
}

if (Test-Path -LiteralPath $TargetAddonDir) {
    $Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $BackupDest = Join-Path $BackupRoot "stellaris_backup_$Stamp"
    New-Item -ItemType Directory -Path $BackupDest -Force | Out-Null
    Write-Host "2. Backup preventivo dell'add-on esistente in $BackupDest..."
    Get-ChildItem -LiteralPath $TargetAddonDir -Force | Copy-Item -Destination $BackupDest -Recurse -Force
    $BackedUpCount = (Get-ChildItem -LiteralPath $BackupDest -Recurse -File).Count
    if ($BackedUpCount -eq 0) {
        throw "Backup preventivo vuoto in ${BackupDest}: impossibile procedere."
    }
    Write-Host "   OK: backup completato ($BackedUpCount file salvati)."
} else {
    Write-Host "2. Nessun add-on precedente in $TargetAddonDir, creazione cartella."
    New-Item -ItemType Directory -Path $TargetAddonDir -Force | Out-Null
}

Write-Host "3. Pulizia mirata e copia nuova build..."
$TargetAppModules = Join-Path $TargetAddonDir "appModules"
if (Test-Path -LiteralPath $TargetAppModules) {
    foreach ($sub in @("stellaris_core", "stellaris_platform")) {
        $subPath = Join-Path $TargetAppModules $sub
        if (Test-Path -LiteralPath $subPath) {
            Remove-Item -LiteralPath $subPath -Recurse -Force
        }
    }
    $routerPath = Join-Path $TargetAppModules "stellaris.py"
    if (Test-Path -LiteralPath $routerPath) {
        Remove-Item -LiteralPath $routerPath -Force
    }
}

$SourceFiles = Get-ChildItem -LiteralPath $SourceAddonDir -Recurse -File -Force | Where-Object {
    $_.FullName -notmatch '\\__pycache__\\' -and
    $_.Extension -ne '.pyc' -and
    $_.Name -ne '.gitkeep'
}

$TargetDocDir = Join-Path $TargetAddonDir "doc"
if (Test-Path -LiteralPath $TargetDocDir) {
    Remove-Item -LiteralPath $TargetDocDir -Recurse -Force
}

$TargetLocaleDir = Join-Path $TargetAddonDir "locale"
if (Test-Path -LiteralPath $TargetLocaleDir) {
    Remove-Item -LiteralPath $TargetLocaleDir -Recurse -Force
}

foreach ($srcFile in $SourceFiles) {
    $rel = $srcFile.FullName.Substring($SourceAddonDir.Length + 1)
    $dstFile = Join-Path $TargetAddonDir $rel
    $dstParent = Split-Path -Parent $dstFile
    if (-not (Test-Path -LiteralPath $dstParent)) {
        New-Item -ItemType Directory -Path $dstParent -Force | Out-Null
    }
    Copy-Item -LiteralPath $srcFile.FullName -Destination $dstFile -Force
}

Get-ChildItem -LiteralPath $TargetAddonDir -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue |
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

Write-Host "4. Verifica integrita' SHA-256 post-deploy..."
foreach ($srcFile in $SourceFiles) {
    $rel = $srcFile.FullName.Substring($SourceAddonDir.Length + 1)
    $dstFile = Join-Path $TargetAddonDir $rel
    if (-not (Test-Path -LiteralPath $dstFile)) {
        throw "File mancante dopo deploy: $rel"
    }
    $srcHash = (Get-FileHash -LiteralPath $srcFile.FullName -Algorithm SHA256).Hash
    $dstHash = (Get-FileHash -LiteralPath $dstFile -Algorithm SHA256).Hash
    if ($srcHash -ne $dstHash) {
        throw "Mismatch SHA-256 per ${rel}: $srcHash vs $dstHash"
    }
    Write-Host "   SHA256 OK: $rel ($($dstHash.Substring(0, 12)))"
}
Write-Host "Deploy completato con successo ($($SourceFiles.Count) file verificati)."
