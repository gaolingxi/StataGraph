# Concept audit: questionnaire evidence → Stata variable lineage

Use \`statagraph audit-concept\` before creating or revising important survey-based X/Y/mechanism measures. This command is **evidence triage, not automatic statistical validation**.

## Command

\`\`\`bash
statagraph audit-concept "path/to/research-project" "家庭消费" \
  --dataset-id chfs \
  --control-root "C:/Users/admin/Documents/data-control" \
  --target total_consump \
  --term 消费 --term 食品 --term 医疗 \
  --notes "00_项目文档/CHFS金融分项变量卡.md" \
  --output "research_logs/measurement_audits/consumption.json"
\`\`\`

The command reads: (1) the project StataGraph index, (2) the central data-control **metadata index only**, (3) an optional explicitly maintained questionnaire-item CSV, and (4) only the \`--notes\` Markdown/text files explicitly named. It **never reads observation-level microdata**, PDFs, XLSX or raw questionnaire scans, and does not run Stata, automatically rewrite code, assign zeroes, or change a study's mainline.

A JSON response has \`status=REVIEW_REQUIRED\` and includes:
- \`metadata_candidates\`: search results with variable name/label/wave hint and exact metadata row. A candidate **does not prove** the variable measures the concept.
- \`stata_lineage\`: target variable's statically parsed source variables plus file/line/raw code, with a warning about macros/loops/merges.
- \`questionnaire_items\`: optional question-level evidence as entered in the CSV (not automatically certified by StataGraph).
- \`review_flags\`: absent questionnaire mapping; questionnaire component not statically linked to the target; missing skip/universe documentation; and \`rowtotal()/rowmean()\` handling requiring investigation.
- \`note_search_hits\`: project-internal search hints with file and line numbers; never verified official questionnaire logic.

## Questionnaire CSV (optional, project-local)

Put source-traceable rows at \`research_graph/questionnaire_items.csv\`, or provide a path using \`--questionnaire-map\`. Use a real question number and **source document/page reference**; do not fabricate these based on variable labels.

\`\`\`csv
concept,dataset_id,wave,variable,question_id,question_text,universe,skip_rule,component_role,evidence_source,review_status
家庭消费,chfs,2019,food_exp,Q...,食品支出,家庭,根据问卷核实,component,CHFS2019问卷页码待核实,draft
\`\`\`

The row above is **illustrative only** and explicitly not verified CHFS metadata. A blank map or missing instrument is legitimate: the report will say \`QUESTIONNAIRE_NOT_MAPPED\` and await source inspection. Do not treat unspecified skip logic as zero or a \`NOT_STATICALLY_LINKED\` flag as proof of omitted construction: computed macros, renames, merges, and Stata parser limitations can produce false positives. Handle totals vs subitems, alternate waves, missing codes, survey routing, imputations and duplicate counting from the **original survey/codebook**, not inferred metadata.

## Automatic research handoff

Only trigger for new/changed important X/Y/mechanism measurement or changed survey wave. Save the JSON report inside the project and use the evidence-backed flags to decide whether ChatGPT should inspect questionnaires or write a **small Stata-only audit** for OpenCode to run. If unchanged/previously verified, reuse the frozen measurement. No endless engineering gate or repetitive re-audit for FE/cluster changes.

## Boundaries

The central \`gaolingxi/data\` registry is the only authority for current data paths. Blocked/unverified rows are metadata, not approved inputs. Questionnaire PDFs require separate human/model reading with page references; they are **not** parsed by this command. Prefer real questionnaire sources over historic project notes, and do not upload private respondent data.
