# Review Intelligence PRD

## 1. 产品概述

### 1.1 产品名称

Review Intelligence

### 1.2 产品定位

一个面向团队工程治理的本地 Web 应用，用于从 GitHub code review 数据中持续沉淀 review records、提炼规范候选，并导出可追溯、可组合、可发布的 agent skill 草案。

### 1.3 产品愿景

让团队规范不再只存在于 reviewer 的脑中和分散的评论里，而是沉淀为可持续学习、可追溯到证据、可被 agent 消费的共享知识资产。

### 1.4 M1 产品形态

M1 不是 dashboard，也不是在线协作平台，而是一个单机运行的规范工厂工作台：

- 浏览器提供可视化操作界面。
- 本机 Python 服务负责同步 GitHub review 数据、分析、存储和导出。
- 用户先按 repo 浏览 review records，再逐步进入 norm candidates 和 skill drafts。

## 2. 背景与问题

当前团队面临以下问题：

- review 经验分散在多个仓库和 PR 中，难以系统复用。
- 规范大多是隐性的，只有在 review 时才暴露。
- 团队项目多、语言多、领域多，单一规范文档难以覆盖。
- 不同 reviewer 的风格与关注点没有结构化沉淀。
- 缺少将 review 结论持续转化为 agent skill 的机制。
- 缺少一个以 GitHub review records 为真相源的可追溯学习闭环。

## 3. 目标与非目标

### 3.1 产品目标

- 支持团队范围内的 GitHub review 数据采集与汇总。
- 将 GitHub review records 作为一等实体进行浏览、检索与追溯。
- 提炼稳定的 review 规律，形成结构化 norm candidates。
- 支持人工将稳定候选提升为 `core`，并按 `core / repo` 生成 skill 草案。
- 支持证据追溯、人工审核、重复执行与后续增量学习。

### 3.2 第一阶段目标

M1 聚焦跑通一个可反复执行的最小闭环：

- 指定 org / repo / 时间窗口完成历史回灌。
- 把 review comments、PR 上下文、文件路径和代码位置归一为 review records。
- 以 repo 为主视角浏览 records，并生成带 evidence 的 norm candidates。
- 人工筛选候选后导出 `core + repo` skill 草案。
- 支持在同步新 records 后手动触发重学。

### 3.3 非目标

第一阶段不追求：

- 覆盖 GitHub 之外的数据源。
- 完整 BI 平台、管理层报表或复杂可视化分析。
- 多人在线协作、权限系统、云端部署。
- `language` / `domain` 两层正式落地。
- 全自动发布生产 skill 而不经人工审核。
- 替代人类 reviewer 做最终裁决。

## 4. 目标用户

### 4.1 直接用户

- Agent / 自动化系统维护者：希望基于真实 review records 生成和迭代 skill。
- 规范维护者 / Tech Lead：希望审阅候选规则、确认 scope 和 evidence。

### 4.2 次级用户

- 技术经理 / 架构负责人：后续可查看团队 review 分布与规范沉淀情况。
- 开发者 / 新成员：后续可借助 skill 更快理解团队 review 关注点。

## 5. 核心用户故事

### 5.1 按 repo 浏览 review records

作为 Agent 维护者，我希望先按 repo 浏览 GitHub review records，看到 reviewer、PR、评论内容摘要、文件路径、代码位置和时间，以便理解这个 repo 的真实 review 依据。

### 5.2 从 records 学出候选规则

作为规范维护者，我希望系统基于已有 review records 生成 norm candidates，并能追溯到具体 evidence record，便于判断这是不是稳定规范。

### 5.3 将候选沉淀为 skill 草案

作为 Agent 维护者，我希望人工确认候选后导出 `core + repo` skill 草案，供后续发布到 SkillsArchive。

### 5.4 让新增 review 参与下一轮学习

作为 Agent 维护者，我希望在同步新增 GitHub review records 后，手动触发重新学习，让候选和 skill 草案迭代更新。

## 6. 核心能力

### 6.1 GitHub 数据采集

系统应支持：

- 采集指定 org / repo 的 PR、reviews、review comments、issue comments。
- 获取 changed files、基础 diff 元数据、review state。
- 支持历史回灌和增量同步。
- 关联 reviewer、author、repo、PR、文件路径与代码位置。

### 6.2 Review Record 归一与上下文补全

系统应支持：

- 将 review comments、PR 顶层评论和相关上下文统一成可浏览的 review records。
- 把 comment 关联到文件路径、代码位置和 PR 基本信息。
- 保留 reviewer、repo、时间、证据来源等元数据。

### 6.3 Review 分析与候选生成

系统应支持：

- 评论主题分类。
- reviewer 支撑性画像聚合。
- 高频问题聚类。
- norm candidate 生成。

### 6.4 Candidate 审核与分层沉淀

系统应支持：

- 维护 candidate 的 `draft / accepted / rejected` 状态。
- 支持人工将稳定候选提升为 `core`。
- 支持将仓库特有候选保留为 `repo`。
- 为每条 candidate 保留 evidence、来源 repo、主要 reviewer。

### 6.5 Skill Draft Composer

系统应支持：

- 将已确认候选按 `core + repo` 组合。
- 生成 skill 文档草案。
- 输出本地可审阅的 skill 产物，供后续人工发布。

### 6.6 可视化任务流

系统应支持：

- 用后台任务执行历史回灌、增量同步、重学、导出。
- 展示极简任务状态：类型、状态、时间、范围、结果摘要、失败原因、重试。
- M1 采用单队列串行执行，优先保证实现简单和状态一致性。

## 7. 分层规范模型

### 7.1 M1 范围

M1 仅正式支持两层：

- `core`：跨仓库共享的核心 review 规范，由人工提升产生。
- `repo`：仓库特有结构、历史约定、兼容性约束。

### 7.2 后续扩展

后续可扩展：

- `language / stack`
- `domain`

但这两层不属于 M1 交付范围。

## 8. 数据模型概要

### 8.1 核心实体

- `repository`
- `pull_request`
- `review`
- `review_comment`
- `issue_comment`
- `review_record`
- `reviewer_profile`
- `norm_candidate`
- `norm`
- `skill_draft`
- `sync_job`

### 8.2 Review Record 字段建议

- `id`
- `source_type`
- `repo`
- `pull_request_number`
- `pull_request_title`
- `reviewer`
- `comment_body`
- `file_path`
- `code_position`
- `review_state`
- `created_at`
- `updated_at`
- `evidence_ref`

### 8.3 规范条目字段建议

- `id`
- `title`
- `statement`
- `rationale`
- `scope`
- `applies_to`
- `evidence`
- `owners`
- `status`
- `version`

## 9. 页面与工作流

### 9.1 主要页面

- `Repo 列表页`：展示已接入 repo、最近同步时间、record 数量、candidate 数量。
- `Repo 详情页 / Review Records`：第一屏展示 record 列表。
- `Review Record 详情页`：展示评论全文、PR 基本信息、文件路径、代码位置、关联 candidate。
- `Candidate 列表页`：展示标题、scope、来源 repo、证据数、主要 reviewer、状态。
- `Candidate 详情页`：展示 statement、rationale、适用范围、evidence records 和人工处理动作。
- `Skill Draft 页`：展示 `core` 与 `repo` 两类草案和导出入口。
- `任务中心`：展示同步、重学、导出任务。

### 9.2 主工作流

```text
Select repo range
  -> bootstrap / refresh GitHub data
  -> normalize into review records
  -> browse repo-centric review records
  -> manually trigger relearn
  -> review norm candidates
  -> export core + repo skill drafts
```

### 9.3 人工审核流

- 系统生成 norm candidates。
- 维护者查看 candidate 及其 evidence records。
- 维护者选择：`接受为 core` / `保留为 repo` / `拒绝`。
- 已确认候选参与 skill draft 生成。

## 10. 同步与学习策略

### 10.1 历史回灌

- 支持指定 org / repo / 时间窗口完成首次历史导入。
- 首次导入后形成本地 review record 库。

### 10.2 增量同步

- 增量同步是正式能力，但优先级低于历史回灌。
- 增量同步以“发现变化的 PR，并重建这些 PR 的 review records”为准，不要求逐实体精准增量。

### 10.3 学习触发

- 新 records 同步后不自动重学。
- 用户手动触发“重新学习 / 更新候选”。
- 重学完成后，candidate 与 skill 草案基于最新 records 更新。

## 11. 成功指标

第一阶段可观察指标：

- 成功采集的 repo 数、PR 数、review 数、comment 数、review record 数。
- 可以按 repo 浏览 records 并查看 evidence 详情的成功率。
- 生成的 norm candidate 数量。
- 被人工接受的 candidate 比例。
- 生成的 `core + repo` skill 草案数量。
- 新同步 records 触发下一轮学习的可重复成功率。

## 12. 风险与约束

### 12.1 主要风险

- 评论语义高度依赖代码上下文，脱离 PR 和文件位置可能误判。
- reviewer 个人偏好可能被误当作团队规范。
- 不同仓库规范可能互相冲突。
- GitHub 可见性、权限边界与速率限制会影响采集完整性。
- 增量同步无法简单依赖单一 `since` 参数，需要以 PR 为中心做重抓与对账。

### 12.2 缓解方式

- 强制保留 evidence 和上下文。
- 规范必须经过人工审核后才能进入 accepted。
- 建立 scope 与冲突标注机制。
- M1 使用单队列串行后台任务降低状态复杂度。
- 第一阶段先从有限 repo 范围启动。

## 13. 里程碑建议

### M1：本地可视化规范工厂

- 本地 Web 应用可运行。
- 支持历史回灌和基础增量同步。
- 以 repo 为主入口浏览 review records。
- 输出 norm candidates 与 reviewer 支撑画像。
- 导出 `core + repo` skill 草案。

### M2：治理能力增强

- 引入更完整的 norm registry 和状态流转。
- 支持 `language / domain` 分层。
- 增强跨 repo 聚合分析与对比。

### M3：发布与协作增强

- 自动生成 skill 仓库变更建议。
- 增加 dashboard 和治理视图。
- 增加 webhook 或更强的增量更新机制。

## 14. 第一阶段验收标准

- 能对至少一个组织下的多个仓库完成历史回灌。
- 能按 repo 浏览 review records，并查看评论、PR、文件路径和代码位置。
- 能输出一批带 evidence 的结构化 norm candidates。
- 能对候选执行 `接受为 core` / `保留为 repo` / `拒绝` 的人工处理。
- 能至少生成一组 `core + repo` 的 skill 草案。
- 整个流程可重复执行，而不是一次性分析脚本。

## 15. 下一步

在本 PRD 通过后，进入技术设计与实现计划阶段，明确：

- 本地 Web 应用架构
- Python 技术选型
- 数据存储方案
- 同步任务模型
- review record / candidate / skill 页面信息架构
- skill 输出格式
