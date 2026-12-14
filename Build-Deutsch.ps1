param([ValidateRange(1,32)][int]$Jobs=12)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    python -B -X utf8 localization/apply_de.py
    if ($LASTEXITCODE) { throw 'Textimport fehlgeschlagen' }
    Copy-Item -LiteralPath Build-Lokal.ps1 -Destination build/de/Build-Lokal.ps1
    & ./build/de/Build-Lokal.ps1 -GraphicsToolOnly
    node localization/title.cjs
    if ($LASTEXITCODE) { throw 'Deutscher Titelbildschirm fehlgeschlagen' }
    node localization/dex.cjs
    if ($LASTEXITCODE) { throw 'Deutsche Pokedex-Grafiken fehlgeschlagen' }
    python -B -X utf8 localization/widths.py
    if ($LASTEXITCODE) { throw 'Textpruefung fehlgeschlagen' }
    & ./build/de/Build-Lokal.ps1 -Jobs $Jobs
    if ($LASTEXITCODE) { throw 'DE-Build fehlgeschlagen' }
    python -B -X utf8 localization/verify_dialogue.py
    if ($LASTEXITCODE) { throw 'ROM-Dialogpruefung fehlgeschlagen' }
    python -B -X utf8 localization/verify_ui.py
    if ($LASTEXITCODE) { throw 'ROM-Menuepruefung fehlgeschlagen' }
    $rom = [IO.File]::ReadAllBytes((Resolve-Path build/de/pokeemerald.gba))
    if ((($rom[160..189] | Measure-Object -Sum).Sum + 25) % 256 -ne 0) { throw 'Headerfehler' }
    Copy-Item -LiteralPath build/de/pokeemerald.gba -Destination Emerald-Legacy-DE-Preview.gba
    Get-FileHash Emerald-Legacy-DE-Preview.gba
} finally {
    Pop-Location
}
