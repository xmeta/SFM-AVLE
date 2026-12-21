# Tavi 保護形式・音声綴りの誤り耐性と費用分離（#229 追補）

本ドキュメントは、`#229` の 2026-12-21 再査読追補に対応する非規範の合成チャネル監査記録です。既存の `compact.py`・`protected.py`・`spoken.py`・固定契約 JSON・SFM-AVLE 公式得点は変更しません。

## 1. 費用分離（`cost_breakdown`）

通常形の検査付きテキスト（`semantic.seal`）と、セッション・宛先・本文を含む CV 綴り（`spoken.spell`）の費用を次の項目に分けて計上します。

* **通常形（`semantic.seal`）**: 本文音節数 + 検査音節数（1 音節）
* **音声綴り（`spoken.spell`）**: ヘッダ（`session\nspeaker\nlistener\n` の UTF-8 バイト×2 音節）+ 本文（UTF-8 バイト×2 音節）+ 検査（2 音節）
* **差分**: `spoken_overhead_vs_plain = spoken_total_syllables - plain_total_syllables`

## 2. 合成破損の監査範囲（`audit_spoken_frame`）

`spoken.spell` / `spoken.hear` に対し、以下を分離して計測します。

* **単一音節置換（網羅）**: 全位置 × 残り 15 音節
* **隣接交換（網羅）**: 異なる隣接音節ペア
* **単一音節脱落・挿入（網羅）**: 全脱落位置、および先頭・中央・末尾の全 16 音節挿入
* **和保存の 2 音節置換（標本）**: 検査和を保存する最悪ケースの 2 音節同時置換を標本計測し、複数誤りの検出限界を明示

## 3. 挿入・脱落後の再同期（`encode_stream` / `decode_stream_resync`）

CV 音節外の明示的境界マーカー（`|`）でターンを区切り、先行ターンの挿入・脱落が後続ターンへ波及しない（失敗ターンは `None` として破棄し、次ターンを正常復号する）ことを確認します。

## 4. 未測定事項（明示）

* **実音声の未測定**: 母語・雑音・発話速度別の音響混同行列、および実話者における否定・許可・禁止・数量・宛先の意味損失は本モジュールの範囲外（未測定）です。

## 5. 検証方法

```sh
PYTHONPATH=reference:. python3 -B -m unittest \
  research.tavi.test_channel_resilience \
  research.tavi.test_spoken \
  research.tavi.test_semantic -v
```
