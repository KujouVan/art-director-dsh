<#
.SYNOPSIS
  一键卸载已注册到 ~/.dsh/skills/ 的 Art Director 技能（不删除本仓库源码）
#>
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
& python -X utf8 (Join-Path $Root 'PPT-Art-Director\scripts\install_skill.py') uninstall --target dsh
& python -X utf8 (Join-Path $Root 'Deck-Art-Director\scripts\install_skill.py') uninstall --target dsh
Write-Host '已清理 ~/.dsh/skills/ 下的 ppt-art-director、ppt-master 与 deck-art-director。' -ForegroundColor Green
