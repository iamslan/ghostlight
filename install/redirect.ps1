# Runs as administrator. While installing, the old update address leads to this PC, and only Ghosts on the hotspot may ask it.
param([ValidateSet('on','off')]$Mode, [string]$Program)
$ErrorActionPreference='Stop'
$hosts="$env:windir\System32\drivers\etc\hosts"; $mark='# ghostlight-install'; $rule='Ghostlight installer'
$text=[IO.File]::ReadAllText($hosts)
$clean=($text -split "`r?`n" | Where-Object { $_ -notlike "*$mark" }) -join "`r`n"
if($Mode -eq 'on'){ $clean=$clean.TrimEnd("`r","`n")+"`r`n192.168.137.1`td10u8i6su6clvi.cloudfront.net`t$mark`r`n" }
if($clean -ne $text){ [IO.File]::WriteAllText($hosts,$clean) }
Get-NetFirewallRule -DisplayName $rule -ErrorAction SilentlyContinue | Remove-NetFirewallRule
if($Mode -eq 'on'){ New-NetFirewallRule -DisplayName $rule -Direction Inbound -Action Allow -Protocol TCP -LocalPort 80 -LocalAddress 192.168.137.1 -RemoteAddress 192.168.137.0/24 -Program $Program | Out-Null }
ipconfig /flushdns | Out-Null
