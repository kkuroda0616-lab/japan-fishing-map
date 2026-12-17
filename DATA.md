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
