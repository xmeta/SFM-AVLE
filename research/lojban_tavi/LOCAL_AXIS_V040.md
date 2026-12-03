# 0.4.0 軸・順序対照の公開開発報告

固定済み採点の再計算および公開原本由来の記述診断。科学的独立再現ではない。

## 実行状態

| 項目 | 値 |
| --- | --- |
| run_status | STOPPED |
| planned_requests | 144 |
| attempted_requests | 0 |
| observed_requests | 0 |
| missing_requests | 144 |
| elapsed_seconds | 124.55545166300726 |
| failure_stage | READINESS |
| failure_message | DEADLINE |

## 主比較（自由回答 batch のみ）

欠測は未算出、観測された形式不適合は0点。単独要求とgrammarは主比較に含まない。

| arm | all_observed | all_format_valid | decode_correct | decode_denominator | axis_totals | structure_correct | world_correct | world_denominator | fidelity_qualified | surface_utf8_bytes | rule_utf8_bytes | wire_utf8_bytes | total_tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| tavi | False | 未測定・未算出 | 未測定・未算出 | 8 | {"predicate":{"correct":null,"denominator":2},"direction":{"correct":null,"denominator":2},"scope":{"correct":null,"denominator":2},"negation":{"correct":null,"denominator":2}} | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 552 | 576 | 4820 | 未測定・未算出 |
| scope-4 | False | 未測定・未算出 | 未測定・未算出 | 8 | {"predicate":{"correct":null,"denominator":2},"direction":{"correct":null,"denominator":2},"scope":{"correct":null,"denominator":2},"negation":{"correct":null,"denominator":2}} | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 144 | 652 | 4488 | 未測定・未算出 |
| ast | False | 未測定・未算出 | 未測定・未算出 | 8 | {"predicate":{"correct":null,"denominator":2},"direction":{"correct":null,"denominator":2},"scope":{"correct":null,"denominator":2},"negation":{"correct":null,"denominator":2}} | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 3505 | 763 | 8716 | 未測定・未算出 |
| mini | False | 未測定・未算出 | 未測定・未算出 | 8 | {"predicate":{"correct":null,"denominator":2},"direction":{"correct":null,"denominator":2},"scope":{"correct":null,"denominator":2},"negation":{"correct":null,"denominator":2}} | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 472 | 476 | 4640 | 未測定・未算出 |
| ja | False | 未測定・未算出 | 未測定・未算出 | 8 | {"predicate":{"correct":null,"denominator":2},"direction":{"correct":null,"denominator":2},"scope":{"correct":null,"denominator":2},"negation":{"correct":null,"denominator":2}} | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 1803 | 748 | 6243 | 未測定・未算出 |
| scope-2 | False | 未測定・未算出 | 未測定・未算出 | 8 | {"predicate":{"correct":null,"denominator":2},"direction":{"correct":null,"denominator":2},"scope":{"correct":null,"denominator":2},"negation":{"correct":null,"denominator":2}} | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 72 | 484 | 4248 | 未測定・未算出 |
| scope-3 | False | 未測定・未算出 | 未測定・未算出 | 8 | {"predicate":{"correct":null,"denominator":2},"direction":{"correct":null,"denominator":2},"scope":{"correct":null,"denominator":2},"negation":{"correct":null,"denominator":2}} | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 108 | 632 | 4432 | 未測定・未算出 |
| en | False | 未測定・未算出 | 未測定・未算出 | 8 | {"predicate":{"correct":null,"denominator":2},"direction":{"correct":null,"denominator":2},"scope":{"correct":null,"denominator":2},"negation":{"correct":null,"denominator":2}} | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 1281 | 378 | 5351 | 未測定・未算出 |
| lojban | False | 未測定・未算出 | 未測定・未算出 | 8 | {"predicate":{"correct":null,"denominator":2},"direction":{"correct":null,"denominator":2},"scope":{"correct":null,"denominator":2},"negation":{"correct":null,"denominator":2}} | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 1500 | 952 | 6144 | 未測定・未算出 |

## 規則再利用の仮定会計

一回のbatchを各課題の規則一回とする仮定バイト計算。学習・キャッシュ・成功した再利用の測定ではない。

| arm | episodes | repeat_wire | rule_once_per_task |
| --- | --- | --- | --- |
| tavi | 1 | 4820 | 4820 |
| tavi | 10 | 48200 | 43016 |
| tavi | 100 | 482000 | 424976 |
| scope-4 | 1 | 4488 | 4488 |
| scope-4 | 10 | 44880 | 39012 |
| scope-4 | 100 | 448800 | 384252 |
| ast | 1 | 8716 | 8716 |
| ast | 10 | 87160 | 80293 |
| ast | 100 | 871600 | 796063 |
| mini | 1 | 4640 | 4640 |
| mini | 10 | 46400 | 42116 |
| mini | 100 | 464000 | 416876 |
| ja | 1 | 6243 | 6243 |
| ja | 10 | 62430 | 55698 |
| ja | 100 | 624300 | 550248 |
| scope-2 | 1 | 4248 | 4248 |
| scope-2 | 10 | 42480 | 38124 |
| scope-2 | 100 | 424800 | 376884 |
| scope-3 | 1 | 4432 | 4432 |
| scope-3 | 10 | 44320 | 38632 |
| scope-3 | 100 | 443200 | 380632 |
| en | 1 | 5351 | 5351 |
| en | 10 | 53510 | 50108 |
| en | 100 | 535100 | 497678 |
| lojban | 1 | 6144 | 6144 |
| lojban | 10 | 61440 | 52872 |
| lojban | 100 | 614400 | 520152 |

## Pareto front

{"frontier_status":"INCOMPLETE","fidelity_constrained_front":null,"descriptive_front":null}

## 条件別集計（全9候補）

単独はscope軸/指定世界セルのみ。全batchと分母が異なる。有効subsetは選択された分母。

| task | mode | constraint | coverage | planned | observed | valid | correct | denominator | valid_subset_correct | valid_subset_denominator | axis_totals | raw_constant | raw_constant_defined | raw_alternating | raw_alternating_defined | valid_position_patterns | planned_wire_bytes | observed_tokens | observed_token_requests | attempt_elapsed_ns |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| decode | batch | free | FULL | 9 | 0 | 0 | 未測定・未算出 | 72 | 0 | 0 | {"predicate":{"denominator":18,"correct":null},"direction":{"denominator":18,"correct":null},"scope":{"denominator":18,"correct":null},"negation":{"denominator":18,"correct":null}} | 0 | 0 | 0 | 0 | {} | 14147 | 未測定・未算出 | 0 | 0 |
| decode | batch | grammar | FULL | 9 | 0 | 0 | 未測定・未算出 | 72 | 0 | 0 | {"predicate":{"denominator":18,"correct":null},"direction":{"denominator":18,"correct":null},"scope":{"denominator":18,"correct":null},"negation":{"denominator":18,"correct":null}} | 0 | 0 | 0 | 0 | {} | 14696 | 未測定・未算出 | 0 | 0 |
| decode | batch-permuted | free | FULL | 9 | 0 | 0 | 未測定・未算出 | 72 | 0 | 0 | {"predicate":{"denominator":18,"correct":null},"direction":{"denominator":18,"correct":null},"scope":{"denominator":18,"correct":null},"negation":{"denominator":18,"correct":null}} | 0 | 0 | 0 | 0 | {} | 14147 | 未測定・未算出 | 0 | 0 |
| decode | batch-permuted | grammar | FULL | 9 | 0 | 0 | 未測定・未算出 | 72 | 0 | 0 | {"predicate":{"denominator":18,"correct":null},"direction":{"denominator":18,"correct":null},"scope":{"denominator":18,"correct":null},"negation":{"denominator":18,"correct":null}} | 0 | 0 | 0 | 0 | {} | 14696 | 未測定・未算出 | 0 | 0 |
| decode | single | free | PARTIAL | 18 | 0 | 0 | 未測定・未算出 | 18 | 0 | 0 | {"scope":{"denominator":18,"correct":null}} | 0 | 0 | 0 | 0 | {} | 26620 | 未測定・未算出 | 0 | 0 |
| decode | single | grammar | PARTIAL | 18 | 0 | 0 | 未測定・未算出 | 18 | 0 | 0 | {"scope":{"denominator":18,"correct":null}} | 0 | 0 | 0 | 0 | {} | 27088 | 未測定・未算出 | 0 | 0 |
| world | batch | free | FULL | 9 | 0 | 0 | 未測定・未算出 | 144 | 0 | 0 | {} | 0 | 0 | 0 | 0 | {} | 34935 | 未測定・未算出 | 0 | 0 |
| world | batch | grammar | FULL | 9 | 0 | 0 | 未測定・未算出 | 144 | 0 | 0 | {} | 0 | 0 | 0 | 0 | {} | 35844 | 未測定・未算出 | 0 | 0 |
| world | batch-permuted | free | FULL | 9 | 0 | 0 | 未測定・未算出 | 144 | 0 | 0 | {} | 0 | 0 | 0 | 0 | {} | 34935 | 未測定・未算出 | 0 | 0 |
| world | batch-permuted | grammar | FULL | 9 | 0 | 0 | 未測定・未算出 | 144 | 0 | 0 | {} | 0 | 0 | 0 | 0 | {} | 35844 | 未測定・未算出 | 0 | 0 |
| world | single | free | PARTIAL | 18 | 0 | 0 | 未測定・未算出 | 18 | 0 | 0 | {} | 0 | 0 | 0 | 0 | {} | 68637 | 未測定・未算出 | 0 | 0 |
| world | single | grammar | PARTIAL | 18 | 0 | 0 | 未測定・未算出 | 18 | 0 | 0 | {} | 0 | 0 | 0 | 0 | {} | 69105 | 未測定・未算出 | 0 | 0 |

## 候補別条件

| arm | task | mode | constraint | coverage | observed | requests | valid | correct | denominator |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| tavi | decode | single | free | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| tavi | decode | single | grammar | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| tavi | decode | batch | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| tavi | decode | batch | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| tavi | decode | batch-permuted | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| tavi | decode | batch-permuted | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| tavi | world | single | free | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| tavi | world | single | grammar | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| tavi | world | batch | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| tavi | world | batch | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| tavi | world | batch-permuted | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| tavi | world | batch-permuted | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| scope-4 | decode | single | free | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| scope-4 | decode | single | grammar | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| scope-4 | decode | batch | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| scope-4 | decode | batch | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| scope-4 | decode | batch-permuted | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| scope-4 | decode | batch-permuted | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| scope-4 | world | single | free | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| scope-4 | world | single | grammar | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| scope-4 | world | batch | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| scope-4 | world | batch | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| scope-4 | world | batch-permuted | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| scope-4 | world | batch-permuted | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| ast | decode | single | free | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| ast | decode | single | grammar | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| ast | decode | batch | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| ast | decode | batch | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| ast | decode | batch-permuted | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| ast | decode | batch-permuted | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| ast | world | single | free | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| ast | world | single | grammar | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| ast | world | batch | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| ast | world | batch | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| ast | world | batch-permuted | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| ast | world | batch-permuted | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| mini | decode | single | free | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| mini | decode | single | grammar | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| mini | decode | batch | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| mini | decode | batch | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| mini | decode | batch-permuted | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| mini | decode | batch-permuted | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| mini | world | single | free | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| mini | world | single | grammar | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| mini | world | batch | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| mini | world | batch | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| mini | world | batch-permuted | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| mini | world | batch-permuted | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| ja | decode | single | free | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| ja | decode | single | grammar | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| ja | decode | batch | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| ja | decode | batch | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| ja | decode | batch-permuted | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| ja | decode | batch-permuted | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| ja | world | single | free | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| ja | world | single | grammar | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| ja | world | batch | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| ja | world | batch | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| ja | world | batch-permuted | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| ja | world | batch-permuted | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| scope-2 | decode | single | free | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| scope-2 | decode | single | grammar | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| scope-2 | decode | batch | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| scope-2 | decode | batch | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| scope-2 | decode | batch-permuted | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| scope-2 | decode | batch-permuted | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| scope-2 | world | single | free | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| scope-2 | world | single | grammar | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| scope-2 | world | batch | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| scope-2 | world | batch | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| scope-2 | world | batch-permuted | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| scope-2 | world | batch-permuted | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| scope-3 | decode | single | free | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| scope-3 | decode | single | grammar | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| scope-3 | decode | batch | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| scope-3 | decode | batch | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| scope-3 | decode | batch-permuted | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| scope-3 | decode | batch-permuted | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| scope-3 | world | single | free | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| scope-3 | world | single | grammar | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| scope-3 | world | batch | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| scope-3 | world | batch | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| scope-3 | world | batch-permuted | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| scope-3 | world | batch-permuted | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| en | decode | single | free | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| en | decode | single | grammar | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| en | decode | batch | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| en | decode | batch | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| en | decode | batch-permuted | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| en | decode | batch-permuted | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| en | world | single | free | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| en | world | single | grammar | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| en | world | batch | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| en | world | batch | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| en | world | batch-permuted | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| en | world | batch-permuted | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| lojban | decode | single | free | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| lojban | decode | single | grammar | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| lojban | decode | batch | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| lojban | decode | batch | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| lojban | decode | batch-permuted | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| lojban | decode | batch-permuted | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 8 |
| lojban | world | single | free | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| lojban | world | single | grammar | PARTIAL | 0 | 2 | 0 | 未測定・未算出 | 2 |
| lojban | world | batch | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| lojban | world | batch | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| lojban | world | batch-permuted | free | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |
| lojban | world | batch-permuted | grammar | FULL | 0 | 1 | 0 | 未測定・未算出 | 16 |

## 対照（元の意味セルに戻して照合）

matched_correctは共通対象の正答数、cell_agreementは両有効の属性/世界判断の一致数。位置列が同じことと意味保持は別。

| sequence | arm | task | mode | constraint | coverage | correct | decision_denominator | raw_position_pattern | matched_free_batch | matched_free | matched_original_order |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 18 | tavi | decode | batch-permuted | free | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":0,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | {"sequence":0,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 38 | tavi | world | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":5,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 41 | tavi | world | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":5,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 42 | tavi | world | batch-permuted | grammar | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":5,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":93,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":58,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 45 | tavi | decode | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":0,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 58 | tavi | world | batch | grammar | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":5,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":5,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 63 | tavi | decode | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":0,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 64 | tavi | world | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":5,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":41,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 70 | tavi | decode | batch | grammar | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":0,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":0,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 89 | tavi | decode | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":0,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":63,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 93 | tavi | world | batch-permuted | free | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":5,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | {"sequence":5,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 107 | tavi | decode | batch-permuted | grammar | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":0,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":18,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":70,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 108 | tavi | decode | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":0,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":45,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 120 | tavi | world | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":5,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":38,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 19 | scope-4 | world | batch-permuted | grammar | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":4,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":47,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":37,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 25 | scope-4 | decode | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":1,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 37 | scope-4 | world | batch | grammar | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":4,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":4,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 40 | scope-4 | decode | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":1,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":97,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 46 | scope-4 | decode | batch-permuted | free | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":1,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | {"sequence":1,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 47 | scope-4 | world | batch-permuted | free | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":4,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | {"sequence":4,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 52 | scope-4 | decode | batch | grammar | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":1,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":1,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 59 | scope-4 | decode | batch-permuted | grammar | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":1,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":46,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":52,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 66 | scope-4 | decode | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":1,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":25,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 78 | scope-4 | world | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":4,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":111,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 82 | scope-4 | world | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":4,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 96 | scope-4 | world | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":4,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":82,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 97 | scope-4 | decode | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":1,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 111 | scope-4 | world | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":4,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 30 | ast | decode | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":15,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 31 | ast | world | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":2,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":142,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 35 | ast | world | batch | grammar | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":2,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":2,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 36 | ast | decode | batch-permuted | free | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":15,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | {"sequence":15,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 49 | ast | decode | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":15,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":30,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 73 | ast | decode | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":15,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":81,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 74 | ast | decode | batch | grammar | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":15,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":15,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 75 | ast | world | batch-permuted | free | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":2,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | {"sequence":2,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 76 | ast | world | batch-permuted | grammar | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":2,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":75,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":35,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 81 | ast | decode | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":15,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 84 | ast | decode | batch-permuted | grammar | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":15,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":36,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":74,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 104 | ast | world | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":2,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 134 | ast | world | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":2,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":104,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 142 | ast | world | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":2,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 21 | mini | world | batch-permuted | free | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":3,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | {"sequence":3,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 23 | mini | decode | batch-permuted | free | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":12,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | {"sequence":12,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 24 | mini | world | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":3,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":125,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 26 | mini | decode | batch | grammar | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":12,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":12,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 56 | mini | decode | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":12,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":136,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 61 | mini | decode | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":12,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":65,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 62 | mini | world | batch | grammar | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":3,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":3,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 65 | mini | decode | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":12,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 71 | mini | world | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":3,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 100 | mini | decode | batch-permuted | grammar | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":12,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":23,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":26,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 114 | mini | world | batch-permuted | grammar | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":3,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":21,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":62,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 125 | mini | world | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":3,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 135 | mini | world | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":3,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":71,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 136 | mini | decode | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":12,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 20 | ja | world | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":16,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 32 | ja | world | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":16,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":130,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 34 | ja | world | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":16,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":20,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 69 | ja | decode | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":6,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":118,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 86 | ja | world | batch-permuted | grammar | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":16,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":119,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":124,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 90 | ja | decode | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":6,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":115,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 110 | ja | decode | batch | grammar | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":6,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":6,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 115 | ja | decode | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":6,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 118 | ja | decode | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":6,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 119 | ja | world | batch-permuted | free | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":16,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | {"sequence":16,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 121 | ja | decode | batch-permuted | free | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":6,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | {"sequence":6,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 124 | ja | world | batch | grammar | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":16,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":16,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 130 | ja | world | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":16,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 139 | ja | decode | batch-permuted | grammar | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":6,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":121,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":110,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 22 | scope-2 | world | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":13,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 44 | scope-2 | decode | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":7,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 48 | scope-2 | decode | batch | grammar | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":7,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":7,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 50 | scope-2 | decode | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":7,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 51 | scope-2 | world | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":13,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 55 | scope-2 | decode | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":7,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":44,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 83 | scope-2 | decode | batch-permuted | free | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":7,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | {"sequence":7,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 85 | scope-2 | world | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":13,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":22,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 88 | scope-2 | world | batch-permuted | free | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":13,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | {"sequence":13,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 95 | scope-2 | decode | batch-permuted | grammar | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":7,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":83,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":48,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 101 | scope-2 | world | batch-permuted | grammar | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":13,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":88,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":128,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 113 | scope-2 | world | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":13,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":51,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 117 | scope-2 | decode | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":7,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":50,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 128 | scope-2 | world | batch | grammar | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":13,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":13,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 33 | scope-3 | decode | batch | grammar | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":8,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":8,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 53 | scope-3 | world | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":9,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 68 | scope-3 | world | batch | grammar | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":9,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":9,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 72 | scope-3 | world | batch-permuted | free | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":9,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | {"sequence":9,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 79 | scope-3 | decode | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":8,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 80 | scope-3 | decode | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":8,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":79,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 102 | scope-3 | world | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":9,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 105 | scope-3 | decode | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":8,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":129,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 109 | scope-3 | world | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":9,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":53,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 127 | scope-3 | world | batch-permuted | grammar | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":9,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":72,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":68,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 129 | scope-3 | decode | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":8,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 137 | scope-3 | world | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":9,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":102,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 140 | scope-3 | decode | batch-permuted | free | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":8,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | {"sequence":8,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 141 | scope-3 | decode | batch-permuted | grammar | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":8,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":140,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":33,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 28 | en | world | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":10,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 39 | en | decode | batch | grammar | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":17,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":17,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 43 | en | decode | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":17,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 54 | en | world | batch-permuted | free | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":10,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | {"sequence":10,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 77 | en | world | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":10,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":28,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 87 | en | world | batch-permuted | grammar | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":10,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":54,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":133,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 91 | en | world | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":10,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":131,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 103 | en | decode | batch-permuted | free | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":17,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | {"sequence":17,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 106 | en | decode | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":17,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":43,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 116 | en | decode | batch-permuted | grammar | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":17,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":103,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":39,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 122 | en | decode | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":17,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":126,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 126 | en | decode | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":17,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 131 | en | world | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":10,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 133 | en | world | batch | grammar | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":10,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":10,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 27 | lojban | decode | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":14,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":123,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 29 | lojban | decode | batch | grammar | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":14,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":14,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 57 | lojban | world | batch-permuted | free | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":11,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | {"sequence":11,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 60 | lojban | decode | batch-permuted | free | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":14,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | {"sequence":14,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 67 | lojban | world | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":11,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 92 | lojban | decode | batch-permuted | grammar | FULL | 未測定・未算出 | 8 | 未測定・未算出 | {"sequence":14,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":60,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":29,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":8,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 94 | lojban | world | batch-permuted | grammar | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":11,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":57,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":143,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} |
| 98 | lojban | world | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":11,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":67,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 99 | lojban | world | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":11,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":138,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 112 | lojban | decode | single | grammar | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":14,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":132,"observed":false,"format_valid":null,"correct":null,"denominator":1,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |
| 123 | lojban | decode | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":14,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 132 | lojban | decode | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":14,"observed":false,"format_valid":null,"correct":null,"denominator":8,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 138 | lojban | world | single | free | PARTIAL | 未測定・未算出 | 1 | 未測定・未算出 | {"sequence":11,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":1,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 | 未測定・未算出 |
| 143 | lojban | world | batch | grammar | FULL | 未測定・未算出 | 16 | 未測定・未算出 | {"sequence":11,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | {"sequence":11,"observed":false,"format_valid":null,"correct":null,"denominator":16,"matched_denominator":16,"matched_correct":null,"both_valid_decisions":0,"cell_agreement":0,"same_raw_position_string":null} | 未測定・未算出 |

## 世界の軸別ペア診断

両端正答と真理値関係を区別する。セルを共有する対は独立標本ではない。

| sequence | arm | mode | constraint | axis | kind | indices | both_correct | relation_correct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | ast | batch | free | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 2 | ast | batch | free | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 2 | ast | batch | free | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 2 | ast | batch | free | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 2 | ast | batch | free | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 2 | ast | batch | free | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 2 | ast | batch | free | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 2 | ast | batch | free | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 2 | ast | batch | free | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 2 | ast | batch | free | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 3 | mini | batch | free | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 3 | mini | batch | free | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 3 | mini | batch | free | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 3 | mini | batch | free | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 3 | mini | batch | free | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 3 | mini | batch | free | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 3 | mini | batch | free | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 3 | mini | batch | free | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 3 | mini | batch | free | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 3 | mini | batch | free | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 4 | scope-4 | batch | free | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 4 | scope-4 | batch | free | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 4 | scope-4 | batch | free | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 4 | scope-4 | batch | free | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 4 | scope-4 | batch | free | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 4 | scope-4 | batch | free | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 4 | scope-4 | batch | free | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 4 | scope-4 | batch | free | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 4 | scope-4 | batch | free | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 4 | scope-4 | batch | free | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 5 | tavi | batch | free | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 5 | tavi | batch | free | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 5 | tavi | batch | free | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 5 | tavi | batch | free | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 5 | tavi | batch | free | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 5 | tavi | batch | free | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 5 | tavi | batch | free | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 5 | tavi | batch | free | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 5 | tavi | batch | free | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 5 | tavi | batch | free | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 9 | scope-3 | batch | free | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 9 | scope-3 | batch | free | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 9 | scope-3 | batch | free | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 9 | scope-3 | batch | free | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 9 | scope-3 | batch | free | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 9 | scope-3 | batch | free | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 9 | scope-3 | batch | free | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 9 | scope-3 | batch | free | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 9 | scope-3 | batch | free | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 9 | scope-3 | batch | free | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 10 | en | batch | free | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 10 | en | batch | free | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 10 | en | batch | free | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 10 | en | batch | free | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 10 | en | batch | free | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 10 | en | batch | free | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 10 | en | batch | free | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 10 | en | batch | free | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 10 | en | batch | free | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 10 | en | batch | free | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 11 | lojban | batch | free | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 11 | lojban | batch | free | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 11 | lojban | batch | free | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 11 | lojban | batch | free | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 11 | lojban | batch | free | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 11 | lojban | batch | free | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 11 | lojban | batch | free | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 11 | lojban | batch | free | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 11 | lojban | batch | free | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 11 | lojban | batch | free | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 13 | scope-2 | batch | free | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 13 | scope-2 | batch | free | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 13 | scope-2 | batch | free | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 13 | scope-2 | batch | free | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 13 | scope-2 | batch | free | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 13 | scope-2 | batch | free | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 13 | scope-2 | batch | free | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 13 | scope-2 | batch | free | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 13 | scope-2 | batch | free | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 13 | scope-2 | batch | free | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 16 | ja | batch | free | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 16 | ja | batch | free | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 16 | ja | batch | free | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 16 | ja | batch | free | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 16 | ja | batch | free | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 16 | ja | batch | free | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 16 | ja | batch | free | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 16 | ja | batch | free | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 16 | ja | batch | free | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 16 | ja | batch | free | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 19 | scope-4 | batch-permuted | grammar | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 19 | scope-4 | batch-permuted | grammar | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 19 | scope-4 | batch-permuted | grammar | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 19 | scope-4 | batch-permuted | grammar | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 19 | scope-4 | batch-permuted | grammar | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 19 | scope-4 | batch-permuted | grammar | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 19 | scope-4 | batch-permuted | grammar | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 19 | scope-4 | batch-permuted | grammar | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 19 | scope-4 | batch-permuted | grammar | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 19 | scope-4 | batch-permuted | grammar | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 21 | mini | batch-permuted | free | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 21 | mini | batch-permuted | free | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 21 | mini | batch-permuted | free | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 21 | mini | batch-permuted | free | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 21 | mini | batch-permuted | free | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 21 | mini | batch-permuted | free | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 21 | mini | batch-permuted | free | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 21 | mini | batch-permuted | free | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 21 | mini | batch-permuted | free | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 21 | mini | batch-permuted | free | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 35 | ast | batch | grammar | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 35 | ast | batch | grammar | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 35 | ast | batch | grammar | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 35 | ast | batch | grammar | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 35 | ast | batch | grammar | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 35 | ast | batch | grammar | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 35 | ast | batch | grammar | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 35 | ast | batch | grammar | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 35 | ast | batch | grammar | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 35 | ast | batch | grammar | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 37 | scope-4 | batch | grammar | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 37 | scope-4 | batch | grammar | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 37 | scope-4 | batch | grammar | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 37 | scope-4 | batch | grammar | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 37 | scope-4 | batch | grammar | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 37 | scope-4 | batch | grammar | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 37 | scope-4 | batch | grammar | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 37 | scope-4 | batch | grammar | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 37 | scope-4 | batch | grammar | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 37 | scope-4 | batch | grammar | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 42 | tavi | batch-permuted | grammar | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 42 | tavi | batch-permuted | grammar | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 42 | tavi | batch-permuted | grammar | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 42 | tavi | batch-permuted | grammar | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 42 | tavi | batch-permuted | grammar | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 42 | tavi | batch-permuted | grammar | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 42 | tavi | batch-permuted | grammar | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 42 | tavi | batch-permuted | grammar | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 42 | tavi | batch-permuted | grammar | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 42 | tavi | batch-permuted | grammar | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 47 | scope-4 | batch-permuted | free | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 47 | scope-4 | batch-permuted | free | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 47 | scope-4 | batch-permuted | free | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 47 | scope-4 | batch-permuted | free | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 47 | scope-4 | batch-permuted | free | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 47 | scope-4 | batch-permuted | free | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 47 | scope-4 | batch-permuted | free | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 47 | scope-4 | batch-permuted | free | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 47 | scope-4 | batch-permuted | free | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 47 | scope-4 | batch-permuted | free | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 54 | en | batch-permuted | free | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 54 | en | batch-permuted | free | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 54 | en | batch-permuted | free | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 54 | en | batch-permuted | free | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 54 | en | batch-permuted | free | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 54 | en | batch-permuted | free | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 54 | en | batch-permuted | free | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 54 | en | batch-permuted | free | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 54 | en | batch-permuted | free | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 54 | en | batch-permuted | free | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 57 | lojban | batch-permuted | free | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 57 | lojban | batch-permuted | free | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 57 | lojban | batch-permuted | free | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 57 | lojban | batch-permuted | free | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 57 | lojban | batch-permuted | free | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 57 | lojban | batch-permuted | free | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 57 | lojban | batch-permuted | free | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 57 | lojban | batch-permuted | free | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 57 | lojban | batch-permuted | free | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 57 | lojban | batch-permuted | free | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 58 | tavi | batch | grammar | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 58 | tavi | batch | grammar | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 58 | tavi | batch | grammar | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 58 | tavi | batch | grammar | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 58 | tavi | batch | grammar | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 58 | tavi | batch | grammar | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 58 | tavi | batch | grammar | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 58 | tavi | batch | grammar | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 58 | tavi | batch | grammar | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 58 | tavi | batch | grammar | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 62 | mini | batch | grammar | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 62 | mini | batch | grammar | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 62 | mini | batch | grammar | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 62 | mini | batch | grammar | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 62 | mini | batch | grammar | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 62 | mini | batch | grammar | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 62 | mini | batch | grammar | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 62 | mini | batch | grammar | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 62 | mini | batch | grammar | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 62 | mini | batch | grammar | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 68 | scope-3 | batch | grammar | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 68 | scope-3 | batch | grammar | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 68 | scope-3 | batch | grammar | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 68 | scope-3 | batch | grammar | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 68 | scope-3 | batch | grammar | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 68 | scope-3 | batch | grammar | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 68 | scope-3 | batch | grammar | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 68 | scope-3 | batch | grammar | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 68 | scope-3 | batch | grammar | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 68 | scope-3 | batch | grammar | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 72 | scope-3 | batch-permuted | free | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 72 | scope-3 | batch-permuted | free | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 72 | scope-3 | batch-permuted | free | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 72 | scope-3 | batch-permuted | free | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 72 | scope-3 | batch-permuted | free | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 72 | scope-3 | batch-permuted | free | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 72 | scope-3 | batch-permuted | free | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 72 | scope-3 | batch-permuted | free | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 72 | scope-3 | batch-permuted | free | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 72 | scope-3 | batch-permuted | free | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 75 | ast | batch-permuted | free | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 75 | ast | batch-permuted | free | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 75 | ast | batch-permuted | free | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 75 | ast | batch-permuted | free | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 75 | ast | batch-permuted | free | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 75 | ast | batch-permuted | free | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 75 | ast | batch-permuted | free | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 75 | ast | batch-permuted | free | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 75 | ast | batch-permuted | free | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 75 | ast | batch-permuted | free | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 76 | ast | batch-permuted | grammar | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 76 | ast | batch-permuted | grammar | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 76 | ast | batch-permuted | grammar | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 76 | ast | batch-permuted | grammar | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 76 | ast | batch-permuted | grammar | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 76 | ast | batch-permuted | grammar | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 76 | ast | batch-permuted | grammar | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 76 | ast | batch-permuted | grammar | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 76 | ast | batch-permuted | grammar | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 76 | ast | batch-permuted | grammar | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 86 | ja | batch-permuted | grammar | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 86 | ja | batch-permuted | grammar | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 86 | ja | batch-permuted | grammar | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 86 | ja | batch-permuted | grammar | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 86 | ja | batch-permuted | grammar | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 86 | ja | batch-permuted | grammar | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 86 | ja | batch-permuted | grammar | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 86 | ja | batch-permuted | grammar | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 86 | ja | batch-permuted | grammar | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 86 | ja | batch-permuted | grammar | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 87 | en | batch-permuted | grammar | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 87 | en | batch-permuted | grammar | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 87 | en | batch-permuted | grammar | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 87 | en | batch-permuted | grammar | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 87 | en | batch-permuted | grammar | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 87 | en | batch-permuted | grammar | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 87 | en | batch-permuted | grammar | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 87 | en | batch-permuted | grammar | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 87 | en | batch-permuted | grammar | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 87 | en | batch-permuted | grammar | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 88 | scope-2 | batch-permuted | free | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 88 | scope-2 | batch-permuted | free | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 88 | scope-2 | batch-permuted | free | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 88 | scope-2 | batch-permuted | free | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 88 | scope-2 | batch-permuted | free | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 88 | scope-2 | batch-permuted | free | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 88 | scope-2 | batch-permuted | free | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 88 | scope-2 | batch-permuted | free | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 88 | scope-2 | batch-permuted | free | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 88 | scope-2 | batch-permuted | free | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 93 | tavi | batch-permuted | free | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 93 | tavi | batch-permuted | free | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 93 | tavi | batch-permuted | free | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 93 | tavi | batch-permuted | free | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 93 | tavi | batch-permuted | free | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 93 | tavi | batch-permuted | free | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 93 | tavi | batch-permuted | free | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 93 | tavi | batch-permuted | free | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 93 | tavi | batch-permuted | free | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 93 | tavi | batch-permuted | free | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 94 | lojban | batch-permuted | grammar | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 94 | lojban | batch-permuted | grammar | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 94 | lojban | batch-permuted | grammar | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 94 | lojban | batch-permuted | grammar | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 94 | lojban | batch-permuted | grammar | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 94 | lojban | batch-permuted | grammar | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 94 | lojban | batch-permuted | grammar | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 94 | lojban | batch-permuted | grammar | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 94 | lojban | batch-permuted | grammar | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 94 | lojban | batch-permuted | grammar | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 101 | scope-2 | batch-permuted | grammar | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 101 | scope-2 | batch-permuted | grammar | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 101 | scope-2 | batch-permuted | grammar | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 101 | scope-2 | batch-permuted | grammar | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 101 | scope-2 | batch-permuted | grammar | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 101 | scope-2 | batch-permuted | grammar | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 101 | scope-2 | batch-permuted | grammar | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 101 | scope-2 | batch-permuted | grammar | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 101 | scope-2 | batch-permuted | grammar | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 101 | scope-2 | batch-permuted | grammar | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 114 | mini | batch-permuted | grammar | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 114 | mini | batch-permuted | grammar | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 114 | mini | batch-permuted | grammar | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 114 | mini | batch-permuted | grammar | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 114 | mini | batch-permuted | grammar | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 114 | mini | batch-permuted | grammar | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 114 | mini | batch-permuted | grammar | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 114 | mini | batch-permuted | grammar | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 114 | mini | batch-permuted | grammar | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 114 | mini | batch-permuted | grammar | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 119 | ja | batch-permuted | free | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 119 | ja | batch-permuted | free | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 119 | ja | batch-permuted | free | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 119 | ja | batch-permuted | free | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 119 | ja | batch-permuted | free | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 119 | ja | batch-permuted | free | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 119 | ja | batch-permuted | free | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 119 | ja | batch-permuted | free | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 119 | ja | batch-permuted | free | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 119 | ja | batch-permuted | free | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 124 | ja | batch | grammar | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 124 | ja | batch | grammar | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 124 | ja | batch | grammar | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 124 | ja | batch | grammar | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 124 | ja | batch | grammar | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 124 | ja | batch | grammar | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 124 | ja | batch | grammar | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 124 | ja | batch | grammar | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 124 | ja | batch | grammar | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 124 | ja | batch | grammar | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 127 | scope-3 | batch-permuted | grammar | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 127 | scope-3 | batch-permuted | grammar | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 127 | scope-3 | batch-permuted | grammar | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 127 | scope-3 | batch-permuted | grammar | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 127 | scope-3 | batch-permuted | grammar | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 127 | scope-3 | batch-permuted | grammar | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 127 | scope-3 | batch-permuted | grammar | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 127 | scope-3 | batch-permuted | grammar | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 127 | scope-3 | batch-permuted | grammar | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 127 | scope-3 | batch-permuted | grammar | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 128 | scope-2 | batch | grammar | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 128 | scope-2 | batch | grammar | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 128 | scope-2 | batch | grammar | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 128 | scope-2 | batch | grammar | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 128 | scope-2 | batch | grammar | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 128 | scope-2 | batch | grammar | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 128 | scope-2 | batch | grammar | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 128 | scope-2 | batch | grammar | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 128 | scope-2 | batch | grammar | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 128 | scope-2 | batch | grammar | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 133 | en | batch | grammar | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 133 | en | batch | grammar | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 133 | en | batch | grammar | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 133 | en | batch | grammar | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 133 | en | batch | grammar | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 133 | en | batch | grammar | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 133 | en | batch | grammar | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 133 | en | batch | grammar | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 133 | en | batch | grammar | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 133 | en | batch | grammar | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |
| 143 | lojban | batch | grammar | predicate | flip | [10,8] | 未測定・未算出 | 未測定・未算出 |
| 143 | lojban | batch | grammar | predicate | nonflip | [12,2] | 未測定・未算出 | 未測定・未算出 |
| 143 | lojban | batch | grammar | direction | flip | [13,14] | 未測定・未算出 | 未測定・未算出 |
| 143 | lojban | batch | grammar | direction | nonflip | [7,0] | 未測定・未算出 | 未測定・未算出 |
| 143 | lojban | batch | grammar | scope | flip | [5,11] | 未測定・未算出 | 未測定・未算出 |
| 143 | lojban | batch | grammar | scope | nonflip | [1,4] | 未測定・未算出 | 未測定・未算出 |
| 143 | lojban | batch | grammar | negation | flip | [9,6] | 未測定・未算出 | 未測定・未算出 |
| 143 | lojban | batch | grammar | negation | world-change-nonflip | [3,15] | 未測定・未算出 | 未測定・未算出 |
| 143 | lojban | batch | grammar | scope | flip | [12,0] | 未測定・未算出 | 未測定・未算出 |
| 143 | lojban | batch | grammar | world | world-change-flip | [4,11] | 未測定・未算出 | 未測定・未算出 |

## 応答原本の診断

定数・交互は指定alphabetの生回答の診断。単一文字の交互性は未算出。形式適合を意味しない。

| sequence | arm | task | mode | constraint | status | format_valid | gold | position_pattern | correct | denominator | raw_content_chars | raw_constant | raw_alternating | raw_label_counts | finish_reason | response_bytes | wire_bytes | tokens | elapsed_ns |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | tavi | decode | batch | free | MISSING | 未測定・未算出 | BAABABBA | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1483 | 未測定・未算出 | 未測定・未算出 |
| 1 | scope-4 | decode | batch | free | MISSING | 未測定・未算出 | BAABABBA | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1476 | 未測定・未算出 | 未測定・未算出 |
| 2 | ast | world | batch | free | MISSING | 未測定・未算出 | TFFTFFTTTFFTFFTT | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 6743 | 未測定・未算出 | 未測定・未算出 |
| 3 | mini | world | batch | free | MISSING | 未測定・未算出 | TFFTFFTTTFFTFFTT | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3216 | 未測定・未算出 | 未測定・未算出 |
| 4 | scope-4 | world | batch | free | MISSING | 未測定・未算出 | TFFTFFTTTFFTFFTT | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3012 | 未測定・未算出 | 未測定・未算出 |
| 5 | tavi | world | batch | free | MISSING | 未測定・未算出 | TFFTFFTTTFFTFFTT | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3337 | 未測定・未算出 | 未測定・未算出 |
| 6 | ja | decode | batch | free | MISSING | 未測定・未算出 | BAABABBA | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1706 | 未測定・未算出 | 未測定・未算出 |
| 7 | scope-2 | decode | batch | free | MISSING | 未測定・未算出 | BAABABBA | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1384 | 未測定・未算出 | 未測定・未算出 |
| 8 | scope-3 | decode | batch | free | MISSING | 未測定・未算出 | BAABABBA | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1462 | 未測定・未算出 | 未測定・未算出 |
| 9 | scope-3 | world | batch | free | MISSING | 未測定・未算出 | TFFTFFTTTFFTFFTT | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2970 | 未測定・未算出 | 未測定・未算出 |
| 10 | en | world | batch | free | MISSING | 未測定・未算出 | TFFTFFTTTFFTFFTT | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3888 | 未測定・未算出 | 未測定・未算出 |
| 11 | lojban | world | batch | free | MISSING | 未測定・未算出 | TFFTFFTTTFFTFFTT | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 4368 | 未測定・未算出 | 未測定・未算出 |
| 12 | mini | decode | batch | free | MISSING | 未測定・未算出 | BAABABBA | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1424 | 未測定・未算出 | 未測定・未算出 |
| 13 | scope-2 | world | batch | free | MISSING | 未測定・未算出 | TFFTFFTTTFFTFFTT | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2864 | 未測定・未算出 | 未測定・未算出 |
| 14 | lojban | decode | batch | free | MISSING | 未測定・未算出 | BAABABBA | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1776 | 未測定・未算出 | 未測定・未算出 |
| 15 | ast | decode | batch | free | MISSING | 未測定・未算出 | BAABABBA | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1973 | 未測定・未算出 | 未測定・未算出 |
| 16 | ja | world | batch | free | MISSING | 未測定・未算出 | TFFTFFTTTFFTFFTT | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 4537 | 未測定・未算出 | 未測定・未算出 |
| 17 | en | decode | batch | free | MISSING | 未測定・未算出 | BAABABBA | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1463 | 未測定・未算出 | 未測定・未算出 |
| 18 | tavi | decode | batch-permuted | free | MISSING | 未測定・未算出 | ABBABAAB | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1483 | 未測定・未算出 | 未測定・未算出 |
| 19 | scope-4 | world | batch-permuted | grammar | MISSING | 未測定・未算出 | FTTFTTFFFTTFTTFF | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3113 | 未測定・未算出 | 未測定・未算出 |
| 20 | ja | world | single | free | MISSING | 未測定・未算出 | T | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 4469 | 未測定・未算出 | 未測定・未算出 |
| 21 | mini | world | batch-permuted | free | MISSING | 未測定・未算出 | FTTFTTFFFTTFTTFF | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3216 | 未測定・未算出 | 未測定・未算出 |
| 22 | scope-2 | world | single | free | MISSING | 未測定・未算出 | T | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2796 | 未測定・未算出 | 未測定・未算出 |
| 23 | mini | decode | batch-permuted | free | MISSING | 未測定・未算出 | ABBABAAB | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1424 | 未測定・未算出 | 未測定・未算出 |
| 24 | mini | world | single | grammar | MISSING | 未測定・未算出 | T | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3174 | 未測定・未算出 | 未測定・未算出 |
| 25 | scope-4 | decode | single | free | MISSING | 未測定・未算出 | A | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1383 | 未測定・未算出 | 未測定・未算出 |
| 26 | mini | decode | batch | grammar | MISSING | 未測定・未算出 | BAABABBA | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1485 | 未測定・未算出 | 未測定・未算出 |
| 27 | lojban | decode | single | grammar | MISSING | 未測定・未算出 | B | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1709 | 未測定・未算出 | 未測定・未算出 |
| 28 | en | world | single | free | MISSING | 未測定・未算出 | F | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3819 | 未測定・未算出 | 未測定・未算出 |
| 29 | lojban | decode | batch | grammar | MISSING | 未測定・未算出 | BAABABBA | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1837 | 未測定・未算出 | 未測定・未算出 |
| 30 | ast | decode | single | free | MISSING | 未測定・未算出 | B | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1880 | 未測定・未算出 | 未測定・未算出 |
| 31 | ast | world | single | grammar | MISSING | 未測定・未算出 | F | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 6700 | 未測定・未算出 | 未測定・未算出 |
| 32 | ja | world | single | grammar | MISSING | 未測定・未算出 | F | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 4494 | 未測定・未算出 | 未測定・未算出 |
| 33 | scope-3 | decode | batch | grammar | MISSING | 未測定・未算出 | BAABABBA | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1523 | 未測定・未算出 | 未測定・未算出 |
| 34 | ja | world | single | grammar | MISSING | 未測定・未算出 | T | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 4495 | 未測定・未算出 | 未測定・未算出 |
| 35 | ast | world | batch | grammar | MISSING | 未測定・未算出 | TFFTFFTTTFFTFFTT | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 6844 | 未測定・未算出 | 未測定・未算出 |
| 36 | ast | decode | batch-permuted | free | MISSING | 未測定・未算出 | ABBABAAB | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1973 | 未測定・未算出 | 未測定・未算出 |
| 37 | scope-4 | world | batch | grammar | MISSING | 未測定・未算出 | TFFTFFTTTFFTFFTT | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3113 | 未測定・未算出 | 未測定・未算出 |
| 38 | tavi | world | single | free | MISSING | 未測定・未算出 | T | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3269 | 未測定・未算出 | 未測定・未算出 |
| 39 | en | decode | batch | grammar | MISSING | 未測定・未算出 | BAABABBA | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1524 | 未測定・未算出 | 未測定・未算出 |
| 40 | scope-4 | decode | single | grammar | MISSING | 未測定・未算出 | B | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1409 | 未測定・未算出 | 未測定・未算出 |
| 41 | tavi | world | single | free | MISSING | 未測定・未算出 | F | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3268 | 未測定・未算出 | 未測定・未算出 |
| 42 | tavi | world | batch-permuted | grammar | MISSING | 未測定・未算出 | FTTFTTFFFTTFTTFF | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3438 | 未測定・未算出 | 未測定・未算出 |
| 43 | en | decode | single | free | MISSING | 未測定・未算出 | B | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1370 | 未測定・未算出 | 未測定・未算出 |
| 44 | scope-2 | decode | single | free | MISSING | 未測定・未算出 | B | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1291 | 未測定・未算出 | 未測定・未算出 |
| 45 | tavi | decode | single | free | MISSING | 未測定・未算出 | B | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1390 | 未測定・未算出 | 未測定・未算出 |
| 46 | scope-4 | decode | batch-permuted | free | MISSING | 未測定・未算出 | ABBABAAB | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1476 | 未測定・未算出 | 未測定・未算出 |
| 47 | scope-4 | world | batch-permuted | free | MISSING | 未測定・未算出 | FTTFTTFFFTTFTTFF | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3012 | 未測定・未算出 | 未測定・未算出 |
| 48 | scope-2 | decode | batch | grammar | MISSING | 未測定・未算出 | BAABABBA | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1445 | 未測定・未算出 | 未測定・未算出 |
| 49 | ast | decode | single | grammar | MISSING | 未測定・未算出 | B | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1906 | 未測定・未算出 | 未測定・未算出 |
| 50 | scope-2 | decode | single | free | MISSING | 未測定・未算出 | A | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1291 | 未測定・未算出 | 未測定・未算出 |
| 51 | scope-2 | world | single | free | MISSING | 未測定・未算出 | F | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2795 | 未測定・未算出 | 未測定・未算出 |
| 52 | scope-4 | decode | batch | grammar | MISSING | 未測定・未算出 | BAABABBA | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1537 | 未測定・未算出 | 未測定・未算出 |
| 53 | scope-3 | world | single | free | MISSING | 未測定・未算出 | F | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2901 | 未測定・未算出 | 未測定・未算出 |
| 54 | en | world | batch-permuted | free | MISSING | 未測定・未算出 | FTTFTTFFFTTFTTFF | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3888 | 未測定・未算出 | 未測定・未算出 |
| 55 | scope-2 | decode | single | grammar | MISSING | 未測定・未算出 | B | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1317 | 未測定・未算出 | 未測定・未算出 |
| 56 | mini | decode | single | grammar | MISSING | 未測定・未算出 | B | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1357 | 未測定・未算出 | 未測定・未算出 |
| 57 | lojban | world | batch-permuted | free | MISSING | 未測定・未算出 | FTTFTTFFFTTFTTFF | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 4368 | 未測定・未算出 | 未測定・未算出 |
| 58 | tavi | world | batch | grammar | MISSING | 未測定・未算出 | TFFTFFTTTFFTFFTT | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3438 | 未測定・未算出 | 未測定・未算出 |
| 59 | scope-4 | decode | batch-permuted | grammar | MISSING | 未測定・未算出 | ABBABAAB | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1537 | 未測定・未算出 | 未測定・未算出 |
| 60 | lojban | decode | batch-permuted | free | MISSING | 未測定・未算出 | ABBABAAB | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1776 | 未測定・未算出 | 未測定・未算出 |
| 61 | mini | decode | single | grammar | MISSING | 未測定・未算出 | A | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1357 | 未測定・未算出 | 未測定・未算出 |
| 62 | mini | world | batch | grammar | MISSING | 未測定・未算出 | TFFTFFTTTFFTFFTT | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3317 | 未測定・未算出 | 未測定・未算出 |
| 63 | tavi | decode | single | free | MISSING | 未測定・未算出 | A | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1390 | 未測定・未算出 | 未測定・未算出 |
| 64 | tavi | world | single | grammar | MISSING | 未測定・未算出 | F | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3294 | 未測定・未算出 | 未測定・未算出 |
| 65 | mini | decode | single | free | MISSING | 未測定・未算出 | A | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1331 | 未測定・未算出 | 未測定・未算出 |
| 66 | scope-4 | decode | single | grammar | MISSING | 未測定・未算出 | A | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1409 | 未測定・未算出 | 未測定・未算出 |
| 67 | lojban | world | single | free | MISSING | 未測定・未算出 | T | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 4300 | 未測定・未算出 | 未測定・未算出 |
| 68 | scope-3 | world | batch | grammar | MISSING | 未測定・未算出 | TFFTFFTTTFFTFFTT | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3071 | 未測定・未算出 | 未測定・未算出 |
| 69 | ja | decode | single | grammar | MISSING | 未測定・未算出 | B | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1639 | 未測定・未算出 | 未測定・未算出 |
| 70 | tavi | decode | batch | grammar | MISSING | 未測定・未算出 | BAABABBA | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1544 | 未測定・未算出 | 未測定・未算出 |
| 71 | mini | world | single | free | MISSING | 未測定・未算出 | F | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3147 | 未測定・未算出 | 未測定・未算出 |
| 72 | scope-3 | world | batch-permuted | free | MISSING | 未測定・未算出 | FTTFTTFFFTTFTTFF | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2970 | 未測定・未算出 | 未測定・未算出 |
| 73 | ast | decode | single | grammar | MISSING | 未測定・未算出 | A | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1906 | 未測定・未算出 | 未測定・未算出 |
| 74 | ast | decode | batch | grammar | MISSING | 未測定・未算出 | BAABABBA | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2034 | 未測定・未算出 | 未測定・未算出 |
| 75 | ast | world | batch-permuted | free | MISSING | 未測定・未算出 | FTTFTTFFFTTFTTFF | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 6743 | 未測定・未算出 | 未測定・未算出 |
| 76 | ast | world | batch-permuted | grammar | MISSING | 未測定・未算出 | FTTFTTFFFTTFTTFF | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 6844 | 未測定・未算出 | 未測定・未算出 |
| 77 | en | world | single | grammar | MISSING | 未測定・未算出 | F | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3845 | 未測定・未算出 | 未測定・未算出 |
| 78 | scope-4 | world | single | grammar | MISSING | 未測定・未算出 | T | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2970 | 未測定・未算出 | 未測定・未算出 |
| 79 | scope-3 | decode | single | free | MISSING | 未測定・未算出 | A | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1369 | 未測定・未算出 | 未測定・未算出 |
| 80 | scope-3 | decode | single | grammar | MISSING | 未測定・未算出 | A | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1395 | 未測定・未算出 | 未測定・未算出 |
| 81 | ast | decode | single | free | MISSING | 未測定・未算出 | A | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1880 | 未測定・未算出 | 未測定・未算出 |
| 82 | scope-4 | world | single | free | MISSING | 未測定・未算出 | F | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2943 | 未測定・未算出 | 未測定・未算出 |
| 83 | scope-2 | decode | batch-permuted | free | MISSING | 未測定・未算出 | ABBABAAB | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1384 | 未測定・未算出 | 未測定・未算出 |
| 84 | ast | decode | batch-permuted | grammar | MISSING | 未測定・未算出 | ABBABAAB | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2034 | 未測定・未算出 | 未測定・未算出 |
| 85 | scope-2 | world | single | grammar | MISSING | 未測定・未算出 | T | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2822 | 未測定・未算出 | 未測定・未算出 |
| 86 | ja | world | batch-permuted | grammar | MISSING | 未測定・未算出 | FTTFTTFFFTTFTTFF | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 4638 | 未測定・未算出 | 未測定・未算出 |
| 87 | en | world | batch-permuted | grammar | MISSING | 未測定・未算出 | FTTFTTFFFTTFTTFF | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3989 | 未測定・未算出 | 未測定・未算出 |
| 88 | scope-2 | world | batch-permuted | free | MISSING | 未測定・未算出 | FTTFTTFFFTTFTTFF | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2864 | 未測定・未算出 | 未測定・未算出 |
| 89 | tavi | decode | single | grammar | MISSING | 未測定・未算出 | A | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1416 | 未測定・未算出 | 未測定・未算出 |
| 90 | ja | decode | single | grammar | MISSING | 未測定・未算出 | A | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1639 | 未測定・未算出 | 未測定・未算出 |
| 91 | en | world | single | grammar | MISSING | 未測定・未算出 | T | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3846 | 未測定・未算出 | 未測定・未算出 |
| 92 | lojban | decode | batch-permuted | grammar | MISSING | 未測定・未算出 | ABBABAAB | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1837 | 未測定・未算出 | 未測定・未算出 |
| 93 | tavi | world | batch-permuted | free | MISSING | 未測定・未算出 | FTTFTTFFFTTFTTFF | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3337 | 未測定・未算出 | 未測定・未算出 |
| 94 | lojban | world | batch-permuted | grammar | MISSING | 未測定・未算出 | FTTFTTFFFTTFTTFF | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 4469 | 未測定・未算出 | 未測定・未算出 |
| 95 | scope-2 | decode | batch-permuted | grammar | MISSING | 未測定・未算出 | ABBABAAB | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1445 | 未測定・未算出 | 未測定・未算出 |
| 96 | scope-4 | world | single | grammar | MISSING | 未測定・未算出 | F | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2969 | 未測定・未算出 | 未測定・未算出 |
| 97 | scope-4 | decode | single | free | MISSING | 未測定・未算出 | B | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1383 | 未測定・未算出 | 未測定・未算出 |
| 98 | lojban | world | single | grammar | MISSING | 未測定・未算出 | T | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 4326 | 未測定・未算出 | 未測定・未算出 |
| 99 | lojban | world | single | grammar | MISSING | 未測定・未算出 | F | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 4325 | 未測定・未算出 | 未測定・未算出 |
| 100 | mini | decode | batch-permuted | grammar | MISSING | 未測定・未算出 | ABBABAAB | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1485 | 未測定・未算出 | 未測定・未算出 |
| 101 | scope-2 | world | batch-permuted | grammar | MISSING | 未測定・未算出 | FTTFTTFFFTTFTTFF | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2965 | 未測定・未算出 | 未測定・未算出 |
| 102 | scope-3 | world | single | free | MISSING | 未測定・未算出 | T | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2902 | 未測定・未算出 | 未測定・未算出 |
| 103 | en | decode | batch-permuted | free | MISSING | 未測定・未算出 | ABBABAAB | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1463 | 未測定・未算出 | 未測定・未算出 |
| 104 | ast | world | single | free | MISSING | 未測定・未算出 | T | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 6675 | 未測定・未算出 | 未測定・未算出 |
| 105 | scope-3 | decode | single | grammar | MISSING | 未測定・未算出 | B | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1395 | 未測定・未算出 | 未測定・未算出 |
| 106 | en | decode | single | grammar | MISSING | 未測定・未算出 | B | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1396 | 未測定・未算出 | 未測定・未算出 |
| 107 | tavi | decode | batch-permuted | grammar | MISSING | 未測定・未算出 | ABBABAAB | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1544 | 未測定・未算出 | 未測定・未算出 |
| 108 | tavi | decode | single | grammar | MISSING | 未測定・未算出 | B | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1416 | 未測定・未算出 | 未測定・未算出 |
| 109 | scope-3 | world | single | grammar | MISSING | 未測定・未算出 | F | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2927 | 未測定・未算出 | 未測定・未算出 |
| 110 | ja | decode | batch | grammar | MISSING | 未測定・未算出 | BAABABBA | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1767 | 未測定・未算出 | 未測定・未算出 |
| 111 | scope-4 | world | single | free | MISSING | 未測定・未算出 | T | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2944 | 未測定・未算出 | 未測定・未算出 |
| 112 | lojban | decode | single | grammar | MISSING | 未測定・未算出 | A | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1709 | 未測定・未算出 | 未測定・未算出 |
| 113 | scope-2 | world | single | grammar | MISSING | 未測定・未算出 | F | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2821 | 未測定・未算出 | 未測定・未算出 |
| 114 | mini | world | batch-permuted | grammar | MISSING | 未測定・未算出 | FTTFTTFFFTTFTTFF | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3317 | 未測定・未算出 | 未測定・未算出 |
| 115 | ja | decode | single | free | MISSING | 未測定・未算出 | A | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1613 | 未測定・未算出 | 未測定・未算出 |
| 116 | en | decode | batch-permuted | grammar | MISSING | 未測定・未算出 | ABBABAAB | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1524 | 未測定・未算出 | 未測定・未算出 |
| 117 | scope-2 | decode | single | grammar | MISSING | 未測定・未算出 | A | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1317 | 未測定・未算出 | 未測定・未算出 |
| 118 | ja | decode | single | free | MISSING | 未測定・未算出 | B | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1613 | 未測定・未算出 | 未測定・未算出 |
| 119 | ja | world | batch-permuted | free | MISSING | 未測定・未算出 | FTTFTTFFFTTFTTFF | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 4537 | 未測定・未算出 | 未測定・未算出 |
| 120 | tavi | world | single | grammar | MISSING | 未測定・未算出 | T | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3295 | 未測定・未算出 | 未測定・未算出 |
| 121 | ja | decode | batch-permuted | free | MISSING | 未測定・未算出 | ABBABAAB | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1706 | 未測定・未算出 | 未測定・未算出 |
| 122 | en | decode | single | grammar | MISSING | 未測定・未算出 | A | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1396 | 未測定・未算出 | 未測定・未算出 |
| 123 | lojban | decode | single | free | MISSING | 未測定・未算出 | B | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1683 | 未測定・未算出 | 未測定・未算出 |
| 124 | ja | world | batch | grammar | MISSING | 未測定・未算出 | TFFTFFTTTFFTFFTT | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 4638 | 未測定・未算出 | 未測定・未算出 |
| 125 | mini | world | single | free | MISSING | 未測定・未算出 | T | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3148 | 未測定・未算出 | 未測定・未算出 |
| 126 | en | decode | single | free | MISSING | 未測定・未算出 | A | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1370 | 未測定・未算出 | 未測定・未算出 |
| 127 | scope-3 | world | batch-permuted | grammar | MISSING | 未測定・未算出 | FTTFTTFFFTTFTTFF | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3071 | 未測定・未算出 | 未測定・未算出 |
| 128 | scope-2 | world | batch | grammar | MISSING | 未測定・未算出 | TFFTFFTTTFFTFFTT | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2965 | 未測定・未算出 | 未測定・未算出 |
| 129 | scope-3 | decode | single | free | MISSING | 未測定・未算出 | B | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1369 | 未測定・未算出 | 未測定・未算出 |
| 130 | ja | world | single | free | MISSING | 未測定・未算出 | F | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 4468 | 未測定・未算出 | 未測定・未算出 |
| 131 | en | world | single | free | MISSING | 未測定・未算出 | T | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3820 | 未測定・未算出 | 未測定・未算出 |
| 132 | lojban | decode | single | free | MISSING | 未測定・未算出 | A | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1683 | 未測定・未算出 | 未測定・未算出 |
| 133 | en | world | batch | grammar | MISSING | 未測定・未算出 | TFFTFFTTTFFTFFTT | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3989 | 未測定・未算出 | 未測定・未算出 |
| 134 | ast | world | single | grammar | MISSING | 未測定・未算出 | T | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 6701 | 未測定・未算出 | 未測定・未算出 |
| 135 | mini | world | single | grammar | MISSING | 未測定・未算出 | F | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 3173 | 未測定・未算出 | 未測定・未算出 |
| 136 | mini | decode | single | free | MISSING | 未測定・未算出 | B | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1331 | 未測定・未算出 | 未測定・未算出 |
| 137 | scope-3 | world | single | grammar | MISSING | 未測定・未算出 | T | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 2928 | 未測定・未算出 | 未測定・未算出 |
| 138 | lojban | world | single | free | MISSING | 未測定・未算出 | F | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 4299 | 未測定・未算出 | 未測定・未算出 |
| 139 | ja | decode | batch-permuted | grammar | MISSING | 未測定・未算出 | ABBABAAB | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1767 | 未測定・未算出 | 未測定・未算出 |
| 140 | scope-3 | decode | batch-permuted | free | MISSING | 未測定・未算出 | ABBABAAB | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1462 | 未測定・未算出 | 未測定・未算出 |
| 141 | scope-3 | decode | batch-permuted | grammar | MISSING | 未測定・未算出 | ABBABAAB | 未測定・未算出 | 未測定・未算出 | 8 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 1523 | 未測定・未算出 | 未測定・未算出 |
| 142 | ast | world | single | free | MISSING | 未測定・未算出 | F | 未測定・未算出 | 未測定・未算出 | 1 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 6674 | 未測定・未算出 | 未測定・未算出 |
| 143 | lojban | world | batch | grammar | MISSING | 未測定・未算出 | TFFTFFTTTFFTFFTT | 未測定・未算出 | 未測定・未算出 | 16 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 未測定・未算出 | 4469 | 未測定・未算出 | 未測定・未算出 |

## 固定gold・順序

{"decode_cells":[{"gold":"BAAB","item_id":"scope-00","meaning":["see","xy","xy",false],"options":[["help","see"],["xy","yx"],["xy","yx"],[true,false]]},{"gold":"ABBA","item_id":"scope-15","meaning":["help","yx","yx",true],"options":[["help","see"],["xy","yx"],["xy","yx"],[true,false]]}],"world_cells":[{"gold":"T","id":"axis-00","item_id":"scope-07","world":"w04"},{"gold":"F","id":"axis-01","item_id":"scope-05","world":"w02"},{"gold":"F","id":"axis-02","item_id":"scope-13","world":"w04"},{"gold":"T","id":"axis-03","item_id":"scope-06","world":"w02"},{"gold":"F","id":"axis-04","item_id":"scope-07","world":"w02"},{"gold":"F","id":"axis-05","item_id":"scope-05","world":"w03"},{"gold":"T","id":"axis-06","item_id":"scope-13","world":"w07"},{"gold":"T","id":"axis-07","item_id":"scope-03","world":"w04"},{"gold":"T","id":"axis-08","item_id":"scope-10","world":"w06"},{"gold":"F","id":"axis-09","item_id":"scope-12","world":"w07"},{"gold":"F","id":"axis-10","item_id":"scope-02","world":"w06"},{"gold":"T","id":"axis-11","item_id":"scope-07","world":"w03"},{"gold":"F","id":"axis-12","item_id":"scope-05","world":"w04"},{"gold":"F","id":"axis-13","item_id":"scope-00","world":"w08"},{"gold":"T","id":"axis-14","item_id":"scope-04","world":"w08"},{"gold":"T","id":"axis-15","item_id":"scope-06","world":"w08"}],"world_pairs":[{"axis":"predicate","indices":[10,8],"kind":"flip"},{"axis":"predicate","indices":[12,2],"kind":"nonflip"},{"axis":"direction","indices":[13,14],"kind":"flip"},{"axis":"direction","indices":[7,0],"kind":"nonflip"},{"axis":"scope","indices":[5,11],"kind":"flip"},{"axis":"scope","indices":[1,4],"kind":"nonflip"},{"axis":"negation","indices":[9,6],"kind":"flip"},{"axis":"negation","indices":[3,15],"kind":"world-change-nonflip"},{"axis":"scope","indices":[12,0],"kind":"flip"},{"axis":"world","indices":[4,11],"kind":"world-change-flip"}],"permutation":[9,6,11,4,3,7,1,5,10,0,8,2,14,15,12,13]}

## 共推論の具体例

未測定・未算出
対話的な訂正の成功率・費用は未測定。例が存在しない場合も修復能力を推定しない。

## 版間の分母・限界

| version | denominator |
| --- | --- |
| 0.1.3 | 9 batch; 8 world judgments/arm |
| 0.2.0 | 18 batch; 32 attributes, 8 structures, 16 worlds/arm |
| 0.3.0 | 75 requests; 54 primary; 8 attributes, 2 structures, 4 worlds/arm |
| 0.4.0 | 144 requests; 18 primary; 8 attributes, 2 structures, 16 worlds/arm |

版間の課題・文脈・gold・分母が異なるので、正答率を直接比較しない。全候補共通文脈でも、出力長・対象指定・grammar・実行順序・キャッシュ等が完全には統制されていない。公開開発、単一モデル、単一run。独立holdout、科学的独立再現、人間・音声・一般化・CVL/CLQI・認証効果なし。

Public-development finite domains with two members in each group; no independent holdout. One CPU model, one run. Full fixed context reused for matched single/batch and position permutations; the target query, output length, and grammar differ. Order/cache effects are not eliminated. Scope single-attribute and two scope world endpoints are budget-limited subsets; other axes tested in batches. No human, audio, new primitive, applied use, scientific replication or certification claim. Permutation changes answer target order, not assertion/table presentation order; the fixed first primary block confounds mode and execution order. Negation nonflip is a fixed-proposition world-change control, not a negation minimal pair; overlapping pairs are not independent.

{"applied_use_claim":"WITHHELD","channel":"text","distribution_status":"UNKNOWN-TARGET-DISTRIBUTION","independent_unit":"one model execution; repeated cells dependent","inference":"descriptive; no p-values or generalization","intended_use":"public development discrimination of representation decoding and finite world judgment","reference":"3.9.0-rc.5 section 24.2 / #143","sampling_frame":"fixed public 16-structure, 8-world census; selected pairs not random independent observations","target_population":"fixed Qwen2.5-3B CPU instance only","transport_evidence_status":"NOT-ASSESSED"}

## 公開範囲・再現

公開原本 149 件、省略補助原本 212 件。省略原本は公開側では検証不可。自動秘匿点検と公開候補の内容点検を実施。秘匿性の数学的保証ではない。

リポジトリルートで実行：

~~~bash
PYTHONPATH=reference:. python3 -B -m research.lojban_tavi.local_axis_pilot replay --output research/lojban_tavi/local_axis_v040_evidence --plan-pin 9dcbc9b35a6fa1158f669b8c409f5dfd543c2da25a4c3d9ba5302702b63ae770 --manifest-pin 1970f784601e21d57a69f567bf1645e9c313dd261bcd22c9ffd4a356c640e207 --omit health-00001.json --omit health-00002.json --omit health-00003.json --omit health-00004.json --omit health-00005.json --omit health-00006.json --omit health-00007.json --omit health-00008.json --omit health-00009.json --omit health-00010.json --omit health-00011.json --omit health-00012.json --omit health-00013.json --omit health-00014.json --omit health-00015.json --omit health-00016.json --omit health-00017.json --omit health-00018.json --omit health-00019.json --omit health-00020.json --omit health-00021.json --omit health-00022.json --omit health-00023.json --omit health-00024.json --omit health-00025.json --omit health-00026.json --omit health-00027.json --omit health-00028.json --omit health-00029.json --omit health-00030.json --omit health-00031.json --omit health-00032.json --omit health-00033.json --omit health-00034.json --omit health-00035.json --omit health-00036.json --omit health-00037.json --omit health-00038.json --omit health-00039.json --omit health-00040.json --omit health-00041.json --omit health-00042.json --omit health-00043.json --omit health-00044.json --omit health-00045.json --omit health-00046.json --omit health-00047.json --omit health-00048.json --omit health-00049.json --omit health-00050.json --omit health-00051.json --omit health-00052.json --omit health-00053.json --omit health-00054.json --omit health-00055.json --omit health-00056.json --omit health-00057.json --omit health-00058.json --omit health-00059.json --omit health-00060.json --omit health-00061.json --omit health-00062.json --omit health-00063.json --omit health-00064.json --omit health-00065.json --omit health-00066.json --omit health-00067.json --omit health-00068.json --omit health-00069.json --omit health-00070.json --omit health-00071.json --omit health-00072.json --omit health-00073.json --omit health-00074.json --omit health-00075.json --omit health-00076.json --omit health-00077.json --omit health-00078.json --omit health-00079.json --omit health-00080.json --omit health-00081.json --omit health-00082.json --omit health-00083.json --omit health-00084.json --omit health-00085.json --omit health-00086.json --omit health-00087.json --omit health-00088.json --omit health-00089.json --omit health-00090.json --omit health-00091.json --omit health-00092.json --omit health-00093.json --omit health-00094.json --omit health-00095.json --omit health-00096.json --omit health-00097.json --omit health-00098.json --omit health-00099.json --omit health-00100.json --omit health-00101.json --omit health-00102.json --omit health-00103.json --omit health-00104.json --omit health-00105.json --omit health-00106.json --omit health-00107.json --omit health-00108.json --omit health-00109.json --omit health-00110.json --omit health-00111.json --omit health-00112.json --omit health-00113.json --omit health-00114.json --omit health-00115.json --omit health-00116.json --omit health-00117.json --omit health-00118.json --omit health-00119.json --omit health-00120.json --omit health-00121.json --omit health-00122.json --omit health-00123.json --omit health-00124.json --omit health-00125.json --omit health-00126.json --omit health-00127.json --omit health-00128.json --omit health-00129.json --omit health-00130.json --omit health-00131.json --omit health-00132.json --omit health-00133.json --omit health-00134.json --omit health-00135.json --omit health-00136.json --omit health-00137.json --omit health-00138.json --omit health-00139.json --omit health-00140.json --omit health-00141.json --omit health-00142.json --omit health-00143.json --omit health-00144.json --omit health-00145.json --omit health-00146.json --omit health-00147.json --omit health-00148.json --omit health-00149.json --omit health-00150.json --omit health-00151.json --omit health-00152.json --omit health-00153.json --omit health-00154.json --omit health-00155.json --omit health-00156.json --omit health-00157.json --omit health-00158.json --omit health-00159.json --omit health-00160.json --omit health-00161.json --omit health-00162.json --omit health-00163.json --omit health-00164.json --omit health-00165.json --omit health-00166.json --omit health-00167.json --omit health-00168.json --omit health-00169.json --omit health-00170.json --omit health-00171.json --omit health-00172.json --omit health-00173.json --omit health-00174.json --omit health-00175.json --omit health-00176.json --omit health-00177.json --omit health-00178.json --omit health-00179.json --omit health-00180.json --omit health-00181.json --omit health-00182.json --omit health-00183.json --omit health-00184.json --omit health-00185.json --omit health-00186.json --omit health-00187.json --omit health-00188.json --omit health-00189.json --omit health-00190.json --omit health-00191.json --omit health-00192.json --omit health-00193.json --omit health-00194.json --omit health-00195.json --omit health-00196.json --omit health-00197.json --omit health-00198.json --omit health-00199.json --omit health-00200.json --omit health-00201.json --omit health-00202.json --omit health-00203.json --omit health-00204.json --omit health-00205.json --omit health-00206.json --omit health-00207.json --omit health-00208.json --omit health-00209.json --omit health-00210.json --omit health-00211.json --omit server-local.log
~~~
