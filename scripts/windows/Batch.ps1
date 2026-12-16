function Invoke-PragueEditorBatch {
    param(
        [Parameter(Mandatory)] [ValidateSet('Check', 'Build')] [string] $Action,
        [Parameter(Mandatory)] [string] $EditorPath,
        [Parameter(Mandatory)] [string] $EditorVersion,
        [Parameter(Mandatory)] [string] $Project,
        [Parameter(Mandatory)] [string] $Player
    )

    $Action = if ($Action -eq 'Build') { 'Build' } else { 'Check' }
    $runId = [Guid]::NewGuid().ToString('N')
    $logs = Join-Path $Project 'Logs'
    $runName = "PragueDrive-$Action-$runId"
    $log = Join-Path $logs "$runName.log"
    $logHint = "unity/Logs/$runName.log"
    $receipt = Join-Path $logs "$runName.receipt"
    $expected = "Prague Drive $Action $runId"
    try {
        $null = [IO.Directory]::CreateDirectory($logs)
    } catch {
        throw 'Could not create the Unity log directory at unity/Logs.'
    }

    # Start-Process joins arguments into a single command line on Windows PowerShell.
    $batch = @(
        '-batchmode', '-quit', '-buildTarget', 'StandaloneWindows64',
        '-projectPath', ('"{0}"' -f $Project),
        '-executeMethod', "PragueDrive.Editor.DesktopBuild.Batch$Action",
        '-pragueDriveBatchId', $runId, '-pragueDriveEditorVersion', $EditorVersion,
        '-logFile', ('"{0}"' -f $log)
    )
    try {
        try {
            $process = Start-Process -FilePath $EditorPath -ArgumentList $batch -Wait -PassThru
            try {
                $exitCode = $process.ExitCode
            } finally {
                $process.Dispose()
            }
        } catch {
            throw "Could not start or wait for Unity $Action. See $logHint."
        }
        if ($exitCode -ne 0) { throw "Unity $Action failed ($exitCode). See $logHint." }

        # The execute method emits this exact receipt after completing the action.
        try {
            $file = Get-Item -LiteralPath $receipt -Force -ErrorAction SilentlyContinue
            $confirmed = $file -is [IO.FileInfo] -and $file.Length -eq $expected.Length -and
                -not ($file.Attributes -band [IO.FileAttributes]::ReparsePoint) -and
                [IO.File]::ReadAllText($receipt) -ceq $expected
        } catch {
            $confirmed = $false
        }
        if (-not $confirmed) {
            throw "Unity $Action exited without a valid completion receipt. See $logHint."
        }
        if ($Action -eq 'Build') {
            $playerFile = Get-Item -LiteralPath $Player -Force -ErrorAction SilentlyContinue
            if ($playerFile -isnot [IO.FileInfo] -or $playerFile.Length -eq 0) {
                throw "Unity exited without a nonempty player. See $logHint."
            }
        }
        Write-Output "Unity $Action completed. See $logHint."
    } finally {
        try {
            [IO.File]::Delete($receipt)
        } catch [IO.IOException], [UnauthorizedAccessException] {
            Write-Warning "Could not remove the Unity $Action receipt in unity/Logs."
        }
    }
}
