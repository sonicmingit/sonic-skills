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
    [string]$Argument
)

$ErrorActionPreference = 'Stop'

# ---------- 路径与常量 ----------
$ScriptDir  = Split-Path -Parent $MyInvocation.MyCommand.Path
$SourceDir  = Join-Path $env:APPDATA 't3code-v2'
$ConfigDir  = Join-Path $env:USERPROFILE '.config\t3-config-sync'
$ConfigFile = Join-Path $ConfigDir 'config.json'

# 默认备份目录：<OneDrive>\Sync\AI\t3code；缺少 OneDrive 环境变量时回退到固定路径
if ($env:OneDrive) {
    $DefaultBackupDir = Join-Path $env:OneDrive 'Sync\AI\t3code'
} else {
    $DefaultBackupDir = 'V:\OneDrive\Sync\AI\t3code'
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

# 读取当前备份目录：优先本机配置文件，其次默认目录
function Get-BackupDir {
    if (Test-Path $ConfigFile) {
        try {
            $cfg = Get-Content $ConfigFile -Raw | ConvertFrom-Json
            if ($cfg.backupDir) { return $cfg.backupDir }
        } catch {
            Write-Warn "读取配置文件失败，改用默认目录：$($_.Exception.Message)"
        }
    }
    return $DefaultBackupDir
}

# 设置备份目录并保存到本机配置
function Set-BackupDir {
    param([string]$Path)
    if (-not $Path) { throw "请提供目录路径，例如：set-dir 'D:\T3Backup'" }
    $full = [System.IO.Path]::GetFullPath($Path)
    if (-not (Test-Path $ConfigDir)) { New-Item -ItemType Directory -Path $ConfigDir -Force | Out-Null }
    @{ backupDir = $full } | ConvertTo-Json | Set-Content -Path $ConfigFile -Encoding UTF8
    Write-Step "备份目录已设置为：$full"
}

# 检测 T3 Code 相关进程
function Get-T3Processes {
    Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -like 'T3 Code*' -or ($_.ExecutablePath -and $_.ExecutablePath -match 't3code') }
}

# 校验 T3 Code 已退出（恢复前必须）
function Assert-T3Closed {
    param([string]$Action)
    $procs = Get-T3Processes
    if ($procs) {
        Write-Err "检测到 T3 Code 正在运行（$($procs.Count) 个进程）。"
        Write-Err "请先完全退出 T3 Code，再执行 $Action。"
        throw "T3 Code 正在运行，无法继续 $Action。"
    }
}

function Get-BackupsRoot {
    Join-Path (Get-BackupDir) 'backups'
}

# 列出已存在的备份目录（按时间戳升序）
function Get-ExistingBackups {
    $root = Get-BackupsRoot
    if (-not (Test-Path $root)) { return @() }
    Get-ChildItem -Path $root -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '^\d{8}-\d{6}$' } |
        Sort-Object Name
}

# ---------- 命令实现 ----------
function Invoke-Backup {
    param([string]$Note)
    $procs = Get-T3Processes
    if ($procs) {
        Write-Warn "T3 Code 正在运行，备份结果可能不一致，建议先退出 T3 Code 再备份。"
    }

    if (-not (Test-Path $SourceDir)) {
        throw "未找到 T3 Code 配置目录：$SourceDir"
    }

    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $dest  = Join-Path (Get-BackupsRoot) $stamp
    New-Item -ItemType Directory -Path $dest -Force | Out-Null

    Write-Step "开始备份：$SourceDir -> $dest"

    $excludeArgs = @()
    foreach ($d in $ExcludeDirs) { $excludeArgs += '/XD'; $excludeArgs += $d }

    robocopy $SourceDir $dest /E /COPY:DAT /R:1 /W:1 /NFL /NDL /NP @excludeArgs | Out-Null
    $rc = $LASTEXITCODE
    if ($rc -ge 16) { throw "备份复制失败，robocopy 返回码 $rc" }
    if (($rc -band 8) -ne 0) {
        Write-Warn "部分文件未能复制（返回码 $rc），通常是 T3 Code 运行中锁定的临时文件；其余配置已备份。若要完整一致，请退出 T3 Code 后再备份。"
    }

    # 写入备份清单（含备注；恢复时会跳过该文件，不会带入配置目录）
    $manifest = [ordered]@{
        timestamp = $stamp
        source    = $SourceDir
        note      = $Note
        createdBy = 'sonic-ops-t3-config-sync'
    }
    $manifest | ConvertTo-Json | Set-Content -Path (Join-Path $dest 'backup-manifest.json') -Encoding UTF8

    Write-Step "备份完成：$dest"
    if ($Note) { Write-Step "备注：$Note" }
    Write-Step "备份目录：$(Get-BackupDir)"
}

function Invoke-Restore {
    param([string]$Stamp)
    Assert-T3Closed -Action '恢复'

    $backups = Get-ExistingBackups
    if ($backups.Count -eq 0) { throw "没有找到任何备份，请先执行备份。" }

    if ($Stamp) {
        $target = $backups | Where-Object { $_.Name -eq $Stamp } | Select-Object -First 1
        if (-not $target) { throw "找不到时间戳为 $Stamp 的备份。" }
    } else {
        $target = $backups | Select-Object -Last 1
    }

    # 恢复前先把当前配置备份一份，防止误操作
    Write-Step "恢复前先备份当前配置…"
    Invoke-Backup -Note '恢复前的自动备份'

    Write-Step "开始恢复：$($target.FullName) -> $SourceDir"

    if (Test-Path $SourceDir) {
        Get-ChildItem -Path $SourceDir -Force -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force
    } else {
        New-Item -ItemType Directory -Path $SourceDir -Force | Out-Null
    }

    robocopy $target.FullName $SourceDir /E /COPY:DAT /R:1 /W:1 /NFL /NDL /NP /XF backup-manifest.json | Out-Null
    $rc = $LASTEXITCODE
    if ($rc -ge 16) { throw "恢复复制失败，robocopy 返回码 $rc" }
    if (($rc -band 8) -ne 0) {
        Write-Warn "恢复时部分文件未能复制（返回码 $rc）。"
    }

    Write-Step "恢复完成，请重新打开 T3 Code。"
}

function Invoke-List {
    Write-Step "备份目录：$(Get-BackupDir)"
    $backups = Get-ExistingBackups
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
  backup            备份当前 T3 Code 配置
  backup <备注>     备份并附带备注
  restore           恢复最近一次备份
  restore <时间戳>  恢复指定备份（时间戳格式 yyyyMMdd-HHmmss）
  list              列出所有备份
  set-dir <路径>    设置备份目录（保存到本机配置）
  show-dir          查看当前备份目录
  help              显示本帮助

源目录：$SourceDir
默认备份目录：$DefaultBackupDir
"@
}

# ---------- 入口 ----------
try {
    switch ($Command) {
        'backup'   { Invoke-Backup -Note $Argument }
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
