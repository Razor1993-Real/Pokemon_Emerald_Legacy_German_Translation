param(
    [ValidateRange(1,32)][int]$Jobs = 12,
    [switch]$GraphicsToolOnly
)
$ErrorActionPreference = 'Stop'
$msys = $env:EMERALD_MSYS2
if (!$msys) { $msys = Join-Path $env:LOCALAPPDATA 'EmeraldLegacyBuild\msys64' }
$bash = Join-Path $msys 'usr\bin\bash.exe'
if (!(Test-Path $bash) -or !(Test-Path "$PSScriptRoot\tools\agbcc\lib\libc.a")) {
    throw 'Lokale Toolchain fehlt. Siehe INSTALL.md und docs/Entwicklung-DE.md.'
}
$oldSystem = $env:MSYSTEM
$oldHere = $env:CHERE_INVOKING
Push-Location $PSScriptRoot
try {
    $env:MSYSTEM = 'UCRT64'
    $env:CHERE_INVOKING = '1'
    if ($GraphicsToolOnly) {
        & $bash -lc 'make -C tools/gbagfx'
        if ($LASTEXITCODE -ne 0) { throw 'gbagfx konnte nicht gebaut werden.' }
        return
    }
    & $bash -lc ('make -j{0} -f make_tools.mk CXX="g++ -include cstdint" && make -j{0}' -f $Jobs)
    if ($LASTEXITCODE -ne 0) { throw "Build fehlgeschlagen (Exitcode $LASTEXITCODE)" }
    Get-FileHash -Algorithm SHA256 -LiteralPath 'pokeemerald.gba'
} finally {
    Pop-Location
    $env:MSYSTEM = $oldSystem
    $env:CHERE_INVOKING = $oldHere
}
