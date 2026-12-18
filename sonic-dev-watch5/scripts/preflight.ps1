[CmdletBinding()]
param(
    [string]$Workspace,
    [ValidateSet('ui', 'ble', 'port', 'docs')]
    [string]$Profile = 'ui',
    [string]$Jdk = $env:WATCH_JDK,
    [string]$BuildTools = $env:WATCH_BUILD_TOOLS,
    [string]$PlatformJar = $env:WATCH_PLATFORM_JAR,
    [string]$AdbPath = $env:WATCH_ADB,
    [string]$AndroidSdk = $env:WATCH_ANDROID_SDK,
    [string]$SigningRoot = $env:WATCH_SIGNING_ROOT,
    [switch]$Configure
)

# 预检只读。显式配置时仅保存非敏感路径，不保存口令或设备地址。
$ErrorActionPreference = 'Stop'
function Find-WatchRoot([string]$Start) {
    $item = Get-Item -LiteralPath $Start -ErrorAction SilentlyContinue
    while ($item) {
        if (Test-Path -LiteralPath (Join-Path $item.FullName '02-tools/check-workspace.py')) { return $item.FullName }
        $item = $item.Parent
    }
}
function Get-WatchPath([string]$Value) {
    if ($Value) { return [IO.Path]::GetFullPath($Value, $PWD.Path) }
}
if (!$Workspace) { $Workspace = Find-WatchRoot $PWD.Path }
if (!$Workspace) { $Workspace = $env:WATCH_WORKSPACE_ROOT }
if (!$Workspace) { $Workspace = $PWD.Path }
$workspacePath = Get-WatchPath $Workspace
$framework = Test-Path -LiteralPath (Join-Path $workspacePath '02-tools/check-workspace.py')
if (!$Jdk) { $Jdk = $env:JAVA_HOME }
if (!$Jdk) {
    $compiler = Get-Command javac.exe -ErrorAction SilentlyContinue
    if ($compiler) { $Jdk = Split-Path (Split-Path $compiler.Source) }
}
if (!$AndroidSdk) { $AndroidSdk = $env:ANDROID_SDK_ROOT }
if (!$AndroidSdk) { $AndroidSdk = $env:ANDROID_HOME }
if (!$AndroidSdk -and $env:LOCALAPPDATA) {
    $candidate = Join-Path $env:LOCALAPPDATA 'Android/Sdk'
    if (Test-Path -LiteralPath $candidate) { $AndroidSdk = $candidate }
}
if ($PSBoundParameters.ContainsKey('AndroidSdk')) {
    if (!$PSBoundParameters.ContainsKey('BuildTools')) { $BuildTools = $null }
    if (!$PSBoundParameters.ContainsKey('PlatformJar')) { $PlatformJar = $null }
    if (!$PSBoundParameters.ContainsKey('AdbPath')) { $AdbPath = $null }
}
if ($AndroidSdk) {
    if (!$BuildTools) {
        $BuildTools = Get-ChildItem (Join-Path $AndroidSdk 'build-tools') -Directory -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -match '^\d+\.\d+\.\d+$' } |
            Sort-Object { [version]$_.Name } -Descending | Select-Object -First 1 -ExpandProperty FullName
    }
    if (!$PlatformJar) {
        $platform = Get-ChildItem (Join-Path $AndroidSdk 'platforms') -Directory -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -match '^android-\d+$' } |
            Sort-Object { [int]$_.Name.Substring(8) } -Descending | Select-Object -First 1
        if ($platform) { $PlatformJar = Join-Path $platform.FullName 'android.jar' }
    }
    if (!$AdbPath -and (Test-Path (Join-Path $AndroidSdk 'platform-tools/adb.exe'))) { $AdbPath = Join-Path $AndroidSdk 'platform-tools/adb.exe' }
}
if (!$AdbPath) { $AdbPath = (Get-Command adb.exe -ErrorAction SilentlyContinue | Select-Object -First 1).Source }
if (!$SigningRoot -and $env:LOCALAPPDATA) {
    $config = Join-Path $env:LOCALAPPDATA 'Sonic/watch/signing.local.json'
    if (Test-Path -LiteralPath $config) { $SigningRoot = (Get-Content -Raw -LiteralPath $config | ConvertFrom-Json).backupRoot }
}
$checks = [Collections.Generic.List[object]]::new()
function Add-PathCheck([string]$Category, [string]$Name, [string]$Path, [bool]$Required = $true) {
    $present = $false
    if ($Category -eq "workspace") { $present = Test-Path -LiteralPath $Path -PathType Container }
    elseif ($Path) { $present = Test-Path -LiteralPath $Path -PathType Leaf }
    $checks.Add([pscustomobject]@{
        category = $Category; name = $Name; path = $Path
        present = [bool]$present; required = $Required
    })
}
Add-PathCheck workspace root $workspacePath
Add-PathCheck knowledge README.md (Join-Path $workspacePath 'README.md') ($framework -or $Profile -eq 'docs')
if ($framework) {
    foreach ($file in 'AGENTS.md','01-docs/xiaomi-watch5/README.md','02-tools/check-signing.py','02-tools/check-workspace.py') {
        Add-PathCheck knowledge $file (Join-Path $workspacePath $file)
    }
} else {
    foreach ($file in 'WATCH5_DEVELOPMENT.md','WATCH5_ENGINEERING_GUIDE.md') {
        Add-PathCheck knowledge $file (Join-Path $workspacePath $file) $false
    }
}
if ($Profile -ne 'docs') {
    foreach ($tool in 'java','javac','jar','keytool') {
        Add-PathCheck build-tool $tool $(if ($Jdk) { Join-Path $Jdk "bin/$tool.exe" })
    }
    Add-PathCheck build-tool android.jar $PlatformJar
    foreach ($tool in 'aapt2.exe','zipalign.exe','lib/d8.jar','lib/apksigner.jar') {
        Add-PathCheck build-tool $tool $(if ($BuildTools) { Join-Path $BuildTools $tool })
    }
    Add-PathCheck device-tool adb $AdbPath $false
}
$missingRequired = @($checks | Where-Object { $_.required -and !$_.present })
$missingOptional = @($checks | Where-Object { !$_.required -and !$_.present })
if ($Configure -and !$missingRequired.Count) {
    $paths = @{ WATCH_JDK=$Jdk; WATCH_ANDROID_SDK=$AndroidSdk; WATCH_BUILD_TOOLS=$BuildTools
        WATCH_PLATFORM_JAR=$PlatformJar; WATCH_ADB=$AdbPath; WATCH_SIGNING_ROOT=$SigningRoot }
    if ($framework) { $paths.WATCH_WORKSPACE_ROOT = $workspacePath }
    foreach ($entry in $paths.GetEnumerator()) {
        if (!$entry.Value) { continue }
        $value = Get-WatchPath $entry.Value
        $kind = if ($entry.Key -in 'WATCH_PLATFORM_JAR','WATCH_ADB') { 'Leaf' } else { 'Container' }
        if (!(Test-Path -LiteralPath $value -PathType $kind)) { throw "路径不可用：$($entry.Key)" }
        if ($entry.Key -eq 'WATCH_SIGNING_ROOT') {
            for ($dir = Get-Item -LiteralPath $value -Force; $dir; $dir = $dir.Parent) {
                if ($dir.LinkType -in 'Junction','SymbolicLink') { throw '备份路径含目录链接，请指定真实目录' }
                if (Test-Path -LiteralPath (Join-Path $dir.FullName '.git')) { throw '备份必须位于 Git 工作树外' }
            }
        }
        if ($entry.Key -eq 'WATCH_SIGNING_ROOT' -and ($value -eq $workspacePath -or $value.StartsWith($workspacePath + [IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase))) { throw '备份必须位于工作区外' }
    }
    foreach ($entry in $paths.GetEnumerator()) {
        if (!$entry.Value) { continue }
        $value = Get-WatchPath $entry.Value
        [Environment]::SetEnvironmentVariable($entry.Key,$value,'User')
        [Environment]::SetEnvironmentVariable($entry.Key,$value,'Process')
    }
}
[ordered]@{
    schema_version = 2
    signing_root_available = [bool]($SigningRoot -and (Test-Path -LiteralPath $SigningRoot -PathType Container))
    configured = [bool]($Configure -and !$missingRequired.Count)
    checked_at = [DateTimeOffset]::Now.ToString('o')
    workspace = $workspacePath
    profile = $Profile
    status = $(if ($missingRequired.Count) { 'missing_required_paths' } else { 'paths_present' })
    status_message = $(if ($missingRequired.Count) { '缺少必需路径，请检查缺失项。' } else { '所需路径已找到，尚未执行工具或验证设备。' })
    scope = '仅检查本地路径存在；未执行工具、查询设备、构建或验证运行结果。'
    documented_device = @{
        evidence_date = '2026-11-04/05'; source = 'WATCH5_DEVELOPMENT.md（历史基线，本次未查询设备）'
        model = 'M2505W1'; api = 34; pixels = '480x480'; density_dpi = 320; nominal_dp = '240x240'; abi = @('armeabi-v7a', 'armeabi')
    }
    checks = @($checks.ToArray())
    missing_required = @($missingRequired | ForEach-Object name)
    missing_optional = @($missingOptional | ForEach-Object name)
    next_step = $(if ($missingRequired.Count) { '检查指定路径和覆盖参数；不要重新下载全部工具，也不要据此判断手表离线。' } else { '读取项目当前状态，只运行与本次任务相关的构建和测试流程。' })
} | ConvertTo-Json -Depth 6
if ($missingRequired.Count) { exit 1 }
exit 0
