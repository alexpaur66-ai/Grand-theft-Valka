param([Parameter(Mandatory)] [string] $FixtureRoot)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../Batch.ps1')

$fixtureName = 'And' + [char]0x011b + 'l [batch fixtures] ' + [Guid]::NewGuid().ToString('N')
$root = [IO.Directory]::CreateDirectory((Join-Path $FixtureRoot $fixtureName)).FullName
$project = [IO.Directory]::CreateDirectory((Join-Path $root 'Unity Project')).FullName
$editor = Join-Path $root 'Editor/Unity.exe'
$player = Join-Path $project 'Builds/Windows/Prague Drive.exe'
$version = '6000.3.30f1'
$privateLogLine = 'fake-private-editor-log-line'
$runs = @{}
$observation = @{ Kind = ''; Args = @(); Editor = ''; Wait = $false; PassThru = $false }

# Replace only the launch. The helper still builds the command, reads the exact
# on-disk observations and cleans up its receipt through its normal entry point.
function Start-Process {
    param([string] $FilePath, [string[]] $ArgumentList, [switch] $Wait, [switch] $PassThru)

    $observation.Args = $ArgumentList
    $observation.Editor = $FilePath
    $observation.Wait = $Wait
    $observation.PassThru = $PassThru
    $action = $ArgumentList[7].Substring('PragueDrive.Editor.DesktopBuild.Batch'.Length)
    $id = $ArgumentList[9]
    $log = $ArgumentList[13].Trim('"')
    $receipt = [IO.Path]::ChangeExtension($log, '.receipt')
    $expected = "Prague Drive $action $id"

    [IO.File]::WriteAllText($log, "$privateLogLine $root $expected")
    $exitCode = 0
    switch ($observation.Kind) {
        'pass' { [IO.File]::WriteAllText($receipt, $expected) }
        'nonzero' {
            [IO.File]::WriteAllText($receipt, $expected)
            $exitCode = 198
        }
        'stale' { [IO.File]::WriteAllText($receipt, "Prague Drive $action $('0' * 32)") }
        'wrong case' { [IO.File]::WriteAllText($receipt, $expected.ToLowerInvariant()) }
        'wrong action' { [IO.File]::WriteAllText($receipt, "Prague Drive Check $id") }
        'empty' { [IO.File]::WriteAllText($receipt, '') }
        'short' { [IO.File]::WriteAllText($receipt, $expected.Substring(0, $expected.Length - 1)) }
        'extra' { [IO.File]::WriteAllText($receipt, "$expected`n") }
        'launch error' { throw "$privateLogLine $root" }
    }
    [PSCustomObject]@{ ExitCode = $exitCode } | Add-Member -MemberType ScriptMethod -Name Dispose -Value {} -PassThru
}

function Assert-BatchRun {
    param([string] $Action, [string] $Kind, [string] $ExpectedFailure = '')

    $observation.Kind = $Kind
    $failure = ''
    $output = [Collections.Generic.List[object]]::new()
    try {
        Invoke-PragueEditorBatch -Action $Action -EditorPath $editor -EditorVersion $version -Project $project -Player $player *>&1 |
            ForEach-Object { $output.Add($_) }
    } catch {
        $failure = $_.Exception.Message
    }

    # Check the actual command as well as the result. The stub never starts an editor.
    $actionName = if ($Action -eq 'Check') { 'Check' } else { 'Build' }
    $id = $observation.Args[9]
    if ($id -cnotmatch '^[0-9a-f]{32}$' -or $runs.ContainsKey($id)) {
        throw "Batch $Action $Kind did not allocate a fresh run ID."
    }
    $runs[$id] = $true
    $runName = "PragueDrive-$actionName-$id"
    $log = Join-Path $project "Logs/$runName.log"
    $logHint = "unity/Logs/$runName.log"
    $expectedArgs = @(
        '-batchmode', '-quit', '-buildTarget', 'StandaloneWindows64',
        '-projectPath', ('"{0}"' -f $project),
        '-executeMethod', "PragueDrive.Editor.DesktopBuild.Batch$actionName",
        '-pragueDriveBatchId', $id, '-pragueDriveEditorVersion', $version,
        '-logFile', ('"{0}"' -f $log)
    )
    if ($observation.Args.Count -ne $expectedArgs.Count -or
        ($observation.Args -join [char]0) -cne ($expectedArgs -join [char]0) -or
        $observation.Editor -cne $editor -or -not $observation.Wait -or -not $observation.PassThru) {
        throw "Batch $Action $Kind runner arguments changed."
    }

    $reported = ($output -join "`n") + $failure
    if ($reported.Contains($privateLogLine) -or $reported.Contains($root)) {
        throw "Batch $Action $Kind exposed private information."
    }
    if ($ExpectedFailure) {
        if ($output.Count -ne 0 -or -not $failure.Contains($ExpectedFailure) -or -not $failure.Contains($logHint)) {
            throw "Batch $Action $Kind should fail with $ExpectedFailure. Got '$reported'."
        }
    } elseif ($failure -or $output.Count -ne 1 -or $output[0] -cne "Unity $actionName completed. See $logHint.") {
        throw "Batch $Action $Kind should succeed. Got '$reported'."
    }
    if (-not [IO.File]::Exists($log) -or [IO.File]::Exists([IO.Path]::ChangeExtension($log, '.receipt'))) {
        throw "Batch $Action $Kind did not preserve the log and remove the receipt."
    }
    return $id
}

try {
    # Exercise the entry point under the fixture's literal square brackets.
    $bin = [IO.Directory]::CreateDirectory((Join-Path $root 'scripts/windows')).FullName
    $entry = Join-Path $bin 'PragueDrive.ps1'
    [IO.File]::Copy((Join-Path $PSScriptRoot '../PragueDrive.ps1'), $entry)
    $report = & $entry -Action Inspect
    if ($report.Project -ne (Join-Path $root 'unity')) {
        throw 'Inspect selected a different checkout when the path contained square brackets.'
    }

    $null = Assert-BatchRun 'cHeCk' 'pass'
    $null = Assert-BatchRun 'Check' 'missing' 'valid completion receipt'
    $null = Assert-BatchRun 'Check' 'launch error' 'Could not start or wait'

    $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($player))
    [IO.File]::WriteAllText($player, 'fake old executable')
    $priorId = Assert-BatchRun 'Build' 'pass'
    $priorReceipt = Join-Path $project "Logs/PragueDrive-Build-$priorId.receipt"
    [IO.File]::WriteAllText($priorReceipt, "Prague Drive Build $priorId")
    foreach ($kind in @('missing', 'stale', 'wrong action', 'wrong case', 'empty', 'short', 'extra')) {
        $null = Assert-BatchRun 'Build' $kind 'valid completion receipt'
    }
    if (-not [IO.File]::Exists($priorReceipt)) { throw 'The launcher touched another run receipt.' }
    $null = Assert-BatchRun 'Build' 'nonzero' 'failed (198)'

    [IO.File]::Delete($player)
    $null = Assert-BatchRun 'Build' 'pass' 'without a nonempty player'
    [IO.File]::WriteAllText($player, '')
    $null = Assert-BatchRun 'Build' 'pass' 'without a nonempty player'
    Write-Output 'PASS Unity batch evidence checks and failure messages.'
} finally {
    Remove-Item -LiteralPath $root -Recurse -Force
}
