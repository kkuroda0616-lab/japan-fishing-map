# 地点データの更新

リポジトリ直下で `python -B -m unittest`、`python -B build_depth.py`、`python check_data.py` を実行する。
生成物は public/、調査用の全件と重複候補は location-review.json に出力する。
取得失敗がある場合も検査用ファイルは生成される。Source coverage incomplete と各取得先のログを確認し、部分取得の結果で公開データを更新しない。

既存地点の所在地は国土数値情報の行政区域（2020年）を加工した
[JapanCityGeoJson](https://github.com/niiyz/JapanCityGeoJson) の市区町村別ファイルと照合した。
行政区域外の点は照合対象中の最寄り自治体を municipalityCandidate に保持する。
釣り座、管理区域、現在の立入可否はこの照合では確定できない。

## 追加地点の審査

配布許諾と座標根拠を確認した追加地点のみ、任意の verified-spots.json に配列で記録する。
必須の項目と形式は reviewed.py の validate を参照。checkedAt は確認日の YYYY-MM-DD、
sources は根拠となる HTTPS URL 一覧。規制状況を確定する場合は管理者の URL を
authorityUrl と sources に含める。coordinateBasis には参照した地物と釣り座の対応を記す。
別名は aliases に入れる。

同じ堤防内でも異なる釣り座を区別できるよう、structureId は釣り場単位で割り当てる。
同一地点として確認した候補の ID を replaces に列記すると、名称と出典を引き継ぐ。
港湾代表点と店舗は統合対象外。既存固定地点との重複は登録前に照合し、既存地点に反映する。
確認済み追加地点は全国検索と表示範囲別のピンに使用する。

## 配信用スナップショット

2026-12-17 に OpenStreetMap contributors の日本国内 leisure=fishing を Overpass で取得。
またいこうの OSM 由来の施設と名称・座標を照合した。個々の出典は sources に保持。
survey-candidates.json は ODbL 1.0（https://opendatacommons.org/licenses/odbl/1-0/）で提供する。
通常ビルドではこのファイルを使用する。外部取得の調査は別の作業ディレクトリで
python -B build_depth.py --refresh を使う。調査結果を直接配信しない。

coastal-cells.zip は環境省生物多様性センター 第5回海辺調査 海辺浅海域を加工したもの。
https://www.biodic.go.jp/shapedata/kg.html
https://www.biodic.go.jp/copyright/terms_of_service.html
調査期間は1997～2001年度。水深の現況や航行の判断には使用できない。
再生成時は同ページの沿岸39都道府県分（北海道は51,52,53,54,56,57）のZIPを
kgXX.zip の形式で作業ディレクトリに置き、pyshp 3 で prepare_contours.py を実行する。
通常ビルドは標準ライブラリのみで展開する。利用者によるZIP取得は不要。

## 全国一括照合（2026年12月17日実行）

通常の Render ビルドでは処理済みの batch-pending.json を使う。
初期表示では非表示。検索と登録数に含めない。航空写真・管理者資料の確認後に
verified-spots.json の replaces に元IDを列挙すると、同一施設の候補をまとめて置換できる。

### 調査環境での再実行

Python 3.12、osmium 4.4、shapely 2.2、pyarrow 26 を使用。調査用の依存パッケージは Render では不要。
Geofabrik の日次版は更新される。今回使った Japan PBF の MD5 は 228c249e5ad6a6a3e062249bfb57f39d。
入力版を更新する場合は出典、ライセンス、掲載範囲、件数差を再確認する。

```sh
python -m pip install osmium shapely pyarrow
curl -fLO https://download.geofabrik.de/asia/japan-latest.osm.pbf
curl -fLO https://download.geofabrik.de/asia/japan-latest.osm.pbf.md5
md5sum -c japan-latest.osm.pbf.md5
curl -fLO https://raw.githubusercontent.com/dataofjapan/land/master/japan.geojson
python fetch_places.py 2026-12-16.0 places-20261216
python national.py japan-latest.osm.pbf japan.geojson review-run places-20261216/*.parquet
```

review-run には未使用のディレクトリ名を指定する。全国抽出、地物復元、既存データとの照合、
配信データ生成、検査を別ディレクトリで行う。差分を確認した後に batch-pending.json と
location-audit.csv をまとめて反映する。新しい出典の利用許諾は自動判定しない。
--baseline は追加の保留ピンだけを除外して照合前の状態を作る。既存の --refresh は別系統の調査用。

### 結果の読み方

- location-audit.csv は今回の処理開始時の1,451行と追加調査733行。審査済み統合の50行を既存分を含む38施設に対応付けた。
  閉場は closed-facilities.json に管理者の告知URL、閉場日、照合した全IDを記録し、保留ピンからも除外する。
  施設の営業終了と釣り禁止は別集計。既存の確認済み地点と閉場IDが重なる場合はビルドを停止する。
  同一IDを再収集した行は省く。近接60m未満、または正規化した名称・別名が一致し1,500m未満の場合は要照合とする。
  別の桟橋を距離だけで同一視しない。重複要照合の件数は確定した重複数に含めない。
- 地理院写真欄は確認用リンクで、閲覧済みを意味しない。距離は OSM の線形に対する近似値。
  陸水面の輪郭・河川中心線・海岸線と、桟橋・防波堤・護岸等を別々に集計し、120m圏内で該当なしなら空欄。
  駐車場ポリゴン内部を0mとする。駐車場まで3m以下、OSMと地理院の双方で水際・構造物から40m超、
  名称が不明確なものや線の中点等は保留ピンからも外す。対岸、私有地、建物、工事区間を判定しきれない。
- port-review.csv は国土交通省港湾局「港湾における釣り施設一覧」（令和8年3月時点）
  https://www.mlit.go.jp/kowan/content/002026808.pdf の港名を抽出して海しるに完全一致で照合。
  資料の堺泉北港は港名欄の堺泉北を使用。 https://www.mlit.go.jp/link.html
- rule-links.csv は水産庁 https://www.jfa.maff.go.jp/j/enoki/yugyo/rule.html の
  海面・内水面のリンクを整理。HTTP欄は取得時の応答で、個別施設の釣り可否を表さない。

### 出典と加工

- © OpenStreetMap contributors、Geofabrik Japan。https://www.openstreetmap.org/copyright
  OSM を使用した照合データベースは ODbL 1.0 で提供。元レコードの権利表示は引き続き適用される。
- Overture Maps Foundation, Places 2026-12-16.0。https://docs.overturemaps.org/attribution/
  施設名・座標等を抽出、絞り込み、照合。Meta、Overture、Foursquare 等。Foursquare のデータは
  Overture スキーマへの変換後に抽出。© 2024 Foursquare Labs, Inc. All rights reserved.
  licenses/NOTICE.txt、Apache-2.0.txt、CDLA-Permissive-2.0.txt を参照し再配布時に同梱。
- 都道府県参考値は地球地図日本（国土地理院、dataofjapan/land 経由）を用いた最寄りの推定。
  https://github.com/dataofjapan/land 。境界や沖合の所属は要確認。釣り台の確認には国土地理院の全国最新写真を使用。

### 水際の追加照合

国土地理院ベクトルタイル提供実験を加工（2026-12-17）。
[提供条件](https://github.com/gsi-cyberjapan/gsimaps-vector-experiment)・[利用規約](https://www.gsi.go.jp/kikakuchousei/kikakuchousei40182.html)。
水際未照合278件についてズーム16の396タイルを取得。水域・河川・海岸線までの概算距離が40m以内で、
建物から2m以内、駐車場、名称や重複の疑義等を除いた57件を確認保留に追加した。釣り可否と釣り座は未確認。
タイル本体は配布しない。gsi-screen.json に照合時の座標と近接した地物の距離・参照先を保存。
再調査は mapbox-vector-tile 2.3.0 と Shapely 2 系で
`python gsi_water.py location-audit.csv ../tile-cache` を実行し、続けて batch_review.py で再集計する。

## 民間8サイトの調査（2026-12-17）

一覧・利用条件を調査した。釣果は取り込まない。一括転載の許諾を確認できないサービスは地点データの取り込みを見送った。既存リンクの利用条件は別途注意する。

| 情報源 | 一覧・出典 | 照合結果 |
|---|---|---|
| ツリスポ | https://tsurispot.com/spots | https://tsurispot.com/terms 第4・5条で無断複製や再配布を制限 |
| アングラーズ | https://anglers.jp/areas | https://anglers.jp/terms/free は HTTP 202 の認証チャレンジで本文未取得。Yahoo!検索の同ページ抜粋で事前承諾なしの複製・再配布制限を確認。全文未確認 |
| みんなの釣り図鑑 | https://tsuri-zukan.jp/sources | https://tsuri-zukan.jp/terms 第4条に無許可の複製再配布の制限。元のOSM等を直接利用 |
| FishCast | https://fishcast.jp/spots | https://fishcast.jp/terms 第5・9条で無断複製やデータベースの相当部分の抽出を制限 |
| CDNT | https://cd-nt.com/data/fishing | https://cd-nt.com/terms/ 過度の自動アクセス・不正スクレイピング禁止。https://cd-nt.com/about/ も確認。一括再配布の許諾は確認できず |
| 海の釣り場情報 | https://tsuriba.info/ | https://tsuriba.info/pages/terms 無断転載・使用を制限 |
| イシグロ | www.ishiguro-gr.com の海上釣堀・管理釣り場一覧 | 同ドメインの /rule/basic/ で無断複写、転送、リンク等を制限 |
| またいこう | https://choka-archive.com/spots/ | https://choka-archive.com/credits/ で名称と座標の ODbL 提供を確認 |

### 全国の海岸・磯・施設の調査台帳

archive-review.csv は © OpenStreetMap contributors（またいこう経由、Geofabrik Japan と照合）。[ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) で提供。
https://choka-archive.com/spots.json の2,631件は47都道府県の一覧のID集合と一致。磯・岬1,611件、海岸・浜758件、釣り施設262件。
台帳は配信用のピンに含めない。分類は元データの区分。緯度経度と県名は原典の参考値で、釣りの許可を示さない。
screen_japan.py と同じ OSM 抽出ファイルを使い、ビルド後に以下で作成する。

    python archive_review.py spots.json ways evidence spatial.json location-review.json

同じ空間照合結果で再集計する場合は末尾2引数だけを渡す。
出典URL一致157件、60m未満または正規化名一致かつ1.5km未満の要照合66件、地形のみ2,350件、名称不明45件、船・店舗等の疑い10件、施設要調査3件。自動統合しない。
あかぐり海釣公園は町の公表寸法と地理院地図で別途確認し、出典URL一致に含めた。
残る施設要調査は魚魚（閉店情報と県境の照合が必要）、BeachBOX（釣り施設か未確定）、フリックフィッシングフィールド（秦野観光情報で施設を確認、運営元サイトは503、釣り座未確定）。

### 2026-12-17 台帳からの参考表示と港湾の釣果照合

地形のみ2,350件中、OSM水際40m以内2,076件と、残り274件のうち国土地理院ベクトルタイル提供実験の海岸線40m以内で建物等の保留条件に該当しない37件を紫色で任意表示する。
元座標を維持し、登録釣り場・検索件数には含めない。水際未確認の237件も破線で区別して任意表示する。追加照合の再実行は `python coastal.py ../tile-cache`。372枚の処理結果は coastal-checks.json に保存。

port-catches.csv は海しるの港湾代表点全1,263行を国交省掲載港名とカンパリの陸釣り地域別一覧（https://fishing.ne.jp/）の取得範囲に照合した調査用記録。
県別・地方の一覧を使った842行と、県別ページが取得できず地方の一覧のみを使った421行を区別した。
ユニーク記事URLは532件。記事本文・投稿者情報・釣果写真は再配布しない。
`python port_catches.py ../sites/shore` で、都道府県名または地方名をファイル名とする [地名,記事URL] の配列と親ディレクトリの report.log（URLと初回HTTP応答）から再集計する。
「対象内一致なし」は一覧の表示地名に一致しない意味で、釣果の有無は判断できない。記事URL99件の初回取得は200が8件、403が91件。初回200の8件も再取得は403。
地名だけで港の同一性を確定せず、記事本文の閲覧可否だけでも登録しない。

鹿島港魚釣園、新潟東港第2東防波堤、直江津港第3東防波堤は運営者の記録、施設案内・規制、地理院写真を照合。港湾代表点は移動させず、確認できた施設への移動ボタンを付けた。
釣果日は過去の記録。新潟・直江津は2026年11月15日で今季の開放終了。

### 全件台帳と重複整理

台帳は archive-review.csv 2,631行と location-audit.csv 2,184行。元の出典・座標を維持し、閉場・保留を含めて検索できる。行数は釣り場数と異なる。
地理院写真とOSMの名称を照合し、太海フラワー磯釣りセンターの代表点と釣り堀、広見ヤナと鮎やな場を各1ピンに集約。太海のOvertureの重複候補も同じ釣り堀にリンク。いずれも座標確認保留。異なる池や堤防は距離だけで統合しない。
ビルド後の内訳は固定33（うち店舗1）、座標確認済み42、確認保留382、港湾代表点1,263、地形参考2,350。台帳は利用時に ledger.js を取得する。
