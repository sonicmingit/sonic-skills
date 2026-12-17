---
name: sonic-rules-Docker部署规则
description: 为自研或第三方项目规划、生成和审查 Linux Docker 部署文件。每个项目同时提供 docker-compose.yaml、独立的 docker-run.sh 和部署 README，适用于源码构建和成品镜像部署。
---

# sonic-rules-Docker部署规则

## 交付范围

先确认用户要方案、审查、修改文件还是实际上线。只审查时列出文件位置、差异、风险和建议，不改文件。只准备文件时不连接服务器、不执行部署入口、不启动容器。实际上线、迁移或恢复交给 `$sonic-ops-规范部署`。

## 准备部署文件

1. 核实项目版本、镜像或构建方式、配置来源和持久化要求。自研项目优先复用仓库已有部署文件。第三方项目以对应版本的上游文档、镜像和示例为依据，保留上游结构，补齐本地部署文件。未知参数列为待确认项。
2. 按 [目录与配置规则](references/directory-rules.md) 分离源码、实例配置和业务数据。整理已有部署时保留版本、访问入口和资源身份，不自动迁移或升级。
3. **每个项目的部署根目录同时提供 `docker-compose.yaml` 和 `docker-run.sh`**。按 [启动入口与脚本规则](references/script-rules.md) 逐服务核对。默认用 Compose 管理，同一实例每次只选一种方式启动。自研 Git 源码项目另提供 `deploy.sh`。
4. 按 [部署说明模板](assets/deployment-readme.md) 编写根目录 `README.md`，说明两种入口的用法、前提和切换注意事项。修改任一入口时同步检查另一份及说明。

## 交付检查

检查相对路径、挂载、配置来源和敏感信息。条件允许时用实际参数执行 `docker compose -f docker-compose.yaml config --quiet`，用 `bash -n` 逐个检查 Bash 文件。报告文件清单、两种方式的差异、已做检查与未验证项。静态检查不能证明上线成功。
