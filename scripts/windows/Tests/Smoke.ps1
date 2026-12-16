param([Parameter(Mandatory)] [string] $FixtureRoot)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../Smoke.ps1')

$fixtureName = 'And' + [char]0x011b + 'l [smoke fixtures] ' + [Guid]::NewGuid().ToString('N')
$root = (New-Item -ItemType Directory -Path (Join-Path $FixtureRoot $fixtureName)).FullName
$prefix = 'prague-smoke-11223344556677889900aabbccddeeff'
$png = [Convert]::FromBase64String('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a0hkAAAAASUVORK5CYII=')

function New-Fixture {
    param([string] $Name, [string] $Json = '{"status":"pass"}', [switch] $MissingDriving)

    $directory = (New-Item -ItemType Directory -Path (Join-Path $root $Name)).FullName
    [IO.File]::WriteAllText((Join-Path $directory "$prefix-result.json"), $Json)
    [IO.File]::WriteAllBytes((Join-Path $directory "$prefix-opening.png"), $png)
    if (-not $MissingDriving) {
        [IO.File]::WriteAllBytes((Join-Path $directory "$prefix-driving.png"), $png)
    }
    return $directory
}

function ExpectFailure {
    param([string] $Directory, [string] $Expected, [switch] $CaptureViews)

    try {
        $null = Get-PragueSmokeArtifacts -Directory $Directory -CaptureViews:$CaptureViews
    } catch {
        if (-not $_.Exception.Message.Contains($Expected)) { throw }
        return
    }
    throw "Accepted an invalid smoke run. Expected $Expected"
}

$pass = New-Fixture -Name 'passing run'
$result = Get-PragueSmokeArtifacts -Directory $pass
if ($result.OutputDirectory -ne $pass -or $result.Report -ne (Join-Path $pass "$prefix-result.json") -or
    $result.OpeningScreenshot -ne (Join-Path $pass "$prefix-opening.png") -or
    $result.DrivingScreenshot -ne (Join-Path $pass "$prefix-driving.png")) {
    throw 'Smoke artifact paths did not preserve spaces and Unicode.'
}

ExpectFailure -Directory (New-Fixture -Name 'failure' -Json '{"status":"fail"}') -Expected 'passing smoke test'
ExpectFailure -Directory (New-Fixture -Name 'wrong status type' -Json '{"status":["pass"]}') -Expected 'passing smoke test'
ExpectFailure -Directory (New-Fixture -Name 'broken json' -Json '{') -Expected 'invalid JSON'
ExpectFailure -Directory (New-Fixture -Name 'wrapped object' -Json '[{"status":"pass"}]') -Expected 'invalid JSON'
ExpectFailure -Directory (New-Fixture -Name 'missing capture' -MissingDriving) -Expected 'screenshot is missing'

$badImage = New-Fixture -Name 'invalid capture'
[IO.File]::WriteAllText((Join-Path $badImage "$prefix-driving.png"), 'this is not a PNG')
ExpectFailure -Directory $badImage -Expected 'not a PNG'

$partial = New-Fixture -Name 'interrupted capture'
[IO.File]::WriteAllBytes((Join-Path $partial "$prefix-opening.png"), [byte[]]$png[0..48])
ExpectFailure -Directory $partial -Expected 'screenshot is incomplete'

$empty = (New-Item -ItemType Directory -Path (Join-Path $root 'empty run')).FullName
ExpectFailure -Directory $empty -Expected 'one new Prague Drive smoke report'

$duplicate = New-Fixture -Name 'duplicate report'
[IO.File]::WriteAllText((Join-Path $duplicate 'prague-smoke-ffeeddccbbaa00998877665544332211-result.json'), '{"status":"pass"}')
ExpectFailure -Directory $duplicate -Expected 'one new Prague Drive smoke report'

try {
    $null = & (Join-Path $PSScriptRoot '../PragueDrive.ps1') -Action Inspect -CaptureViews
    throw 'Inspect unexpectedly accepted -CaptureViews.'
} catch {
    if (-not $_.Exception.Message.Contains('-CaptureViews requires -Action Smoke')) { throw }
}

# Simulate only the player launch. Exercise the real argument quoting, fresh
# output directory and report reader without an installed player or editor.
$player = Join-Path $root 'Prague Drive.exe'
$launch = @{}
function Start-Process {
    param([string] $FilePath, [string] $WorkingDirectory, [string[]] $ArgumentList, [switch] $PassThru)

    $run = $ArgumentList[2].Trim('"')
    # Start-Process resolves -WorkingDirectory as a wildcard path.
    $resolved = @(Resolve-Path -Path $WorkingDirectory)
    if ($FilePath -ne $player -or $resolved.Count -ne 1 -or $resolved[0].Path -ne $root -or -not $PassThru -or
        [IO.Path]::GetDirectoryName($run) -ne $root -or -not [IO.Directory]::Exists($run)) {
        throw 'Unexpected smoke player or output directory.'
    }
    $launch.Arguments = $ArgumentList
    [IO.File]::WriteAllText((Join-Path $run "$prefix-result.json"), '{"status":"pass"}')
    $images = @('opening', 'driving')
    if ($ArgumentList -ccontains '--prague-views') { $images += @('andel', 'rain-seat', 'hill-dusk', 'andel-night') }
    foreach ($image in $images) {
        [IO.File]::WriteAllBytes((Join-Path $run "$prefix-$image.png"), $png)
    }
    $process = [PSCustomObject]@{ ExitCode = 0 }
    $process | Add-Member -MemberType ScriptMethod -Name WaitForExit -Value { return $true }
    $process | Add-Member -MemberType ScriptMethod -Name Dispose -Value {}
    return $process
}

$standard = Invoke-PragueSmokePlayer -Player $player -OutputDirectory $root
$expected = @('-nolog', '--prague-smoke', ('"{0}"' -f $standard.OutputDirectory))
if (($launch.Arguments -join [char]0) -cne ($expected -join [char]0) -or
    ($standard.PSObject.Properties.Name -join ',') -cne 'OutputDirectory,Report,OpeningScreenshot,DrivingScreenshot') {
    throw 'The default smoke launch or result changed.'
}

$views = Invoke-PragueSmokePlayer -Player $player -OutputDirectory $root -CaptureViews
$run = $views.OutputDirectory
$expected = @('-nolog', '--prague-smoke', ('"{0}"' -f $run), '--prague-views')
if ($run -eq $standard.OutputDirectory -or ($launch.Arguments -join [char]0) -cne ($expected -join [char]0) -or
    $views.OpeningScreenshot -ne (Join-Path $run "$prefix-opening.png") -or
    $views.DrivingScreenshot -ne (Join-Path $run "$prefix-driving.png") -or
    $views.AndelScreenshot -ne (Join-Path $run "$prefix-andel.png") -or
    $views.RainSeatScreenshot -ne (Join-Path $run "$prefix-rain-seat.png") -or
    $views.AndelNightScreenshot -ne (Join-Path $run "$prefix-andel-night.png") -or
    $views.HillDuskScreenshot -ne (Join-Path $run "$prefix-hill-dusk.png")) {
    throw 'Unexpected view capture launch or result.'
}
foreach ($shot in @($views.AndelScreenshot, $views.RainSeatScreenshot, $views.HillDuskScreenshot, $views.AndelNightScreenshot)) {
    # A valid image from a different run cannot fill a missing view.
    $other = [IO.Path]::GetFileName($shot).Replace($prefix, 'prague-smoke-ffeeddccbbaa00998877665544332211')
    [IO.File]::Move($shot, (Join-Path $run $other))
    ExpectFailure -Directory $run -Expected 'screenshot is missing' -CaptureViews
    [IO.File]::WriteAllText($shot, 'this is not a PNG')
    ExpectFailure -Directory $run -Expected 'not a PNG' -CaptureViews
    [IO.File]::WriteAllBytes($shot, [byte[]]$png[0..48])
    ExpectFailure -Directory $run -Expected 'screenshot is incomplete' -CaptureViews
    [IO.File]::WriteAllBytes($shot, $png)
}

Write-Output 'PASS default and optional smoke views, including brackets, spaces and Unicode in output paths.'
