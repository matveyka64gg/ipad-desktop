$path=Join-Path $PSScriptRoot 'server.py'
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | Where-Object { $_.CommandLine -and $_.CommandLine.EndsWith('"'+$path+'"') -or $_.CommandLine -and $_.CommandLine.EndsWith(' '+$path) } | ForEach-Object {Stop-Process -Id $_.ProcessId -ErrorAction SilentlyContinue}
