# t3-config.ps1
# T3 Code 配置备份 / 恢复 / 同步脚本
# 属于技能：sonic-ops-T3配置同步
#
# 用法：
#   .\t3-config.ps1 backup             备份当前配置
#   .\t3-config.ps1 backup "备注"       备份并附带备注
#   .\t3-config.ps1 restore            恢复最近一次备份
#   .\t3-config.ps1 restore <时间戳>   恢复指定备份（时间戳格式 yyyyMMdd-HHmmss）
#   .\t3-config.ps1 list               列出所有备份
#   .\t3-config.ps1 set-dir <路径>     设置备份目录（保存到本机配置）
#   .\t3-config.ps1 show-dir           查看当前备份目录
#   .\t3-config.ps1 help               显示帮助

[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [ValidateSet('backup', 'restore', 'list', 'set-dir', 'show-dir', 'help')]
    [string]$Command = 'help',

    [Parameter(Position = 1)]
    [string]$Argument,

    [switch]$IncludeUserData
)

$ErrorActionPreference = 'Stop'

# ---------- 路径与常量 ----------
$ScriptDir  = Split-Path -Parent $MyInvocation.MyCommand.Path
$DesktopDataDir = Join-Path $env:APPDATA 't3code-v2'
$ServerDataDir  = Join-Path $env:USERPROFILE '.t3\userdata'
$ConfigDir  = Join-Path $env:LOCALAPPDATA 't3-config-sync'
$ConfigFile = Join-Path $ConfigDir 'config.json'

# 建议默认备份目录；首次使用须由用户确认并写入本机配置
$DefaultBackupDir = if ($env:OneDrive) {
    Join-Path $env:OneDrive 'Backup\AI\t3code'
} else {
    $null
}

# 备份时跳过的可再生成缓存目录（按目录名匹配）
$ExcludeDirs = @(
    'Cache',
    'Code Cache',
    'DawnGraphiteCache',
    'DawnWebGPUCache',
    'GPUCache',
    'GPUPersistentCache',
    'GrShaderCache',
    'ShaderCache'
)

# ---------- 工具函数 ----------
function Write-Step { param([string]$Msg) Write-Host "[T3配置同步] $Msg" -ForegroundColor Cyan }
function Write-Warn { param([string]$Msg) Write-Host "[T3配置同步] $Msg" -ForegroundColor Yellow }
function Write-Err  { param([string]$Msg) Write-Host "[T3配置同步] $Msg" -ForegroundColor Red }

# 首次使用必须先确认目录并保存到本机配置
function Assert-BackupDirConfirmed {
    if (-not (Test-Path $ConfigFile)) {
        if ($DefaultBackupDir) {
            throw "首次使用，请先确认建议备份目录：$DefaultBackupDir。确认后运行 set-dir 保存目录，再重试。"
        }
        throw "未找到 OneDrive 环境变量。请先指定并确认备份目录，再运行 set-dir 保存选择。"
    }
    try {
        $cfg = Get-Content $ConfigFile -Raw | ConvertFrom-Json
        if (-not $cfg.backupDir) { throw "未保存已确认的目录。" }
    } catch {
        throw "本机备份目录配置无效，请重新确认目录并运行 set-dir 保存。"
    }
}

# 读取当前备份目录：优先本机配置文件，其次建议默认目录
function Get-BackupDir {
    if (Test-Path $ConfigFile) {
        try {
            $cfg = Get-Content $ConfigFile -Raw | ConvertFrom-Json
            if ($cfg.backupDir) { return $cfg.backupDir }
            throw "本机配置中没有已确认的备份目录。"
        } catch {
            throw "无法读取已确认的备份目录，请重新设置：$($_.Exception.Message)"
        }
    }
    if ($DefaultBackupDir) { return $DefaultBackupDir }
    throw "未找到 OneDrive 环境变量，请先指定并确认备份目录。"
}

# 设置备份目录并保存到本机配置
function Set-BackupDir {
    param([string]$Path)
    if (-not $Path) { throw "请提供已确认的备份目录路径。" }
    if (-not [System.IO.Path]::IsPathRooted($Path)) { throw "请提供完整目录路径。" }
    $full = [System.IO.Path]::GetFullPath($Path)
    if (-not (Test-Path $ConfigDir)) { New-Item -ItemType Directory -Path $ConfigDir -Force | Out-Null }
    @{ backupDir = $full } | ConvertTo-Json | Set-Content -Path $ConfigFile -Encoding UTF8
    Write-Step "备份目录已设置为：$full"
}

# 检测桌面客户端及 T3 后台服务进程。后台服务会持续写入 userdata 中的 SQLite 数据库。
function Get-T3Processes {
    Get-CimInstance Win32_Process -ErrorAction Stop |
        Where-Object {
            $_.Name -like 'T3 Code*' -or
            $_.Name -match '^t3code(-server)?(\.exe)?$' -or
            ($_.ExecutablePath -and $_.ExecutablePath -match 't3code') -or
            ($_.CommandLine -and $_.CommandLine -match '(?i)t3code.*server|[\\/]t3(\.exe)?\s+(server|service)')
        }
}

function Get-T3RunningTasks {
    Get-ScheduledTask -ErrorAction Stop |
        Where-Object { ($_.TaskName -match '(?i)t3code|t3-code') -and $_.State -eq 'Running' }
}

# 校验 T3 Code 已退出（恢复前必须）
function Assert-T3Closed {
    param([string]$Action)
    $procs = Get-T3Processes
    $tasks = Get-T3RunningTasks
    if ($procs -or $tasks) {
        if ($procs) { Write-Err "检测到 T3 Code 客户端或服务进程（$(@($procs).Count) 个）。" }
        if ($tasks) { Write-Err "检测到 T3 Code 后台任务仍在运行（$(@($tasks).Count) 个）。" }
        Write-Err "请退出 T3 Code，并停止仍在运行的 T3 后台服务，再执行 $Action。"
        throw "T3 Code 客户端或后台服务仍在运行，无法继续 $Action。"
    }
}

function Get-BackupsRoot {
    $root = [IO.Path]::GetFullPath((Join-Path (Get-BackupDir) 'backups'))
    foreach ($path in @($DesktopDataDir, $ServerDataDir)) {
        $data = [IO.Path]::GetFullPath($path).TrimEnd('\') + '\'
        if (($root + '\').StartsWith($data, 'OrdinalIgnoreCase') -or $data.StartsWith(($root + '\'), 'OrdinalIgnoreCase')) {
            throw '备份路径与数据目录重叠。'
        }
    }
    return $root
}

# 列出已存在的备份目录（按时间戳升序）
function Get-ExistingBackups {
    $root = Get-BackupsRoot
    if (-not (Test-Path $root)) { return @() }
    Get-ChildItem -LiteralPath $root -Directory -ErrorAction Stop |
        Where-Object { $_.Name -match '^\d{8}-\d{6}$' } |
        Sort-Object Name
}

# ---------- 命令实现 ----------
function Invoke-Backup {
    param([string]$Note, [switch]$IncludeUserData)
    Assert-BackupDirConfirmed
    Assert-T3Closed -Action '备份'

    if (-not (Test-Path $DesktopDataDir)) {
        throw "未找到 T3 Code 桌面数据目录：$DesktopDataDir"
    }

    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $dest  = Join-Path (Get-BackupsRoot) $stamp
    while (Test-Path $dest) {
        Start-Sleep -Milliseconds 1100
        $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
        $dest  = Join-Path (Get-BackupsRoot) $stamp
    }
    $final = $dest
    $dest = "$final.partial-$([guid]::NewGuid())"
    [IO.Directory]::CreateDirectory($dest) | Out-Null

    $excludeArgs = @()
    foreach ($d in $ExcludeDirs) { $excludeArgs += '/XD'; $excludeArgs += $d }

    $included = [System.Collections.Generic.List[string]]::new()
    $sources = @(@{ Name = 'desktop'; Path = $DesktopDataDir })
    if ($IncludeUserData) {
        $sources += @{ Name = 'userdata'; Path = $ServerDataDir }
    } else {
        Write-Step '按本次选择跳过服务端 userdata（聊天数据库、附件和服务端设置）。'
    }

    foreach ($source in $sources) {
        if (-not (Test-Path $source.Path)) {
            if ($source.Name -eq 'userdata') {
                Write-Warn "未找到服务端用户数据目录，聊天记录和服务端附件不会包含在本次备份中：$($source.Path)"
                continue
            }
            throw "未找到 T3 Code 桌面数据目录：$($source.Path)"
        }

        $sourceDest = Join-Path $dest $source.Name
        New-Item -ItemType Directory -Path $sourceDest -Force | Out-Null
        Write-Step "备份 $($source.Name)：$($source.Path) -> $sourceDest"
        $options = @()
        if ($source.Name -eq 'desktop') { $options = $excludeArgs }
        robocopy $source.Path $sourceDest /XJ /E /COPY:DAT /R:1 /W:1 /NFL /NDL /NP @options | Out-Null
        $rc = $LASTEXITCODE
        if ($rc -ge 16 -or (($rc -band 8) -ne 0)) { throw "备份 $($source.Name) 复制失败，robocopy 返回码 $rc" }
        if (!(Get-ChildItem -LiteralPath $sourceDest -Recurse -Force -File | Select-Object -First 1)) {
            throw "备份内容为空，停止发布：$sourceDest"
        }
        $included.Add($source.Name)
    }

    # 写入备份清单（含备注；恢复时会跳过该文件，不会带入配置目录）
    $manifest = [ordered]@{
        timestamp = $stamp
        format    = 2
        sources   = $included.ToArray()
        note      = $Note
        createdBy = 'sonic-ops-t3-config-sync'
    }
    $manifest | ConvertTo-Json | Set-Content -Path (Join-Path $dest 'backup-manifest.json') -Encoding UTF8

    [IO.Directory]::Move($dest, $final)
    Write-Step "备份完成：$final"
    if ($Note) { Write-Step "备注：$Note" }
    Write-Step "备份目录：$(Get-BackupDir)"
}

function Invoke-Restore {
    param([string]$Stamp)
    Assert-BackupDirConfirmed
    Assert-T3Closed -Action '恢复'

    $backups = @(Get-ExistingBackups)
    if ($backups.Count -eq 0) { throw "没有找到任何备份，请先执行备份。" }

    if ($Stamp) {
        $target = $backups | Where-Object { $_.Name -eq $Stamp } | Select-Object -First 1
        if (-not $target) { throw "找不到时间戳为 $Stamp 的备份。" }
    } else {
        $target = $backups | Select-Object -Last 1
    }

    # 新备份使用 desktop/ 与 userdata/ 子目录；旧版备份根目录本身就是桌面数据。
    $desktopBackup = Join-Path $target.FullName 'desktop'
    $userdataBackup = Join-Path $target.FullName 'userdata'
    $manifestPath = Join-Path $target.FullName 'backup-manifest.json'
    $manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($manifest.timestamp -ne $target.Name -or $manifest.createdBy -ne 'sonic-ops-t3-config-sync') {
        throw '备份清单来源或时间戳不符，停止恢复。'
    }
    $legacyBackup = $null -eq $manifest.format -or $manifest.format -eq 1
    $restoreUserData = $false
    if ($legacyBackup) {
        if ((Test-Path -LiteralPath $desktopBackup) -or (Test-Path -LiteralPath $userdataBackup)) { throw '旧版清单与目录不符。' }
    } else {
        if ($manifest.format -ne 2 -or $manifest.sources -isnot [array] -or $manifest.sources -notcontains 'desktop' -or
            @($manifest.sources | Where-Object { $_ -notin 'desktop','userdata' }).Count -gt 0) { throw '未知备份格式或缺少桌面数据。' }
        $restoreUserData = $manifest.sources -contains 'userdata'
        if ($restoreUserData -ne (Test-Path -LiteralPath $userdataBackup -PathType Container)) { throw 'userdata 与清单不符。' }
    }
    $paths = @($target.FullName, $DesktopDataDir)
    if ($restoreUserData) { $paths += $ServerDataDir }
    foreach ($path in $paths) {
        if (Test-Path -LiteralPath $path) {
            if ((Get-Item -LiteralPath $path -Force).LinkType -in 'Junction','SymbolicLink') { throw "拒绝目录链接：$path" }
            if (Get-ChildItem -LiteralPath $path -Force -Recurse | Where-Object { $_.LinkType -in 'Junction','SymbolicLink' } | Select-Object -First 1) { throw '数据内有链接，请人工核对。' }
        }
    }

    if ($legacyBackup) {
        $desktopBackup = $target.FullName
        Write-Warn '这是旧版备份，只包含桌面客户端数据；恢复时会保留当前服务端 userdata（包括聊天记录）。'
    }

    $restorePairs = @(@{ Name = 'desktop'; Backup = $desktopBackup; Target = $DesktopDataDir })
    if ($restoreUserData) {
        $restorePairs += @{ Name = 'userdata'; Backup = $userdataBackup; Target = $ServerDataDir }
    } elseif (-not $legacyBackup) {
        Write-Warn '该备份不含 userdata；现有聊天记录和服务端数据将保留。'
    }

    # 先复制到各自同卷的独立目录。所有副本就绪后才切换，失败时恢复旧目录。
    $runId = [guid]::NewGuid().ToString('N')
    foreach ($pair in $restorePairs) {
        $pair.Stage = "$($pair.Target).stage-$runId"
        $pair.Old = "$($pair.Target).old-$runId"
        $options = @()
        if ($legacyBackup) { $options = @('/XF','backup-manifest.json') }
        robocopy $pair.Backup $pair.Stage /E /XJ /COPY:DAT /R:1 /W:1 /NFL /NDL /NP @options | Out-Null
        if ($LASTEXITCODE -ge 8 -or !(Get-ChildItem -LiteralPath $pair.Stage -Recurse -File -Force | Select-Object -First 1)) {
            throw "恢复副本为空或复制失败，原目录未切换：$($pair.Stage)"
        }
    }
    if (Test-Path -LiteralPath $DesktopDataDir) {
        Invoke-Backup -Note '恢复前的自动备份' -IncludeUserData:$restoreUserData
    } elseif ($restoreUserData -and (Test-Path -LiteralPath $ServerDataDir)) {
        throw '仅存在服务端数据，请先单独保护该目录再恢复。'
    }
    Assert-T3Closed -Action '切换目录'
    $started = @()
    try {
        foreach ($pair in $restorePairs) {
            if ([IO.Directory]::Exists($pair.Target)) {
                [IO.Directory]::Move($pair.Target, $pair.Old)
                Write-Step "保留原目录：$($pair.Old)"
            }
            $started += $pair
            [IO.Directory]::Move($pair.Stage, $pair.Target)
            $pair.Switched = $true
        }
    } catch {
        [array]::Reverse($started)
        foreach ($pair in $started) {
            try {
                if ($pair.Switched) { [IO.Directory]::Move($pair.Target, $pair.Stage) }
                if ([IO.Directory]::Exists($pair.Old)) { [IO.Directory]::Move($pair.Old, $pair.Target) }
            } catch { Write-Err "自动回退失败，保留现场：$($pair.Old)" }
        }
        throw
    }

    Write-Step "恢复完成，请重新打开 T3 Code。"
}

function Invoke-List {
    Assert-BackupDirConfirmed
    Write-Step "备份目录：$(Get-BackupDir)"
    $backups = @(Get-ExistingBackups)
    if ($backups.Count -eq 0) {
        Write-Host "（暂无备份）"
        return
    }
    Write-Host ''
    Write-Host ('{0,-20} {1,12}   {2}' -f '时间戳', '大小', '备注')
    Write-Host ('{0,-20} {1,12}   {2}' -f '--------', '----', '----')
    foreach ($b in $backups) {
        $size = (Get-ChildItem $b.FullName -Recurse -File -ErrorAction SilentlyContinue | Measure-Object -Property Length -Sum).Sum
        $sizeMb = if ($size) { '{0:N1} MB' -f ($size / 1MB) } else { '0 MB' }
        $note = ''
        $mf = Join-Path $b.FullName 'backup-manifest.json'
        if (Test-Path $mf) {
            try { $m = Get-Content $mf -Raw | ConvertFrom-Json; $note = $m.note } catch {}
        }
        Write-Host ('{0,-20} {1,12}   {2}' -f $b.Name, $sizeMb, $note)
    }
    Write-Host ''
    Write-Host '恢复最近一次：t3-config.ps1 restore'
    Write-Host '恢复指定备份：t3-config.ps1 restore <时间戳>'
}

function Invoke-ShowDir {
    Assert-BackupDirConfirmed
    Write-Step "当前备份目录：$(Get-BackupDir)"
    if (Test-Path $ConfigFile) {
        Write-Host "（来自本机配置 $ConfigFile）"
    } else {
        Write-Host "（使用默认目录）"
    }
}

function Show-Help {
    Write-Host @"
用法：t3-config.ps1 <命令> [参数]

命令：
  backup            备份桌面配置（默认不包含 userdata）
  backup <备注>     备份桌面配置并附带备注
  backup -IncludeUserData  同时备份服务端 userdata（聊天数据库、附件等）
  restore           恢复最近一次备份
  restore <时间戳>  恢复指定备份（时间戳格式 yyyyMMdd-HHmmss）
  list              列出所有备份
  set-dir <路径>    设置备份目录（保存到本机配置）
  show-dir          查看当前备份目录
  help              显示本帮助

桌面数据：$DesktopDataDir
服务端用户数据（对话数据库、附件等）：$ServerDataDir
默认备份目录：$DefaultBackupDir
"@
}

# ---------- 入口 ----------
try {
    switch ($Command) {
        'backup'   { Invoke-Backup -Note $Argument -IncludeUserData:$IncludeUserData }
        'restore'  { Invoke-Restore -Stamp $Argument }
        'list'     { Invoke-List }
        'set-dir'  { Set-BackupDir -Path $Argument }
        'show-dir' { Invoke-ShowDir }
        'help'     { Show-Help }
    }
} catch {
    Write-Err $_.Exception.Message
    exit 1
}
