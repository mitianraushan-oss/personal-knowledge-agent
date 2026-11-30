<#
.SYNOPSIS
  Stops the locally running Personal Knowledge Agent (API :8100, UI :3100).
#>
param([int]$ApiPort = 8100, [int]$UiPort = 3100)

foreach ($port in $ApiPort, $UiPort) {
    $owners = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique
    if (-not $owners) { Write-Host "Nothing running on port $port"; continue }
    foreach ($id in $owners) {
        Stop-Process -Id $id -Force
        Write-Host "Stopped process $id on port $port"
    }
}
