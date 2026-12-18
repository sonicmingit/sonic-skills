---
name: sonic-dev-小米手表开发
description: "开发、修复或移植国行 Xiaomi Watch 5 的 Android APK，复用已验证的原生工程、圆屏布局、资源加载和 BLE 排错经验。用于 mi-watch-dev 工作区接手、签名备份核验、外部 APK 同步、新建手表应用和真机问题诊断；不用于 REDMI Watch 5、海外 Wear OS 或 Vela 应用。"
---

# sonic-dev-小米手表开发

首次使用按下文配置环境。文档预检不要求构建工具。操作旧样例前另核对其入口。仅在宿主允许且分工有收益时委派，否则按相同设计和验收条件本机执行。

把新需求推进到可构建、可安装、验证边界明确的 APK；优先复用本机证据，减少重新搜参数、找工具和试错。适用基线来自 2026-11-04/05 的国行 eSIM 实机，不把历史事实当作当前设备在线状态。

## 使用方法

在新聊天中调用 `$sonic-dev-小米手表开发`，并说明应用需求和目标工作目录。例如：“使用 $sonic-dev-小米手表开发，在当前手表工作区开发一个倒计时应用，支持开始、暂停和重置。”技能提供已验证的设备基线、工程入口和排错流程。

若技能列表尚未刷新，直接读取本 `SKILL.md`。本技能不包含 Android SDK、JDK、业务源码或个人签名；资料不可达时按下面说明处理，不冒充已经完成工程检查。

## 开发目录与接手

关联工作区为 [sonicmingit/mi-watch-dev](https://github.com/sonicmingit/mi-watch-dev)。以用户指定目录为准。从所在目录向上找到同时包含 `AGENTS.md`、`README.md` 和 `02-tools/check-workspace.py` 的框架根，支持独立项目内的嵌套 Git 根和不同 worktree。先读当前检出的工作区规则与项目索引，再读项目 README、项目规则和最新交接。目录迁移时以当前分支为准。

- `03-projects/` 放独立仓库，框架只跟踪占位文件。`05-apps/` 放随主仓库提交的应用，禁止嵌套仓库。项目标识统一以 `mi-watch` 开头，跨目录唯一。检查各仓库状态并分别提交。
- `04-links/` 登记外部项目。按 `LINKING.md` 维护项目路径与最新源包，按 `SYNC.md` 核对并同步副本。手表工作区只管理 `04-links/` 的登记信息和 `00-artifacts/` 的交付副本。除非用户明确要求操作外部仓库，否则“所有项目”“所有分支”和批量检查、提交、合并、推送均排除链接项目的原仓库。按需只读核对发布来源，不修改外部源码、脚本或 Git 状态，不代为构建或发布。
- 开发、签名、换机和交付前执行[签名与交付](references/delivery.md)。签名密钥按包名存放在备份根，打包前先到备份根按包名查找清单并读该包目录的 `README.md`；口令从本机环境变量读取，读不到就提示需要设置的变量名。框架提供 `02-tools/check-signing.py` 时用它检查已有交付包。历史项目先按签名与交付中的迁移流程区分目录、库口令和私钥可用性。按目标应用和发行渠道分别判断，其他应用的备份缺项单独报告。
- 交付到 `00-artifacts/<项目标识>/`，按 `01-docs/templates/APK_RELEASE.md` 配同名说明。核对版本、证书、对齐和源包与副本 SHA-256 后，仅替换同变体旧交付对。更新根索引，执行 `python 02-tools/check-workspace.py`。设备证据与待测项分开记录。
- 工作区外的独立应用沿用其项目流程。用户指定独立目录时在指定目录开发。

### 首次配置和日常预检

所有工具路径相对于当前工作区，技能文件相对于实际加载的 SKILL.md。用 PowerShell 7.2+，将 `$skillRoot` 设为本技能目录，在目标工作区内执行。先读当前环境，不重复询问已配置的项目。脚本优先识别当前目录祖先中的工作区，再回退到 WATCH_WORKSPACE_ROOT。显式指定 -Workspace 时优先使用它。

```powershell
& "$skillRoot/scripts/preflight.ps1" -Profile docs
& "$skillRoot/scripts/preflight.ps1" -Profile ui
# 首次使用或换机，核对目标工作树和工具后保存当前用户的非敏感路径
& "$skillRoot/scripts/preflight.ps1" -Configure -Workspace . -Profile ui
```

- 缺项时只补对应参数。工作区用 -Workspace，JDK 用 -Jdk，SDK 用 -AndroidSdk，分开安装时用 -BuildTools 和 -PlatformJar，设备工具用 -AdbPath，签名备份根用 -SigningRoot。相对路径从命令运行目录解析。
- 对应变量为 WATCH_WORKSPACE_ROOT、WATCH_JDK、WATCH_ANDROID_SDK、WATCH_BUILD_TOOLS、WATCH_PLATFORM_JAR、WATCH_ADB 和 WATCH_SIGNING_ROOT。优先使用显式参数和 WATCH_*，再查 JAVA_HOME、ANDROID_SDK_ROOT、ANDROID_HOME、PATH 及本机签名配置。切换 SDK 时同步确认工具版本。只有 -Configure 会写入当前进程和 Windows 用户环境，其他已启动的进程需要重新打开。令牌和设备序列号不持久化；签名口令由用户自己设置在本机环境变量 `WATCH_STORE_PASSWORD`（必要时 `WATCH_KEY_PASSWORD`），技能和脚本只读取、不记录、不代为保存。
- ui、ble、port 检查构建工具，docs 只检查文档入口。路径存在不代表已构建、可签名或设备在线。未找到当前框架时按目标仓库规则处理，可显式传 -Workspace . 检查独立工程。旧资料仅按需通过 WATCH_HISTORY_ROOT 定位。
- 当前设备知识库见工作区 `01-docs/xiaomi-watch5/README.md`。新建项目先运行 `python 02-tools/new-watch-app.py mi-watch-demo --mode main --package cn.example.watchdemo --title 示例 --dry-run`，用实际参数替换示例，确认未占用后去掉 --dry-run。main 随主仓库，independent 初始化独立仓库，已有外部项目按 04-links 登记。模板构建只产出未签名包，首次签名遵守 [签名与交付](references/delivery.md)。
- 接收外部项目发布的产物前核对 WATCH_WORKSPACE_ROOT 指向预期工作树。已接入的同步脚本调用工作区 `02-tools/sync-external.py`，先预演再核对版本、来源和交付索引。没有脚本时按 `04-links/SYNC.md` 操作。

## 先设计，再选模型委派开发

此规则用于手表应用进入代码实现或修复阶段；仅调研、整理文档、维护本技能或复制已有 APK 时，不为了套流程启动开发子 Agent。

1. 主 Agent 先把需求与开发设计落盘，明确交互、实现方案、修改范围、依赖、异常路径、验证和交付标准；再进入代码开发。已有设计可复用补齐，小改用短设计说明，不重复做整套设计。使用 [设计与模型选型规则](references/design-and-model-selection.md) 准备交接材料。
2. 在开发设计中记录难度、主要未知项、可选模型与成本依据、最终模型及推理档位。依据当前平台实际开放的模型，选择能完成任务的最低合理成本方案；不能只因任务小就牺牲签名、数据和业务正确性，也不默认使用最高档模型。
3. 默认委派一个实施子 Agent。主 Agent 负责需求、设计、选型与针对风险的验收；子 Agent 按设计编码、执行适当验证并回交结果。只传递必要的设计、规则、相关源码与证据，明确修改边界和停止条件，避免继承整段无关聊天或重复侦测环境。平台不支持子 Agent 或不能选择目标模型时如实说明，提出可执行替代方案，不假装已切换模型。
4. 当前用户已授权按难度初选模型，不为正常选型反复询问。实施后若需要升级到更高成本模型或推理档位，先说明失败证据、已尝试的修正、升级作用及预计工作范围，询问用户是否升级；未得到同意不自行升级或反复启动更多 Agent。设备、权限、凭据或需求缺失先解决对应条件，不把升级模型当作通用补救。
5. 实施子 Agent 回交后由主 Agent 核对改动和验收证据，更新设计中的模型决策与实际完成情况，再交付；不把子 Agent 的“已完成”直接当实测结论。

## 选择复用入口

以下路径相对历史资料根。先查目标项目和共用资料，再按需复用可访问的旧工程。当前版本、授权和暂停状态始终回到专项记录读取，不写死在技能中。

| 当前任务 | 读取与复用 |
| --- | --- |
| 新建原生 APK | 工程手册 §2–4；`tesla-watch/preview-apk/build.ps1`、`AndroidManifest.xml`、`src/`。复制前去掉 Tesla 文案、资产、包名和模拟业务，不把整套车控原型当通用模板 |
| 圆屏布局/手势 | 工程手册 §5；`tesla-watch/preview-apk/qa/home-0.10-review.md` 与原生 View 实现；HTML 预览不能代替手表截图 |
| 图片缺失/WebView失败 | 工程手册 §6；`tesla-watch/preview-apk/design/RESOURCES_0.7.md`。先分文件打开、解码、绘制，旧资产缺失的精确根因未证实 |
| BLE或外设通信 | 工程手册 §7；`tesla-watch/ble-app/README.md`、`test.ps1`、`tesla-watch/probe/TEST_GUIDE.md`。会话认证与实际控制是否实现以最新记录为准 |
| 第三方 APK 移植/手机联动 | 工程手册 §8；`watch/analysis/ninebot-rea/COMPATIBILITY_RESULT.md`、`watch/analysis/ninebot-phone/bridge-probe/SESSION_2026-11-05.md` 及后续记录。固定 APK 补丁不可跨版本照搬 |
| 汇总/交接 | 工程手册 §9、`docs/watch5/PROJECT_TEMPLATE.md`；更新目标项目 README 的当前状态，旧资料中的 `Agent.md` 仍用于追溯 |

## 已知基线及关键约束

- M2505W1、Android14/API34、480×480px、320dpi，名义全屏为 **240dp**；ABI 为 `armeabi-v7a, armeabi`。新设备/固件再核对，不因芯片支持64位就只提供arm64库。
- 已验证 Java + Activity/View/Canvas 与 SDK 命令行构建。Kotlin/Compose/Gradle 可按用户需求采用，但需单独验收；不默认 GMS、Wear Data Layer、OMS 或 Vela 可用。
- 固定图片优先 `res/drawable-nodpi` + `R.drawable`，aapt2 先生成 R 再编译。`assets/` 合法；检查最终 APK 资源和已安装版本，避免反复换图片格式掩盖文件打开错误。WebView 初始化通用报错不证明 provider 缺失。
- Canvas 的480设计坐标需统一缩放及触摸逆变换。圆屏中部放宽、上下收窄；字号、返回、翻页触控范围、键盘和大字号分别检查。Canvas 不会自动补齐字体缩放和 TalkBack 语义。
- 构建工具和 JDK 按预检结果与目标项目版本要求选择。保留现有包名/签名/钥匙数据；新应用独立包名。复制前检查个人默认配置，不复制 `.private/`、已生成个人 APK 或账号数据。
- ADB 每条设备命令明确 `-s` 目标；不随意重启共享服务或清数据。真实设备地址每次确认，不能复用历史 IP。启动后查看当前版本截图，黑屏、表盘、logo和别的应用都不能作为验收。
- BLE 权限、扫描、连接、发现、订阅、认证、发送、结果分阶段，均有取消和超时；拒绝旧回调。写入/队列成功不等于外设执行成功，未认证回复不等于配对完成。
- 无设备时完成代码、协议测试、构建和资源检查，列出待实测项。安装、启动、通信、账号授权、真实业务分别给证据。个人 VIN/密钥/令牌不进入通用文档，截图保护不为验收而关闭。

涉及圆形图标、表冠、实体键、系统手势或多启动入口时，先读 [界面和交互约束](references/watch-ui.md)，验收覆盖边缘裁切、返回和入口切换。

## 测试文件与日志导出

- 每次运行前先指定输出目录。每个应用选用固定的应用名称作为单层目录名，电脑和手表使用同名目录，如 `Download/logs/按键与手势测试/`。电脑以当前工作区为基准，仅把生成的测试文件放入 `download/test/<应用名称>/`，测试日志及应用导出日志的本地副本放入 `download/logs/<应用名称>/`。禁止将测试产物散落在工作区根目录、源码目录、桌面或其他目录。按用途归类：测试生成的 XML、截图、模拟输入 JSON 归 test；诊断 JSON、logcat、错误报告归 logs。测试源码和正式 APK 按工程结构管理。
- 手表侧对应系统共享下载目录的 `Download/test/<应用名称>/` 和 `Download/logs/<应用名称>/`。所有应用内手动或自动导出（含诊断值、错误报告）统一写入后者，即使格式为 JSON、XML 或图片。Android 使用系统下载集合和相对路径 `Environment.DIRECTORY_DOWNLOADS + "/logs/" + appFolder + "/"`，不硬编码挂载点。写入成功再提示实际文件名和位置；失败清理本次半成品并报告错误，不改投其他目录。
- 所有日志文件名以生成端本地时间 `yyyyMMdd-HHmmss` 开头，精确到秒，保留真实扩展名，如 `20261106-142443.json`。同秒重试或并发写入时独占创建并追加序号（如 `20261106-142443-02.json`），不得覆盖既有文件。日志正文按需记录应用、版本和带时区的时间，避免写入令牌、密钥等敏感数据。
- 交付前检查测试脚本、ADB 截图/拉取目标和应用导出路径，实际验证同秒连续导出可分别打开。只清理本次创建的临时文件。历史文件沿用原路径，迁移或删除须另有要求。

每次新建、更新、签名、换机或交付 APK 前必须执行 [签名与交付](references/delivery.md)，先核对包名、版本、已有证书和备份。签名不匹配停止覆盖安装，不卸载清数据。

## 执行与收尾

新应用先跑通标题、图片、按钮、返回的最小原生页，再扩展业务。已有应用按请求做最小相关修改；不重新设计用户已确认的界面。新应用用项目模板记录要求，随后验证构建/签名/对齐/资源；需要上机时依现有授权安装核对。

缺少设备不必停止独立开发；但无账号/实体卡/现场条件时不能制造配对或控车成功。历史用户要求“两个 agent”、固定 MAC 或个人默认值不自动推广成新任务要求。汇总资料也不恢复其他暂停任务。

交付写明 APK 路径、版本、构建结果、实际验证和未覆盖范围；可复用的新结论写回工程手册，专项证据留在应用目录。

## 技能维护

唯一维护源位于当前 OneDrive 根目录下的 `AI/skills/sonic/sonic-dev-watch5/`。按 Sonic 规范从 `OneDrive`、`OneDriveConsumer`、`OneDriveCommercial` 环境变量定位；用户明确指定时使用指定位置，多候选或变量缺失按规范处理，不猜固定盘符。英文目录名与中文技能名不同。更新后核对当前 Agent 实际加载的技能目录，避免安装副本分叉。保存在 OneDrive 目录不等于已经确认云端同步。

修改本技能前先读取同级 `sonic-rules-skills/SKILL.md`；每次实际变更更新 [CHANGELOG.md](CHANGELOG.md)，完成检查后按规范同步到 `sonicmingit/sonic-skills`。仅调用本技能开发手表应用不触发技能发布流程。通用校验器的小写英文命名约定不等于平台实际限制，不能仅据此把中文名称改回英文。
