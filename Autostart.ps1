param([switch]$Remove)
$path=Join-Path ([Environment]::GetFolderPath('Startup')) 'ipad desktop.lnk'
if ($Remove) { Remove-Item -LiteralPath $path -ErrorAction SilentlyContinue;return }
$shortcut=(New-Object -ComObject WScript.Shell).CreateShortcut($path)
$shortcut.TargetPath="$env:LOCALAPPDATA\iPadDesktop\env\Scripts\pythonw.exe"
if(Test-Path "$PSScriptRoot\runtime\pythonw.exe"){$shortcut.TargetPath="$PSScriptRoot\runtime\pythonw.exe"}
$shortcut.Arguments='"'+(Join-Path $PSScriptRoot 'launch.py')+'" server'
$shortcut.WorkingDirectory=$PSScriptRoot
$shortcut.Save()

