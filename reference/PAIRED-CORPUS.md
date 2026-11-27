# PAIR-REL/1.0.0：公開開発用の対応付き言語コーパス

## 目的と証拠境界

同一のCMRを3種類の限定言語表現で復元する、decoder trialの入力を整備する。一般日本語・一般英語・既存人工言語の性能比較ではない。新規の小規模人工言語と、日本語・英語の制御文を対象にする。共通出力規約は同一、言語説明だけが異なる。語彙・文法説明の長さ、モデルの既有知識、トークナイザは統制されていない。言語差の因果効果や普遍的優劣は主張しない。

有限集合は3参加者から選ぶ順序付き異なる2人（6通り）×述語2×肯否2×可能性2=48意味。言語ごとに48、合計144表現。意味IDは全条件で対応。可能性の作用域は否定を含む命題全体。言語表現の完全性・一意性を同一著者の逆変換で確認するが、独立gold監査や人間による自然性評価ではない。共通CMRの出力契約は既存のstrict canonical JSON比較に合わせる。KNOWN/public-development限定で、公開語彙・規則の訓練汚染は防げない。データセットから得られる長さはUTF-8バイト数・Unicodeコードポイント数のみで、書記素数・トークン数・C3・費用・言語全体の評価ではない。

| arm | 例（同じ意味） |
|---|---|
| en | It is possible that Aki does not see Beni. |
| ja | アキがベニを見ない可能性がある。 |
| mini | a vek b - ? |

## 生成と検証

```sh
PYTHONPATH=reference python -m sfm_avle_ref.paired_corpus generate --directory pair-rel
PYTHONPATH=reference python -m sfm_avle_ref.paired_corpus verify --directory pair-rel
```

新規ディレクトリに benchmark.json、各言語の surfaces と specification、corpus-report.json、manifest.json を生成する。途中失敗時の不完全ディレクトリは破棄し、新規生成する。verifyは生成時と同じソースから全ファイルを再生成し、ファイル集合と原本バイトを照合する。原本を保管し、変更時は新しいcorpus版に分離する。manifestは改変検出・再現用であり、独立登録の証明ではない。

## ローカル評価への入力

[LOCAL-DECODER.md](LOCAL-DECODER.md) のprepare/runを各armごとに使用する。benchmarkは全armで同一。surfaces/specificationをja/en/miniの組に置換し、同じモデルリビジョン・設定・タイムアウト・モデル証拠で別々のtrial bundleを作成する。実験開始前に全bundleを準備し、順序・反復回数・予算・失敗処理も固定する。各armのraw item statusを対応IDで比較し、評価不能を0点や欠測除外で置換しない。これは比較実験の素材であり、反復・順序の制御、統計推論、横断レポート集計は未実装。

CIは生成・原本照合・grammar roundtrip・変異テスト・既存local prepare互換性を検証する。LLMを起動せず、実モデル性能やCVL・認証を付与しない。
