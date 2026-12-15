<#
.SYNOPSIS
  启动统一双格式（PPTX / HTML）美术工作台：http://127.0.0.1:8765/#new
#>
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:DAD_ROOT = Join-Path $Root 'Deck-Art-Director'
$env:PAD_ROOT = Join-Path $Root 'PPT-Art-Director'
& (Join-Path $Root 'PPT-Art-Director\start.ps1') @args
