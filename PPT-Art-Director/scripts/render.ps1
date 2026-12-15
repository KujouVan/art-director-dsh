$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'powerpoint-lock.ps1')
$mutex = Enter-PadPowerPoint
$presentation = $null
$powerpoint = $null
try {
    $powerpoint = New-Object -ComObject PowerPoint.Application
    $presentation = $powerpoint.Presentations.Open($env:PAD_DECK, -1, 0, 0)
    $ratio = [double]$presentation.PageSetup.SlideWidth / [double]$presentation.PageSetup.SlideHeight
    $width = if ($ratio -ge 1) { 1280 } else { [int][Math]::Round(1280 * $ratio) }
    $height = [int][Math]::Round($width / $ratio)
    if ($env:PAD_SINGLE_SLIDE) {
        $slide = $presentation.Slides.Item([int]$env:PAD_SINGLE_SLIDE)
        try {
            $slide.Export((Join-Path $env:PAD_RENDER '001.png'), 'PNG', $width, $height)
        } finally {
            [void][Runtime.InteropServices.Marshal]::ReleaseComObject($slide)
        }
    } else {
        $presentation.Export($env:PAD_RENDER, 'PNG', $width, $height)
    }
} finally {
    try {
    if ($null -ne $presentation) {
        $presentation.Close()
        [void][Runtime.InteropServices.Marshal]::ReleaseComObject($presentation)
    }
    if ($null -ne $powerpoint) {
        [void][Runtime.InteropServices.Marshal]::ReleaseComObject($powerpoint)
    }
    } finally { $mutex.ReleaseMutex(); $mutex.Dispose() }
}
