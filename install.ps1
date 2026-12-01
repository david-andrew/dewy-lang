# Install, update or roll back the Dewy toolchain on Windows x86_64.
# dewy-installer-revision 2
#
#   irm https://dewy-lang.org/install.ps1 | iex
#   & ([scriptblock]::Create((irm https://dewy-lang.org/install.ps1))) -Nightly
#   & ([scriptblock]::Create((irm https://dewy-lang.org/install.ps1))) -Release TAG
#   powershell -ExecutionPolicy Bypass -File install.ps1 [-Stable|-Nightly|-Release TAG] [-Prefix DIR] [-NoModifyPath] [-List]
#
# Works in Windows PowerShell 5.1 and PowerShell 7 and changes no execution
# policy. By default it installs the stable release named by
# https://dewy-lang.org/toolchain-channel.txt; -Nightly follows
# toolchain-nightly.txt, and -Release pins one release (a tag, a date
# YYYY-MM-DD or a commit, looked up in toolchain-releases.txt). The layout
# and transaction match install.sh, under PREFIX (default $HOME\.dewy):
#   toolchains\<release>\    immutable verified toolchains (bin\, lib\, RELEASE)
#   toolchains\current       two lines: the active and the previous release
#   toolchains\channel       what `dewy update` follows: stable, nightly or pinned
#   bin\dewy.cmd, bin\dewy-core.cmd   launchers; `dewy update`, `dewy rollback`
#   libexec\dewy-install.ps1 the verified installer of the active release
# Everything is downloaded and verified (Get-FileHash) before anything
# changes; the toolchain is staged under PREFIX\toolchains, smoke-tested,
# renamed into place and activated by atomically replacing toolchains\current.
# Only the user PATH changes. DEWY_INSTALL_CHANNEL_URL and
# DEWY_INSTALL_DOWNLOAD_URL (a URL or a local directory) select a mirror; the
# nightly channel and the release index sit next to the channel file.

& {
param([object[]]$argv)
if ($null -eq $argv) { $argv = @() }
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2
$ProgressPreference = 'SilentlyContinue'

# (matches the revision line at the top: an updater never hands over to an
# older installer)
$InstallerRevision = 2
$TagPattern = '^dewy-[0-9]+\.[0-9]+\.[0-9]+-dev\.[0-9]{8}\.([0-9a-f]{12})$'
$DatePattern = '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
$CommitPattern = '^[0-9a-f]{7,40}$'
$NamePattern = '^[A-Za-z0-9][A-Za-z0-9._-]*$'
$MemberPattern = '^dewy-core(/[A-Za-z0-9_+@-][A-Za-z0-9._+@-]*)*/?$'
$Platform = 'windows-x86_64'
$Asset = "dewy-core-$Platform.tar.gz"
# (Recover is set once the arguments are valid: a usage error needs no reinstall)
$State = @{ Staging = $null; Lock = $null; FetchDir = $null; Recover = $false; ExitCode = 0 }

function Fail([string]$message) { throw [System.InvalidOperationException]::new($message) }
function Test-IOException($record) {
    $e = $record.Exception
    while ($null -ne $e) {
        if ($e -is [System.IO.IOException] -or $e -is [System.UnauthorizedAccessException]) { return $true }
        $e = $e.InnerException
    }
    return $false
}
function Info([string]$message) { Write-Host $message }
function Warn-Refresh { Write-Warning 'Could not download the update installer; using the current installer' }

function Show-Usage {
    Info @'
Install the Dewy toolchain.

Usage: install.ps1 [-Stable | -Nightly | -Release TAG] [-Prefix DIR] [-NoModifyPath]
       install.ps1 -List

  -Stable          install the stable release (the default)
  -Nightly         install the newest nightly release and follow nightlies
  -Release TAG     install this release and stay on it; TAG is a full tag
                   (dewy-0.0.0-dev.YYYYMMDD.<commit>), a date YYYY-MM-DD
                   (that day's newest release) or a commit
  -List            list the published releases, marking stable, nightly
                   and the installed ones
  -Prefix DIR      install into DIR instead of $HOME\.dewy
  -NoModifyPath    do not add DIR\bin to the user PATH

Afterwards `dewy update` follows the installed channel; `dewy update
--stable`, `--nightly` or `--release TAG` switches, `dewy update --list`
lists the releases, `dewy version` shows the channel and `dewy rollback`
switches back to the previous toolchain.
'@
}

function Get-Download([string]$url, [string]$destination) {
    try {
        if ($url -match '^https?://') {
            if ($PSVersionTable.PSVersion.Major -lt 6) {
                [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
            }
            Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $destination
        } else {
            $path = $url
            if ($path -match '^file:') { $path = ([Uri]$path).LocalPath }
            Copy-Item -LiteralPath $path -Destination $destination
        }
    } catch {
        Fail "could not download ${url}: $($_.Exception.Message)"
    }
}

function Get-Sha256([string]$path) {
    (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLowerInvariant()
}

function Assert-Sum([string]$path, [string]$expected, [string]$name) {
    $actual = Get-Sha256 $path
    if ($actual -cne $expected) { Fail "checksum mismatch for $name (expected $expected, got $actual); nothing was changed" }
}

# Printable ASCII and LF only: channel and checksum files are data, never code.
function Read-PlainLines([string]$path) {
    $bytes = [IO.File]::ReadAllBytes($path)
    if ($bytes.Length -eq 0 -or $bytes[$bytes.Length - 1] -ne 10) { return $null }
    foreach ($b in $bytes) { if ($b -ne 10 -and ($b -lt 32 -or $b -gt 126)) { return $null } }
    $text = [Text.Encoding]::ASCII.GetString($bytes, 0, $bytes.Length - 1)
    return , $text.Split([char]10)
}

function Find-Sum([string]$path, [string]$name) {
    $lines = Read-PlainLines $path
    if ($null -eq $lines) { return $null }
    foreach ($line in $lines) {
        if ($line -cnotmatch '^([0-9a-f]{64})  ([A-Za-z0-9][A-Za-z0-9._-]*)$') { return $null }
        if ($Matches[2] -ceq $name) { return $Matches[1] }
    }
    return $null
}

# toolchain-channel.txt, format 1 (see docs/DEVELOPMENT.md).
function Read-Channel([string]$path) {
    $lines = Read-PlainLines $path
    if ($null -eq $lines -or $lines.Count -lt 4 -or $lines.Count -gt 64) { return $null }
    if ($lines[0] -cne 'dewy-toolchain-channel 1') { return $null }
    if ($lines[1] -cnotmatch '^release (.+)$') { return $null }
    $tag = $Matches[1]
    if ($tag -cnotmatch $TagPattern) { return $null }
    if ($lines[$lines.Count - 1] -cne 'end') { return $null }
    $sums = @{}
    for ($i = 2; $i -lt $lines.Count - 1; $i++) {
        if ($lines[$i] -cnotmatch '^sha256 ([0-9a-f]{64}) ([A-Za-z0-9][A-Za-z0-9._-]*)$') { return $null }
        if ($sums.ContainsKey($Matches[2])) { return $null }
        $sums[$Matches[2]] = $Matches[1]
    }
    return @{ Tag = $tag; Sums = $sums }
}

# toolchain-releases.txt: `dewy-toolchain-releases 1`, then one
# `release <tag>` line per published release, newest first, then `end`.
function Read-Index([string]$path) {
    $lines = Read-PlainLines $path
    if ($null -eq $lines -or $lines.Count -lt 2 -or $lines[0] -cne 'dewy-toolchain-releases 1' -or $lines[$lines.Count - 1] -cne 'end') { return $null }
    $tags = New-Object System.Collections.Generic.List[string]
    for ($i = 1; $i -lt $lines.Count - 1; $i++) {
        if ($lines[$i] -cnotmatch '^release (.+)$') { return $null }
        if ($Matches[1] -cnotmatch $TagPattern) { return $null }
        $tags.Add($lines[$i].Substring(8))
    }
    return , $tags.ToArray()
}

function Get-Index($urls) {
    $path = Join-Path $State.FetchDir 'releases.txt'
    Get-Download $urls.Index $path
    $tags = Read-Index $path
    if ($null -eq $tags) { Fail "invalid release index at $($urls.Index)" }
    return , $tags
}

# A date names that day's newest release; a commit must match exactly one.
function Resolve-Alias([string]$want, $urls) {
    $found = @()
    foreach ($tag in (Get-Index $urls)) {
        if ($tag -cnotmatch $TagPattern) { continue }
        $hex = $Matches[1]
        $day = $tag.Split('.')[-2]
        if ($want -cmatch $DatePattern) {
            if ($day -ceq $want.Replace('-', '') -and $found.Count -eq 0) { $found = @($tag) }
        } else {
            $prefix = $want
            if ($prefix.Length -gt 12) { $prefix = $prefix.Substring(0, 12) }
            if ($hex.StartsWith($prefix, [StringComparison]::Ordinal)) { $found += $tag }
        }
    }
    if ($found.Count -eq 0) { Fail "no published release matches $want (dewy update --list shows them)" }
    if ($found.Count -gt 1) { Fail "$want matches several releases: $($found -join ' '); give the full tag" }
    return $found[0]
}

# toolchains\channel: what a plain `dewy update` follows (stable when absent).
function Read-Mode([string]$toolchains) {
    $path = Join-Path $toolchains 'channel'
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        $lines = @([IO.File]::ReadAllLines($path))
        if ($lines.Count -ge 1 -and $lines[0] -cin @('stable', 'nightly', 'pinned')) { return $lines[0] }
    }
    return 'stable'
}

function Write-Mode([string]$toolchains, [string]$mode) {
    $next = Join-Path $toolchains ".channel.$PID"
    [IO.File]::WriteAllText($next, "$mode`r`n", [Text.Encoding]::ASCII)
    Set-FileAtomically $next (Join-Path $toolchains 'channel')
}

function Get-ModeText([string]$mode) {
    if ($mode -ceq 'pinned') { return 'pinned to this release (dewy update --stable or --nightly follows a channel again)' }
    return "following $mode (dewy update installs its newest release)"
}

# The dewy-installer-revision line near the top of an installer (1 if absent).
function Get-InstallerRevision([string]$path) {
    $lines = [IO.File]::ReadAllLines($path)
    for ($i = 0; $i -lt [Math]::Min(5, $lines.Count); $i++) {
        if ($lines[$i] -cmatch '^# dewy-installer-revision ([0-9]{1,4})$') { return [int]$Matches[1] }
    }
    return 1
}

function Show-Releases([string]$toolchains, $urls) {
    $tags = Get-Index $urls
    $marked = @{}
    foreach ($which in @(@('stable', $urls.Stable), @('nightly', $urls.Nightly))) {
        $path = Join-Path $State.FetchDir "$($which[0]).txt"
        try { Get-Download $which[1] $path } catch { continue }
        $channel = Read-Channel $path
        if ($null -ne $channel) { $marked[$which[0]] = $channel.Tag }
    }
    $pointer = @{ Current = ''; Previous = '' }
    if (Test-Path -LiteralPath $toolchains) { $pointer = Read-Pointer $toolchains }
    Info 'Published Dewy toolchain releases, newest first:'
    foreach ($tag in $tags) {
        $marks = @()
        if ($marked['stable'] -ceq $tag) { $marks += 'stable' }
        if ($marked['nightly'] -ceq $tag) { $marks += 'nightly' }
        if ($pointer.Current -ceq $tag) { $marks += 'installed' }
        if ($pointer.Previous -ceq $tag) { $marks += 'previous' }
        if ($marks.Count -gt 0) { Info "  $tag  ($($marks -join ', '))" } else { Info "  $tag" }
    }
    $mode = Read-Mode $toolchains
    if (-not $pointer.Current) {
        Info "Nothing is installed in $(Split-Path -Parent $toolchains)."
    } elseif ($mode -ceq 'pinned') {
        Info "Installed: $($pointer.Current), pinned."
    } else {
        Info "Installed: $($pointer.Current), following $mode."
    }
    Info 'Switch with: dewy update --stable, --nightly or --release TAG (a tag, a date YYYY-MM-DD or a commit)'
}

function Resolve-Release([string]$release, [string]$channelUrl, [string]$metadata) {
    if ($release) {
        $tag = $release
        $archiveSum = Find-Sum $metadata $Asset
        $installerSum = Find-Sum $metadata 'install.ps1'
        if (-not $archiveSum -or -not $installerSum) { Fail "SHA256SUMS of $tag does not list $Asset and install.ps1" }
    } else {
        $channel = Read-Channel $metadata
        if ($null -eq $channel) { Fail "invalid toolchain channel at $channelUrl" }
        $tag = $channel.Tag
        if (-not $channel.Sums.ContainsKey($Asset) -or -not $channel.Sums.ContainsKey('install.ps1')) { Fail "the channel lists no $Asset or install.ps1" }
        $archiveSum = $channel.Sums[$Asset]
        $installerSum = $channel.Sums['install.ps1']
    }
    if ($tag -cnotmatch $TagPattern) { Fail "not a Dewy toolchain release tag: $tag" }
    return @{ Tag = $tag; Short = $Matches[1]; ArchiveSum = $archiveSum; InstallerSum = $installerSum }
}

function Invoke-Native([string]$exe, [string[]]$arguments) {
    $saved = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $output = @(& $exe @arguments 2>&1 | ForEach-Object { "$_" })
        return @{ Code = $LASTEXITCODE; Output = $output }
    } finally {
        $ErrorActionPreference = $saved
    }
}

# Every member must be a regular file or directory below dewy-core/ with a
# plain name; links, absolute paths and .. are rejected before extraction.
function Expand-Toolchain([string]$archive, [string]$out) {
    $tar = Join-Path $env:SystemRoot 'System32\tar.exe'
    $names = Invoke-Native $tar @('-tzf', $archive)
    $listing = Invoke-Native $tar @('-tvzf', $archive)
    if ($names.Code -ne 0 -or $listing.Code -ne 0 -or $names.Output.Count -eq 0) { Fail "$Asset is not a readable archive" }
    foreach ($name in $names.Output) {
        if ($name -cnotmatch $MemberPattern) { Fail "$Asset contains an unexpected path: $name" }
    }
    foreach ($line in $listing.Output) {
        if (-not ($line.StartsWith('-') -or $line.StartsWith('d'))) { Fail "$Asset contains a link or special file: $line" }
    }
    New-Item -ItemType Directory -Path $out | Out-Null
    $result = Invoke-Native $tar @('-xzf', $archive, '-C', $out)
    if ($result.Code -ne 0) { Fail "could not extract ${Asset}: $($result.Output -join ' ')" }
    $links = @(Get-ChildItem -LiteralPath $out -Recurse -Force | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint })
    if ($links.Count -gt 0) { Fail "$Asset produced a link" }
}

function Get-ReleaseField([string]$path, [string]$key) {
    foreach ($line in [IO.File]::ReadAllLines($path)) {
        $fields = $line.Split(' ', 2)
        if ($fields.Count -eq 2 -and $fields[0] -ceq $key) { return $fields[1] }
    }
    return $null
}

# Returns the problem, or $null for a complete toolchain of this release.
function Test-Toolchain([string]$dir, [string]$short) {
    foreach ($required in @('bin\dewy-core.exe', 'lib\core\rt.jo', 'PACKAGE.json', 'RELEASE')) {
        if (-not (Test-Path -LiteralPath (Join-Path $dir $required) -PathType Leaf)) { return "the toolchain lacks $required" }
    }
    $release = Join-Path $dir 'RELEASE'
    if (([IO.File]::ReadAllLines($release))[0] -cne 'dewy-toolchain-release 1') { return 'unrecognised toolchain RELEASE file' }
    $hostName = Get-ReleaseField $release 'platform'
    if ($hostName -cne $Platform) { return "the toolchain is for $hostName, not $Platform" }
    $revision = Get-ReleaseField $release 'revision'
    if ($null -eq $revision -or -not $revision.StartsWith($short)) { return "the toolchain revision $revision does not match the release" }
    return $null
}

# The compiler reports its version and builds and runs a tiny program, with
# no inherited DEWY_* settings and no build tools on PATH.
function Test-Smoke([string]$dir) {
    $work = Join-Path $State.Staging 'smoke'
    if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force }
    New-Item -ItemType Directory -Path $work | Out-Null
    $compiler = Join-Path $dir 'bin\dewy-core.exe'
    $saved = @{}
    foreach ($item in @(Get-ChildItem env: | Where-Object { $_.Name -match '^DEWY_' -or $_.Name -eq 'PATH' })) {
        $saved[$item.Name] = $item.Value
        Remove-Item -LiteralPath "env:$($item.Name)"
    }
    $env:PATH = Join-Path $env:SystemRoot 'System32'
    Push-Location -LiteralPath $work
    try {
        $version = Invoke-Native $compiler @('--version')
        if ($version.Code -ne 0) { Write-Warning "dewy-core --version failed (exit $($version.Code)): $($version.Output -join "`n")"; return $false }
        [IO.File]::WriteAllText((Join-Path $work 'smoke.dewy'), "main=():>void=>{let values=[20 22] if sum(values) =? 42 exit(42) else exit(1)}`n")
        $build = Invoke-Native $compiler @('build', (Join-Path $work 'smoke.dewy'), '-o', (Join-Path $work 'smoke.exe'))
        if ($build.Code -ne 0) { Write-Warning "the smoke build failed (exit $($build.Code)): $($build.Output -join "`n")"; return $false }
        $run = Invoke-Native (Join-Path $work 'smoke.exe') @()
        if ($run.Code -ne 42) { Write-Warning "smoke program exited with $($run.Code) instead of 42"; return $false }
        return $true
    } finally {
        Pop-Location
        Remove-Item -LiteralPath env:PATH -ErrorAction SilentlyContinue
        foreach ($name in $saved.Keys) { Set-Item -LiteralPath "env:$name" -Value $saved[$name] }
    }
}

# A file opened without sharing is the lock; the system releases it when an
# installer exits for any reason, so an interrupted run leaves no stale lock.
function Enter-Lock([string]$toolchains) {
    $path = Join-Path $toolchains '.lock'
    $deadline = (Get-Date).AddSeconds(600)
    $waiting = $false
    while ($true) {
        try {
            $State.Lock = [IO.File]::Open($path, [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
            return
        } catch {
            if (-not (Test-IOException $_)) { throw }
            if (-not $waiting) { Info "Waiting for another Dewy installation to finish ($path)"; $waiting = $true }
            if ((Get-Date) -gt $deadline) { Fail "timed out waiting for $path" }
            Start-Sleep -Milliseconds 500
        }
    }
}

function Read-Pointer([string]$toolchains) {
    $pointer = @{ Current = ''; Previous = '' }
    $path = Join-Path $toolchains 'current'
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        $lines = @([IO.File]::ReadAllLines($path))
        if ($lines.Count -ge 1 -and $lines[0] -cmatch $NamePattern) { $pointer.Current = $lines[0] }
        if ($lines.Count -ge 2 -and $lines[1] -cmatch $NamePattern) { $pointer.Previous = $lines[1] }
    }
    return $pointer
}

# Replace a file by rename; retry briefly while a launcher holds it open.
function Set-FileAtomically([string]$source, [string]$destination) {
    for ($attempt = 0; ; $attempt++) {
        try {
            if (Test-Path -LiteralPath $destination -PathType Leaf) {
                [IO.File]::Replace($source, $destination, [NullString]::Value)
            } else {
                [IO.File]::Move($source, $destination)
            }
            return
        } catch {
            if ($attempt -ge 50 -or -not (Test-IOException $_)) { throw }
            Start-Sleep -Milliseconds 100
        }
    }
}

function Write-Pointer([string]$toolchains, [string]$current, [string]$previous) {
    $next = Join-Path $toolchains ".current.$PID"
    [IO.File]::WriteAllText($next, "$current`r`n$previous`r`n", [Text.Encoding]::ASCII)
    Set-FileAtomically $next (Join-Path $toolchains 'current')
}

function Write-TextFile([string]$path, [string]$content) {
    if ((Test-Path -LiteralPath $path -PathType Leaf) -and [IO.File]::ReadAllText($path) -ceq $content) { return }
    $next = Join-Path (Split-Path -Parent $path) (".$(Split-Path -Leaf $path).$PID")
    [IO.File]::WriteAllText($next, $content, [Text.Encoding]::ASCII)
    Set-FileAtomically $next $path
}

# The commands that start a program use the npm cmd-shim form: the failed
# `goto` ends the batch file, so cmd.exe neither rereads a launcher that
# `dewy update` replaced nor masks the program's exit code, which becomes
# cmd.exe's own.
function Write-Launcher([string]$prefix, [string]$name) {
    $content = @"
@echo off
rem Dewy launcher written by the Dewy installer: runs the active toolchain's
rem compiler. "$name update [--stable|--nightly|--release TAG|--list]",
rem "$name rollback" and "$name version" manage toolchains.
setlocal DisableDelayedExpansion
set "DEWY_ROOT=$prefix"
if /i "%~1"=="update" goto manage
if /i "%~1"=="rollback" goto manage
set "DEWY_TOOLCHAIN="
if exist "%DEWY_ROOT%\toolchains\current" set /p DEWY_TOOLCHAIN=<"%DEWY_ROOT%\toolchains\current"
if not defined DEWY_TOOLCHAIN goto missing
if /i "%~1"=="version" goto version
if /i "%~1"=="--version" goto tag
endlocal & goto #_undefined_# 2>NUL || title %COMSPEC% & "%DEWY_ROOT%\toolchains\%DEWY_TOOLCHAIN%\bin\dewy-core.exe" %*
:manage
endlocal & goto #_undefined_# 2>NUL || title %COMSPEC% & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%DEWY_ROOT%\libexec\dewy-install.ps1" -Prefix "%DEWY_ROOT%" %*
:version
set "DEWY_CHANNEL="
if exist "%DEWY_ROOT%\toolchains\channel" set /p DEWY_CHANNEL=<"%DEWY_ROOT%\toolchains\channel"
if not defined DEWY_CHANNEL goto tag
setlocal EnableDelayedExpansion
echo(!DEWY_TOOLCHAIN! (!DEWY_CHANNEL!)
exit /b 0
:tag
setlocal EnableDelayedExpansion
echo(!DEWY_TOOLCHAIN!
exit /b 0
:missing
echo ${name}: no Dewy toolchain is active in "%DEWY_ROOT%"; run the installer again 1>&2
exit /b 1
"@
    Write-TextFile (Join-Path $prefix "bin\$name.cmd") ($content.Replace("`r`n", "`n").Replace("`n", "`r`n") + "`r`n")
}

function Remove-Unused([string]$toolchains, $pointer) {
    foreach ($dir in @(Get-ChildItem -LiteralPath $toolchains -Directory)) {
        if ($dir.Name.StartsWith('.') -or $dir.Name -ceq $pointer.Current -or $dir.Name -ceq $pointer.Previous) { continue }
        # Rename first so that a half-deleted toolchain is never reused. A
        # running compiler can keep it locked; it is retried next time.
        $trash = Join-Path $toolchains ".trash.$($dir.Name).$PID"
        try {
            [IO.Directory]::Move($dir.FullName, $trash)
            Remove-Item -LiteralPath $trash -Recurse -Force -ErrorAction SilentlyContinue
        } catch {
            Info "Keeping $($dir.Name) for now: $($_.Exception.Message)"
        }
    }
}

function Add-UserPath([string]$bin) {
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
    try {
        $raw = [string]$key.GetValue('Path', '', [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        $entries = @($raw.Split(';') | Where-Object { $_ -ne '' })
        $normal = $bin.TrimEnd('\')
        foreach ($entry in $entries) {
            if ([Environment]::ExpandEnvironmentVariables($entry).TrimEnd('\') -ieq $normal) {
                Info "PATH already contains $bin"
                return
            }
        }
        $key.SetValue('Path', (@($bin) + $entries) -join ';', [Microsoft.Win32.RegistryValueKind]::ExpandString)
    } finally {
        $key.Close()
    }
    # Setting a variable through the API broadcasts the change to new shells.
    [Environment]::SetEnvironmentVariable('DEWY_INSTALL_PATH_CHANGED', '1', 'User')
    [Environment]::SetEnvironmentVariable('DEWY_INSTALL_PATH_CHANGED', $null, 'User')
    Info "Added $bin to the user PATH"
}

function Invoke-Rollback([string]$toolchains) {
    $pointer = Read-Pointer $toolchains
    if (-not $pointer.Current) { Fail "no Dewy toolchain is active in $toolchains" }
    if (-not $pointer.Previous -or -not (Test-Path -LiteralPath (Join-Path $toolchains "$($pointer.Previous)\bin\dewy-core.exe"))) {
        Fail "there is no previous toolchain to roll back to (active: $($pointer.Current))"
    }
    Write-Pointer $toolchains $pointer.Previous $pointer.Current
    Info "Rolled back to $($pointer.Previous) (from $($pointer.Current); dewy rollback switches again)."
}

function Install-Dewy([object[]]$arguments) {
    $release = ''
    $prefix = ''
    $modifyPath = $true
    $action = 'install'
    $mode = ''
    $list = $false
    for ($i = 0; $i -lt $arguments.Count; $i++) {
        $arg = [string]$arguments[$i]
        $chosen = ''
        if ($arg -in @('-Release', '--release', '-Prefix', '--prefix')) {
            if ($i + 1 -ge $arguments.Count) { Fail "$arg needs a value" }
            $i++
            if ($arg -like '*release') { $release = [string]$arguments[$i]; $chosen = 'pinned' } else { $prefix = [string]$arguments[$i] }
        } elseif ($arg -in @('-Stable', '--stable')) {
            $chosen = 'stable'
        } elseif ($arg -in @('-Nightly', '--nightly')) {
            $chosen = 'nightly'
        } elseif ($arg -in @('-List', '--list')) {
            $list = $true
        } elseif ($arg -in @('-NoModifyPath', '--no-modify-path')) {
            $modifyPath = $false
        } elseif ($arg -in @('update', '-Update', '--update')) {
            $action = 'update'
            $modifyPath = $false
        } elseif ($arg -in @('rollback', '-Rollback', '--rollback')) {
            $action = 'rollback'
        } elseif ($arg -in @('-h', '--help', '-Help')) {
            Show-Usage
            return
        } else {
            Fail "unknown option: $arg (see -Help)"
        }
        if ($chosen) {
            if ($mode -and $mode -cne $chosen) { Fail 'choose one of -Stable, -Nightly and -Release' }
            $mode = $chosen
        }
    }
    if ($release -and $release -cnotmatch $TagPattern -and $release -cnotmatch $DatePattern -and $release -cnotmatch $CommitPattern) {
        Fail "not a Dewy toolchain release tag, date (YYYY-MM-DD) or commit: $release"
    }
    if ($action -eq 'rollback' -and ($mode -or $list)) { Fail 'rollback takes no release or channel; it switches to the previous toolchain' }
    $State.Recover = ($action -ne 'rollback' -and -not $list)

    $onWindows = ($PSVersionTable.PSVersion.Major -lt 6) -or (Get-Variable -Name IsWindows -ValueOnly)
    if (-not $onWindows) { Fail 'install.ps1 is for Windows; use install.sh on Linux and macOS' }
    $arch = $env:PROCESSOR_ARCHITEW6432
    if (-not $arch) { $arch = $env:PROCESSOR_ARCHITECTURE }
    if ($arch -ne 'AMD64') { Fail "unsupported host: Windows $arch. Dewy toolchains exist for Windows x86_64, Linux x86_64/aarch64 and macOS arm64." }
    if (-not (Test-Path -LiteralPath (Join-Path $env:SystemRoot 'System32\tar.exe'))) { Fail 'tar.exe (Windows 10 1803 or later) is required' }

    if (-not $prefix) { $prefix = Join-Path $HOME '.dewy' }
    $prefix = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($prefix).TrimEnd('\')
    if ($prefix -match '[%"!^]') { Fail "the prefix must not contain % `" ! or ^: $prefix" }
    $toolchains = Join-Path $prefix 'toolchains'

    $channelUrl = $env:DEWY_INSTALL_CHANNEL_URL
    if (-not $channelUrl) { $channelUrl = 'https://dewy-lang.org/toolchain-channel.txt' }
    $siteSeparator = '/'
    if ($channelUrl -notmatch '^[A-Za-z][A-Za-z0-9+.-]+://') { $siteSeparator = '\' }
    $site = $channelUrl.Substring(0, [Math]::Max(0, $channelUrl.LastIndexOfAny([char[]]@('/', '\'))))
    $urls = @{ Stable = $channelUrl; Nightly = "$site${siteSeparator}toolchain-nightly.txt"
               Index = "$site${siteSeparator}toolchain-releases.txt"; Installer = "$site${siteSeparator}install.ps1" }

    if ($list) {
        $State.FetchDir = Join-Path ([IO.Path]::GetTempPath()) ('dewy-install.' + [Guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $State.FetchDir | Out-Null
        Show-Releases $toolchains $urls
        return
    }
    if ($action -eq 'rollback') {
        if (-not (Test-Path -LiteralPath $toolchains)) { Fail "no Dewy toolchains are installed in $prefix" }
        Enter-Lock $toolchains
        Invoke-Rollback $toolchains
        return
    }

    # A plain install follows stable; a plain update follows the recorded
    # channel and leaves a pinned release alone.
    if (-not $mode) {
        $mode = 'stable'
        if ($action -eq 'update') { $mode = Read-Mode $toolchains }
    }
    if ($mode -ceq 'pinned' -and -not $release) {
        $pinned = 'a release'
        if (Test-Path -LiteralPath $toolchains) { $current = (Read-Pointer $toolchains).Current; if ($current) { $pinned = $current } }
        Info "Dewy is pinned to $pinned (dewy update --release); nothing was changed."
        Info 'Follow a channel again with: dewy update --stable (or --nightly)'
        return
    }
    $modeUrl = $channelUrl
    if ($mode -ceq 'nightly') { $modeUrl = $urls.Nightly }

    $downloadUrl = $env:DEWY_INSTALL_DOWNLOAD_URL
    if (-not $downloadUrl) { $downloadUrl = 'https://github.com/david-andrew/dewy-lang/releases/download' }
    $downloadUrl = $downloadUrl.TrimEnd('/', '\')
    $separator = '/'
    if ($downloadUrl -notmatch '^[A-Za-z][A-Za-z0-9+.-]+://') { $separator = '\' }
    $downloadRoot = "$downloadUrl$separator"

    # Resolve and refresh before taking the lock. Keep the running copy
    # outside staging so another install cannot remove it.
    $guard = $null
    $runningSum = ''
    if ($action -eq 'update') {
        $guard = $env:DEWY_INSTALL_REEXEC
        if ($PSCommandPath) {
            try { $runningSum = Get-Sha256 $PSCommandPath } catch { $runningSum = '' }
        }
    }
    $installer = $null
    if ($guard) {
        if ($runningSum -cne $guard) { Fail 'could not verify the running update installer; nothing was changed' }
        $installer = $PSCommandPath
        # Reuse the manifest that selected this script, even if the channel moved.
        $metadata = Join-Path (Split-Path -Parent $installer) 'release.txt'
    } else {
        $State.FetchDir = Join-Path ([IO.Path]::GetTempPath()) ('dewy-install.' + [Guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $State.FetchDir | Out-Null
        $metadata = Join-Path $State.FetchDir 'release.txt'
        if ($release -and $release -cnotmatch $TagPattern) { $release = Resolve-Alias $release $urls }
        $url = $modeUrl
        if ($release) { $url = "$downloadRoot$release${separator}SHA256SUMS" }
        try {
            Get-Download $url $metadata
        } catch {
            if ($action -eq 'update') { Warn-Refresh }
            throw
        }
    }
    if ($release -and $release -cnotmatch $TagPattern) {
        # (the update process this one replaced already checked the index)
        $State.FetchDir = Join-Path ([IO.Path]::GetTempPath()) ('dewy-install.' + [Guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $State.FetchDir | Out-Null
        $release = Resolve-Alias $release $urls
    }
    $resolved = Resolve-Release $release $modeUrl $metadata
    $tag = $resolved.Tag
    $short = $resolved.Short
    $installerSum = $resolved.InstallerSum
    $installerUrl = "$downloadRoot$tag${separator}install.ps1"
    if ($action -eq 'update') {
        if ($guard) {
            if ($installerSum -cne $guard) { Fail 'the running update installer does not match the release; nothing was changed' }
        } else {
            $installer = Join-Path $State.FetchDir 'install.ps1'
            try {
                Get-Download $installerUrl $installer
            } catch {
                Warn-Refresh
                $installer = $null
            }
            if ($installer) {
                Assert-Sum $installer $installerSum 'install.ps1'
                # (an older release's installer cannot switch channels: this one installs it)
                if ($runningSum -cne $installerSum -and (Get-InstallerRevision $installer) -ge $InstallerRevision) {
                    $env:DEWY_INSTALL_REEXEC = $installerSum
                    try {
                        $global:LASTEXITCODE = 0
                        & $installer @arguments
                        $State.ExitCode = $LASTEXITCODE
                        $State.Recover = $false
                    } finally {
                        $env:DEWY_INSTALL_REEXEC = $guard
                    }
                    return
                }
            }
        }
    }

    foreach ($dir in @($toolchains, (Join-Path $prefix 'bin'), (Join-Path $prefix 'libexec'))) {
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
    }
    Enter-Lock $toolchains
    # Leftovers from interrupted runs; the lock guarantees none is active.
    Get-ChildItem -LiteralPath $toolchains -Force | Where-Object { $_.Name -match '^\.(staging|trash|current|channel)\.' } |
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    $State.Staging = Join-Path $toolchains ('.staging.' + [Guid]::NewGuid().ToString('N').Substring(0, 12))
    New-Item -ItemType Directory -Path $State.Staging | Out-Null
    $pointer = Read-Pointer $toolchains
    # (an intact current toolchain is left alone; a damaged one is reinstalled)
    if ($action -eq 'update' -and $tag -ceq $pointer.Current -and
        $null -eq (Test-Toolchain (Join-Path $toolchains $tag) $short)) {
        if ((Read-Mode $toolchains) -cne $mode) {
            Write-Mode $toolchains $mode
            Info "Dewy is up to date ($tag), now $(Get-ModeText $mode)."
        } else {
            Info "Dewy is up to date ($tag)."
        }
        return
    }

    # Fresh installs and update fallbacks use the regular installer download.
    if (-not $installer) {
        $installer = Join-Path $State.Staging 'install.ps1'
        Get-Download $installerUrl $installer
        Assert-Sum $installer $installerSum 'install.ps1'
    }
    # The newest installer that has seen a release stays the updater, so an
    # older release's installer never takes over channel switching. A piped
    # install fetches this installer from the website again.
    if ((Get-InstallerRevision $installer) -lt $InstallerRevision) {
        $siteCopy = Join-Path $State.Staging 'site-install.ps1'
        if ($PSCommandPath -and (Get-InstallerRevision $PSCommandPath) -ge $InstallerRevision) {
            $installer = Join-Path $State.Staging 'updater.ps1'
            Copy-Item -LiteralPath $PSCommandPath -Destination $installer
        } else {
            $fetched = $true
            try { Get-Download $urls.Installer $siteCopy } catch { $fetched = $false }
            if ($fetched -and (Get-InstallerRevision $siteCopy) -ge $InstallerRevision) {
                $installer = $siteCopy
            } else {
                Write-Warning "$tag has an older installer; dewy update may not switch channels until you reinstall"
            }
        }
    }

    # 3. Reuse a verified toolchain, or download, verify, extract and test one.
    $target = Join-Path $toolchains $tag
    if ((Test-Path -LiteralPath $target) -and $null -eq (Test-Toolchain $target $short) -and (Test-Smoke $target)) {
        Info "Using the installed toolchain $tag"
    } else {
        $archive = Join-Path $State.Staging $Asset
        Get-Download "$downloadRoot$tag$separator$Asset" $archive
        Assert-Sum $archive $resolved.ArchiveSum $Asset
        $unpacked = Join-Path $State.Staging 'unpacked'
        Expand-Toolchain $archive $unpacked
        $problem = Test-Toolchain (Join-Path $unpacked 'dewy-core') $short
        if ($problem) { Fail "$Asset is not a $Platform toolchain for ${tag}: $problem; nothing was changed" }
        if (-not (Test-Smoke (Join-Path $unpacked 'dewy-core'))) { Fail 'the downloaded toolchain failed its smoke test; nothing was changed' }
        if (Test-Path -LiteralPath $target) {
            [IO.Directory]::Move($target, (Join-Path $toolchains ".trash.$tag.$PID"))
        }
        [IO.Directory]::Move((Join-Path $unpacked 'dewy-core'), $target)
    }

    # 4. Launchers and the updater, each replaced by rename.
    Write-Launcher $prefix 'dewy'
    Write-Launcher $prefix 'dewy-core'
    $updater = Join-Path $prefix 'libexec\dewy-install.ps1'
    if (-not (Test-Path -LiteralPath $updater) -or (Get-Sha256 $updater) -cne (Get-Sha256 $installer)) {
        $next = Join-Path $prefix "libexec\.dewy-install.ps1.$PID"
        Copy-Item -LiteralPath $installer -Destination $next
        Set-FileAtomically $next $updater
    }

    # 5. Activate: one rename switches the toolchain. Keep one previous one.
    $previous = $pointer.Current
    if ($previous -ceq $tag) { $previous = $pointer.Previous }
    Write-Pointer $toolchains $tag $previous
    Write-Mode $toolchains $mode
    $State.Recover = $false
    Remove-Unused $toolchains @{ Current = $tag; Previous = $previous }

    $bin = Join-Path $prefix 'bin'
    if ($modifyPath) {
        Add-UserPath $bin
        if (-not (($env:PATH -split ';') -contains $bin)) { $env:PATH = "$bin;$env:PATH" }
    }
    $revision = Get-ReleaseField (Join-Path $target 'RELEASE') 'revision'
    Info "Installed Dewy toolchain $tag ($Platform, revision $revision)"
    Info "  compiler:  $target\bin\dewy-core.exe"
    Info "  launchers: $bin\dewy.cmd, $bin\dewy-core.cmd"
    Info "  channel:   $(Get-ModeText $mode)"
    if ($previous) { Info "  previous:  $previous (dewy rollback switches back)" }
    if (-not $modifyPath) { Info "Add $bin to PATH, or run $bin\dewy.cmd directly." }
}

try {
    Install-Dewy $argv
} catch {
    [Console]::Error.WriteLine("dewy install: $($_.Exception.Message)")
    if ($State.Recover) { [Console]::Error.WriteLine('Reinstall with: irm https://dewy-lang.org/install.ps1 | iex') }
    $State.ExitCode = 1
} finally {
    if ($State.Staging -and (Test-Path -LiteralPath $State.Staging)) {
        Remove-Item -LiteralPath $State.Staging -Recurse -Force -ErrorAction SilentlyContinue
    }
    if ($State.Lock) { $State.Lock.Dispose() }
    if ($State.FetchDir) {
        Remove-Item -LiteralPath $State.FetchDir -Recurse -Force -ErrorAction SilentlyContinue
    }
}
# A script file reports failure through its exit code; `irm | iex` must not
# close the caller's session.
if ($PSCommandPath) { exit $State.ExitCode }
if ($State.ExitCode) { $global:LASTEXITCODE = $State.ExitCode }
} $args
