param(
    [Parameter(Mandatory)][string]$BuildDir,
    [switch]$ProbeOnly,
    [switch]$AdcDiagnostic,
    [switch]$Ble,
    [switch]$BleVerbose,
    [string]$Sdk = 'C:\ncs\v3.4.0',
    [string]$Bundle = 'C:\ncs\toolchains\dcbdc366a1'
)
$ErrorActionPreference = 'Stop'
if (([int]$ProbeOnly.IsPresent + [int]$AdcDiagnostic.IsPresent + [int]$Ble.IsPresent) -gt 1) { throw "Select one build profile." }
if ($BleVerbose -and !$Ble) { throw "BleVerbose requires Ble." }
$settings = Get-Content -Raw -LiteralPath "$Bundle\environment.json" | ConvertFrom-Json
foreach ($item in $settings.env_vars) {
    $value = if ($item.type -eq 'string') { $item.value } else {
        ($item.values | ForEach-Object { Join-Path $Bundle $_ }) -join ';'
    }
    if ($item.existing_value_treatment -eq 'prepend_to') {
        $value += ';' + [Environment]::GetEnvironmentVariable($item.key, 'Process')
    }
    [Environment]::SetEnvironmentVariable($item.key, $value, 'Process')
}
$env:ZEPHYR_BASE = Join-Path $Sdk 'zephyr'
$build = [IO.Path]::GetFullPath($BuildDir)
# The SDK Kconfig step splits board paths at spaces. Stage only build inputs.
$source = Join-Path "$build-src" 'holyiot_dev'
New-Item -ItemType Directory -Force -Path $source | Out-Null
foreach ($name in 'boards','src','prj.conf','CMakeLists.txt') {
    Copy-Item (Join-Path $PSScriptRoot $name) $source -Recurse -Force
}
if (!$ProbeOnly) {
    Copy-Item "$PSScriptRoot/sensors.overlay" $source -Force
    Copy-Item "$PSScriptRoot/../common" "$build-src" -Recurse -Force
}

[string[]]$options = if ($ProbeOnly) { @('-DCONFIG_SENSOR=n','-DCONFIG_ADC=n','-DDTC_OVERLAY_FILE=') } else {
    $overlay = (Join-Path $source 'sensors.overlay').Replace('\', '/')
    $adc = 'n'
    if ($AdcDiagnostic) {
        Copy-Item "$PSScriptRoot/adc_vdd.overlay" $source -Force
        $overlay += ';' + (Join-Path $source 'adc_vdd.overlay').Replace('\', '/')
        $adc = 'y'
    }
    @('-DCONFIG_SENSOR=y', "-DCONFIG_ADC=$adc", "-DDTC_OVERLAY_FILE=$overlay")
}
if ($Ble) {
    Copy-Item "$PSScriptRoot/ble.conf","$PSScriptRoot/ble.overlay" $source -Force
    Copy-Item "$PSScriptRoot/../../shared_protocol" "$build-src" -Recurse -Force
    $extra = (Join-Path $source 'ble.conf').Replace('\', '/')
    $bleOverlay = (Join-Path $source 'ble.overlay').Replace('\', '/')
    $options[2] += ";$bleOverlay"
    $options += "-DEXTRA_CONF_FILE=$extra", "-DWING_VERBOSE_RTT=$BleVerbose"
} else {
    $options += '-DEXTRA_CONF_FILE='
}
Push-Location $Sdk
try {
    & "$Bundle\opt\bin\python.exe" -m west build --no-sysbuild -b holyiot_yj16013 -d $build $source -- @options
    if ($LASTEXITCODE -ne 0) { throw "west build failed ($LASTEXITCODE)" }
} finally {
    Pop-Location
}
