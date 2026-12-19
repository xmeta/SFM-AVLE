# 環境固有スクリプト群（`local_information_gpu_*`）の整理・退避設計（#185）

本ドキュメントは、特定のローカル実行環境（WSL / RTX 2070 SUPER / GGUF / CUDA シンボル解決等）の診断・管理に紐づくファイル群の依存閉包と、安全に分離・退避するための構成をまとめたものです。

## スナップショット（退避基準点）

* Git タグ：`archive/local-gpu-e1-2026-12-20`（`main` の現行コミットを固定済み）
* 対象ファイル数：**計 153 ファイル**（大文字小文字を区別しない `local_information_gpu` 一致）
  * `research/lojban_tavi/`：**99 ファイル**（Python 54、Markdown 15、JSON 30）
  * `reference/tests/`：**54 ファイル**（`test_local_information_gpu_*.py`）

## そのまま単独移動できない依存関係（SHA-256 ピン留め）

`local_information_gpu_*` のみを無造作に別ディレクトリや別リポジトリへ移動すると、以下の上位モジュールが `Path(__file__).parent` からの相対パス＋SHA-256 検証で失敗します。

1. **直接依存する `e1` モジュール（3 ファイル＋対応テスト 3 ファイル）**
   * `local_information_e1_conditional_optimum.py`（`local_information_gpu_finite_schedule.py`, `local_information_gpu_durable_admission.py`, `progress_v9/v10`, `allocation_observation_v14` を SHA-256 固定）
   * `local_information_e1_evidence_gate.py`（`progress_v10`, `allocation_observation_v14` を SHA-256 固定）
   * `local_information_e1_identifiability.py`（`local_information_gpu_e1_draft.json` を SHA-256 固定）
   * `local_information_e1_evidence_gate_observation_v16.json`（観測記録）
2. **さらに `e1` を参照するファイル**
   * `LOCAL_INFORMATION_E1_EVIDENCE_GATE.md`
   * `local_information_holdout_candidate.py`
   * `local_information_prospective_bridge.py`

※`.github/workflows/` には `local_information_gpu` へのハードコード参照はありません。ただし `reference-harness.yml` は `python -m unittest discover -s reference/tests -v` で 54 本の GPU テストもまとめて実行します。

## 安全な分離手順（推奨）

1. **現在（本 PR）**：`archive/local-gpu-e1-2026-12-20` タグで履歴を永久保存し、上記依存閉包を明文化する。
2. **次フェーズ（一括移動 PR または別リポジトリ切り出し）**：
   * `local_information_gpu_*` だけでなく、依存する `local_information_e1_*`・`holdout_candidate`・`prospective_bridge` を**同一ディレクトリ単位でまとめて移動**する（`read_pin` の相対パスと SHA-256 を無改変で維持）。
   * 対応する 54 本以上のテストを `archive/local_gpu_e1/tests/` へ分離し、既定 CI（`reference-harness.yml`）の実行時間と保守ノイズを削減する。
   * 移動後、`#98` 等の過去 Issue からの参照リンクをタグ `archive/local-gpu-e1-2026-12-20` または新パスへ案内する。
