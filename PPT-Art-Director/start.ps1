$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
try {
    if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw '没有找到 Python。请安装 Python 3.10 或更新版本，并加入 PATH。' }
    & python -X utf8 scripts/check_environment.py
    if ($LASTEXITCODE -ne 0) { throw '启动检查未通过，请按上面的提示处理后重试。' }
    & python -X utf8 app.py
    if ($LASTEXITCODE -ne 0) { throw '工作台启动或运行失败，请检查终端中的具体错误。' }
} catch { Write-Host $_.Exception.Message -ForegroundColor Red; exit 1 }
