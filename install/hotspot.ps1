# Opens a Windows mobile hotspot, or puts the owner's own hotspot settings back. Needs Windows PowerShell 5.1, no administrator.
#   hotspot.ps1 start NAME   (the password comes on standard input)      hotspot.ps1 status      hotspot.ps1 restore
param([ValidateSet('start','status','restore')]$Mode, [string]$Name)
$ErrorActionPreference='Stop'
$save=Join-Path (Split-Path $MyInvocation.MyCommand.Path) 'original-hotspot.xml'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Networking.Connectivity.NetworkInformation,Windows.Networking.Connectivity,ContentType=WindowsRuntime]
[void][Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager,Windows.Networking.NetworkOperators,ContentType=WindowsRuntime]
[void][Windows.Networking.NetworkOperators.NetworkOperatorTetheringOperationResult,Windows.Networking.NetworkOperators,ContentType=WindowsRuntime]
$T=[Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager]
$ext=[System.WindowsRuntimeSystemExtensions].GetMethods()|?{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1}
$act=$ext|?{!$_.IsGenericMethod}|select -First 1
$op=$ext|?{$_.IsGenericMethod -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'}|select -First 1
function Wait-Act($a){ $t=$act.Invoke($null,@($a)); if(!$t.Wait(20000)){throw 'Windows did not answer'} }
function Wait-Op($a){ $t=$op.MakeGenericMethod([Windows.Networking.NetworkOperators.NetworkOperatorTetheringOperationResult]).Invoke($null,@($a)); if(!$t.Wait(25000)){throw 'Windows did not answer'}; $t.Result }
$p=[Windows.Networking.Connectivity.NetworkInformation]::GetInternetConnectionProfile()
if(!$p){throw 'Windows only opens a hotspot while this PC is connected to a network'}
$m=$T::CreateFromConnectionProfile($p)
$c=$m.GetCurrentAccessPointConfiguration()
if($Mode -eq 'start'){
  if(!(Test-Path $save)){
    $to=$null; try{$to=$T::IsNoConnectionsTimeoutEnabled()}catch{}
    [pscustomobject]@{Ssid=$c.Ssid;Pass=(ConvertTo-SecureString $c.Passphrase -AsPlainText -Force);Band=[int]$c.Band;Auth=$(try{[int]$c.AuthenticationKind}catch{$null});Timeout=$to;On=("$($m.TetheringOperationalState)" -eq 'On')}|Export-Clixml $save
  }
  if("$($m.TetheringOperationalState)" -ne 'Off'){ [void](Wait-Op ($m.StopTetheringAsync())) }
  $c.Ssid=$Name; $c.Passphrase=[Console]::In.ReadLine()
  $c.Band=[Windows.Networking.NetworkOperators.TetheringWiFiBand]::TwoPointFourGigahertz      # the Ghost has no 5 GHz
  try{$c.AuthenticationKind=[Windows.Networking.NetworkOperators.TetheringWiFiAuthenticationKind]::Wpa2}catch{}
  Wait-Act ($m.ConfigureAccessPointAsync($c))
  try{Wait-Act ($T::DisableNoConnectionsTimeoutAsync())}catch{}
  $r=Wait-Op ($m.StartTetheringAsync()); if("$($r.Status)" -ne 'Success'){throw "Windows could not open the hotspot: $($r.Status) $($r.AdditionalErrorMessage)"}
}
if($Mode -eq 'restore' -and (Test-Path $save)){
  $o=Import-Clixml $save
  if("$($m.TetheringOperationalState)" -ne 'Off'){ [void](Wait-Op ($m.StopTetheringAsync())) }
  $c.Ssid=$o.Ssid; $c.Passphrase=[Net.NetworkCredential]::new('',$o.Pass).Password
  $c.Band=[Windows.Networking.NetworkOperators.TetheringWiFiBand]$o.Band
  if($null -ne $o.Auth){$c.AuthenticationKind=[Windows.Networking.NetworkOperators.TetheringWiFiAuthenticationKind]$o.Auth}
  Wait-Act ($m.ConfigureAccessPointAsync($c))
  if($o.Timeout){Wait-Act ($T::EnableNoConnectionsTimeoutAsync())}
  if($o.On){ [void](Wait-Op ($m.StartTetheringAsync())) }
  Remove-Item $save
}
"state=$($m.TetheringOperationalState) clients=$($m.ClientCount)"
