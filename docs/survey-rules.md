# Questionnaire rules lookup

`survey-rules` returns a reviewed indicator definition, its reachable question nodes and separate conditional edges, and the source edition/page. Unlike `audit-concept`, it reads a **curated** rules file; it does not infer rules from PDF, labels, or Stata code.

```sh
statagraph survey-rules "定期存款" --dataset-id chfs --wave 2017 --version official-archive-2020
statagraph survey-rules "定期存款" --dataset-id chfs --wave 2017 --version official-archive-2020 --question D2101 --answer "拒答"
```

The second command returns a `selected_rule` of `missing` and a null point value. With `--answer "没有"` it returns `structural_zero` and 0, even though both branches target D2109. `--answer "有"` returns `read_amount` and D2104. Only documented condition labels are accepted: a numeric code or unreviewed label returns `unverified` and never a zero.

This first pilot covers one indicator in the **2017 questionnaire distributed with the CHFS center's 2020 archive**, not a revised data release. It is read-only and does not classify respondent records, run a regression, or infer variable names or stored missing codes. The linked source and page allow review before implementing a measure. For illustrative cross-wave differences see [CHFS deposits](../references/chfs-deposits.md); do not borrow rules from a different version.

To extend locally, make a reviewed JSON file shaped like the [bundled rules](../src/statagraph/survey_rule_data/chfs-2017-official-archive-2020.json), and pass `--rule-file`. Use unique dataset/wave/version and question IDs, explicit branch conditions, printed pages and a source URL. Two conditions may point to the same question but cannot share the same normalized condition at the same start question. A null target represents a terminal rule, not a zero. Keep raw answer-code mapping and imputation policies out until separately verified.
