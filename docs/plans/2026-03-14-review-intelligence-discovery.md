# Review Intelligence Discovery

## 背景

我们希望建设一个服务于团队的系统，不只是拉取单个 reviewer 的记录，而是持续采集、分析、总结所有人的 GitHub review 行为，并将稳定的团队规范沉淀为可维护、可组合、可发布的 agent skills。

当前已有验证：通过 `gh search prs --reviewed-by <user>`、PR reviews API、PR comments API，可以拉取实际 review 记录与 inline comments。抽样分析已经证明：review 数据足以支撑风格总结、规范候选提炼，以及 skill 化的第一步。

## 核心问题

### 现状痛点

- 规范大量存在于 review 评论中，分散、隐性、难检索。
- 团队跨多个仓库、语言、业务域，无法用一份单体规范覆盖所有场景。
- 不同 reviewer 有不同关注点，既有个人偏好，也有团队共识，二者目前混在一起。
- 即使发现了规律，也缺少一条稳定链路把 review 经验转成 agent 可消费的 skill。

### 要解决的核心目标

- 获取并汇总所有 reviewer 的 review 记录，而非只分析某一个人。
- 区分并沉淀通用核心规范、语言/技术栈规范、领域规范、项目规范。
- 让规范可追溯到证据、可演进、可组合、可发布。
- 最终输出不仅是报告，还要是 agent 可以直接加载和使用的 skill。

## 第一阶段范围

### 范围内

- 数据源先限定为 GitHub。
- 覆盖 PR、review、inline comments、review state、changed files、diff、仓库元数据。
- 先支持组织/仓库级 review 采集与分析。
- 先做规范候选提炼、人工审核、skill 发布链路。

### 暂不纳入

- 飞书/Slack/会议纪要/口头反馈。
- 事故复盘、ADR、设计文档、lint 规则等其他规范源。
- 自动直接修改 skill 仓库内容的全自动闭环。

## 为什么不直接依赖现有开源方案

### 可借鉴的开源方向

- `Apache DevLake`：适合做组织级工程数据采集和指标底座。
- `GrimoireLab` / `CHAOSS Augur`：适合做多仓库分析、研究、报表。
- `Awesome Reviewers`：适合借鉴如何从真实 review 样本蒸馏 reviewer heuristics。
- `Reviewpad` / `PR-Agent`：适合借鉴 review policy 自动化和 agent 化执行。

### 但它们不直接解决的问题

- 不能直接把 review 评论沉淀成结构化规范资产。
- 不提供团队级 `norm registry`。
- 不提供从规范条目自动装配 skill 的发布层。
- 不解决“通用 / 语言 / 领域 / 项目”四层规范治理。

结论：现有项目可作为参考或数据底座，但我们仍需要一个新的 `review-intelligence` 项目，专门负责 review intelligence、norm 治理和 skill 生成。

## 备选方案

### 方案 A：直接在 SkillsArchive 内扩展

把抓取脚本、分析脚本、报告、skill 生成全部放进 skill 仓库。

优点：
- 启动快。
- 修改成本低。
- 适合快速试验。

缺点：
- 数据采集、分析、治理、发布全部耦合。
- 当 reviewer、仓库、语言增多后会迅速变复杂。
- 难以形成独立服务或 dashboard。

### 方案 B：新服务 + SkillsArchive 作为发布面

建立独立 Python 项目 `review-intelligence` 负责采集、理解、治理、组装；把经过审核的产物发布到 SkillsArchive。

优点：
- 分层清晰，最适合团队级治理。
- 可以同时满足数据分析和 skill 产出。
- 后续扩飞书/事故复盘/设计文档时更自然。

缺点：
- 前期要多做一层系统。
- 需要设计好发布和审核流程。

### 方案 C：先报表平台，后补 skill

优先做 review 数据仓和 dashboard，skill 先靠人工整理。

优点：
- 指标和可视化会较快看到价值。
- 易于给管理层展示团队 review 全貌。

缺点：
- 离“可执行规范资产”仍然很远。
- 无法尽快形成 agent 工作流。

### 推荐

推荐 `方案 B`：`review-intelligence` 做知识生产，`SkillsArchive` 做知识发布。

## 推荐架构

### 四层模型

- `采集层`：从 GitHub 拉取 review 相关原始数据。
- `理解层`：把评论、上下文、diff 归一和分类。
- `知识层`：沉淀规范条目、证据、适用范围、版本与状态。
- `发布层`：把规范装配为 skill，并发布到 skill 仓库。

### 六个核心组件

#### 1. GitHub Connector

负责：
- 增量采集 PR、reviews、comments、files、diff 元数据。
- 按 org / repo / reviewer / 时间窗口回溯。
- 做基础限流、断点续拉、幂等入库。

#### 2. Normalizer

负责：
- 统一 review body、inline comment、thread、文件路径、语言标签。
- 关联 comment 与具体文件、代码位置、变更内容。
- 保留上下文，避免脱离 diff 误解评论意图。

#### 3. Review Intelligence Engine

负责：
- 评论主题分类。
- reviewer 风格画像。
- 高频模式发现。
- 规范候选生成。

重点不是模仿某个人的说话方式，而是抽取 reviewer 背后的 heuristics。

#### 4. Norm Registry

负责：
- 存储规范条目、适用范围、证据、冲突关系、状态和版本。
- 充当团队规范的真相源。
- 允许草案、接受、废弃等状态流转。

#### 5. Skill Composer

负责：
- 将规范条目按场景组合成 skill。
- 生成 `SKILL.md`、`references/`、`CHANGELOG.md` 等产物。
- 输出到 SkillsArchive 或生成待审 PR。

#### 6. Dashboard / Copilot Interface

负责：
- 给人看：团队 review 趋势、reviewer 差异、规范覆盖度。
- 给 agent 用：当前 PR 应该重点套用哪些规范。

## Skill 分层模型

不建议按“某个人一个 skill”来长期维护。更合理的是按规范层级维护，再把 reviewer 样本当作证据来源。

### 1. Core Skill

所有项目共享的核心审查原则，例如：
- 命名是否贴合领域。
- 是否引入多余抽象。
- 错误处理是否丢失上下文。
- 兼容性和迁移风险是否考虑。
- 测试是否覆盖主要风险。

### 2. Language / Stack Skill

例如：
- `go-review`
- `python-review`
- `typescript-review`
- `proto-review`

用于沉淀语言和技术栈特有的 review 经验。

### 3. Domain Skill

例如：
- `chat-domain-review`
- `memory-domain-review`
- `billing-domain-review`
- `ml-platform-review`

用于沉淀领域建模、边界划分、关键约束。

### 4. Repo Skill

例如：
- `midreal-chat-review`
- `macaron-api-review`

用于沉淀项目特有结构、兼容包袱和历史约定。

### 组合方式

最终对某个 PR 生效的 skill 应由以下部分组合：

`core + language/stack + domain + repo`

这样既能复用通用规则，又能在具体仓库上落到足够细。

## 规范条目模型

系统内部不应先写散文化 skill，而应先维护结构化规范条目，再由发布层组装成文档。

建议每条规范至少包含：

- `id`
- `title`
- `statement`
- `rationale`
- `scope`
- `applies_to`
- `signals`
- `anti_patterns`
- `good_examples`
- `evidence`
- `owners`
- `status`
- `version`

这样后续才能支持：
- 自动组合 skill。
- 自动生成 checklist。
- 冲突检测。
- 规范变更 diff。
- 证据追溯。

## 推荐的知识流

```text
GitHub reviews/comments/diff
  -> normalize
  -> classify/cluster
  -> generate norm candidates
  -> human review
  -> norm registry
  -> compose skills
  -> publish to SkillsArchive
```

## MVP 建议

### 第一阶段 MVP

目标：
- 跑通一条从 GitHub 到 skill 草案的闭环。

建议只做：
- 指定 org / repo 的 review 采集。
- 基础 review/comment/diff 入库。
- 主题分类与 reviewer 画像。
- 规范候选输出为 Markdown/JSON。
- 人工审核后生成第一版 skill 草案。

### 第二阶段

- 加入多仓库、多 reviewer 汇总。
- 引入规范状态流转、owner、版本。
- 自动生成 skill PR。
- 加入 dashboard。

### 第三阶段

- 接入飞书/文档/事故复盘等多源规范输入。
- 做更强的 recommendation 和 review copilot。
- 做规范效果评估和覆盖率回流。

## 初步结论

这是一个“团队 review 知识操作系统”，不是单纯的评论抓取工具，也不是某个经理风格模仿器。

`review-intelligence` 最适合承担：
- review 数据采集
- 规范候选提炼
- 团队级规范治理
- 多层 skill 组合与发布

`SkillsArchive` 更适合继续作为最终 skill 发布面，而不是分析系统本体。
