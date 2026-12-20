<#
.SYNOPSIS
    Save the HP fan table as a CSV next to this script.
.EXAMPLE
    .\ReadHPCurves.ps1 -ThermalProfile Balanced
.NOTES
    Select the profile in OMEN Gaming Hub first. ThermalProfile only labels
    the export. This script reads the table and leaves the firmware unchanged.
#>
[CmdletBinding()]
param([ValidateSet("Balanced","Performance","Eco","Other")][string]$ThermalProfile="Other")
$ErrorActionPreference = 'Stop'
$board = (Get-CimInstance Win32_BaseBoard | Select-Object -First 1).Product.Trim()
$bios = (Get-CimInstance Win32_BIOS | Select-Object -First 1).SMBIOSBIOSVersion.Trim()
$method = Get-CimInstance -Namespace root/wmi -ClassName hpqBIntM | Where-Object { $_.InstanceName -eq 'ACPI\PNP0C14\0_0' } | Select-Object -First 1
if (!$method) { throw 'HP WMI interface unavailable on this computer.' }
$request = New-CimInstance -Namespace root/wmi -ClassName hpqBDataIn -ClientOnly -Property @{
    Sign = [byte[]](83,69,67,85)
    Command = [uint32]0x20008
    CommandType = [uint32]0x2F
    Size = [uint32]4
    hpqBData = [byte[]](0,0,0,0)
}
$response = Invoke-CimMethod -InputObject $method -MethodName hpqBIOSInt128 -Arguments @{InData=$request}
$out = $response.OutData
if ($null -eq $out -or $out.rwReturnCode -ne 0) { throw 'Could not read the fan table. This BIOS may not expose it.' }
$bytes = $out.Data
$n = [int]$bytes[1]
if ($bytes[0] -ne 2 -or $n -lt 1 -or $n -gt 42 -or $bytes.Length -lt (2+3*$n)) { throw 'Unrecognized table format.' }
$rows = for ($i=0; $i -lt $n; $i++) {
    $offset = 2+3*$i
    [pscustomobject]@{
        board=$board
        bios=$bios
        profile=$ThermalProfile
        temperature_C=[int]$bytes[$offset+2]
        fan1_level=[int]$bytes[$offset]
        fan2_level=[int]$bytes[$offset+1]
    }
}
$file=Join-Path $PSScriptRoot ("HP-{0}-{1}.csv" -f $ThermalProfile,(Get-Date -Format 'yyyyMMdd-HHmmss'))
$rows | Export-Csv -LiteralPath $file -NoTypeInformation -Encoding UTF8 -Delimiter ';' -NoClobber
Write-Output $file
