# Windows PowerShell, lettura della tabella HP, nessuna scrittura sul firmware.
[CmdletBinding()]
param([ValidateSet("Bilanciato","Prestazioni","Eco","Altro")][string]$Profilo="Altro")
$ErrorActionPreference = 'Stop'
$board = (Get-CimInstance Win32_BaseBoard | Select-Object -First 1).Product.Trim()
$bios = (Get-CimInstance Win32_BIOS | Select-Object -First 1).SMBIOSBIOSVersion.Trim()
$method = Get-CimInstance -Namespace root/wmi -ClassName hpqBIntM | Where-Object { $_.InstanceName -eq 'ACPI\PNP0C14\0_0' } | Select-Object -First 1
if (!$method) { throw 'Interfaccia HP WMI non disponibile sul sistema fisico.' }
$request = New-CimInstance -Namespace root/wmi -ClassName hpqBDataIn -ClientOnly -Property @{
    Sign = [byte[]](83,69,67,85)
    Command = [uint32]0x20008
    CommandType = [uint32]0x2F
    Size = [uint32]4
    hpqBData = [byte[]](0,0,0,0)
}
$response = Invoke-CimMethod -InputObject $method -MethodName hpqBIOSInt128 -Arguments @{InData=$request}
$out = $response.OutData
if ($null -eq $out -or $out.rwReturnCode -ne 0) { throw 'Lettura della tabella non supportata dal BIOS.' }
$bytes = $out.Data
$n = [int]$bytes[1]
if ($bytes[0] -ne 2 -or $n -lt 1 -or $n -gt 42 -or $bytes.Length -lt (2+3*$n)) { throw 'Formato tabella non riconosciuto.' }
$rows = for ($i=0; $i -lt $n; $i++) {
    $offset = 2+3*$i
    [pscustomobject]@{
        board=$board
        bios=$bios
        profile=$Profilo
        temperature_C=[int]$bytes[$offset+2]
        fan1_level=[int]$bytes[$offset]
        fan2_level=[int]$bytes[$offset+1]
    }
}
$file=Join-Path $PSScriptRoot ("HP-{0}-{1}.csv" -f $Profilo,(Get-Date -Format 'yyyyMMdd-HHmmss'))
$rows | Export-Csv -LiteralPath $file -NoTypeInformation -Encoding UTF8 -Delimiter ';' -NoClobber
Write-Output $file
