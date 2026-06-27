@echo off
setlocal

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ports = @(3000, 8000); " ^
  "foreach ($port in $ports) { " ^
  "  try { " ^
  "    $pids = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction Stop | Select-Object -ExpandProperty OwningProcess -Unique; " ^
  "    foreach ($pid in $pids) { Stop-Process -Id $pid -Force -ErrorAction SilentlyContinue; Write-Host ('Stopped process ' + $pid + ' on port ' + $port) } " ^
  "  } catch { " ^
  "    Write-Host ('No process listening on port ' + $port); " ^
  "  } " ^
  "}"

echo.
echo Demo services have been stopped.
pause
