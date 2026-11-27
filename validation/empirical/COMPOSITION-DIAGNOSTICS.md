# PAIR-COMP初回実測の事前登録済み節別診断

[事前登録](https://github.com/xmeta/SFM-AVLE/issues/45#issuecomment-7210636554) の探索的診断を実行する読み取り専用ツール。実験開始後に実装したが、実験の確定arm reportが存在しない時点で実装を開始し、主評価・実行条件を変更しない。

```sh
python validation/empirical/diagnose_comp_pilot.py --bundle /path/to/or-comp-pilot-001 --reference-checkout /path/to/original-reference
```

元参照commitと外部study pinを固定し、別のクリーンcheckoutで元summarizeを隔離Pythonにより実行。元bundleと隣接resultsの既存原本を2回読み取って同一バイト集合であることを確認し、一時私有ディレクトリに同名構成を保存する。取得中に正常なarm追加や差替えがあれば今回の読取を拒否し、オフライン診断のみ再実行する（推論再試行ではない）。元summarizeはこのsnapshotを読み、検証前後のsnapshot全バイトを照合する。診断は同じ取得バイトを使用し、snapshot以後のlive原本追加・変更はその結果に含めない。snapshotのdigestを出力する。保存reportのdigest照合後、完成済みarmのみ96件の診断を行う。未完了armはNOT-ASSESSABLE、全arm完了まで対応比較なし。ネットワーク・APIキー・原本書き換え不要。信頼されたホスト/checkoutが前提でOS隔離ではない。

各節p1/p2についてIDが一意ならstructure=MATCH（対応可能という意味のみ）、predicate、順序付きagent/themeの個別argument JSON、必須negatedのbool型/値、modalityの有無/値を比較する。欠落/重複節はstructure=MISMATCHかつ各field評価不能。INVALID/ABSTAINも評価不能。extra/missingキー（metadataを含み、主採点での除外とは別の診断）、余分なargument・命題、重複IDは別集計し、任意のモデル生成キー文字列は出力しない。分母はfieldごとの評価可能件数であり、評価不能は0点補完しない。主評価は元reportから参照し、節診断で再採点しない。表現長、使用量、elapsed合計は補助診断。API報告costは独立請求監査ではない。

missing/extra_fieldsは対応可能なオブジェクトのキー診断であり、欠落節・重複節の全fieldを数えない。structure=MATCHは対応可能、fieldの分母は全96件に対する評価可能件数とともに読むこと。

CIの結合試験は元参照commitの別checkoutを使用し、#51の合成fixtureで原本と実summarizeを生成する。テストプロセス内でのみstudy pinをfixtureに置換する。本番CLIにはpin変更オプションなし。誤study/参照/source、改変report、snapshot変更拒否とlive置換後のsnapshot診断、未完了arm非評価、全arm対応値保持を検査する。

この診断は単一固定studyに限定される。全体exact率や正式C1/C3/CVL/認証を変更せず、因果効果を同定しない。
