# 0.4.0 公開開発識別実験（事前固定）

Issue #96 / #97 / #98、#143の適用範囲原則。0.3.0の量化作用域非識別、形式不適合、T偏重、交互パターン、文脈交絡への診断。旧実験・候補言語・規範仕様は変更しない。

## 固定条件

実行前に独立査読と必須CI成功を確認する。一回のみ、追加API・再試行なし。固定planとmanifestはJSON exact bytes。

- plan SHA-256: `9dcbc9b35a6fa1158f669b8c409f5dfd543c2da25a4c3d9ba5302702b63ae770`
- manifest SHA-256: `1970f784601e21d57a69f567bf1645e9c313dd261bcd22c9ffd4a356c640e207`
- 9候補×16要求、計144。最初の18件は自由出力の元順序batch（復号8、世界16、候補ごと）。残り126は同じ意味・世界・説明文脈の対照。自由/grammarはgrammarキーのみ異なる。単一復号は両構造のscope属性、単一世界判断はw03のscope反転両端。単一とbatchはターゲット列・出力長のみ変更。出力順序入替は表・命題の提示順自体は変えない。実行順・cache等の交絡は残る。
- 16世界セル（8真8偽）、10対照（共有セルあり）。w03/w04のscope反転、述語/方向の反転/非反転、否定の同世界反転と固定命題の別世界非反転、別世界反転。否定の同世界非反転は不可能。128意味×世界を3 oracleで照合。元/入替の正解は位置ごとに補集合、定数・交互は各半数。復号はBAAB/ABBA。固定位置列を両順で使用しても合算50%。これは任意の適応的近道や公開データ記憶を排除する証明ではない。
- モデル Qwen2.5-3B-Instruct Q4_K_M、CPU8 threads、context4096、seed42、temperature0、stream false、n1。モデル・server・39依存ファイルのdigestとserver引数はmanifest固定。ready120秒、request90秒、総3600秒、完了token上限8/32/64（全要求合計4032）。0.3.0の75件352秒を参考に、長い入力を考慮し上限を固定。完走を保証しない。
- 正確な文字・長さ・stopのみ受理。形式失敗は観測済み0、HTTP/envelope/時間切れ等は停止・欠測suffix。生原本を保つ。統計的推論なし、Brierは確率を尋ねないため未測定。パレートは主比較全件観測・usage有効が条件。完全忠実度（8/8かつ16/16）制約と記述的（形式適合必須）を別報告する。費用は表層・規則UTF-8・全wire・tokens・実測時間。N=1/10/100仮想再利用は規則1回/課題のバイト会計で学習費ではない。

## 再現

リポジトリルートから `PYTHONPATH=reference:. python3 -B -m research.lojban_tavi.local_axis_pilot prepare --plan /tmp/axis-plan.json --manifest /tmp/axis-manifest.json` で登録済みファイルを再生成する。実測は同CLIの run、固定plan/manifestパスとpin、ローカルモデル/server、未存在outputを指定する（外部API不要）。公開原本の限定replayは補助原本の省略を明示し、全ローカルreplayと区別する。

公開開発パネルの一モデル一実行であり、独立確認・未知概念・人間・音声・学習/対話修復・実用途への一般化は未評価。対象分布不明、移送未検証、CVL-3/独立CVL-4・認証・CLQIへの効果なし。
