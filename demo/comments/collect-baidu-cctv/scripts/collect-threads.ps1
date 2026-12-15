param([string]$Manifest)
$env:BSK_AUTO_START='0'
$scope='collect-baidu-cctv'
$items = Get-Content -Raw -Encoding utf8 $Manifest | ConvertFrom-Json
$ex = Get-Content -Raw -Encoding utf8 (Join-Path $PSScriptRoot 'eval-extract-thread.js')
foreach($it in $items){
  $tag = $it.tid + '-p' + $it.pn
  $j = bsk sync --scope $scope --json 2>$null | ConvertFrom-Json
  $nav = bsk navigate --scope $scope --observation $j.observation_id $it.url 2>&1 | Out-String
  Start-Sleep -Milliseconds 5200
  $j2 = bsk sync --scope $scope --json 2>$null | ConvertFrom-Json
  $o = bsk evaluate --scope $scope --observation $j2.observation_id $ex 2>$null | Out-String
  $outFile = Join-Path (Join-Path $PSScriptRoot '..') ('evidence\comments-' + $tag + '.json')
  $o | Out-File -Encoding utf8 $outFile
  $s=$o.IndexOf('{'); $e=$o.LastIndexOf('}')
  if($s -ge 0 -and $e -gt $s){
    try { $r = $o.Substring($s,$e-$s+1) | ConvertFrom-Json; Write-Output ('DONE ' + $tag + ' count=' + $r.count + ' title=' + $r.title + ' url=' + $r.url) } catch { Write-Output ('DONE ' + $tag + ' PARSE-ERR ' + $_.Exception.Message) }
  } else { Write-Output ('DONE ' + $tag + ' NO-JSON nav=' + ($nav -split "`n" | Select-Object -Last 1)) }
  Start-Sleep -Milliseconds 1200
}