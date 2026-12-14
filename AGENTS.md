# AGENTS.md — StataGraph

## GitHub Issue 执行闭环（2026-12-14）

**每个 Issue 的每一批都要明确三方交付。** 写清 ChatGPT 本批要提交的方案、代码和测试；Dot 要完成的审核、补齐、派发和验收；OpenCode 要运行的固定入口和回传内容。另列任务 ID、阶段、版本、验收条件、当前状态和 `next_actor`。普通 Issue 缺少这些栏，由 Dot 补齐，不要求用户重发。

1. **ChatGPT 写代码并发 Issue。** 先提交可复现的代码和执行入口，再在对应 GitHub 仓库发 Issue。写清 `project: StataGraph`（仓库名原样，不加括号或简称）、任务 ID/版本、代码提交 SHA、允许的输入、预期输出和验收标准。普通 Issue 不需要特殊前缀；用户先发了 Issue 但没附代码，也不必重发，由 Dot 接手补齐。
2. **Dot 审核、补齐、派发。** 核对任务来源、范围、代码、数据口径与权限，补缺、测试并固定可运行版本；确认未重复领取或完成后，只派发本批已审核入口。讨论、来历不明的 Issue 或评论不等于执行授权；不把 Issue 文本交给 shell。未接通执行通道的项目如实标注，不冒充已派发。
3. **本地 OpenCode 只运行。** 用已批准的输入和入口直接运行，不编写、修复或改动代码，不改研究口径，不上传原始数据或凭据。按项目约定回传真实状态、日志摘要和允许分享的产物；保留已有 `OPENCODE_TASK.md` / `OPENCODE_REPORT.md` 及其他交接约定。
4. **Dot 验收并继续。** 已接通的项目以回执事件续接，不定时扫 Issue，也不让用户逐批催或到 Orca 手动输入“继续”。按 Issue + 阶段 + 代码版本去重；部分完成就接下一批的审核、补代码、测试和派发。全部验收通过，或确有需要用户处理的阻塞时再通知；未验收不关闭 Issue。

本节优先于下文及关联交接文档中冲突的角色分工、OpenCode 代写/修复、Orca 必经或手动催办规定。原有研究口径、数据与隐私门禁、暂停状态、发布审批、Gemini 讨论及产物格式继续有效；本节不自动开启新 Runner 或改变触发权限。

### 科研数据处理默认用 Stata（2026-12-14）

科研数据的清洗、整理、合并、指标构造、描述统计和回归默认用 Stata（可复现 .do）。除非用户明确指定其他语言，不用 Python/R 等替代；Stata 无法完成时先说明具体阻碍，由用户决定，不能因本地 Runner 便利擅自改语言。本规则不限制 Runner、回执、下载、文件搬运等基础设施，也不改变教学语言或软件项目自身语言；已验收结果不自动重跑。科研数据处理语言与旧约定冲突时，以本节为准。

### 运行交付：代码、日志、输出表（2026-12-14）

每个需要运行的任务，验收必须交齐：① 可复现代码、执行入口和固定版本（科研默认 .do）；② 实际运行日志（.log 或运行日志链接，记录版本、状态和错误）；③ 可核对的输出表（CSV、XLSX、Word 等，按任务指定）。注明是合成测试还是真实数据、样本或覆盖范围和口径。缺任何一项不得称该批已完成；失败时交真实日志并列缺项，不编造结果。纯文档等无需运行的任务如实标不适用，不伪造日志或表。受限数据和敏感日志留本地，只共享脱敏汇总、允许的日志摘要和路径。


StataGraph is a research-aware code/data/log/experiment-history tool with a metadata-only database graph for Stata projects.

## Goal

Help humans and coding agents recover the structure and experiment history of empirical Stata projects without rereading the repository from scratch.

Primary graph:

`raw data -> cleaned data -> analysis data -> variables -> regressions -> tables -> experiment history`

## Priorities

1. Practical usefulness on real `.do` / `.ado` / `.log` projects.
2. Correct locations and raw evidence when a construct is recognized.
3. Data lineage, variable lineage, regression specification, output provenance, and branch-result history.
4. Unified research-history search across Stata logs, Markdown branch notes, and branch registries.
5. Stable machine-readable output for a later MCP layer.
6. Parser completeness only when it improves the above.

## Research-history rule

Branch history is durable even when temporary code is disposable. The durable sources are:

- Stata `.log` / `.smcl`
- `research_logs/*.md`, `branch_logs/*.md`, `BRANCH.md`, `BRANCH_LOG.md`
- `BRANCH_REGISTRY.md`

StataGraph should make it easy to answer:

- Has this specification already been run?
- Which branch/TASK_ID contains a variable, FE, cluster rule, sample, or result?
- What coefficient / SE / p-value / N did a branch produce?
- Why was a branch kept, closed, dropped, or promoted?
- Which `.do` file corresponds to the log?
- Which Markdown note and registry row describe the same experiment?
- Which runs stopped with a Stata `r(#)` error?

Use a lightweight structured index for metadata/results and search original source files on demand. Do not duplicate every full log or Markdown file into `.statagraph/index.json`.

Records sharing a `BRANCH_ID` or `TASK_ID` should be linked through `related_records`. Search should be organized around the research question or experiment identity, not around remembering filenames.

Temporary branch code may be discarded by the research workflow; retained log/Markdown/registry evidence must remain searchable. StataGraph indexes history but never rewrites or deletes source evidence.

## Non-goals

- Full Stata language implementation.
- Executing Stata.
- Replacing Git/research logs with an internal memory system.
- Treating every textual warning as a runtime error; Stata `r(#)` evidence is the primary runtime-error signal.
- Building generic software call graphs when no research use case depends on them.
- Engineering a checker/automation stack before the index proves useful.

## Parser rule

Use dependency-free tolerant parsing first. Do not switch the whole project to Tree-sitter merely for architectural purity. Add a Tree-sitter backend only after real-project tests show a concrete accuracy gain.

Existing `tree-sitter-stata` projects may be studied or optionally integrated later, but incomplete macro/options support must not block practical indexing.

## Database graph rule

The database graph is a metadata-only layer over the user's central `gaolingxi/data` control repository.

Allowed inputs:
- `catalog/datasets.csv` for dataset identity and release metadata
- `catalog/data_registry.csv` for current local path and verification status
- `metadata/<dataset>/files.csv` for file inventory
- sibling `metadata/<dataset>/variables.csv` for variable names, labels, storage types, and original display formats

Hard boundaries:
1. Read these metadata files only. Do not open raw microdata files, inspect observation-level values, or sample records to build the database index.
2. Do not recursively scan the local data mirror to guess paths. Resolve data identity from `dataset_id`; the only current local path authority is `catalog/data_registry.csv`.
3. Expose a local path only when `verification_status=VERIFIED` and `canonical_local_relpath` is present. `BLOCKED`, `REVIEW`, `UNRESOLVED`, missing, and unregistered entries may remain searchable as catalog metadata but are never approved local inputs.
4. Keep the generated `.statagraph/database_index.json` as a local ignored cache. Do not commit it or write it into the raw data mirror.
5. Preserve source metadata file and row references for every result.
6. A year parsed from a file path is only a search hint. Do not treat it as proof of survey wave or cross-wave comparability.
7. Variable-name/label similarity is not evidence that two variables share the same definition, unit, respondent, or statistical universe. Preserve missing labels as missing; do not invent definitions.
8. The database indexer must never modify `gaolingxi/data` catalog files, registry rows, metadata, or raw data.

The database graph is separate from a project's research graph. A later MCP layer may query both and link an original database variable to a project variable only when the source evidence supports the match.

## Research workflow compatibility

StataGraph must work with the repository workflow defined in `gaolingxi/research-project-orchestrator`:

- source/raw-data preparation
- project-ready analysis data
- model regression: mainline + branches
- branch logs retained even when temporary branch code is discarded
- branch Markdown stores interpretation/decision when available
- `BRANCH_REGISTRY.md` provides the compact project map
- promoted mainline results retain formal code + log + outputs

## Development sequence

- V0.1: Stata code/data lineage + CLI + tests
- V0.2: Stata log index/search + result/error recovery
- V0.2.1: unified log + research Markdown + branch-registry history
- V0.2.2: metadata-only microdata database graph + dataset/file/variable search
- V0.3: MCP server for OpenCode/Codex/Claude-compatible clients, querying both project and database graphs
- V0.4: optional Tree-sitter backend and incremental indexing

Prefer small changes driven by failures on actual Stata and microdata repositories.
