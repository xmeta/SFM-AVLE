# Decider 選択型予備実験の固定原本監査

#62 のarchive index・全81 indexed files（予備実験75、別試行中立probe4、派生2）を固定し、元参照commit 08f9a8396e5afb123ed9d379082fcf495f10b288 の別clean checkoutで再検証する。READMEは説明資料でありhash対象外だがcapture比較に含める。既存原本・参照実装を変更しない。

    python -B validation/empirical/audit_decider_archive.py --archive validation/empirical/openrouter-decider-choice-pilot-001 --reference-checkout /path/to/original

index pin、ファイル/ディレクトリ集合、非regular/symlink、全hash・bytes censusを検査。私有snapshotを作成し、限定環境・隔離Pythonで元choice_pilot.auditのみを実行。保存offline-audit・summary、36件/288正解、使用量、全3対応表、probe束縛と結果を照合。記述診断を元定義から再計算し比較（elapsed sumのみ1e-12許容、他はJSON数値一致）。前後のcapture、元checkoutのclean/revisionを照合。APIキー不要、モデル呼出なし。OSネットワーク隔離・包括的秘密監査・独立モデル/課金/goldの真正性は保証しない。正式C1/C3/CVL/認証なし。

CIはPython3.11/3.12の既存archive auditに追加。負例は別コピーに対しindex・plan・response・probe・派生2ファイルの改変、欠落、余分ファイル/dir、symlink、誤revisionを拒否する。
