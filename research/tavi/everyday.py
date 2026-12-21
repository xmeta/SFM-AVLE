"""Fixed-arity prefix vocabulary. Arguments follow the Japanese gloss."""
LEXICON = {}


def group(arity, entries):
    for item in entries.split():
        form, key, gloss = item.split("/")
        if form in LEXICON:
            raise ValueError(form)
        LEXICON[form] = (key, arity, gloss)


group(0, """
mi/i/私 tu/you/あなた mu/we/私たち sa/he/彼 si/she/彼女
ki/this/これ ka/that/それ ko/yonder/あれ re/gap/関係節の空所
ma/who/誰 mo/what/何 lu/where/どこ le/when/いつ
li/why/なぜ lafi/how/どうやって lupi/how_many/いくつ
na/now/今 nani/yesterday/昨日 natu/tomorrow/明日
nami/recently/さっき nusu/soon/もうすぐ
koko/here/ここ soko/there/そこ keko/far_there/あそこ
ha/hello/こんにちは hi/thanks/ありがとう hu/sorry/ごめん
he/ok/了承 ho/hold/保留 hani/repeat/もう一度お願いします haku/refuse/断ります
""")
# Everyday content words
group(0, """
pana/person/人 nena/child/子ども tomo/friend/友達 fani/family/家族
mono/thing/物 buka/book/本 pena/pen/ペン kasi/key/鍵
moto/car/車 teli/phone/電話 kaba/bag/かばん peko/box/箱
mesa/table/机 seda/chair/椅子 toko/tool/道具 kopa/cup/コップ
pani/water/水 mesu/meal/食事 pano/bread/パン riso/rice/米
tana/tea/茶 kafi/coffee/コーヒー pomo/apple/りんご sola/salt/塩
domo/home/家 mise/shop/店 seki/station/駅 gako/school/学校
mado/window/窓 dora/door/ドア miti/road/道 sato/town/町
toki/time/時間 dina/day/日 luno/moon/月 soli/sun/太陽
rani/rain/雨 kase/wind/風 moro/morning/朝 yoru/night/夜
kane/money/お金 nama/label/名前 sora/sky/空 hata/work/仕事
""")
group(1, """
ta/assert/述べる ke/question/問う pa/request/依頼する po/propose/提案する
pe/permit/許可する pi/order/命令する pu/promise/約束する
paku/ask_permission/許可を求める te/correct/言い直す no/not/否定
ba/past/過去 bi/present/現在 fu/future/未来
bo/start/開始 bu/ongoing/継続 be/complete/完了 buni/unfinished/未完 boto/repeated/反復
fo/probably/たぶん fe/sure/確信 fa/wish/願望
feli/glad/うれしい komu/confused/困惑した biko/surprised/驚いた
supa/above/上 sita/below/下 mape/front/前 pato/behind/後ろ
hida/left/左 migi/right/右 naka/inside/内側 soto/outside/外側
horo/hours/時間数 meto/metres/メートル数
nemi/sleep/眠る tati/stand/立つ suwa/sit/座る kuru/come/来る
hasi/run/走る ruki/walk/歩く matu/wait/待つ
yosi/good/良い waru/bad/悪い tuyu/hot/熱い hiyu/cold/冷たい
deka/large/大きい tisa/small/小さい haya/fast/速い
suki/hungry/空腹だ tika/near/近い toru/far/遠い
to/very/とても su/little/少し
""")
group(2, """
me/and/そして la/but/しかし so/therefore/理由→結果 lo/if/条件→帰結
se/rephrase/つまり ne/topic_change/話題を変えて
ku/compound/修飾語→主要語 ri/relative/名詞→空所付き節
ni/at_time/時→事態 nu/at_place/場所→事態
tima/clock/時→分 dura/during/期間→事態
mita/via/経路→移動 kora/distance/距離→移動
go/go/主体→行先 baki/buy/主体→対象 tabe/eat/主体→食物
nomi/drink/主体→飲物 miru/see/主体→対象 kiku/hear/主体→対象
yomu/read/主体→対象 kaku/write/主体→内容 tuku/make/主体→対象
moti/have/主体→所有物 sira/know/主体→内容 momo/think/主体→内容
saga/find/主体→対象 hake/open/主体→対象 sime/close/主体→対象
tasu/help/主体→相手 hosi/want/主体→対象 saki/like/主体→対象
kasu/quantity/数→物
""")
group(3, """
doli/give/主体→受取人→物 teru/say/主体→相手→内容
tori/receive/主体→渡し手→物 data/date/年→月→日
""")

# Unified 0.2 additions. Existing forms remain unchanged.
group(0, "sena/context_claim/文脈で示された命題")
group(1, """
gona/depart/出かける nori/together/一緒に
kema/well/大丈夫だ pino/forbid/禁止する
""")
group(2, "mafu/meet/主体→相手 memo/remember/主体→対象")

# Relations and their short, modifier-first nominal forms.
group(2, """
reka/designed_for/容器→想定内容物 noka/contains/容器→実際の内容物
da/purpose_term/想定内容物→容器 di/content_term/実際の内容物→容器
""")

group(1, "ru/outer/外側の関係節を参照")
