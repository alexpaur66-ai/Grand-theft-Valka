param([Parameter(Mandatory)] [string] $FixtureRoot)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../Smoke.ps1')

$fixtureName = 'And' + [char]0x011b + 'l smoke fixtures ' + [Guid]::NewGuid().ToString('N')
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
    param([string] $Directory, [string] $Expected)

    try {
        $null = Get-PragueSmokeArtifacts -Directory $Directory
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

Write-Output 'PASS smoke evidence checks, including spaces and Unicode in output paths.'
