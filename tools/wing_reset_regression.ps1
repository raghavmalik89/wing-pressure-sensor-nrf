param(
    [Parameter(Mandatory)][string]$Build,
    [Parameter(Mandatory)][string]$Output,
    [ValidateRange(1, 100)][int]$Cycles = 10,
    [string]$SdkPython = 'C:/ncs/toolchains/dcbdc366a1/opt/bin/python.exe',
    [string]$BlePython = (Join-Path $env:TEMP 'wing-ble-verifier/Scripts/python.exe')
)
$ErrorActionPreference = 'Stop'
$destination = [IO.Path]::GetFullPath($Output)
if (Test-Path -LiteralPath $destination) { throw 'Choose a new output directory.' }
New-Item -ItemType Directory -Path $destination | Out-Null
$probe = Join-Path $PSScriptRoot 'holyiot_bench.py'
$central = Join-Path $PSScriptRoot 'wing_ble_verify.py'
$results = foreach ($cycle in 1..$Cycles) {
    $label = 'reset-{0:d2}' -f $cycle
    $trace = Join-Path $destination "$label.txt"
    & $SdkPython -u $probe $Build $trace --readback-only --system-reset --seconds 5
    $rttOk = $LASTEXITCODE -eq 0
    $text = if (Test-Path -LiteralPath $trace) { Get-Content -Raw -LiteralPath $trace } else { '' }
    $reasonOk = $text -match 'identity .* reset=0x00000004'
    $sensorsOk = $text -match 'post READY .*actual_hz=50/100'
    $advertisingOk = $text -match 'BLE advertising WING-73817271'
    $bleOk = $false
    if ($rttOk -and $reasonOk -and $sensorsOk -and $advertisingOk) {
        & $BlePython -u $central (Join-Path $destination $label) --connect-only | Write-Host
        $bleOk = $LASTEXITCODE -eq 0
    }
    [pscustomobject]@{
        cycle = $cycle; utc = [DateTime]::UtcNow.ToString('o'); rtt = $rttOk
        reset_reason = $reasonOk; sensors = $sensorsOk; advertising = $advertisingOk
        verified_gatt = $bleOk
    }
}
$summary = Join-Path $destination 'summary.json'
ConvertTo-Json -InputObject @($results) | Set-Content -LiteralPath $summary -Encoding utf8
$results | Format-Table
if ($results | Where-Object { -not $_.verified_gatt }) { exit 1 }
