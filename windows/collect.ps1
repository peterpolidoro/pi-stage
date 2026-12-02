<#
.SYNOPSIS
  Collect what this Windows PC knows about a PI C-884 motion controller on USB.

.DESCRIPTION
  Read-only. Installs nothing, changes no settings and sends nothing to the
  controller. Writes one text file per topic into OutDir.

  Run it with the controller powered and plugged into this PC. It is also
  meant to be run on any PC that fails to connect, to see why.

  Written on Linux; run and corrected on Windows 11 with Windows PowerShell 5.1
  on 2026-12-02, unelevated. If a section errors on another PC, fix the script
  rather than working around it.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\collect.ps1
#>
[CmdletBinding()]
param(
    [string]$OutDir
)

# Not a parameter default: Windows PowerShell 5.1 started with -File leaves
# $PSScriptRoot empty while the param block is bound.
if (-not $OutDir) { $OutDir = Join-Path $PSScriptRoot 'from-windows\raw' }

$ErrorActionPreference = 'Continue'
$PiVid = 'VID_1A72'          # Physik Instrumente; the C-884 is PID_101C
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

function Save-Section {
    param([string]$Name, [scriptblock]$Block)
    $path = Join-Path $OutDir "$Name.txt"
    try {
        $text = & $Block 2>&1 | Out-String -Width 400
    } catch {
        $text = "ERROR while collecting: $($_.Exception.Message)"
    }
    if ([string]::IsNullOrWhiteSpace($text)) { $text = '(nothing found)' }
    Set-Content -Path $path -Value $text -Encoding UTF8
    Write-Host ('{0,-26} {1,7} chars' -f $Name, $text.Length)
}

function Format-EventGroups {
    # One entry per distinct message, newest first, with how often it occurred. At most 15 entries.
    $groups = @($input) | Group-Object Id, Message | Select-Object -First 15
    foreach ($g in $groups) {
        $latest = $g.Group | Sort-Object TimeCreated -Descending | Select-Object -First 1
        '--- {0} time(s), last on {1:yyyy-MM-dd HH:mm:ss}, id {2}, {3}' -f $g.Count, $latest.TimeCreated, $latest.Id, $latest.ProviderName
        $latest.Message
    }
}

Save-Section '01-system' {
    "Collected: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
    Get-CimInstance Win32_OperatingSystem | Format-List Caption, Version, BuildNumber, OSArchitecture
    Get-CimInstance Win32_ComputerSystem | Format-List Manufacturer, Model
    "PowerShell: $($PSVersionTable.PSVersion)"
    $principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
    "Running elevated: $($principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator))"
    # Memory integrity (HVCI) and Secure Boot decide whether old kernel drivers may load.
    $hvci = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity' -ErrorAction SilentlyContinue
    "Memory integrity (HVCI) Enabled value: $(if ($hvci) { $hvci.Enabled } else { 'key absent' })"
    try {
        $dg = Get-CimInstance -Namespace root\Microsoft\Windows\DeviceGuard -ClassName Win32_DeviceGuard -ErrorAction Stop
        "Security services running: $(@($dg.SecurityServicesRunning) -join ', ') (a 2 in this list means memory integrity is running)"
        "Virtualization-based security status: $($dg.VirtualizationBasedSecurityStatus) (2 means running)"
        "Code integrity policy enforcement status: $($dg.CodeIntegrityPolicyEnforcementStatus)"
    } catch {
        "Win32_DeviceGuard not readable ($($_.Exception.Message))"
    }
    $ci = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\CI\Config' -ErrorAction SilentlyContinue
    "Vulnerable driver blocklist value: $(if ($ci -and $null -ne $ci.VulnerableDriverBlocklistEnable) { $ci.VulnerableDriverBlocklistEnable } else { 'absent' })"
    # Confirm-SecureBootUEFI needs an elevated session; the registry value does not.
    try { "Secure Boot: $(Confirm-SecureBootUEFI)" } catch {
        $sb = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\SecureBoot\State' -ErrorAction SilentlyContinue
        "Secure Boot, from the registry value UEFISecureBootEnabled: $(if ($sb) { $sb.UEFISecureBootEnabled } else { 'key absent' })"
    }
}

Save-Section '02-pi-usb-devices' {
    # Present and remembered devices. "Present" says whether it is plugged in now.
    $devices = Get-PnpDevice | Where-Object { $_.InstanceId -match $PiVid }
    if (-not $devices) { "No $PiVid device is known to this PC, plugged in or remembered." }
    foreach ($d in $devices) {
        "==== $($d.InstanceId)"
        $d | Format-List FriendlyName, Class, Present, Status, Problem, ConfigManagerErrorCode, Manufacturer, Service
        Get-PnpDeviceProperty -InstanceId $d.InstanceId -ErrorAction SilentlyContinue |
            Where-Object { $_.KeyName -match 'Driver|Service|Problem|DevNodeStatus|HardwareIds|CompatibleIds|BusReportedDeviceDesc|InstallDate|LastArrivalDate|LastRemovalDate|Class|Stack|Parent|LocationInfo|LocationPaths' } |
            Format-Table KeyName, Data -AutoSize -Wrap
    }
}

Save-Section '03-pi-signed-driver' {
    Get-CimInstance Win32_PnPSignedDriver | Where-Object { $_.DeviceID -match $PiVid } |
        Format-List DeviceName, DeviceID, DriverProviderName, DriverVersion, DriverDate, InfName, IsSigned, Signer, DeviceClass
}

Save-Section '04-usb-present' {
    # A device whose descriptor could not be read (bad cable or port) shows up here as USB\VID_0000&PID_0002.
    # The stack names the drivers on each device, including filters put there by security software.
    Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like 'USB\VID_*' } | Sort-Object InstanceId |
        Format-Table Status, Class, FriendlyName, InstanceId,
            @{ n = 'Stack'; e = { ((Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName DEVPKEY_Device_Stack -ErrorAction SilentlyContinue).Data) -join ', ' } } -AutoSize
}

Save-Section '05-installed-software' {
    $keys = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
            'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
            'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
    Get-ItemProperty $keys -ErrorAction SilentlyContinue |
        Where-Object { $_.DisplayName -match 'Physik|PIMikro|PI GCS|PI Software|PI USB|PITerminal|PIUpdate|PIPython|LabVIEW|MATLAB|libusb|Zadig' -or $_.Publisher -match 'Physik Instrumente' } |
        Sort-Object DisplayName | Format-Table DisplayName, DisplayVersion, Publisher, InstallDate -AutoSize -Wrap
}

Save-Section '06-pi-registry' {
    # PIPython and PI's programs find the GCS DLL through the GCSTranslator "Path" value.
    foreach ($key in 'HKLM:\SOFTWARE\PI', 'HKLM:\SOFTWARE\PI\GCSTranslator',
                     'HKLM:\SOFTWARE\WOW6432Node\PI', 'HKLM:\SOFTWARE\WOW6432Node\PI\GCSTranslator') {
        if (Test-Path $key) {
            "[$key]"
            Get-ItemProperty $key | Select-Object * -ExcludeProperty PS* | Format-List
            Get-ChildItem $key -ErrorAction SilentlyContinue | ForEach-Object { "  subkey: $($_.PSChildName)" }
        } else {
            "[$key] absent"
        }
    }
}

Save-Section '07-pi-files' {
    $roots = @("$env:ProgramFiles\Physik Instrumente (PI)", "${env:ProgramFiles(x86)}\Physik Instrumente (PI)",
               "$env:ProgramFiles\PI", "${env:ProgramFiles(x86)}\PI", "$env:ProgramData\PI", "$env:PUBLIC\PI")
    foreach ($key in 'HKLM:\SOFTWARE\PI\GCSTranslator', 'HKLM:\SOFTWARE\WOW6432Node\PI\GCSTranslator') {
        $p = (Get-ItemProperty $key -ErrorAction SilentlyContinue).Path
        if ($p) { $roots += $p }
    }
    $roots = $roots | Where-Object { $_ } | Select-Object -Unique
    foreach ($r in $roots) { '{0}  exists: {1}' -f $r, (Test-Path $r) }
    foreach ($r in ($roots | Where-Object { Test-Path $_ })) {
        Get-ChildItem $r -Recurse -ErrorAction SilentlyContinue -Include 'PI_GCS2_DLL*.dll', 'PIMikroMove*.exe', 'PITerminal*.exe', '*.inf', '*.sys' |
            Select-Object FullName, Length, LastWriteTime, @{ n = 'FileVersion'; e = { $_.VersionInfo.FileVersion } } |
            Format-Table -AutoSize -Wrap
    }
}

Save-Section '08-inf-claiming-pi' {
    # Driver packages already staged on this PC that claim PI's USB vendor ID.
    $hits = Select-String -Path "$env:windir\INF\*.inf" -Pattern $PiVid -ErrorAction SilentlyContinue
    if (-not $hits) { "No INF in $env:windir\INF mentions ${PiVid}: no PI USB driver is staged on this PC." }
    $hits | Select-Object -First 200 | ForEach-Object { '{0}:{1}: {2}' -f (Split-Path $_.Path -Leaf), $_.LineNumber, $_.Line.Trim() }
}

Save-Section '09-driver-store' {
    pnputil /enum-drivers
}

Save-Section '10-setupapi-log' {
    # Windows' own record of each attempt to install a driver for the device.
    $log = "$env:windir\INF\setupapi.dev.log"
    if (Test-Path $log) {
        $hits = Select-String -Path $log -Pattern $PiVid -Context 2, 30
        if (-not $hits) { "setupapi.dev.log has no entry for $PiVid." }
        $hits | Select-Object -Last 10
    } else {
        'setupapi.dev.log not found'
    }
}

Save-Section '11-events' {
    # Events about a driver name its service or file, not the USB id, so search for the service too.
    $services = @(Get-PnpDevice | Where-Object { $_.InstanceId -match $PiVid } | ForEach-Object { $_.Service } |
        Where-Object { $_ } | Select-Object -Unique)
    $pattern = (@($PiVid, 'Physik Instrumente') + @($services | ForEach-Object { [regex]::Escape($_) })) -join '|'
    "Searching the last 4000 events of each log for $pattern"
    foreach ($logName in 'Microsoft-Windows-Kernel-PnP/Configuration', 'Microsoft-Windows-DeviceSetupManager/Admin',
                         'Microsoft-Windows-CodeIntegrity/Operational', 'System') {
        "==== $logName"
        try {
            $events = Get-WinEvent -LogName $logName -MaxEvents 4000 -ErrorAction Stop |
                Where-Object { $_.Message -match $pattern } | Select-Object -First 40
            if (-not $events) { '  (no matching events)' }
            $events | Format-List TimeCreated, Id, LevelDisplayName, Message
        } catch {
            "  (not readable: $($_.Exception.Message))"
        }
    }
    # Drivers that Windows refused to load, whatever they are called. A blocked PI driver would be among them.
    # Repeats of one message are counted instead of listed.
    '==== Code integrity: errors and warnings among the last 1000, not filtered by name'
    try {
        Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-CodeIntegrity/Operational'; Level = 2, 3 } -MaxEvents 1000 -ErrorAction Stop |
            Format-EventGroups
    } catch {
        "  (none, or not readable: $($_.Exception.Message))"
    }
    '==== System log: drivers and services that failed to load, among the last 1000 such events, not filtered by name'
    try {
        Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Service Control Manager'; Id = 7000, 7001, 7026 },
                                      @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-Kernel-PnP'; Id = 219 } -MaxEvents 1000 -ErrorAction Stop |
            Format-EventGroups
    } catch {
        "  (none, or not readable: $($_.Exception.Message))"
    }
}

Save-Section '12-python' {
    foreach ($exe in 'py', 'python', 'python3') {
        $cmd = Get-Command $exe -ErrorAction SilentlyContinue
        if ($cmd) { "$exe -> $($cmd.Source)" } else { "$exe not found" }
    }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        'Installed Pythons (py -0p):'
        py -0p
        'Relevant packages in the default Python:'
        py -m pip list 2>&1 | Select-String -Pattern 'pipython|pyusb|libusb|pyserial'
    }
}

Save-Section '13-driver-policy' {
    # Settings that decide where Windows may look for a driver and whether a device may be installed at all.
    foreach ($key in 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DriverSearching',
                     'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\DriverSearching',
                     'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate',
                     'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DeviceInstall') {
        if (Test-Path $key) {
            "[$key]"
            Get-ItemProperty $key | Select-Object * -ExcludeProperty PS* | Format-List
            if ($key -like '*\Policies\*') {
                Get-ChildItem $key -Recurse -ErrorAction SilentlyContinue | ForEach-Object {
                    "[$($_.Name)]"
                    $_ | Get-ItemProperty | Select-Object * -ExcludeProperty PS* | Format-List
                }
            }
        } else {
            "[$key] absent"
        }
    }
}

Save-Section '14-running-programs' {
    # A program that already holds the controller can keep the others out.
    $programs = Get-Process | Where-Object {
        $_.ProcessName -match 'PIMikro|PITerminal|PIUpdate|PIFirmware|PIStages|GCS|LabVIEW|MATLAB|^python|Micro-?Manager|ImageJ|^javaw?$'
    }
    if (-not $programs) { 'No program that usually talks to a PI controller is running.' }
    $programs | Sort-Object ProcessName | Format-Table ProcessName, Id, StartTime, Path -AutoSize -Wrap
}

Write-Host "`nDone. Output is in $OutDir"
