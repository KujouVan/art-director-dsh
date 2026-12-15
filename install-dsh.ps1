<#
.SYNOPSIS
  Art Director Suite — DeepSeek Harness (DSH) Windows 一键安装脚本
.DESCRIPTION
  1. 检查本机 Python、Node.js、Edge、PowerPoint 与 FFmpeg 状态；
  2. 安装 Python 依赖（PPT-Art-Director/requirements.txt）；
  3. 自动将 ppt-art-director、ppt-master、deck-art-director 注册到 ~/.dsh/skills/（自动写入当前解压绝对路径）；
  4. 运行双仓库 DSH 体检并提示启动统一网页工作台。
#>
param(
    [switch]$SkipPip,
    [switch]$SkipEnvCheck
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$PadRoot = Join-Path $Root 'PPT-Art-Director'
$DadRoot = Join-Path $Root 'Deck-Art-Director'

Write-Host '==================================================' -ForegroundColor Cyan
Write-Host '  Art Director Suite · DeepSeek Harness 一键安装  ' -ForegroundColor Cyan
Write-Host '==================================================' -ForegroundColor Cyan
Write-Host "仓库路径: $Root"

# 1. 基础环境检测
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) {
    Write-Error '未检测到 python，请先安装 Python 3.10+ 并勾选加入 PATH。'
    exit 1
}
$pyVer = (& python --version 2>&1) -join ' '
Write-Host "[OK] Python: $pyVer" -ForegroundColor Green

$node = Get-Command node -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $node) {
    throw '未检测到 Node.js。请安装 Node.js 22+，加入 PATH 后重新运行安装脚本。'
}
$nodeVer = (& $node.Source --version) -join ' '
if ($LASTEXITCODE -ne 0 -or $nodeVer -notmatch '^v(\d+)\.') {
    throw "无法识别 Node.js 版本（$nodeVer）。请检查 PATH 后重试。"
}
if ([int]($Matches[1]) -lt 22) {
    throw "当前 Node.js 为 $nodeVer；请升级到 Node.js 22+ 后重新运行安装脚本。"
}
& $node.Source --eval 'process.exit(typeof WebSocket === typeof Function ? 0 : 1)'
if ($LASTEXITCODE -ne 0) {
    throw '当前 Node.js 未启用全局 WebSocket，无法运行 Edge 验收。请检查 Node.js 安装及 NODE_OPTIONS 后重试。'
}
Write-Host "[OK] Node.js: $nodeVer（版本及 WebSocket 检查通过）" -ForegroundColor Green

$ffmpeg = Get-Command ffmpeg -ErrorAction SilentlyContinue
if ($ffmpeg) {
    Write-Host '[OK] FFmpeg: 已就绪（视频/GIF 参考采样可用）' -ForegroundColor Green
} else {
    Write-Host '[提示] 未检测到 FFmpeg（如需分析视频/GIF 参考，可运行: winget install Gyan.FFmpeg）' -ForegroundColor Yellow
}

$hasPpt = $false
try {
    $null = Get-ItemProperty -Path 'Registry::HKEY_CLASSES_ROOT\PowerPoint.Application\CLSID' -ErrorAction Stop
    $hasPpt = $true
} catch {}
if ($hasPpt) {
    Write-Host '[OK] Microsoft PowerPoint 桌面版: 已就绪（PPTX 实渲染可用）' -ForegroundColor Green
} else {
    Write-Host '[提示] 未检测到 Microsoft PowerPoint 桌面版（仅影响 PPTX 实渲染；HTML 离线演示不受影响）' -ForegroundColor Yellow
}

# 2. 安装 Python 依赖
if (-not $SkipPip) {
    Write-Host "`n[步骤 1/3] 安装 Python 依赖..." -ForegroundColor Cyan
    & python -m pip install -r (Join-Path $PadRoot 'requirements.txt')
    if ($LASTEXITCODE -ne 0) {
        Write-Error 'Python 依赖安装失败，请检查网络或手动执行: python -m pip install -r PPT-Art-Director\requirements.txt'
        exit $LASTEXITCODE
    }
}

# 3. 安装三大 Skill 到 ~/.dsh/skills/
Write-Host "`n[步骤 2/3] 注册 DeepSeek Harness 技能到 ~/.dsh/skills/ ..." -ForegroundColor Cyan
& python -X utf8 (Join-Path $PadRoot 'scripts\install_skill.py') upgrade --target dsh
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& python -X utf8 (Join-Path $DadRoot 'scripts\install_skill.py') upgrade --target dsh
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# 4. 体检
Write-Host "`n[步骤 3/3] 运行安装体检..." -ForegroundColor Cyan
$padDocArgs = @('-X', 'utf8', (Join-Path $PadRoot 'scripts\install_skill.py'), 'doctor', '--target', 'dsh')
if ($SkipEnvCheck -or (-not $hasPpt)) { $padDocArgs += '--skip-env' }
& python @padDocArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& python -X utf8 (Join-Path $DadRoot 'scripts\install_skill.py') doctor --target dsh
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`n==================================================" -ForegroundColor Green
Write-Host '  安装完成！已注册到 ~/.dsh/skills/ ：' -ForegroundColor Green
Write-Host '   - ppt-art-director（PPT 美术重设计与原生动画）' -ForegroundColor Green
Write-Host '   - ppt-master（内置开源 PPTX 构建引擎）' -ForegroundColor Green
Write-Host '   - deck-art-director（HTML 离线点击演示与 GSAP 动效）' -ForegroundColor Green
Write-Host '==================================================' -ForegroundColor Green
Write-Host "下一步："
Write-Host "  1. 运行 .\start.ps1 打开统一美术工作台 http://127.0.0.1:8765/#new"
Write-Host "  2. 打开 DeepSeek Harness（dsh），直接让它使用 deck-art-director 或 ppt-art-director 即可！"
