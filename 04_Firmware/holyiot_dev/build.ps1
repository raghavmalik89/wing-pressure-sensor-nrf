param(
    [Parameter(Mandatory)][string]$BuildDir,
    [switch]$ProbeOnly,
    [switch]$AdcDiagnostic,
    [switch]$Ble,
    [switch]$BleVerbose,
    [switch]$QuietRtt,
    [switch]$Dcdc,
    [switch]$IdleAudit,
    [switch]$MotionStandby,
    [switch]$MotionProbe,
    [ValidateRange(1,86400)][int]$StandbySeconds = 600,
    [switch]$TwimPm,
    [switch]$Ble2M,
    [switch]$PowerPoll,
    [switch]$FaultTest,
    [string]$Sdk = 'C:\ncs\v3.4.0',
    [string]$Bundle = 'C:\ncs\toolchains\dcbdc366a1'
)
$ErrorActionPreference = 'Stop'
if (([int]$ProbeOnly.IsPresent + [int]$AdcDiagnostic.IsPresent + [int]$Ble.IsPresent) -gt 1) { throw "Select one build profile." }
if (($BleVerbose -or $QuietRtt -or $Dcdc -or $IdleAudit -or $TwimPm -or $Ble2M -or $FaultTest -or $PowerPoll) -and !$Ble) { throw "BleVerbose, QuietRtt, Dcdc, IdleAudit, TwimPm, Ble2M, PowerPoll and FaultTest require Ble." }
if (($MotionStandby -or $MotionProbe) -and (!$Ble -or $FaultTest -or ($MotionStandby -and $MotionProbe))) {
    throw "Select one motion profile with Ble and without FaultTest."
}
if ($BleVerbose -and $QuietRtt) { throw "Select either BleVerbose or QuietRtt." }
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
    if ($Dcdc) {
        Copy-Item "$PSScriptRoot/dcdc.overlay" $source -Force
        $dcdcOverlay = (Join-Path $source "dcdc.overlay").Replace('\', '/')
        $options[2] += ";$dcdcOverlay"
    }
    $motion = $MotionStandby -or $MotionProbe
    $motionConf = if ($motion) { 'y' } else { 'n' }
    if ($motion) {
        Copy-Item "$PSScriptRoot/motion.overlay" $source -Force
        $motionOverlay = (Join-Path $source 'motion.overlay').Replace('\', '/')
        $options[2] += ";$motionOverlay"
    }
    $options += "-DWING_MOTION_PROBE=$MotionProbe", "-DWING_MOTION_STANDBY=$MotionStandby",
        "-DWING_STANDBY_SECONDS=$StandbySeconds", "-DCONFIG_LIS2DW12_TRIGGER_GLOBAL_THREAD=$motionConf",
        "-DCONFIG_LIS2DW12_WAKEUP=$motionConf", "-DCONFIG_POWEROFF=$motionConf", "-DCONFIG_GPIO=$motionConf", "-DCONFIG_REBOOT=$motionConf"
    $idleAuditConf = if ($IdleAudit) { 'y' } else { 'n' }
    $twimPmConf = if ($TwimPm) { 'y' } else { 'n' }
    $options += "-DWING_IDLE_AUDIT=$IdleAudit", "-DCONFIG_THREAD_RUNTIME_STATS=$idleAuditConf"
    $options += "-DCONFIG_PM_DEVICE=$twimPmConf", "-DCONFIG_PM_DEVICE_RUNTIME=$twimPmConf", "-DCONFIG_PM_DEVICE_RUNTIME_DEFAULT_ENABLE=n"
    if ($TwimPm) {
        Copy-Item "$PSScriptRoot/twim_pm.overlay" $source -Force
        $twimPmOverlay = (Join-Path $source 'twim_pm.overlay').Replace('\', '/')
        $options[2] += ";$twimPmOverlay"
    }
    $phy2m = if ($Ble2M) { 'y' } else { 'n' }
    $options += "-DCONFIG_BT_CTLR_PHY_2M=$phy2m", "-DCONFIG_BT_AUTO_PHY_PERIPHERAL_2M=$phy2m"
    $rtt = if ($BleVerbose) { 4096 } else { 1024 }
    $options += "-DEXTRA_CONF_FILE=$extra", "-DWING_VERBOSE_RTT=$BleVerbose", "-DWING_QUIET_RTT=$QuietRtt", "-DCONFIG_SEGGER_RTT_BUFFER_SIZE_UP=$rtt", "-DWING_FAULT_TEST=$FaultTest", "-DWING_POWER_POLL=$PowerPoll"
} else {
    $options += '-DEXTRA_CONF_FILE=', '-DCONFIG_SEGGER_RTT_BUFFER_SIZE_UP=4096'
}
Push-Location $Sdk
try {
    & "$Bundle\opt\bin\python.exe" -m west build --no-sysbuild -b holyiot_yj16013 -d $build $source -- @options
    if ($LASTEXITCODE -ne 0) { throw "west build failed ($LASTEXITCODE)" }
} finally {
    Pop-Location
}
