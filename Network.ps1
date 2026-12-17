#Requires -RunAsAdministrator
param([switch]$Remove)
$ErrorActionPreference='Stop'
$name='iPadDesktop-8744'
if(Get-NetFirewallRule -Name $name -ErrorAction SilentlyContinue){Remove-NetFirewallRule -Name $name}
if($Remove){return}
$c=Get-Content "$env:LOCALAPPDATA\iPadDesktop\config.json" -Raw -Encoding utf8 | ConvertFrom-Json
$pc=([ipaddress]$c.ip).ToString()
$ipad=([ipaddress]$c.ipad).ToString()
$private='^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)'
if($pc -notmatch $private -or $ipad -notmatch $private -or $pc -eq $ipad){throw 'Check LAN settings'}
$nic=Get-NetIPAddress -IPAddress $pc -AddressFamily IPv4
$prefix=$nic.PrefixLength
$a=([ipaddress]$pc).GetAddressBytes()
$b=([ipaddress]$ipad).GetAddressBytes()
for($i=0;$i -lt $prefix;$i++){
 $j=[math]::Floor($i/8)
 if((($a[$j] -bxor $b[$j]) -band (128 -shr ($i%8))) -ne 0){throw 'Not the same subnet'}
}
New-NetFirewallRule -Name $name -DisplayName 'ipad desktop HTTPS' -Direction Inbound -Action Allow -Protocol TCP -LocalAddress $pc -RemoteAddress $ipad -LocalPort 8744 -InterfaceAlias $nic.InterfaceAlias -EdgeTraversalPolicy Block
