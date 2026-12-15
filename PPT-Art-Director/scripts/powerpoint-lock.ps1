# One lock across this Windows session and all workbench PowerPoint helper processes.
function Enter-PadPowerPoint {
    $mutex = [Threading.Mutex]::new($false, 'Local\PPTArtDirector.PowerPoint')
    try {
        try { $acquired = $mutex.WaitOne(180000) }
        catch [Threading.AbandonedMutexException] { $acquired = $true }
        if (-not $acquired) { throw 'PowerPoint is busy; retry after the current export.' }
        return $mutex
    } catch { $mutex.Dispose(); throw }
}
