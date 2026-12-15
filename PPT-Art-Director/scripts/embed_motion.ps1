$ErrorActionPreference = 'Stop'
$m = Get-Content -LiteralPath $env:PAD_MOTION_MANIFEST -Raw -Encoding UTF8 | ConvertFrom-Json
. (Join-Path $PSScriptRoot 'powerpoint-lock.ps1')
$mutex = Enter-PadPowerPoint
$ppt = $null
$deck = $null
function ContainsText($shape) {
    if ($shape.Type -eq 6) {
        foreach ($child in $shape.GroupItems) {if (ContainsText $child) {return $true}}
        return $false
    }
    return ($shape.HasTextFrame -ne 0 -and $shape.TextFrame.HasText -ne 0)
}
try {
    $ppt = New-Object -ComObject PowerPoint.Application
    $deck = $ppt.Presentations.Open($m.source, -1, 0, 0)
    foreach ($page in $m.native_pages) {
        $slide=$deck.Slides.Item([int]$page)
        $seq=$slide.TimeLine.MainSequence
        $entered=@{}
        foreach ($effect in $seq) {if ($effect.Exit -eq 0) {$entered[$effect.Shape.Id]=$true}}
        $foreground=@()
        foreach ($shape in $slide.Shapes) {
            if ($shape.Name -match '^(PAD_BG_|PAD_DECOR_)') {continue}
            $text=ContainsText $shape
            $full=($shape.Width -ge $deck.PageSetup.SlideWidth*0.98 -and $shape.Height -ge $deck.PageSetup.SlideHeight*0.98)
            if (!$text -and ($full -or $shape.Type -notin @(6,11,13))) {continue}
            $foreground+=$shape
            if (!$entered.ContainsKey($shape.Id)) {
                $effect=$seq.AddEffect($shape,10,0,3)
                $effect.Timing.Duration=0.4
            }
        }
        $trigger=1
        foreach ($shape in $foreground) {
            $effect=$seq.AddEffect($shape,10,0,$trigger)
            $effect.Exit=-1
            $effect.Timing.Duration=0.45
            $trigger=2
        }
    }
    foreach ($v in $m.videos) {
        $slide = $deck.Slides.Item([int]$v.page)
        $ratio = [double]$v.width / [double]$v.height
        $width = [double]$deck.PageSetup.SlideWidth
        $height = $width / $ratio
        if ($height -lt $deck.PageSetup.SlideHeight) {$height=[double]$deck.PageSetup.SlideHeight; $width=$height*$ratio}
        $left=($deck.PageSetup.SlideWidth-$width)/2
        $top=($deck.PageSetup.SlideHeight-$height)/2
        $media = $slide.Shapes.AddMediaObject2($v.file, 0, -1, $left, $top, $width, $height)
        $media.Name = 'PAD_Entrance_Video'
        $media.AnimationSettings.PlaySettings.PlayOnEntry = -1
        $media.AnimationSettings.PlaySettings.LoopUntilStopped = 0
        $media.AnimationSettings.PlaySettings.HideWhileNotPlaying = 0
        # Media is opaque; keep original editable text and text groups above it.
        foreach ($shape in @($slide.Shapes)) {
            if ($shape.Id -ne $media.Id -and (ContainsText $shape)) {
                $shape.ZOrder(0)
            }
        }
    }
    $deck.SaveAs($m.output,24)
    $deck.Close(); $deck=$null
    $deck=$ppt.Presentations.Open($m.output,-1,0,0)
    $rows=@()
    foreach ($slide in $deck.Slides) {
        foreach ($shape in $slide.Shapes) {
            if ($shape.Name -eq 'PAD_Entrance_Video') {
                $rows += @{page=$slide.SlideIndex;play_on_entry=$shape.AnimationSettings.PlaySettings.PlayOnEntry;loop=$shape.AnimationSettings.PlaySettings.LoopUntilStopped;length_ms=$shape.MediaFormat.Length}
                if ($shape.AnimationSettings.PlaySettings.PlayOnEntry -ne -1 -or $shape.AnimationSettings.PlaySettings.LoopUntilStopped -ne 0) {throw 'Playback properties not retained'}
            }
        }
    }
    @{reopened=$true;pages=$deck.Slides.Count;videos=$rows} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $m.report -Encoding UTF8
} finally {
    try {
    if ($null -ne $deck) {$deck.Close();[void][Runtime.InteropServices.Marshal]::ReleaseComObject($deck)}
    if ($null -ne $ppt) {[void][Runtime.InteropServices.Marshal]::ReleaseComObject($ppt)}
    } finally { $mutex.ReleaseMutex(); $mutex.Dispose() }
}
