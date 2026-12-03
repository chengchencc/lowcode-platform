# 验收矩阵（需求 → 用例 → 结果）

> 本文件是 G1 验收的**唯一汇总口径**。`bash scripts/check.sh` 全绿、代码覆盖率、单元测试数量都不能替代这里。
>
> 用例设计规则见 `testing/acceptance/README.md`；场景基线见 `testing/plan/TEST-PLAN.md` §6。
> 最近更新：2026-12-02（收尾全量门禁：477 pytest + 146 vitest、API 104/104、E2E @p0 44/44、G3 200 轮全绿；两条 P0 E2E flaky 已稳定化——设计器发布状态断言改为精确匹配，发起页日期选择改为派发 click 并等面板收起后再断言。产品负责人同日确认 Docker PG/MySQL 迁移、A4 打印与 UAT 最终走查，ENV-01/02、UAT-01、PRINT-01 转 PASS；打印表单按设计列数还原并标签左置，E2E @p1 覆盖，打印预览确认；同日新增统一认证 OAuth 2.0（联软 XIAM，登录页双入口、Provider 可扩展），AUTH-02 转 PARTIAL；2026-12-03 生产 XIAM 登录联调通过，AUTH-02 转 PASS。2026-11-25 的 FLOW-04/ENV-04/TASK-08 等变更见各用例行）

## 0. 汇总

| 指标 | 数值 |
|---|---|
| P0 场景 | 44 |
| P1 场景 | 5 |
| 已设计用例 | 133 条 + 38 项非功能检查 |
| 已自动化 | G1 API 112 条 + 3 MySQL-only skipped；G2 E2E 48 条（@p0 门禁 46 条）；G3 随机序列 200 轮 |
| 最近一次执行通过率 | API 112/112（100%，3 条 MySQL-only skip）；E2E @p0 门禁 46/46（100%）；G3 200/200 |
| 未关闭 S1 / S2 | 0 / 0（BUG-API-001..016、BUG-UI-001..005 已修） |
| 待确认产品决策 | 0（D-01–D-04 已确认；D-05 默认执行） |

### 0.1 用例文件

| 文件 | 覆盖 | 数量 |
|---|---|---|
| `P0-CASES-01-DESIGN-PERM.md` | AUTH / ORG / FORM / FLOW / PERM | 40 条 |
| `P0-CASES-02-EXECUTION-EXCEPTION.md` | INIT / TASK / 驳回退回撤回终止 / CC / EXT / NOTIFY | 49 条 |
| `P0-CASES-03-SEARCH-SEC-NFR.md` | SEARCH / ARCHIVE / DASH / SEC / CONC + ENV/PERF/UAT | 43 条 + 38 项检查 |
| `P0-DECISIONS.md` | 已确认决策、实现默认、文档冲突 | — |

状态定义：

- `TODO`：未设计
- `DESIGNED`：用例已写，待执行
- `PARTIAL`：部分子用例已执行，尚未覆盖整个场景
- `AUTOMATED`：已进入 API/E2E 套件
- `PASS` / `FAIL`：最近一次执行结果
- `BLOCKED`：环境或依赖阻塞
- `N/A`：不适用或已由新用例替代

---

## 1. 认证、组织与派单

| 用例 ID | 优先级 | 需求来源 | 验收点 | 验证层 | 自动化位置 | 状态 | 最近结果 | 缺陷 |
|---|---|---|---|---|---|---|---|---|
| AUTH-01 | P0 | PRD F6.4；TECH §5.2 | 登录/登出/改密/停用；旧 token 立即失效；错误提示不泄露账号存在性 | API+E2E | `testing/api/test_auth.py` | PASS | R4: 登录/登出/改密/停用/重置密码 PASS | — |
| AUTH-02 | P1 | PRD F6.7；TECH §5.2.1；`docs/OAUTH-XIAM.md` | 统一认证 OAuth 2.0 授权码登录：保留本地登录；只匹配已有本地账号；state 防 CSRF、开放重定向/停用账号拒绝；参数与返回字段可配置 | API+E2E+vitest | `backend/tests/test_oauth.py`；`testing/api/test_oauth.py`；`frontend/src/__tests__/oauth.spec.ts`；`testing/e2e/specs/oauth.spec.ts` | PASS | 2026-12-03 生产 XIAM 联调通过；账号按 `userName` 匹配本地 `username`；state 存 localStorage 待处理列表（TTL/一次性消费），支持多标签/重复尝试 | — |
| ORG-01 | P0 | PRD F6.2；PRD §3.3.2 | 部门树、主管、角色成员维护；主管/角色派单解析正确 | API+E2E | `testing/api/test_org.py` | PARTIAL | R2: 向上查找/无主管兜底 PASS；角色成员变更/CRUD 待执行 | — |
| ORG-02 | P0 | PRD F6.2；R1 / D-01 | 已派任务保持原处理人；后续节点按最新组织解析，主管人可向上查找 | API+E2E | `testing/api/test_custom_flows.py` | PARTIAL | R6: 运行中换主管、已派不变、后续按新主管 PASS；部门移动/角色变更待执行 | — |

## 2. 表单设计与版本

| 用例 ID | 优先级 | 需求来源 | 验收点 | 验证层 | 自动化位置 | 状态 | 最近结果 | 缺陷 |
|---|---|---|---|---|---|---|---|---|
| FORM-01 | P0 | PRD F1.2–F1.7 | 全控件表单设计→发布→发起页渲染；子表/公式/级联/附件/人员正确 | API+E2E | `testing/api/test_form_controls.py` | PARTIAL | R14: 全控件发布/发起页/提交/公式/子表/人员部门/附件图片 PASS；设计器拖拽/预览待执行 | — |
| FORM-02 | P0 | PRD F1.5；F2.6 | 旧实例锁旧版；新流程锁最新已发布版；草稿不影响线上 | API+E2E | `testing/api/test_form_flow_design.py` | PARTIAL | R12: 版本发布/旧流程锁旧版/新流程锁新版 PASS；旧实例详情待执行 | — |
| FORM-03 | P0 | PRD F3.2；§7 安全 | 绕过前端直接调 API：hidden/必填/值规则仍被服务端拦截 | API | `testing/api/test_form_flow_design.py` | PARTIAL | R12: 必填缺失、草稿/提交伪造 hidden 值被拦 PASS；值规则/子表待执行 | BUG-API-012（已修） |
| FORM-04 | P0 | PRD F1.4；F2.3；PHASE2 M8/M9 | 布局/展示控件/联动规则在发起与审批视角的显隐/只读/必填正确 | E2E+vitest | `testing/api/test_form_rules.py`；`frontend/src/__tests__/render.spec.ts` | PARTIAL | R15: 布局列数/分区折叠/展示控件/联动规则隐藏+清空 PASS；R20（2026-11-25）：只读态标量字段统一纯文本（无禁用输入框/选择器/开关），设计器预览锁定 auto_fill/auto_number 与真实发起页一致 PASS；设计器拖拽/预览拖拽待执行 | BUG-UI-004（已修） |
| FORM-05 | P0 | PRD F1.5；F2.6 | 发布后不自动产生空草稿；打开设计器默认只读查看已发布版本；可显式新建草稿，也可删除未发布草稿 | E2E | `testing/e2e/specs/design.spec.ts` | PASS | 本轮：表单/流程发布后无新草稿，新建→删除草稿链路通过 | BUG-UI-002（已修） |

## 3. 流程设计与发布

| 用例 ID | 优先级 | 需求来源 | 验收点 | 验证层 | 自动化位置 | 状态 | 最近结果 | 缺陷 |
|---|---|---|---|---|---|---|---|---|
| FLOW-01 | P0 | PRD F2.1–F2.4；§3.3 | 顺序/条件/嵌套/并行/会签/或签/填写/抄送/结束全部可配置、可发布、可运行 | API+E2E | `testing/api/test_custom_flows.py` 等 | PARTIAL | R14: 审批/条件/并行 all/any/填写/抄送/结束跨用例 PASS；单流程全组合待执行 | — |
| FLOW-02 | P0 | PRD F2.7 | 孤儿节点、无审批人、引用不存在字段、空分支等不可发布，错误可定位 | API | `testing/api/test_flow_validation.py` | PARTIAL | R13: 无审批人发布拒绝 PASS；孤儿节点/字段引用/空分支待执行 | — |
| FLOW-03 | P0 | PRD F2.7；§7 | 深嵌套/100 节点/重名/删除被引用字段：行为明确，不产生 500 | API+手工 | `testing/api/test_flow_extreme.py` | PARTIAL | R15: 100 节点、重名节点 PASS；深嵌套/删除引用字段待执行 | — |
| FLOW-04 | P1 | PRD F2.9 | 流程配置在线导出/导入：导出含元信息与当前发布定义；导入生成草稿并绑定目标表单，组织引用保留待人工调整；调整后校验发布；编码冲突可控 | API+E2E | `testing/api/test_flow_import_export.py`；`testing/e2e/specs/design.spec.ts` | PASS | R22（2026-11-25）：API 往返（导出→导入草稿→校验→发布）与 E2E（导出下载、导入预选表单并进入设计器）PASS | — |

## 4. 权限与可见性

| 用例 ID | 优先级 | 需求来源 | 验收点 | 验证层 | 自动化位置 | 状态 | 最近结果 | 缺陷 |
|---|---|---|---|---|---|---|---|---|
| PERM-01 | P0 | PRD F2.3；§3.4 | 节点×字段 hidden/readonly/editable/required 正确；分区批量+单字段覆盖 | API+E2E | `testing/api/test_form_flow_design.py` | PARTIAL | R12: base hidden + 单字段 readonly/editable-required PASS；分区批量/条件覆盖待执行 | — |
| PERM-02 | P0 | PRD §3.4；§7 安全；D-04 | hidden 字段不出现在响应/快照/导出/打印；伪造提交值被过滤 | API+E2E | `testing/api/test_snapshots.py` | PARTIAL | R7: hidden key/值、导出、快照/对照 PASS；打印/附件待执行 | BUG-API-001/004/008（已修） |
| PERM-03 | P0 | PRD §2；§7；F6 | 参与者/管理员/设计者/无关人员四视角正确；越权 ID 返回 403/404 | API+E2E | `testing/api/test_permissions.py` | PARTIAL | R2: 无关人/设计者实例访问 PASS；快照/导出/任务 IDOR 待执行 | — |
| PERM-04 | P0 | PRD F3.2/F4.4；TECH M6 决策；D-04 | 附件下载权限：上传者/管理员/实例参与者；临时附件正确绑定；hidden 字段附件不可见 | API+E2E | `testing/api/test_hidden_attachment.py` | PARTIAL | R11: 临时/提交绑定/参与者/无关人/非法扩展名/hidden 附件元数据+下载 PASS；打印待执行 | BUG-API-009/010（已修） |
| PERM-05 | P0 | PRD F8.1；§3.4 | 流程级 `history_view` 可配置已办处理人打开运行中单据的字段范围：`own_nodes` 本人节点并集（默认）/ `full` 全部只读 / `start` 仅发起阶段；均只读，发起人视角不泄露补充字段；终态仍按归档视角 | API+E2E | `backend/tests/test_instances_api.py`、`testing/e2e/specs/permissions.spec.ts`、`testing/e2e/specs/design.spec.ts` | PASS | 本轮：三种策略后端单测、已办入口 E2E、设计器设置持久化 E2E 均通过；补运行中实例跟随当前发布版本（无需新单）用例 PASS | BUG-API-016（已修） |
| SEC-01 | P0 | PRD §7 安全 | IDOR：实例/任务/附件/模板/审计/导出接口逐一用无关用户访问 | API | `testing/api/test_security_extra.py` | PARTIAL | R14: 任务/模板/审计/终止/快照 IDOR PASS；附件/导出全接口待执行 | — |
| SEC-02 | P0 | PRD §7 安全；PHASE2 M10 | 富文本 XSS、CSV 注入、上传白名单/大小/路径穿越 | API+手工 | `testing/api/test_security_extra.py` | PARTIAL | R14: 富文本原始 HTML 拒绝、CSV 注入转义、上传白名单 PASS；路径穿越/大小待执行 | — |

## 5. 发起与提交

| 用例 ID | 优先级 | 需求来源 | 验收点 | 验证层 | 自动化位置 | 状态 | 最近结果 | 缺陷 |
|---|---|---|---|---|---|---|---|---|
| INIT-01 | P0 | PRD F2.5；F3.1 | 发起范围（全员/角色/部门）正确；无权限看不到入口，直接访问也被拒 | API+E2E | `testing/api/test_initiate_scope.py` | PARTIAL | R13: 角色范围、部门范围（含子部门）、直接访问拒绝 PASS；全员范围已由样例流程覆盖 | — |
| INIT-02 | P0 | PRD F3.2；F3.3；D-04 | 自动填充、标题字段、隐藏字段、只读字段、草稿保存/恢复正确 | API+E2E | `testing/api/test_initiate.py` | PARTIAL | R3: 发起页/草稿/提交 PASS；hidden schema 裁剪 PASS；其余待执行 | BUG-API-001（已修） |
| INIT-03 | P0 | PRD F3.4；§7 一致性 | 连点/刷新/网络重试只产生一个实例和一套任务 | API+E2E | `testing/api/test_initiate.py` | PARTIAL | R2: 单会话重复提交 PASS；双会话并发待执行 | — |
| INIT-04 | P0 | PRD F3.5；§3.3.2；D-01 | 表单人员/部门主管/指定部门/角色/发起人自审规则正确；流程级「防自审」开关默认开启、关闭后允许发起人 | API+E2E | `testing/api/test_approver_sources.py`；`backend/tests/test_auto_fill.py` | PARTIAL | R15: 表单人员/表单部门主管/发起人指定/角色剔除发起人 PASS；R21（2026-11-25）：防自审开关默认/关闭两态（角色来源）单测与 API PASS；指定部门/上一节点来源待执行 | BUG-API-013（已修） |

## 6. 审批处理与流程状态

| 用例 ID | 优先级 | 需求来源 | 验收点 | 验证层 | 自动化位置 | 状态 | 最近结果 | 缺陷 |
|---|---|---|---|---|---|---|---|---|
| TASK-01 | P0 | PRD F4.1 | 待办/已办/我发起/抄送内容、计数、分页、筛选正确；会签组合并展示 | API+E2E | `testing/api/test_tasks.py` | PARTIAL | R2: done/mine 验证；筛选/分页/合并待执行 | — |
| TASK-02 | P0 | PRD F4.2/F4.3；§3.5.4 | 同意/驳回/退回/撤回/终止在合法与非法状态下的守卫、提示、通知 | API+E2E | `testing/api/test_tasks.py` | PARTIAL | R4: 同意/驳回/撤回/终止守卫 PASS；退回/通知待执行 | — |
| TASK-03 | P0 | PRD §3.5.3；F4.3 | 会签 all/any：同时待办、分别操作、一人驳回、或签后取消其余 | API+E2E | `testing/api/test_custom_flows.py` | PARTIAL | R6: 会签 all 正向、或签 any 取消其余 PASS；组内驳回待执行 | — |
| TASK-04 | P0 | PRD §3.5.3；D-03 | 并行组 all/any 汇合正确；不提前推进、不永久卡住；退回取消整组并重派 | API+E2E | `testing/api/test_custom_flows.py` | PARTIAL | R6: all/any 汇合、并行组退回整组重派 PASS；提前推进/卡死边界待执行 | — |
| TASK-05 | P0 | PRD F4.3/F4.4/F4.6 | 处理意见/附件/字段修改：必填可配、diff 留痕且以选项标签/文件名/人名展示（不露 code）、附件权限正确 | API+E2E+vitest | `testing/api/test_task_notify.py`；`frontend/src/__tests__/fieldValueDisplay.spec.ts`；`frontend/src/__tests__/render.spec.ts` | PARTIAL | R13: 意见/附件必填、附件绑定 PASS；R19（2026-11-24）：处理历史与快照对照的选择框/附件/人员/部门/日期改为可读文本 PASS；R21（2026-11-25）：审批弹窗改动预览显示字段名称/子表列，不再露 key PASS；附件下载权限待执行 | BUG-UI-003、BUG-UI-005（已修） |
| TASK-06 | P0 | PRD F4.3；§7 | 同一任务两人同时处理、同一人双击、多标签页：结果唯一且可解释 | API+E2E | `testing/api/test_tasks.py` | PARTIAL | R2: 重复提交/重复处理 PASS；双会话并发待执行 | — |
| TASK-07 | P0 | PHASE3 M14 §4 | 转办/委托：派单、可见性、留痕、窗口边界/重叠/撤销正确 | API+E2E | `testing/api/test_delegation.py` | PARTIAL | R5: 转办推进、委托派单/委托人可见、自委托/重叠拒绝 PASS；通知/时间线/会签组转办待执行 | BUG-API-006/007（已修） |
| TASK-08 | P1 | PRD §3.5.4；F4.3 | 审批人「撤回审批」：本人同意且下游未处理时可撤回，下游待办取消、本节点重派；下游已处理/会签未完成/并行分支活跃时拒绝；实例状态与字段数据不变 | API+E2E+vitest | `backend/tests/test_engine_service.py`、`testing/api/test_custom_flows.py`、`testing/e2e/specs/approve.spec.ts` | PASS | R21（2026-11-25）：引擎 3 条 + API 2 条 + E2E @p1 覆盖撤回成功、下游已处理拒绝、非本人拒绝、实例结束拒绝；同轮发起人撤回守卫 E2E 改为服务端隐藏入口 + 接口兜底 422 PASS | — |

## 7. 驳回、退回与异常路径

| 用例 ID | 优先级 | 需求来源 | 验收点 | 验证层 | 自动化位置 | 状态 | 最近结果 | 缺陷 |
|---|---|---|---|---|---|---|---|---|
| REJECT-01 | P0 | PRD F3.6；§3.5.4 | 驳回→发起人；轮次+1；意见/快照可查；仅可编辑字段可改；重走全流程 | API+E2E | `testing/api/test_lifecycle.py` | PARTIAL | R4: 驳回→REJECTED、重提轮次+1、重走 PASS；快照/diff 待执行 | — |
| RETURN-01 | P0 | PRD §3.5.4；F4.3；D-03 | 退回指定前序节点：数据不回滚；前序不重走；目标节点收到任务 | API+E2E | `testing/api/test_custom_flows.py` | PARTIAL | R6: 并行组退回取消整组、目标重派 PASS；顺序退回/非法目标待执行 | — |
| WITHDRAW-01 | P0 | PRD §3.5.4 | 已被处理不可撤回；撤回后任务取消、通知正确 | API+E2E | `testing/api/test_lifecycle.py` | PARTIAL | R4: 无人处理可撤回、任务取消、旧任务拒绝 PASS；已处理后撤回/通知待执行 | — |
| TERMINATE-01 | P0 | PRD §3.5.4 | 有权限者才能终止；终止后不可处理；相关人收到通知 | API+E2E | `testing/api/test_lifecycle.py` | PARTIAL | R4: 管理员终止、任务取消、非管理员拒绝 PASS；通知/时间线待执行 | — |
| CC-01 | P0 | PRD F4.1/F7.1；§3.5.2 | 抄送可见不可操作；通知生成；不阻塞主线 | API+E2E | `testing/api/test_lifecycle.py` | PARTIAL | R4: 抄送可读/标记已读、不可处理 PASS；附件/隐藏字段待执行 | — |
| EXT-01 | P0 | PRD F5.1–F5.4 | 运行中追加字段：仅该实例生效；权限/必填/停用正确；进快照/归档 | API+E2E | `testing/api/test_ext_fields.py` | PARTIAL | R14: 当前节点可编辑必填/发起人不可见/后续只读/归档可见/停用 PASS；快照/通知待执行 | — |
| NOTIFY-01 | P0 | PRD F7.1/F7.2 | 新待办/结果/抄送/取消/驳回通知齐全；已读/跳转正确；≤10s 感知 | API+E2E | `testing/api/test_task_notify.py` | PARTIAL | R15: 新待办/结果/抄送/取消/驳回、角标、已读 PASS；撤回/终止通知/10s 轮询待执行 | — |

## 8. 检索、归档与首页

| 用例 ID | 优先级 | 需求来源 | 验收点 | 验证层 | 自动化位置 | 状态 | 最近结果 | 缺陷 |
|---|---|---|---|---|---|---|---|---|
| SEARCH-01 | P0 | PHASE3 M13 §3；PRD F8.1；D-05 | 文本包含/等于、数字范围、日期、选项操作符正确；表单编号与实例单号不混用 | API+E2E | `testing/api/test_search_operators.py` | PARTIAL | R10: 文本/数字/日期/布尔/选项/多选/人员/部门/空值、AND、mine/all 权限 PASS；编号语义待执行 | — |
| SEARCH-02 | P0 | PHASE3 M13 §3；SEARCH-FILTER-PLAN | 新增/修改后可检索；重建索引与在线数据一致；权限范围正确 | API | `testing/api/test_search.py` | PARTIAL | R15: 提交索引同步、重建、配置删除 PASS；跨版本/编号语义待执行 | BUG-API-011（已修） |
| ARCHIVE-01 | P0 | PRD F8.1；M6；D-05 | 归档台账含全部办结状态（通过/驳回/撤回/终止），不含运行中/草稿；CSV 列完整（含动态字段）、中文不乱码；非管理员不可导出 | API+E2E | `testing/api/test_archive.py` | PARTIAL | R14: 批量/单实例导出、BOM/转义、动态字段列 PASS；本轮全部办结状态 PASS，列序待执行 | BUG-API-003/004/005（已修） |
| MANAGE-01 | P0 | PRD F8.1 | 实例管理含运行中+全部办结状态、不含草稿；按最后活动时间倒序；可检索/筛状态；非管理员不可访问 | API+E2E | `testing/api/test_archive.py`、`testing/e2e/specs/search-archive-export.spec.ts` | PASS | 本轮：manage 接口/页面/权限/排序，API 6 条 + E2E 4 条通过 | — |
| DASH-01 | P0 | PHASE3 M11 §1；D-02 | 普通用户/设计者个人工作台；管理员额外概览；空状态不报错 | API+E2E | `testing/api/test_task_notify.py` | PARTIAL | R15: 设计者 admin=null、个人待办/我发起/管理员计数 PASS；空状态/轮询待执行 | BUG-API-002（已修） |

## 9. 并发、环境与性能

| 用例 ID | 优先级 | 需求来源 | 验收点 | 验证层 | 自动化位置 | 状态 | 最近结果 | 缺陷 |
|---|---|---|---|---|---|---|---|---|
| CONC-01 | P0 | PRD §7 一致性 | 会签同时操作、撤回/同意、终止/同意、转办/自动派单并发时结果可解释 | API | `testing/api/test_concurrency.py` | PARTIAL | R10: 并发会签、撤回-同意、终止-同意、或签同时操作 PASS；转办-同意在 SQLite 500，需 MySQL 验证 | — |
| ENV-01 | P0 | PRD §7 部署；README Docker | Docker PostgreSQL 16（默认）/ MySQL 8 全新部署可启动；重启持久化；附件卷 | 手工脚本 | 待建 | PASS | 2026-12-02 产品负责人确认：PG16/MySQL 8 部署、重启持久化、附件卷通过 | — |
| ENV-02 | P0 | PRD §7；TECH §3.1 | 空库迁移、上一版本升级迁移成功；SQLite/MySQL/PG 核心链路一致 | 手工脚本 | 待建 | PASS | 2026-12-02 产品负责人确认迁移验证通过 | — |
| ENV-03 | P0 | TECH §9 时间统一；PRD §7 | UTC 存储与 Asia/Shanghai 展示边界；首页今日/本周/本月跨日正确 | API+手工 | 待建 | DESIGNED | — | — |
| ENV-04 | P1 | PRD 决策 12 | 系统名称由 `APP_NAME` 配置，公开 `GET /meta` 下发；登录页、侧边栏、浏览器标题跟随；空值/空白退回默认名 | API+vitest | `testing/api/test_meta.py`；`backend/tests/test_config.py`；`frontend/src/__tests__/appMeta.spec.ts` | PASS | R21（2026-11-25）：公开读取、名称去空白与空值兜底、Logo 缩写与标题格式通过 | — |
| PERF-01 | P0 | PRD §7 规模；TEST-PLAN §10.3 | 1k/10k 实例列表与筛选、100 节点设计器、待办/首页达到基线 | 脚本 | 待建 | DESIGNED | — | — |
| UAT-01 | P0 | TEST-PLAN §13.2 | 产品负责人独立走完：配置新流程、发起审批、驳回重提、检索导出 | 手工 | — | PASS | 2026-12-02 最终走查确认通过；此前 R19 的 3 个问题已修 | UAT-001..003（已修） |

## 10. P1 模块（试用期内覆盖）

| 用例 ID | 优先级 | 需求来源 | 验收点 | 验证层 | 自动化位置 | 状态 | 最近结果 | 缺陷 |
|---|---|---|---|---|---|---|---|---|
| SHEET-01 | P1 | PHASE3 M12 §2 | 共享表格：创建/编辑/自动保存/冲突/导出/权限 | API+E2E | 待建 | TODO | — | — |
| AI-01 | P1 | PHASE3 M15 §5 | 默认关闭；生成→校验→预览→应用；不自动发布；限流/审计/失败重试 | API+E2E | 待建 | TODO | — | — |
| PRINT-01 | P1 | PHASE2 M10 §4 | A4 打印：分页/字段/时间线/hidden 字段正确；表单按设计列数排版 | 手工+E2E | `testing/e2e/specs/mobile-print.spec.ts` | PASS | 2026-12-02 产品负责人确认 A4 分页/字段/时间线/hidden 字段通过；同日优化打印表单：还原设计列数 + 标签左置，`@p1` 布局用例与打印预览均通过 | — |
| MOBILE-01 | P1 | PHASE2 M10 §4 | 390px 核心路径可用，无横向溢出 | E2E+手工 | `testing/e2e/specs/mobile-print.spec.ts` | PARTIAL | R17: 发起中心/填写页/详情页 390px 无横向溢出；其余页面待覆盖 | — |

---

## 11. 需求决策与待确认清单

| # | 问题 | 结论 | 依据 / 影响用例 |
|---|---|---|---|
| 1 | 运行中修改部门/角色/主管，已派任务与后续节点按哪个时点解析？ | 已派任务保持原处理人不变；后续进入新节点时按当时最新组织解析派单 | 产品负责人 2026-11-19；ORG-02、INIT-04 |
| 2 | 撤回与终止的角色/状态，以及通知接收人？ | 撤回：仅发起人，且尚无任何任务被处理过；终止：仅平台管理员，任意非终态；通知受影响处理人与发起人（按 F7.1） | PRD §3.5.4、F7.1；WITHDRAW-01、TERMINATE-01 |
| 3 | 抄送人能否下载附件、能否看到 hidden 字段？ | 跟随字段权限：可见字段只读、附件可下载；hidden 字段及其附件不可见 | 产品负责人 2026-11-19；CC-01、PERM-02/04 |
| 4 | 导出 CSV 对 `= + - @` 开头单元格的处理策略？ | 单元格前加单引号 `'`，Excel 显示原文本且不执行公式；导出说明中注明 | 产品负责人 2026-11-19；SEC-02、ARCHIVE-01 |
| 5 | "表单编号"与"实例单号"的生成规则、唯一性与展示口径？ | 表单编号 = 表单模板编码；实例单号 = 表单内 `auto_number` 字段值（标识位 + YYYYMMDD + 当日流水）；列表和筛选按此区分 | 产品负责人 2026-11-19；TECH §3.3；SEARCH-01、ARCHIVE-01 |
| 6 | 委托期内原处理人是否仍保留查看权/处理权？ | 保留实例查看权，不再处理；委托只影响新派发任务，已有待办需逐条转办 | PHASE3 M14 §4.2/§4.4；TASK-07、PERM-03 |
| 7 | 已有人处理过时，「撤回」按钮是否提前隐藏？ | 保持现状：按钮仍显示，点击后由服务端拒绝并提示；不提前隐藏 | 产品负责人 2026-11-20；WITHDRAW-01、R17 |
| 8 | 条件分支允许为空吗？ | 允许：空分支视为直接跳过；缺「否则」仅提示，不阻断发布 | 产品负责人 2026-11-20；FLOW-02 |

---

## 12. 执行记录

| 轮次 | 日期 | 范围 | 执行人 | 通过/总数 | 报告 |
|---|---|---|---|---|---|
| R0 | 2026-11-19 | E2E 工程冒烟（登录/菜单/种子数据，非验收结论） | Claude | 6/6 | `testing/.runtime/playwright-report/` |
| R1 | 2026-11-19 | P0 用例设计（Spec-only，三份草案） | Claude + 需求方确认 | 132 条 / 44 场景 | `P0-CASES-*.md`、`P0-DECISIONS.md` |
| R2 | 2026-11-19 | P0 G1 API 黑盒第一批（AUTH/ORG/INIT/TASK/PERM） | Claude | 17/20（2 缺陷） | `testing/reports/2026-11-19-p0-api-r1.md` |
| R3 | 2026-11-19 | 修复 BUG-API-001/002 后复跑（API + E2E + 全量 check） | Claude | 20/20 API；6/6 E2E；452 pytest + 128 vitest 全绿 | `testing/reports/2026-11-19-p0-api-r1.md` |
| R4 | 2026-11-19 | P0 G1 API 第二批（AUTH/REJECT/WITHDRAW/TERMINATE/CC/ARCHIVE/导出） | Claude | 30/30（BUG-API-003/004/005 已修） | `testing/reports/2026-11-19-p0-api-r2.md` |
| R5 | 2026-11-19 | P0 G1 API 第三批（转办/委托/归档批量导出） | Claude | 34/34（BUG-API-006/007 已修） | `testing/reports/2026-11-19-p0-api-r3.md` |
| R6 | 2026-11-19 | P0 G1 API 第四批（自建流程：ORG-02/或签/并行退回） | Claude | 37/37（无新缺陷） | `testing/reports/2026-11-19-p0-api-r4.md` |
| R7 | 2026-11-19 | P0 G1 API 第五批（快照/快照对照 hidden 裁剪） | Claude | 38/38（BUG-API-008 已修） | `testing/reports/2026-11-19-p0-api-r5.md` |
| R8 | 2026-11-19 | P0 G1 API 第六批（附件权限/并发会签） | Claude | 42/42（BUG-API-009 已修） | `testing/reports/2026-11-19-p0-api-r6.md` |
| R9 | 2026-11-19 | P0 G1 API 第七批（SEARCH 业务字段筛选） | Claude | 45/45（无新缺陷） | `testing/reports/2026-11-19-p0-api-r7.md` |
| R10 | 2026-11-19 | P0 G1 API 第八批（SEARCH 其余操作符/并发竞态） | Claude | 49/49（无新缺陷） | `testing/reports/2026-11-19-p0-api-r8.md` |
| R11 | 2026-11-19 | P0 G1 API 第九批（hidden 附件/转办竞态） | Claude | 50 passed + 1 skipped（BUG-API-010 已修） | `testing/reports/2026-11-19-p0-api-r9.md` |
| R12 | 2026-11-19 | P0 G1 API 第十批（表单版本/服务端校验/权限矩阵） | Claude | 52 passed + 1 skipped（BUG-API-011/012 已修） | `testing/reports/2026-11-19-p0-api-r10.md` |
| R13 | 2026-11-20 | P0 G1 API 第十一批（发起范围/发布校验/意见附件必填/通知） | Claude | 57 passed + 1 skipped（无新缺陷） | `testing/reports/2026-11-20-p0-api-r11.md` |
| R14 | 2026-11-20 | P0 G1 API 第十二批（全控件/展示布局/扩展字段/安全/百节点） | Claude | 63 passed + 1 skipped（无新缺陷） | `testing/reports/2026-11-20-p0-api-r12.md` |
| R15 | 2026-11-20 | P0 G1 API 第十三批（审批人来源） | Claude | 66 passed + 1 skipped（BUG-API-013 已修） | `testing/reports/2026-11-20-p0-api-r13.md` |
| R16 | 2026-11-20 | P0 G1 API 第十四批（联动规则/通知边界/检索重建/首页口径/重名节点） | Claude | 71 passed + 1 skipped（无新缺陷） | `testing/reports/2026-11-20-p0-api-r14.md` |
| R17 | 2026-11-20 | P0 G2 浏览器旅程（12 条核心旅程 + 设计器复杂配置/委托创建/筛选/快照/移动/打印） | Claude | **41/41** | `testing/reports/2026-11-20-p0-e2e-r17.md` |
| R18 | 2026-11-20 | P0 API 剩余子项 + G3 引擎不变量 | Claude | **94 passed + 3 skipped；G3 200 轮** | `testing/reports/2026-11-20-p0-api-r18.md` |
| R19 | 2026-11-20 | UAT 第一轮（产品负责人独立走查） | 产品负责人 + Claude | 3 个问题，全部修复 | `testing/reports/2026-11-20-uat-r1.md` |
| R23 | 2026-12-02 | 收尾全量门禁（G0 + G1 + G2 @p0 + G3），含两条 P0 E2E flaky 稳定化 | Claude | 477 pytest + 146 vitest；API 104/104（3 skip）；E2E @p0 44/44；G3 200 轮；受影响 spec ×5 复跑通过 | — |
| R24 | 2026-12-02 | 统一认证 OAuth 2.0 接入（mock XIAM） | Claude | 后端 511；API 112/112（3 skip）；E2E @p0 46/46 + @p1 2/2；前端 156 | — |
| R25 | 2026-12-03 | 生产 XIAM 统一认证登录联调 | 产品负责人 + Claude | 登录页、回调、账号映射通过；AUTH-02 转 PASS | — |

> R20–R22 的结论记录在各用例行的「最近结果」中，本表自 R23 起继续登记。

## 13. 变更记录

| 日期 | 变更 |
|---|---|
| 2026-11-19 | 初始化 P0/P1 场景矩阵；登记 6 条需求待确认项 |
| 2026-11-19 | 确认组织变更、编号语义、CSV 注入、抄送附件 4 条规则；引用 PRD/PHASE3 关闭撤回/终止与委托 2 条 |
| 2026-11-19 | 三份 P0 草案完成（132 条 + 38 检查）；确认 D-01–D-04；矩阵状态更新为 DESIGNED |
| 2026-11-19 | G1 API R1 执行 20 条：17 通过、3 失败；登记 BUG-API-001（hidden key 泄露）、BUG-API-002（设计者概览） |
| 2026-11-19 | 修复 BUG-API-001/002；API 复跑 20/20、E2E 6/6、受影响后端单测 97 passed |
| 2026-11-19 | 全量 `check.sh` 五项全绿（452 pytest + 128 vitest + ruff/vue-tsc/build） |
| 2026-11-19 | G1 API R2：30/30；修复 BUG-API-003（归档状态）、004（导出 hidden 列）、005（CSV 注入）；全量 check 全绿 |
| 2026-11-19 | G1 API R3：34/34；修复 BUG-API-006（转办卡死，S1）、007（origin 可见性）；全量 check 全绿 |
| 2026-11-19 | G1 API R4：37/37；自建流程覆盖 ORG-02、或签 any、并行退回 D-03；无新缺陷 |
| 2026-11-19 | G1 API R5：38/38；修复 BUG-API-008（运行中快照/对照泄露 hidden 字段） |
| 2026-11-19 | G1 API R6：42/42；修复 BUG-API-009（提交携带附件未绑定实例）；并发会签通过 |
| 2026-11-19 | G1 API R7：45/45；SEARCH 文本/数字/AND/权限与错误分支通过；无新缺陷 |
| 2026-11-19 | G1 API R8：49/49；SEARCH 其余操作符、撤回/终止/或签并发竞态通过；无新缺陷 |
| 2026-11-19 | G1 API R9：50 passed + 1 skipped；修复 BUG-API-010（hidden 附件元数据/下载泄露）；转办竞态需 MySQL |
| 2026-11-19 | G1 API R10：52 passed + 1 skipped；修复 BUG-API-011（检索索引模板 id）、012（草稿 hidden 值落库） |
| 2026-11-20 | G1 API R11：57 passed + 1 skipped；INIT-01/FLOW-02/TASK-05/NOTIFY-01 部分覆盖；无新缺陷 |
| 2026-11-20 | G1 API R12：63 passed + 1 skipped；全控件/展示布局/EXT-01/SEC-01/02/FLOW-03 百节点通过；无新缺陷 |
| 2026-11-20 | G1 API R13：66 passed + 1 skipped；修复 BUG-API-013（发起人指定审批人被过滤） |
| 2026-11-20 | G1 API R14：71 passed + 1 skipped；联动规则/通知边界/检索重建/首页口径/重名节点通过；无新缺陷 |
| 2026-11-20 | G2 E2E R17：41/41；12 条核心旅程 + 设计器条件/并行/字段权限配置、委托创建、区间筛选、10s 轮询、快照/移动/打印冒烟全部通过 |
| 2026-11-20 | G1 API R18：94 passed + 3 skipped；补流程发布/组织变更/IDOR/值规则/编号语义/通知/动态字段快照；修复 BUG-API-014（发布校验旧表单）、015（上一节点来源）、BUG-UI-001（委托人员选项） |
| 2026-11-20 | G3 不变量落地：随机流程 + 随机动作 200 轮通过；覆盖并行/条件/驳回/重提/all/any |
| 2026-11-20 | UAT R1：修复 UAT-001 退回空列表（无前序审批时隐藏）、UAT-002 驳回/撤回入口（修改重提/复制新申请）、UAT-003 导出选项显示标签 |
| 2026-12-02 | 收尾全量门禁全绿：477 pytest + 146 vitest、API 104/104、E2E @p0 44/44、G3 200 轮；两条 P0 E2E flaky 已稳定化（发布状态断言 strict mode 冲突、日期选择面板动画期误触导致悬停回显），受影响 spec `--repeat-each=5` 通过 |
| 2026-12-02 | 产品负责人确认 Docker PG/MySQL 迁移、A4 打印与 UAT 最终走查通过；ENV-01/02、UAT-01、PRINT-01 转 PASS |
| 2026-12-02 | 打印表单优化：打印媒体下重新启用设计稿多列栅格、标签左置；新增 `@p1` 打印排版 E2E（@p0 门禁仍 44 条）；产品负责人打印预览确认通过 |
| 2026-12-02 | 新增统一认证 OAuth 2.0（联软 XIAM）：登录页双入口、后端 Provider 适配/state/开放重定向防护、前端回调页、`docs/OAUTH-XIAM.md`；AUTH-02 转 PARTIAL（mock 全链路通过，待生产联调） |
| 2026-12-03 | 生产 XIAM 登录联调通过；AUTH-02 转 PASS；state 存储改为 localStorage 待处理列表（TTL/一次性消费），适配新标签页/重复尝试 |
