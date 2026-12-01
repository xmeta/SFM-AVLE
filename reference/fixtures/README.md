# Golden edge-case fixtures

These fixtures lock SFM-AVLE 3.8.0 implementation conventions that are easy for independent evaluators to implement differently.

- `denominator-zero.json` — V1 category with no positive gold is excluded, not silently scored as a normal zero category.
- `unreachable.json` — C3/C5 `UNDEFINED` fidelity threshold maps to `q_cost = 0` while remaining diagnostically distinguishable from a finite high cost.
- `na.json` — a Required metric cannot be converted to `N/A` at scoring time.
- `undecided.json` — semantic equivalence `UNDECIDED` remains a distinct state and is never success.
- `crossmodal.json` — X1–X3 score semantic/structural success rather than literal string identity.

- `c3a-reuse.json` — C3a equal/custom weighting and `(tau,h)` aggregation golden values.

- `certification-draft.json` — portable certification identity/canonicalization conformance fixture; reference-only, not an empirical certification.

- `hidden-seed-conformance.json` — public test-only seed package for deterministic commitment/generator conformance; never a real certification secret.
- `ai-governance-report.json` — reference-only governance PASS fixture used to test certificate/report binding.

## 3.7.0 発行実装との互換性

`certification-3.7.0.json` は、コミット `0c0a447f83a8f8d29da7c100e19c9446662d1861` の参照 CLI と同コミットの CUSTOM 適合試験用ドラフトから再生成した固定出力である。このコミットを別ディレクトリにチェックアウトし、そのルートで以下を実行すると再現できる。

```sh
PYTHONPATH=reference python -m sfm_avle_ref.cli certify reference/fixtures/certification-draft.json --output /tmp/certification-3.7.0.json
```

この標本で確認する範囲は、当時の出力形式、証明書 ID、ゲート結果のダイジェストの互換性である。ドラフト中の実装・評価報告のハッシュは試験用の固定値であり、実運用での認証実績は示さない。
