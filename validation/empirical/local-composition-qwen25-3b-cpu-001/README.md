# ローカルPAIR-COMP 初回実モデル評価

[事前登録](https://github.com/xmeta/SFM-AVLE/issues/45#issuecomment-7213442499) / [開始記録](https://github.com/xmeta/SFM-AVLE/issues/45#issuecomment-7213454224)。Qwen2.5-3B-Instruct Q4_K_M、llama.cpp b12774、CPU 8 threads、en→mini→ja各96、温度0、ctx4096、max_tokens1024、HTTP120s/親150s。2026-11-27T08:21:21Z開始。実行driver exit0、runtime4482.67s（準備含む）。独立したクラウド実験とは合流しない。

全288項目のHTTP200/CONTENT/stop、全288 INVALID-RESPONSE、通信障害/timeout/abstain/nonmatch/exact 0。各armのstrict exact rate=0、全study COMPUTED、全3対応表neither_match96、差0。COMPUTEDは実行・採点完了であり、モデル品質合格・言語等価の主張ではない。床効果のため言語の意味復元能力の優劣は判定しない。

事後診断：原本のstrict parse_jsonで英78/人工2/日35の重複キー、人工7のその他JSONエラー。parse成功の残り英18/人工87/日61は全てCMR schema欠落。分類は最初の拒否理由で排他的（JSON不正の応答にもschema欠落があり得る）。意味内容にも別の誤りがあり得る。修復・再採点なし。原本保持。中立接続試験の成功は実コーパスの形式適合性を保証しない。

原本bundle/report、補助サーバーログ、派生監査/事後診断を区別し、indexに全hashを保存。モデル・サーバー取得物のhash/argv/環境はbundle/model-evidenceに含む（巨大な重み/実行ファイル自体は保存しない）。ログは計測補助資料でありcache後のprompt eval等を含むため正式token usageに転用しない。キー完全一致・hex・保持stdout検査済み（包括的秘密監査ではない）。

元参照commit ad4ae4f212981a6da50f84135db8ce82fd1b00ee と監査commit 0fd738bc3246a303a53c4c5a22ecf1dcd29c8625 を別のclean checkoutに用意する。監査commitはPR #58の修正HEADであり保存時点で査読/CI未完了。

    python -B /path/to/audit-checkout/validation/empirical/audit_local_study.py --bundle "$ARCHIVE/local-comp-qwen25-3b-cpu-001" --results "$ARCHIVE/local-comp-qwen25-3b-cpu-001.results" --reference-checkout /path/to/original-reference --study-sha256 cf8fa93eb782c0416cc8ccb3fa40d9144d7a95c6f980a84622062bf3880f86b8

ARCHIVEは本ディレクトリの絶対パス。期待exit0、COMPUTED、保存offline-audit.jsonとJSON値一致。元実行やモデル推論を再実行しない。正式C1/C3/CVL/認証、独立モデル/正解/使用量の検証なし。
