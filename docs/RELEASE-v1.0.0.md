# FlowForm v1.0.0 发布说明

> 发布日期：2026-12-02
> 版本：v1.0.0（后端 `app.__version__`、前端 `package.json` 已同步）
> 定位：单组织内部低代码表单 + 审批流平台的首次正式发布。

## 发布范围

一期 M1–M6、二期 M7–M10、三期 M11–M16 已实现，主要包括：

- **表单设计器**：全控件、布局/展示控件、联动规则、版本化发布；运行中追加字段。
- **流程设计器**：顺序/条件/并行/会签/或签/填写/抄送/结束；发起人指定审批人、防自审开关、流程配置 JSON 导出导入。
- **权限与安全**：节点×字段权限矩阵、hidden 字段全链路裁剪、快照回放、JWT + 改密/停用即时失效、IDOR/CSV 注入/上传白名单防护。
- **审批处理**：同意/驳回/退回/撤回/终止；转办与委托；消息通知、首页与工作台。
- **检索归档**：业务字段筛选、实例管理、归档台账、CSV 导出（含动态列）、A4 打印。
- **部署**：Docker Compose，PostgreSQL 16（默认）/ MySQL 8 / SQLite（开发）。

## 质量状态（2026-12-02 收尾）

| 门禁 | 结果 |
|---|---|
| G0 单元/集成/构建 | 477 pytest + 146 vitest，ruff / vue-tsc / build 全绿 |
| G1 API 黑盒 | 104 passed + 3 MySQL-only skipped |
| G2 浏览器旅程 | 46 条自动化；收尾 @p0 44/44 通过 |
| G3 引擎不变量 | 200 轮随机序列通过 |
| 环境与人工验收 | Docker PG16/MySQL 8 部署与迁移、UAT 最终走查、A4 打印由产品负责人确认通过 |

## 升级与部署

- 数据库迁移：`bash scripts/migrate.sh`（等价 `alembic upgrade head`）；空库与升级迁移均已验证。
- 部署：`bash scripts/docker-up.sh`（默认 PostgreSQL 16）或 `bash scripts/docker-up.sh --mysql`。
- 系统名称：通过 `APP_NAME` 配置，公开 `GET /api/v1/meta` 下发。
- 离线部署见 `docs/OFFLINE-DEPLOY.md`。

## 已知限制与后续计划

- P1 未完成：共享表格（SHEET-01）、AI 生成表单/流程（AI-01）、移动端其余页面（MOBILE-01）。
- 仍需补充的验证：UTC/Asia-Shanghai 时区边界（ENV-03）、1k/10k 性能基线（PERF-01）、MySQL 并发专项（CONC-01）、内网镜像包（OFFLINE-01）、归档列序口径（FORMAT-01）。
- 详细状态与排期见 `docs/PROJECT-PLAN.md` 与 `testing/acceptance/ACCEPTANCE-MATRIX.md`。

## 验证入口

```bash
bash scripts/check.sh && bash scripts/api.sh && bash scripts/e2e.sh @p0 && bash scripts/invariants.sh
```

测试说明见 `testing/README.md`。
