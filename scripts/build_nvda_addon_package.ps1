$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

$root = Split-Path -Parent $PSScriptRoot
$src = Join-Path $root "addon"
$dist = Join-Path $root "dist"
$poCompiler = Join-Path $root "tools\compile_po.py"
if (Test-Path -LiteralPath $poCompiler) {
    & python -B $poCompiler
    if ($LASTEXITCODE -ne 0) {
        throw "Errore compilazione cataloghi gettext con $poCompiler"
    }
}
$manifest = Get-Content -LiteralPath (Join-Path $src "manifest.ini") -Raw
if ($manifest -notmatch '(?m)^\s*version\s*=\s*(\S+)') {
    throw "version non trovata in addon/manifest.ini"
}
$version = $Matches[1]
New-Item -ItemType Directory -Force -Path $dist | Out-Null
$out = Join-Path $dist ("stellaris-" + $version + ".nvda-addon")
if (Test-Path -LiteralPath $out) {
    Remove-Item -LiteralPath $out -Force
}

$srcFull = (Resolve-Path -LiteralPath $src).Path.TrimEnd('\')
$zip = [System.IO.Compression.ZipFile]::Open($out, [System.IO.Compression.ZipArchiveMode]::Create)
try {
    Get-ChildItem -LiteralPath $srcFull -Recurse -File -Force |
        Where-Object {
            $_.Extension -ne ".pyc" -and
            $_.FullName -notmatch '\\__pycache__\\' -and
            $_.Name -ne ".gitkeep"
        } |
        ForEach-Object {
            $rel = $_.FullName.Substring($srcFull.Length + 1).Replace('\', '/')
            [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
                $zip,
                $_.FullName,
                $rel,
                [System.IO.Compression.CompressionLevel]::Optimal
            )
        }
} finally {
    $zip.Dispose()
}

$z = [System.IO.Compression.ZipFile]::OpenRead($out)
$n = $z.Entries.Count
$hasManifest = ($z.Entries | Where-Object { $_.FullName -eq "manifest.ini" }).Count
$bad = ($z.Entries | Where-Object { $_.FullName -match '\\|__pycache__|\.pyc$|\.gitkeep$' }).Count
$z.Dispose()

Write-Output "PACCHETTO=$out FILE=$n MANIFEST=$hasManifest ANOMALIE=$bad"
Write-Output ("SHA256=" + (Get-FileHash -LiteralPath $out -Algorithm SHA256).Hash)
if ($hasManifest -ne 1 -or $bad -ne 0) {
    throw "Verifica archivio fallita: MANIFEST=$hasManifest ANOMALIE=$bad"
}
