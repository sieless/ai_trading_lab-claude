Get-PnpDevice | Where-Object { $_.FriendlyName -match "WWAN|LTE|Mobile|Broadband|XMM|Modem|Cellular|Sierra|Fibocom|Quectel" } | Format-Table Status,Class,FriendlyName,InstanceId -AutoSize

Write-Host "=== ALL NET CLASS DEVICES ===" -ForegroundColor Cyan
Get-PnpDevice | Where-Object { $_.Class -eq "Net" } | Format-Table Status,Class,FriendlyName,InstanceId -AutoSize

Write-Host "=== ALL NETADAPTERS ===" -ForegroundColor Cyan
Get-NetAdapter | Format-Table Name,InterfaceDescription,Status,LinkSpeed -AutoSize

Write-Host "=== CHECK FOR MODERN DEVICES ===" -ForegroundColor Cyan
Get-PnpDevice | Where-Object { $_.Status -ne "OK" } | Format-Table Status,Class,FriendlyName,InstanceId -AutoSize

Write-Host "=== CHECK MODEMS ===" -ForegroundColor Cyan
Get-PnpDevice -Class Modem | Format-Table Status,Class,FriendlyName,InstanceId -AutoSize
