## 0.4.0 公開開発実測の追記候補

状態 STOPPED、観測 0/144、試行 0、経過 124.555 秒。停止段階 READINESS、記録理由 DEADLINE。公開原本からの再計算であり、科学的独立再現ではない。

|課題/条件|形式適合/観測/予定|strict正答/予定判断|有効subset正答/判断|定数/定義数|交互/定義数|生ラベル数|
|---|---|---|---|---|---|---|
|decode/batch/free|未測定（観測0/予定9）|未算出/72|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未測定（該当生回答なし）|
|decode/batch/grammar|未測定（観測0/予定9）|未算出/72|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未測定（該当生回答なし）|
|decode/batch-permuted/free|未測定（観測0/予定9）|未算出/72|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未測定（該当生回答なし）|
|decode/batch-permuted/grammar|未測定（観測0/予定9）|未算出/72|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未測定（該当生回答なし）|
|decode/single/free|未測定（観測0/予定18）|未算出/18|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未測定（該当生回答なし）|
|decode/single/grammar|未測定（観測0/予定18）|未算出/18|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未測定（該当生回答なし）|
|world/batch/free|未測定（観測0/予定9）|未算出/144|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未測定（該当生回答なし）|
|world/batch/grammar|未測定（観測0/予定9）|未算出/144|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未測定（該当生回答なし）|
|world/batch-permuted/free|未測定（観測0/予定9）|未算出/144|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未測定（該当生回答なし）|
|world/batch-permuted/grammar|未測定（観測0/予定9）|未算出/144|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未測定（該当生回答なし）|
|world/single/free|未測定（観測0/予定18）|未算出/18|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未測定（該当生回答なし）|
|world/single/grammar|未測定（観測0/予定18）|未算出/18|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未測定（該当生回答なし）|

生ラベル数は指定alphabetのみの回答を集計し、形式不適合を含み得る。1文字の交互性は未定義。有効subsetは選択された分母。欠測は0に補完しない。観測ゼロは能力0点を意味しない。

### 復号軸別（予定分母）

|条件|述語|方向|scope|否定|完全構造|
|---|---|---|---|---|---|
|decode/batch/free|未算出/18|未算出/18|未算出/18|未算出/18|未算出/18|
|decode/batch/grammar|未算出/18|未算出/18|未算出/18|未算出/18|未算出/18|
|decode/batch-permuted/free|未算出/18|未算出/18|未算出/18|未算出/18|未算出/18|
|decode/batch-permuted/grammar|未算出/18|未算出/18|未算出/18|未算出/18|未算出/18|
|decode/single/free|対象外|対象外|未算出/18|対象外|対象外|
|decode/single/grammar|対象外|対象外|未算出/18|対象外|対象外|

### 世界判断の軸別対（全batchのみ）

|条件|軸|種別|両端正答/予定対|関係正答/定義対|関係定義/予定対|
|---|---|---|---|---|---|
|world/batch/free|direction|flip|未算出/9|未算出（分母なし）|0/9|
|world/batch/free|direction|nonflip|未算出/9|未算出（分母なし）|0/9|
|world/batch/free|negation|flip|未算出/9|未算出（分母なし）|0/9|
|world/batch/free|negation|world-change-nonflip|未算出/9|未算出（分母なし）|0/9|
|world/batch/free|predicate|flip|未算出/9|未算出（分母なし）|0/9|
|world/batch/free|predicate|nonflip|未算出/9|未算出（分母なし）|0/9|
|world/batch/free|scope|flip|未算出/18|未算出（分母なし）|0/18|
|world/batch/free|scope|nonflip|未算出/9|未算出（分母なし）|0/9|
|world/batch/free|world|world-change-flip|未算出/9|未算出（分母なし）|0/9|
|world/batch/grammar|direction|flip|未算出/9|未算出（分母なし）|0/9|
|world/batch/grammar|direction|nonflip|未算出/9|未算出（分母なし）|0/9|
|world/batch/grammar|negation|flip|未算出/9|未算出（分母なし）|0/9|
|world/batch/grammar|negation|world-change-nonflip|未算出/9|未算出（分母なし）|0/9|
|world/batch/grammar|predicate|flip|未算出/9|未算出（分母なし）|0/9|
|world/batch/grammar|predicate|nonflip|未算出/9|未算出（分母なし）|0/9|
|world/batch/grammar|scope|flip|未算出/18|未算出（分母なし）|0/18|
|world/batch/grammar|scope|nonflip|未算出/9|未算出（分母なし）|0/9|
|world/batch/grammar|world|world-change-flip|未算出/9|未算出（分母なし）|0/9|
|world/batch-permuted/free|direction|flip|未算出/9|未算出（分母なし）|0/9|
|world/batch-permuted/free|direction|nonflip|未算出/9|未算出（分母なし）|0/9|
|world/batch-permuted/free|negation|flip|未算出/9|未算出（分母なし）|0/9|
|world/batch-permuted/free|negation|world-change-nonflip|未算出/9|未算出（分母なし）|0/9|
|world/batch-permuted/free|predicate|flip|未算出/9|未算出（分母なし）|0/9|
|world/batch-permuted/free|predicate|nonflip|未算出/9|未算出（分母なし）|0/9|
|world/batch-permuted/free|scope|flip|未算出/18|未算出（分母なし）|0/18|
|world/batch-permuted/free|scope|nonflip|未算出/9|未算出（分母なし）|0/9|
|world/batch-permuted/free|world|world-change-flip|未算出/9|未算出（分母なし）|0/9|
|world/batch-permuted/grammar|direction|flip|未算出/9|未算出（分母なし）|0/9|
|world/batch-permuted/grammar|direction|nonflip|未算出/9|未算出（分母なし）|0/9|
|world/batch-permuted/grammar|negation|flip|未算出/9|未算出（分母なし）|0/9|
|world/batch-permuted/grammar|negation|world-change-nonflip|未算出/9|未算出（分母なし）|0/9|
|world/batch-permuted/grammar|predicate|flip|未算出/9|未算出（分母なし）|0/9|
|world/batch-permuted/grammar|predicate|nonflip|未算出/9|未算出（分母なし）|0/9|
|world/batch-permuted/grammar|scope|flip|未算出/18|未算出（分母なし）|0/18|
|world/batch-permuted/grammar|scope|nonflip|未算出/9|未算出（分母なし）|0/9|
|world/batch-permuted/grammar|world|world-change-flip|未算出/9|未算出（分母なし）|0/9|

共有セルを持つ対は独立試行ではない。単独scopeは指定された2属性/候補のみ、世界単独は固定flip対の2セル/候補のみ。全batchの分母と混同しない。

### 対応比較

|条件|grammar/入替側形式適合/観測|対応側形式適合/観測|両有効判断一致/共通有効判断|同一位置列/定義件数|
|---|---|---|---|---|
|decode/batch/grammar/matched_free|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|decode/batch/grammar/matched_free_batch|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|decode/batch-permuted/free/matched_free_batch|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|decode/batch-permuted/free/matched_original_order|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|decode/batch-permuted/grammar/matched_free|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|decode/batch-permuted/grammar/matched_free_batch|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|decode/batch-permuted/grammar/matched_original_order|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|decode/single/free/matched_free_batch|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|decode/single/grammar/matched_free|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|decode/single/grammar/matched_free_batch|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|world/batch/grammar/matched_free|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|world/batch/grammar/matched_free_batch|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|world/batch-permuted/free/matched_free_batch|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|world/batch-permuted/free/matched_original_order|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|world/batch-permuted/grammar/matched_free|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|world/batch-permuted/grammar/matched_free_batch|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|world/batch-permuted/grammar/matched_original_order|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|world/single/free/matched_free_batch|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|world/single/grammar/matched_free|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|
|world/single/grammar/matched_free_batch|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|未算出（分母なし）|

### 費用・front

予定wire 390694 B、要求試行時間合計 未測定（試行0件）、応答原本 0 B、観測token 未測定・未算出（usage有効 未算出（分母なし））。
front状態 INCOMPLETE、忠実度front null、記述front null。nullは未算出であり空集合とは異なる。

|候補|予定表層B|予定規則B|予定wire B|観測token|N=1/10/100 仮定会計|
|---|---|---|---|---|---|
|tavi|552|576|4820|未測定・未算出|[{"episodes":1,"repeat_wire":4820,"rule_once_per_task":4820},{"episodes":10,"repeat_wire":48200,"rule_once_per_task":43016},{"episodes":100,"repeat_wire":482000,"rule_once_per_task":424976}]|
|scope-4|144|652|4488|未測定・未算出|[{"episodes":1,"repeat_wire":4488,"rule_once_per_task":4488},{"episodes":10,"repeat_wire":44880,"rule_once_per_task":39012},{"episodes":100,"repeat_wire":448800,"rule_once_per_task":384252}]|
|ast|3505|763|8716|未測定・未算出|[{"episodes":1,"repeat_wire":8716,"rule_once_per_task":8716},{"episodes":10,"repeat_wire":87160,"rule_once_per_task":80293},{"episodes":100,"repeat_wire":871600,"rule_once_per_task":796063}]|
|mini|472|476|4640|未測定・未算出|[{"episodes":1,"repeat_wire":4640,"rule_once_per_task":4640},{"episodes":10,"repeat_wire":46400,"rule_once_per_task":42116},{"episodes":100,"repeat_wire":464000,"rule_once_per_task":416876}]|
|ja|1803|748|6243|未測定・未算出|[{"episodes":1,"repeat_wire":6243,"rule_once_per_task":6243},{"episodes":10,"repeat_wire":62430,"rule_once_per_task":55698},{"episodes":100,"repeat_wire":624300,"rule_once_per_task":550248}]|
|scope-2|72|484|4248|未測定・未算出|[{"episodes":1,"repeat_wire":4248,"rule_once_per_task":4248},{"episodes":10,"repeat_wire":42480,"rule_once_per_task":38124},{"episodes":100,"repeat_wire":424800,"rule_once_per_task":376884}]|
|scope-3|108|632|4432|未測定・未算出|[{"episodes":1,"repeat_wire":4432,"rule_once_per_task":4432},{"episodes":10,"repeat_wire":44320,"rule_once_per_task":38632},{"episodes":100,"repeat_wire":443200,"rule_once_per_task":380632}]|
|en|1281|378|5351|未測定・未算出|[{"episodes":1,"repeat_wire":5351,"rule_once_per_task":5351},{"episodes":10,"repeat_wire":53510,"rule_once_per_task":50108},{"episodes":100,"repeat_wire":535100,"rule_once_per_task":497678}]|
|lojban|1500|952|6144|未測定・未算出|[{"episodes":1,"repeat_wire":6144,"rule_once_per_task":6144},{"episodes":10,"repeat_wire":61440,"rule_once_per_task":52872},{"episodes":100,"repeat_wire":614400,"rule_once_per_task":520152}]|

再利用は仮定上のバイト会計。学習、キャッシュ、保持、修復成功、実用費用は未測定。

### 過去の公開開発結果と研究台帳

0.1.3 世界45/72（形式適合9/9）。0.2.0 復号strict 0/288（9/9形式不適合）、世界strict 40/144（5/9形式適合）。0.3.0 復号6/72（3/18形式適合）、世界18/36（31/36形式適合）。各版で構造・世界・文脈・分母が違うため改善率や順位の直接比較は不可。
0.4.0も公開開発・固定単一モデル・単一run。全候補共通文脈でも対象指定、出力長、grammar、順序、キャッシュの交絡は残る。定数・交互・入替の診断は意味理解の十分条件ではない。#142の有限理論の性質と実モデルの経験的能力は別証拠である。
G01〜G11の正式達成・CVL-3/独立CVL-4・CLQI・認証はこの結果のみでは確定しない。必要資源：凍結候補と独立gold、未公開構造/概念、異なるモデル系列と反復、独立主体・実装・標本、人的習得/共推論実験、音声測定、対象分布/外的妥当性および正式受入証拠。候補変更やIssue完了判断は別途行う。
共推論例（修復成功は未測定）：観測例なし

### 解釈と設計判断

# 0.4.0 停止結果の解釈（論文・Issue追記候補）

正式固定runは終了コード2、STOPPED（READINESS / DEADLINE）。経過124.55545166300726秒、予定144要求、試行0、観測0、評価POST 0。公開原本149件、補助原本212件を省略した公開候補が生成された。公開report JSONとpublication JSONの件数・停止記録を確認した。原因はreadiness期限超過という停止理由までしか確定しておらず、モデル、サーバ、資源その他の根本原因は未確定である。

0.4.0は全9候補に同一文脈・軸単独・Grammar・順序入替対照を適用する識別設計を改善したが、意味復号、真理値判断、形式適合、対照効果、応答時間・token費用は未測定。予定wire 390,694 bytesは計画上のサイズであり通信実績ではない。観測ゼロを正答ゼロ、能力低下、形式不適合、優位性の証拠として扱わない。主比較全観測・usageの条件を満たさず、frontはINCOMPLETE、両frontはnull（未算出）であり空集合ではない。#142有限理論と実モデル能力の証拠を分離する。

候補は維持し、今回の停止による選抜・棄却・言語仕様変更は行わない。G01〜G11の正式研究目標は未達のままとし、CVL-3/独立CVL-4、CLQI、認証効果を主張しない。固定runの再試行は禁止。停止原因の調査は評価POSTを伴わない別工程とし、将来の評価には別途事前登録・承認された契約が必要。公開原本からの再計算は科学的独立再現ではない。
