# PAIR-SCOPE/0.1.0：有限量化作用域の開発用census

#65の第一段階。研究用ASTであり正式CMRではない。A,Bは互いに素な非空2要素領域。x:Aに全称、y:Bに存在を束縛し、述語see/help、引数方向xy/yx、量化順xy/yx、外側否定有無の16構造を生成。α改名(x,y)→(u,v)は意味保存。3言語×16構造×2表現＝96表現、各16世界の256構造世界組。独立観測数ではない。日本語・英語は明示量化の制御断片、miniはこのプロトコル専用の新断片。日本語の「Bの少なくとも一人yが存在し、Aの各xについて、...」等は制御文法の定義により後続全体への束縛を表す。一般自然文の意味等価性は独立言語学的監査を要する。

世界は固定述語/引数方向ごとの2×2真理値表。bit 2*i+jはxy方向でR(A_i,B_j)、yx方向でR(B_j,A_i)を意味する。世界を別述語/方向間で同一実世界と扱わない。量化順と否定の変更だけを同じ世界で比較。全称存在は各行に真がある9/16、存在全称は全真の列がある7/16。差は対角/反対角の2世界。外側否定は補集合。独立bit-mask式との全256照合、8作用域対・8否定対、96表現の文法復号と衝突検査を行う。符号化器と復号器の同一設計者による検証であり独立gold監査ではない。

生成・再検証（外部ファイルに出力）:

    PYTHONPATH=reference python -B -m sfm_avle_ref.paired_scope generate --file /path/to/new-census.json
    PYTHONPATH=reference python -B -m sfm_avle_ref.paired_scope verify --file /path/to/new-census.json

生成censusは合成conformance用・公開開発用。実モデルの評価課題/holdoutではない。次段階で独立した言語表現の意味点検、固定候補の構造復元4質問、世界条件付き真理値判断、同義・反実仮想対の比較を別々に設計する。構造復元と推論を合成しない。世界表示・質問長・候補順・モデル/バッチ条件・難度調整用と独立評価用の分離を事前固定。天井/床効果の解消は未確認。モデル呼出・正式C1/C3/CVL/認証なし。

## 実測前の計画固定（PAIR-SCOPE-EXECUTION-PLAN/0.1.0）

既存の選択型課題を対象とする、公開開発用の事前登録候補である。STRUCTURE=96、WORLD-TRUTH=384、WORLD-CONTRAST=768 の各ケースを混合せず、モード別の全数計画として固定する。実際の送信予定 JSON の UTF-8 バイト列、各 body の SHA-256、質問と選択肢の順序、意味ラベル対応、gold、提示順、世界表、および依存 cluster を含める。送信時には、評価計画から切り出した `payload_utf8` の UTF-8 バイト列をそのまま送ることを想定し、計画全体や `gold` はモデルへ送信しない。固定原本には `gold` が含まれるため、独立 holdout としては扱わない。

    PYTHONPATH=reference python -B -m sfm_avle_ref.paired_scope_plan generate WORLD-CONTRAST --file /tmp/new-scope-plan.json
    PYTHONPATH=reference python -B -m sfm_avle_ref.paired_scope_plan verify WORLD-CONTRAST --file /tmp/new-scope-plan.json --sha256 <externally-registered-sha256>

生成時に表示された digest は、結果取得前に別の記録（査読済み commit や Issue 等）へ登録する。検査側が自ら再計算した digest を承認済み digest とみなしてはならない。`verify` は、外部で固定した digest との一致に加え、現在の設計から再生成した全バイト列との完全一致を要求する。既存実験の世界・gold・モデル名・候補配置は変更しない。計画を変更する場合は、実行前に新しい計画として再登録する。実行時のモデル実リビジョン、API 契約、費用・同意、送信順と応答原本の照合、停止・欠測処理は別途固定が必要であり、本実装は送信機能を持たない。独立 holdout 設計、言語学的監査、AI 実測、識別力の実証は未完了であり、正式指標・認証・CLQI は変更しない。
