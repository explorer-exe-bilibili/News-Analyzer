param([int]$Rate=-1)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $MyInvocation.MyCommand.Path
$data=Get-Content -LiteralPath (Join-Path $root 'script.json') -Raw -Encoding UTF8 | ConvertFrom-Json
Add-Type -AssemblyName System.Speech
$s=New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.SelectVoice('Microsoft Kangkang')
$s.Rate=$Rate
$s.Volume=100
foreach($sec in $data.sections){
  $dir=Join-Path $root ('audio\' + $sec.id)
  if(Test-Path $dir){ Remove-Item $dir -Recurse -Force }
  New-Item -ItemType Directory -Path $dir -Force | Out-Null
  $i=0
  foreach($c in $sec.chunks){
    $i++
    $text=$c.d; if($c.PSObject.Properties.Name -contains 's' -and $c.s){ $text=$c.s }
    $path=Join-Path $dir ('{0:d2}.wav' -f $i)
    $s.SetOutputToWaveFile($path)
    $s.Speak($text)
    $s.SetOutputToNull()
    Write-Output ($sec.id + ' ' + $i + ' ' + $path)
  }
}
$s.Dispose()