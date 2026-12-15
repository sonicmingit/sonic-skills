# 更新日志

## 2026-12-15 · 工作区交付副本、仓库边界与离线校验

- 对齐 AI Passport 工作区规则：在 `references/workspace-rules.md` 更新目录树，增补 `00-artifacts/`、`07-tools/`、`hardware-reference.md` 与 `.tools/` 边界说明，明确各项目源码 `baseline` 远程采用相对路径 `../../../03-sources/ai-passport`。
- 在 `SKILL.md` 与 `references/validation.md` 补充 `00-artifacts/<project-name>/` 最新全量镜像及同名说明（`06-templates/firmware-release.md`）同步流程，以及 `python 07-tools/check-workspace.py` 离线校验步骤。
- 对齐模型选择与分工规则：按六维难度与风险选择最低合理成本模型，宿主允许时默认子 Agent 实施、主 Agent 复核。
- 重算 `references/content-hashes.json` 摘要，并同步工作区交付快照 `06-templates/skills/sonic-dev-ai-passport/`。

## 2026-12-13 执行流程与边界检查

- 校验模板哈希和解压边界，隔离已有工程与新模板。

## 2026-11-13

- 恢复设备 Wi-Fi 配置热点和本地 Web 配置页的公开初始默认值，模板明确标记为初始配置，保留已有设备凭据。

- 共享技能及 Web 模板改用已有设备或本机私有配置中的访问密码，演示仅提示获取位置。
- 重算模板和技能文件的 SHA-256，登记仓库技能索引。

## 2026-11-07

- 首次创建 Sonic AI Passport 开发规范，整合原五个 passport 技能的实施、环境、构建、调试与授权测试流程。
- 纳入目录排序、稳定项目名、模型难度评估与设计交接、项目根目录运行截图、总结归档和设备固定访问密码。
- 收录用户选择的电脑第一版/手机第二版通用 Web 配置模板，定义稳定热点后缀、扫描与配对契约及离线资源规则。
- 明确保留 mock 接口、视觉密度待验和真实硬件未验边界，不把模板当成生产固件。
