# PAIR-COMP-CHOICE/1.0.0（研究用・オフライン評価コア）

既存の固定PAIR-COMP/1.0.0の96項目×3言語を、8選択質問（各命題のagent/theme/negated/modality）に変換する。述語see/help、3参加者の存在、2命題という既知の定数を質問に含めず、測定能力として数えない。候補提示ありの閉集合・意味要素評価であり、自由生成のstrict exact scoreと同一尺度でない。言語規則とsurface以外の正解CMR・生成軸・item IDは送らない。候補は全項目・全言語共通の固定mapping（a,b,c／positive,negated／asserted,possible）。項目依存の候補配置signatureを排除する。現有限母集団では各質問の正解位置周辺度数も均衡する（32/32/32または48/48）。意味ラベルと位置の交絡は残る。表現なしの定数option_0 baselineは320/768要素正解（5/12）、全一致0/96。これはモデルを呼ばない定数基準であり、表現なしモデル対照とは異なる。後続で全項目共通の別回転、表現なし対照、質問順/バッチ干渉を別登録する。公開コーパスの既知性は解消しない。

OpenRouter Decisions API（https://openrouter.ai/api/alpha/decisions）の実機中立接続試験（[事前登録](https://github.com/xmeta/SFM-AVLE/issues/45#issuecomment-7217552646)）で観測した応答契約を利用。要求model perplexity/pplx-decider-v1.3:free、応答model perplexity/pplx-decider-v1.3-20261112、provider Perplexity。provider only perplexity、fallback false、max_price prompt/completion/request 0。usageはinput_tokens/output_tokens/cost/is_byokを検査。cost=0とis_byok=falseを必須。post-response検査は請求保証ではない。各choiceの全確率・厳密数値・支持集合・質量誤差1e-6以内・argmax一致を検査。丸めや欠落は補完しない。将来API丸め仕様が変われば新契約が必要。同率最大は選択未確定として扱い、正解で解決しない。拒否/不正応答は例外（実行経路で基盤・応答契約障害として停止予定）。サーバーconfidenceは別項目とし選択肢確率に代用しない。

意味要素正解率・8要素全一致・決定論的CMR再構築・元judgeによる状態・各質問の多クラスBrier（二乗誤差和、正規化確率では0〜2。許容質量誤差内の非正規化値では微小超過し得る）の平均を区別。質問別周辺確率の積を全意味構造のjoint確率としない。不整合な役割/可能性の組合せをgoldや既知の生成制約で補正しない。CMR固定フィールドは測定対象外。独立gold/モデル同定/課金監査なし。正式C1/C3/CVL/認証効果なし。

今回の実装にはHTTP送信・実行計画/外部pin・原本保存・全arm集計のrunnerは含まない。合成fixtureだけで全288件の再構築、候補位置、誤答・同率・不正確率/欠落/モデル/料金拒否を検証。実モデル評価は別事前登録・査読済み送信境界・quota/停止契約を追加してから実施する。既存生成型の参照採点と原本は変更しない。
