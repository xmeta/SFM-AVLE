# PAIR-COMP-CHOICE-NO-SURFACE/1.0.0

#62の予備実験に対する表現除去対照。元pilotのplan/summary pin・全36送信hashを照合し、同じ固定12項目と同じ言語規則・8質問・候補・free model/provider/価格契約を維持する。surfaceのみ固定文字列 [SURFACE OMITTED] に置換。各言語3反復（同一言語内wireは完全同一）、言語順を循環、計9リクエスト・72質問回答。各回答ベクトルを元12 goldにオフライン照合（各回答96要素比較）。108件の独立項目・864件の独立判断とは数えない。固定goldの周辺度数均衡・全ベクトルの一意性を検査。一意選択であればどの固定ベクトルも要素40/96=5/12、全一致高々1/12。tieは誤答。周辺Brierはgoldに対し算出、均等予測7/12、one-hot予測7/6（全質問平均）。反復の選択ベクトル種類数・同率・tokenも保存。表現なしでは正解を識別不能なため正解率は識別能力のテストではなく設計上固定された基準。主に選択偏り・確率誤差・反復変動を観測する。欠落マーカーがモデル判断を変える可能性、強制選択・公開コーパス既知性、少数反復、時間差を明記。元pilotとの因果的比較や一般化・校正保証なし。

元pilotの通信・時刻・identity・保存helperを再利用、独立protocol/plan/結果dir。runner/replayの固定契約は別実装で、既存pilot変更なし。quota>=9、10秒間隔、初回60秒/UTC日、固定TLS、再試行なし、最初の契約/通信障害で停止。明示同意、別事前登録と外部pin、新規dir、原本hex/hash/派生集計、offline replay。完全反復のみarm率、全36件pilotとの対応表は生成しない。拒否/不正応答は欠測として停止し、得点化しない。開始前空dirは未開始/監査不能。markerは実送信証明でなく、課金・無料枠・独立モデル同定・秘密監査の保証なし。正式C1/C3/CVL/認証なし。

    PYTHONPATH=reference python -B -m sfm_avle_ref.choice_no_surface prepare --study-id NEW-ID --preregistration-id NEW-REGISTRATION --plan /path/to/plan.json
    PYTHONPATH=reference python -B -m sfm_avle_ref.choice_no_surface verify --plan /path/to/plan.json --pin REGISTERED_SHA256
    PYTHONPATH=reference python -B -m sfm_avle_ref.choice_no_surface run --plan /path/to/plan.json --pin REGISTERED_SHA256 --output /path/to/new-results --ack-public-cloud
    PYTHONPATH=reference python -B -m sfm_avle_ref.choice_no_surface summarize --plan /path/to/plan.json --pin REGISTERED_SHA256 --output /path/to/new-results

実送信は独立査読・CI・main統合・新規事前登録後。今回は合成試験のみ。
