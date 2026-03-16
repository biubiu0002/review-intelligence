# Review Intelligence Technical Design

## 1. Overview

Review Intelligence 的 M1 目标是做成一个本地运行的规范工厂工作台：

- 用本地 Web 界面承载同步、浏览、审核和导出。
- 用 Python 后端负责 GitHub 数据采集、归一、分析和本地存储。
- 用 GitHub review records 作为上游真相源。
- 用 norm candidates 作为人工审核层。
- 用 `core + repo` skill drafts 作为 M1 终态产物。

M1 关注的是一条可重复执行的学习闭环，而不是线上协作能力或完整治理平台。

## 2. Goals and Non-Goals

### 2.1 Goals

- 提供一个本地 Web 应用，让用户通过界面完成历史回灌、增量同步、重学和导出。
- 将 GitHub review 数据统一成可浏览的 `review_records`。
- 提供以 repo 为主入口的 review evidence 浏览体验。
- 支持 candidate 审核与 `core + repo` skill draft 导出。
- 用最简单的后台任务模型保证长任务可执行、可观察、可重试。

### 2.2 Non-Goals

- 多用户协作、权限和云端部署。
- 语言层、领域层的正式治理。
- 自动发布到 SkillsArchive。
- webhook 驱动的近实时同步。
- 完整 thread 还原或复杂 BI 可视化。

## 3. Product Shape

### 3.1 User-facing shape

M1 是单机 Web 工具，用户通过浏览器使用。主导航建议包括：

- `Repos`
- `Candidates`
- `Skill Drafts`
- `Jobs`
- `Settings`（GitHub token / 基础配置）

### 3.2 Main user journey

```text
Connect GitHub
  -> add repo scope
  -> run bootstrap job
  -> inspect repo-centric review records
  -> trigger relearn
  -> review candidates
  -> export skill drafts
```

### 3.3 Core product principle

下游任何结论都必须能回到上游 evidence：

- candidate 必须能追溯到 review records
- skill draft 必须能追溯到 candidate
- candidate 页面要能点回具体 review record

## 4. Information Architecture

### 4.1 Repo list page

功能：展示当前已接入的 repo 范围与状态。

每个 repo 卡片或表格行至少包含：

- repo 名称
- 最近同步时间
- review record 数量
- candidate 数量
- 最近一次学习时间

交互：点击进入 repo 详情页，默认落在 `Review Records` 标签。

### 4.2 Repo detail / Review Records page

这是 M1 最核心页面，也是默认主入口。

#### List fields

每条 review record 显示：

- reviewer
- PR 标题 / 编号
- comment 摘要
- 文件路径
- 代码位置
- 时间
- candidate 引用状态

#### Filters

M1 最小筛选集：

- 时间窗口
- reviewer
- 是否已关联 candidate

#### Actions

- 查看 record 详情
- 跳转到关联 candidate
- 在页内看到当前 repo 的最近同步与最近学习状态

### 4.3 Review Record detail page

展示最小必要证据上下文：

- 评论全文
- PR 标题、编号、作者、链接
- repo 名称
- reviewer
- 文件路径
- 代码位置
- 创建时间 / 更新时间
- 关联 candidate 列表

M1 默认不强制展示完整 diff 片段和完整 thread，还原重点放在“足够支持 candidate 审核”。

### 4.4 Candidate list page

每条 candidate 显示：

- 标题
- scope（core / repo）
- 来源 repo
- 证据数
- 主要 reviewer
- 状态（draft / accepted / rejected）

该页面默认从 repo 详情页进入，也保留跨 repo 查看入口。

### 4.5 Candidate detail page

展示：

- statement
- rationale
- applies_to / scope
- 主要 reviewer / repo 来源
- evidence records 列表
- 当前状态

人工动作只保留最小集合：

- 接受为 core
- 保留为 repo
- 拒绝

### 4.6 Skill Draft page

按 `core` 与 `repo` 两类展示草案：

- skill 名称
- 来源 candidate 数
- 最近生成时间
- 内容预览
- 导出动作

M1 只支持导出本地产物，不支持自动创建 PR。

### 4.7 Jobs page

采用极简任务状态页，不展示详细工程日志。

每条任务显示：

- 类型
- 状态
- 时间
- 作用范围
- 结果摘要
- 失败原因
- 重试按钮

## 5. System Architecture

### 5.1 High-level layers

建议采用以下分层：

- `presentation`
  - 本地 Web UI
  - HTTP API / 页面路由
- `application`
  - 同步任务编排
  - 重学任务编排
  - 导出任务编排
- `domain`
  - review records
  - norm candidates
  - skill drafts
  - sync jobs
- `infrastructure`
  - GitHub API client
  - SQLite / 本地存储
  - 文件导出

### 5.2 Runtime shape

建议采用单进程或轻量双组件形态：

- Python Web server
- 同进程后台 job runner
- 本地 SQLite 数据库
- 本地导出目录

M1 不引入分布式队列，不拆独立 worker 进程，优先降低实现成本。

## 6. Data Model

### 6.1 Core entities

建议至少设计如下实体：

- `repositories`
- `pull_requests`
- `reviews`
- `review_comments`
- `issue_comments`
- `review_records`
- `reviewer_profiles`
- `norm_candidates`
- `candidate_evidences`
- `skill_drafts`
- `sync_jobs`
- `sync_checkpoints`

### 6.2 Review Record

`review_record` 是 M1 一等实体，负责承接浏览、追溯和学习输入。

建议字段：

- `id`
- `repo_id`
- `pull_request_id`
- `source_type`
- `source_id`
- `reviewer_login`
- `pr_number`
- `pr_title`
- `comment_body`
- `comment_summary`
- `file_path`
- `line_start`
- `line_end`
- `review_state`
- `created_at`
- `updated_at`
- `raw_payload_ref`

### 6.3 Norm Candidate

建议字段：

- `id`
- `title`
- `statement`
- `rationale`
- `scope_type`
- `repo_id`
- `status`
- `evidence_count`
- `primary_reviewer_summary`
- `created_at`
- `updated_at`

### 6.4 Skill Draft

建议字段：

- `id`
- `scope_type`
- `scope_key`
- `name`
- `content_markdown`
- `source_candidate_count`
- `generated_at`
- `export_path`

### 6.5 Sync Job

建议字段：

- `id`
- `job_type`
- `status`
- `scope_json`
- `summary`
- `error_message`
- `created_at`
- `started_at`
- `finished_at`

## 7. Sync Strategy Feasibility

### 7.1 Historical bootstrap

可行性高。

实现策略：

- 按 repo 配置待同步范围。
- 通过 GitHub API 分页拉取 PR。
- 对每个 PR 拉取 reviews、review comments、issue comments、changed files 和必要元数据。
- 入库后归一为 review records。

M1 允许 bootstrap 是耗时后台任务。

### 7.2 Incremental refresh

可行，但必须按 PR 级别设计，而不是假设所有子实体都有精确 `since`。

建议策略：

- 为每个 repo 保存同步水位。
- 通过“最近更新的 PR”扫描变化范围。
- 结合评论更新时间找到发生变化的 PR。
- 对这些 changed PR 重新拉取其 review 相关数据并 upsert。
- 重建这些 PR 对应的 review records。

### 7.3 Why serial jobs for M1

M1 采用单队列串行后台任务，原因：

- 历史回灌和重学都是长任务。
- 同步与重学并行时容易产生状态覆盖。
- 单队列足以支撑 M1 的本地工具定位。
- 串行设计更容易做幂等、重试和结果解释。

## 8. Learning and Candidate Generation

### 8.1 Trigger model

学习不自动触发。

流程：

- 用户完成同步
- 系统提示存在新 review records
- 用户手动触发 `relearn`
- 系统基于当前 records 集合生成或更新 candidates
- 用户审阅后生成 skill drafts

### 8.2 Reviewer profile role

reviewer profile 在 M1 中是支撑性输出，不是独立产品主面。

作用：

- 辅助解释某条 candidate 主要由哪些 reviewer 贡献
- 帮助区分个人偏好与更稳定的团队规范
- 不阻塞 candidate 主流程

### 8.3 Promotion rules

M1 默认采用人工提升：

- 系统只生成候选
- 人工决定是否提升为 `core`
- 仓库特有规则可保留为 `repo`

## 9. Export Strategy

### 9.1 Draft generation

Skill draft 生成输入为已确认候选：

- `core` draft：所有被人工接受为 core 的候选
- `repo` draft：对应 repo 下保留的 repo 候选

### 9.2 Output form

M1 输出本地文件即可，建议至少包含：

- `SKILL.md`
- 候选来源摘要
- 导出时间与来源 candidate 数

### 9.3 Publishing boundary

发布到 SkillsArchive 保持人工步骤。

M1 不实现：

- 自动提交变更
- 自动创建 PR
- 自动合并

## 10. Recommended Tech Stack

建议采用保守、易落地的 Python Web 技术栈：

- Web framework：FastAPI
- Server-side UI：Jinja2 templates 或轻量前端
- ORM / DB：SQLModel 或 SQLAlchemy + SQLite
- Background jobs：应用内串行 job runner
- GitHub API：REST client with retry / rate-limit handling

如果后续需要更强交互，再考虑将前端拆分为独立 SPA，但这不属于 M1 必需。

## 11. Acceptance Criteria

- 用户可以在本地 Web 界面配置并查看 repo 范围。
- 用户可以发起历史回灌任务，并在任务页看到结果。
- 用户可以在 repo 详情页看到 review record 列表。
- 用户可以打开 record 详情查看评论、PR、文件路径和代码位置。
- 用户可以触发重学并得到一批 candidates。
- 用户可以在 candidate 页面执行 `接受为 core` / `保留为 repo` / `拒绝`。
- 用户可以导出至少一组 `core + repo` skill drafts。

## 12. Next Design Step

这份技术设计之后，下一步应补两类落地文档：

- 项目目录结构设计
- 实现计划与任务拆分

建议先按这份设计建立项目骨架，再进入实现计划。
