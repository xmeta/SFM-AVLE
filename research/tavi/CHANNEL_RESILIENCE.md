# Tavi 保護形式・音声綴りの誤り耐性と費用分離（#229 追補）

本ドキュメントは、`#229` の 2026-12-21 再査読追補に対応する非規範の合成チャネル監査記録です。既存の `compact.py`・`protected.py`・`spoken.py`・固定契約 JSON・SFM-AVLE 公式得点は変更しません。

## 1. 費用分離（`cost_breakdown`）

* **通常形（`semantic.seal`）**: 本文音節数 + 検査音節数（1 音節）
* **音声綴り（`spoken.spell`）**: ヘッダ（`session\nspeaker\nlistener\n` の UTF-8 バイト×2 音節）+ 本文（UTF-8 バイト×2 音節）+ 検査（2 音節）
* **差分**: `spoken_overhead_vs_plain = spoken_total_syllables - plain_total_syllables`
* **適用範囲の限定**: `cost_breakdown` は `semantic.seal` が受理する正準 CV 単語・非負整数 `xu` タグの共通部分に限定されます（`name`/`loan` タグや `vo ` グループ宛発話は対象外）。

## 2. 合成破損の監査範囲（`audit_spoken_frame`）

`spoken.spell` / `spoken.hear` に対し、以下を分離して計測します。

* **単一音節置換（網羅）**: 全 `n` 位置 × 残り 15 音節
* **隣接交換（網羅）**: 異なる隣接音節ペア
* **単一音節脱落（網羅）**: 全 `n` 位置
* **単一音節挿入（網羅）**: 全 `n + 1` 位置 × 全 16 音節
* **両検査式保存の 2 音節置換（領域層化・網羅）**: 総和・重み付き和の両検査を通過する 2 音節置換を次の 6 区分に分けて網羅計測し、**検査通過数（`checksum_passed`）**と**最終受理数（`misaccepted`、`spoken.hear` 通過）**を分離して記録します:
  * `session`（セッション名部）、`routing`（区切り・話者・宛先部）、`header`（`session`+`routing` 全体）、`body`（本文部）、`header_body`（ヘッダ–本文横断）、`payload_check`（ペイロード–検査音節混合）。

## 3. 挿入・脱落後の再同期（`encode_stream` / `decode_stream_resync`）

CV 音節外の明示的境界マーカー（`|`）でターンを区切り、先行ターンの挿入・脱落が後続ターンへ波及しないことを確認します。

* **前提条件（明示）**: 境界マーカー `|` が無傷であることを前提としています。マーカー自体の破損・消失および伝送費用は本計測に含まれません。

## 4. 未測定事項（明示）

* **実音声の未測定**: 母語・雑音・発話速度別の音響混同行列、および実話者における否定・許可・禁止・数量・宛先の意味損失は本モジュールの範囲外（未測定）です。

## 5. 検証方法

```sh
PYTHONPATH=reference:. python3 -B -m unittest \
  research.tavi.test_channel_resilience \
  research.tavi.test_spoken \
  research.tavi.test_semantic -v
```
