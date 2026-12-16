# Inspect by default. Prepare opens interactive installers on the Windows PC.
[CmdletBinding()]
param(
    [ValidateSet('Inspect', 'Prepare', 'Open', 'Check', 'Build', 'Play', 'Smoke')]
    [string] $Action = 'Inspect',
    [string] $EditorPath = '',
    [string] $HubPath = '',
    [string] $SmokeOutput = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$repository = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$project = Join-Path $repository 'unity'
$versionFile = Join-Path $project 'ProjectSettings/ProjectVersion.txt'
$version = '6000.3.30f1'
if (Test-Path -LiteralPath $versionFile -PathType Leaf) {
    $match = Select-String -LiteralPath $versionFile -Pattern '^m_EditorVersion:\s*(\d+\.\d+\.\d+f\d+)\s*$'
    if (-not $match) { throw 'Unity editor version missing in ProjectVersion.txt.' }
    $version = $match.Matches[0].Groups[1].Value
}
$player = Join-Path $project 'Builds/Windows/Prague Drive.exe'
$onWindows = [Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT
$hasGit = $null -ne (Get-Command git.exe -CommandType Application -ErrorAction SilentlyContinue)
if ($onWindows) {
    if (-not $HubPath) { $HubPath = Join-Path $env:ProgramFiles 'Unity Hub/Unity Hub.exe' }
    if (-not $EditorPath) { $EditorPath = Join-Path $env:ProgramFiles "Unity/Hub/Editor/$version/Editor/Unity.exe" }
}
$hasHub = $HubPath -and (Test-Path -LiteralPath $HubPath -PathType Leaf)
$hasEditor = $EditorPath -and (Test-Path -LiteralPath $EditorPath -PathType Leaf)
$required = @(
    'ProjectSettings/ProjectVersion.txt',
    'Packages/manifest.json',
    'Assets/Scenes/Prague.unity',
    'Assets/Settings/PragueURP.asset',
    'Assets/Settings/PragueRenderer.asset',
    'Assets/Editor/DesktopBuild.cs',
    'Assets/PragueDrive/Runtime/PragueGame.cs',
    'Assets/PragueDrive/Runtime/PragueSmokeChecks.cs',
    'Assets/PragueDrive/Runtime/PragueSmokeRun.cs',
    'Assets/PragueDrive/Resources/Smichov/Ground.bytes',
    'Assets/PragueDrive/Resources/Smichov/Street.bytes',
    'Assets/PragueDrive/Resources/Smichov/Details.bytes',
    'Assets/PragueDrive/Resources/Smichov/Route.csv',
    'Assets/PragueDrive/Resources/Smichov/Houses.bytes',
    'Assets/PragueDrive/Resources/Smichov/Foliage.bytes',
    'Assets/PragueDrive/Resources/Smichov/Bank.bytes',
    'Assets/PragueDrive/Resources/Smichov/Gardens.bytes',
    'Assets/PragueDrive/Resources/Smichov/Fixtures.bytes',
    'Assets/PragueDrive/Resources/Shaders/PragueSky.shader',
    'Assets/PragueDrive/Resources/Shaders/PragueShower.shader',
    'Assets/PragueDrive/Resources/Shaders/PragueSurface.shader',
    'Assets/PragueDrive/Resources/Shaders/PragueSkids.shader',
    'Assets/PragueDrive/Resources/Names/Streets.txt',
    'Assets/PragueDrive/Resources/Names/Places.txt',
    'Assets/PragueDrive/Resources/Radio/01-blue-hour-on-kampa.ogg',
    'Assets/PragueDrive/Resources/Radio/02-last-tram-home.ogg',
    'Assets/PragueDrive/Resources/Radio/03-silver-on-the-vltava.ogg',
    'Assets/PragueDrive/Resources/Radio/04-radlice-redline.ogg',
    'Assets/PragueDrive/Resources/Shaders/StreetMask.png',
    'Assets/PragueDrive/Resources/Shaders/Reflections.jpg',
    'Assets/PragueDrive/Resources/Fleet/Parked.bytes',
    'Assets/PragueDrive/Resources/Traffic/Motors.bytes',
    'Assets/PragueDrive/Resources/Traffic/Lanes.csv',
    'Assets/PragueDrive/Resources/Traffic/Details.png',
    'Assets/PragueDrive/Resources/Transit/Tram.bytes',
    'Assets/PragueDrive/Resources/Transit/Track.csv',
    'Assets/PragueDrive/Resources/Crowd/Residents.bytes',
    'Assets/PragueDrive/Resources/Crowd/Promenades.csv',
    'Assets/PragueDrive/Resources/Architecture/Andel.bytes',
    'Assets/PragueDrive/Resources/Architecture/Distance.bytes',
    'Assets/PragueDrive/Resources/Car/Vltava.bytes',
    'Assets/PragueDrive/Resources/Cabin/Cockpit.bytes',
    'Assets/PragueDrive/Resources/Cabin/RearGlass.shader',
    'Assets/PragueDrive/Resources/Cabin/Walnut.png',
    'Assets/PragueDrive/Resources/Cabin/Transfers.png',
    'Assets/PragueDrive/Resources/Cabin/Hide.png',
    'Assets/PragueDrive/Resources/Cabin/Glove.bytes',
    'Assets/PragueDrive/Resources/Cabin/Nappa.png',
    'Assets/PragueDrive/Resources/Architecture/Street.bytes',
    'Notices/CREDITS.txt',
    'Notices/barlow-OFL.txt'
)
$missing = @($required | Where-Object { -not (Test-Path -LiteralPath (Join-Path $project $_) -PathType Leaf) })
$ready = $missing.Count -eq 0
$report = [PSCustomObject]@{
    Windows = $onWindows
    Git = $hasGit
    Hub = [bool]$hasHub
    TargetVersion = $version
    Editor = [bool]$hasEditor
    Project = $project
    ProjectFilesPresent = $ready
    MissingFiles = $missing
    WindowsBuild = Test-Path -LiteralPath $player -PathType Leaf
}
if ($Action -eq 'Inspect') { return $report }
if (-not $onWindows) { throw 'Run this action on the Windows PC. Inspect is available on other platforms.' }

if ($Action -eq 'Smoke') {
    if (-not $report.WindowsBuild) { throw 'The Windows player has not been built in this checkout.' }
    . (Join-Path $PSScriptRoot 'Smoke.ps1')
    $output = Get-PragueSmokeOutputDirectory -Path $SmokeOutput
    Invoke-PragueSmokePlayer -Player $player -OutputDirectory $output
    return
}

function Install-PraguePrerequisite {
    param([string] $PackageId)
    $winget = Get-Command winget.exe -CommandType Application -ErrorAction SilentlyContinue
    if (-not $winget) { throw 'WinGet is unavailable. Use the official installer for the missing prerequisite.' }
    & $winget.Source install --id $PackageId --exact --source winget --interactive
    if ($LASTEXITCODE -ne 0) { throw "Installer for $PackageId returned $LASTEXITCODE." }
}

if ($Action -eq 'Prepare') {
    if (-not $hasGit) { Install-PraguePrerequisite 'Git.Git' }
    if (-not $hasHub) {
        Install-PraguePrerequisite 'Unity.UnityHub'
        if (-not (Test-Path -LiteralPath $HubPath -PathType Leaf)) {
            throw 'Locate Unity Hub and pass its executable using -HubPath.'
        }
    }
    if ($hasEditor) { Write-Output "Editor $version located. Open the project when ready."; return }
    # An official deep link asks Hub to display the matching editor installer.
    # Do not silently accept the Unity terms or provision a license.
    $uri = "https://services.api.unity.com/unity/editor/release/v1/releases?version=$version&limit=10"
    $revision = $null
    try {
        $catalog = Invoke-RestMethod -Uri $uri -TimeoutSec 20
        foreach ($release in $catalog.results) {
            if ($release.version -eq $version -and $release.shortRevision -match '^[a-f0-9]{12}$') {
                $revision = $release.shortRevision
                break
            }
        }
    } catch { Write-Warning 'The official editor catalog could not be read.' }
    if ($revision) {
        Start-Process -FilePath $HubPath -ArgumentList "unityhub://$version/$revision"
    } else {
        Start-Process -FilePath $HubPath
        Write-Output "Select Unity $version in Hub or the official Unity download archive."
    }
    return
}

if ($Action -eq 'Play') {
    if (-not $report.WindowsBuild) { throw 'The Windows player has not been built in this checkout.' }
    Start-Process -FilePath $player -WorkingDirectory (Split-Path $player)
    return
}
if (-not $ready) { throw "Incomplete checkout. Missing $($missing -join ', ')" }
if (-not $hasEditor) { throw "Unity $version required. Use Prepare or pass the exact editor with -EditorPath." }
$projectArgs = @('-projectPath', ('"{0}"' -f $project))
if ($Action -eq 'Open') {
    Start-Process -FilePath $EditorPath -ArgumentList $projectArgs
    return
}
if (Test-Path -LiteralPath (Join-Path $project 'Temp/UnityLockfile')) {
    throw 'Close the Unity project before a batch check or build.'
}
$logs = Join-Path $project 'Logs'
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$log = Join-Path $logs "PragueDrive-$Action.log"
$batch = @('-batchmode', '-quit', '-buildTarget', 'StandaloneWindows64') + $projectArgs
$batch += @('-executeMethod', "PragueDrive.Editor.DesktopBuild.$Action", '-logFile', ('"{0}"' -f $log))
$process = Start-Process -FilePath $EditorPath -ArgumentList $batch -Wait -PassThru
if ($process.ExitCode -ne 0) { throw "Unity $Action failed ($($process.ExitCode)). See $log." }
if ($Action -eq 'Build' -and -not (Test-Path -LiteralPath $player -PathType Leaf)) {
    throw "Unity exited without a player. See $log."
}
Write-Output "Unity $Action completed. See $log."
