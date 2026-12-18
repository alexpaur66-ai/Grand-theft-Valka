function Get-PragueSmokeOutputDirectory {
    param([string] $Path)

    if ($Path -notmatch '^[A-Za-z]:[\\/]') {
        throw 'Give Smoke an existing absolute local directory with -SmokeOutput.'
    }
    $fullPath = [IO.Path]::GetFullPath($Path)
    $drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($fullPath))
    if ($drive.DriveType -notin @('Fixed', 'Removable', 'Ram')) {
        throw 'Choose a smoke output directory on a local drive.'
    }
    $directory = [IO.DirectoryInfo]::new($fullPath)
    if (-not $directory.Exists) {
        throw 'Create the smoke output directory before running Smoke.'
    }
    for ($parent = $directory; $null -ne $parent; $parent = $parent.Parent) {
        if ($parent.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw 'Choose a smoke output directory with no redirected parent directories.'
        }
    }
    return $directory.FullName
}

function Get-PragueSmokeArtifacts {
    param([string] $Directory, [switch] $CaptureViews)

    $reports = @(Get-ChildItem -LiteralPath $Directory -Filter 'prague-smoke-*-result.json' -File)
    if ($reports.Count -ne 1 -or $reports[0].Name -cnotmatch '^prague-smoke-[0-9a-f]{32}-result\.json$') {
        throw "Expected one new Prague Drive smoke report. See $Directory"
    }
    $report = $reports[0]
    if ($report.Length -eq 0 -or $report.Length -gt 64KB -or
        ($report.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "The smoke report is empty or invalid. See $Directory"
    }
    try {
        $json = Get-Content -LiteralPath $report.FullName -Raw -Encoding UTF8
        if (-not $json.TrimStart().StartsWith('{')) { throw 'Expected a JSON object.' }
        $contents = $json | ConvertFrom-Json
    } catch {
        throw "The smoke report is invalid JSON. See $Directory"
    }
    if ($null -eq $contents -or $contents -is [array]) {
        throw "Expected a smoke result object. See $Directory"
    }
    $status = $contents.PSObject.Properties['status']
    if ($null -eq $status -or $status.Value -isnot [string] -or $status.Value -cne 'pass') {
        throw "The player did not report a passing smoke test. See $Directory"
    }

    $prefix = $report.BaseName.Substring(0, $report.BaseName.Length - '-result'.Length)
    $screenshots = [ordered]@{
        OpeningScreenshot = Join-Path $Directory "$prefix-opening.png"
        DrivingScreenshot = Join-Path $Directory "$prefix-driving.png"
    }
    if ($CaptureViews) {
        $screenshots.AndelScreenshot = Join-Path $Directory "$prefix-andel.png"
        $screenshots.RainSeatScreenshot = Join-Path $Directory "$prefix-rain-seat.png"
        $screenshots.HillDuskScreenshot = Join-Path $Directory "$prefix-hill-dusk.png"
        $screenshots.AndelNightScreenshot = Join-Path $Directory "$prefix-andel-night.png"
    }
    foreach ($screenshot in $screenshots.Values) {
        if (-not (Test-Path -LiteralPath $screenshot -PathType Leaf)) {
            throw "A smoke screenshot is missing. See $Directory"
        }
        $file = Get-Item -LiteralPath $screenshot
        if ($file.Length -le 8 -or ($file.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "A smoke screenshot is empty or invalid. See $Directory"
        }
        $stream = [IO.File]::OpenRead($file.FullName)
        try {
            $signature = [byte[]]::new(8)
            $count = $stream.Read($signature, 0, $signature.Length)
            if ($count -ne $signature.Length -or [BitConverter]::ToString($signature) -ne '89-50-4E-47-0D-0A-1A-0A') {
                throw "A smoke screenshot is not a PNG. See $Directory"
            }
            # Unity's PNG encoder ends with a zero-length IEND chunk.
            # A process that stopped part-way through a screenshot may still
            # have written the PNG signature.
            $end = [byte[]]::new(12)
            if ($stream.Length -ge 45) {
                $null = $stream.Seek(-12, [IO.SeekOrigin]::End)
                $null = $stream.Read($end, 0, $end.Length)
            }
            if ([BitConverter]::ToString($end) -ne '00-00-00-00-49-45-4E-44-AE-42-60-82') {
                throw "A smoke screenshot is incomplete. See $Directory"
            }
        } finally {
            $stream.Dispose()
        }
    }

    $result = [ordered]@{
        OutputDirectory = $Directory
        Report = $report.FullName
    }
    [PSCustomObject]($result + $screenshots)
}

function Invoke-PragueSmokePlayer {
    param([string] $Player, [string] $OutputDirectory, [switch] $CaptureViews, [switch] $OriginalLook)

    # A fresh directory makes even an exit-code-zero launch with no report fail.
    $name = 'Prague Drive smoke ' + [Guid]::NewGuid().ToString('N')
    $run = (New-Item -ItemType Directory -Path (Join-Path $OutputDirectory $name)).FullName
    # Start-Process joins arguments into a command line. The GUID directory
    # always ends with a filename character, so enclosing it in quotes is safe.
    $arguments = @('-nolog', '--prague-smoke', ('"{0}"' -f $run))
    if ($CaptureViews) { $arguments += '--prague-views' }
    # Start in the original light (F7 in the game) for before/after captures.
    if ($OriginalLook) { $arguments += '--prague-look-original' }
    $workingDirectory = [WildcardPattern]::Escape((Split-Path -LiteralPath $Player))
    $process = Start-Process -FilePath $Player -WorkingDirectory $workingDirectory `
        -ArgumentList $arguments -PassThru
    try {
        if (-not $process.WaitForExit(180000)) {
            try { $process.Kill() } catch [InvalidOperationException] {
                if (-not $process.HasExited) { throw }
            }
            throw "The smoke player timed out after 180 seconds. See $run"
        }
        if ($process.ExitCode -ne 0) {
            throw "The smoke player exited with code $($process.ExitCode). See $run"
        }
    } finally {
        $process.Dispose()
    }
    Get-PragueSmokeArtifacts -Directory $run -CaptureViews:$CaptureViews
}
