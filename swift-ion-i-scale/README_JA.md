# SWIFT-ION / foF2 I-scale 追加パッチ

対象: `sgsy4c2zh7-tech/SWIFT-ION` の main（確認したコミット `0722b5f31211f3ac7aba89d79a57b60326247cd6`）。既存の予報モデル、NICT比較処理、SWIFT-TEC、他UIは置き換えません。NICT比較HTMLとPages workflowのみ、既存の位置を確認して追記します。

## 適用手順（Windows PowerShell）

1. ZIPをSWIFT-IONとは別のフォルダに展開します。
2. SWIFT-IONリポジトリを最新の状態でローカルに用意し、PowerShellをそのフォルダで開きます。
3. 下記の例のZIP展開先を実際の場所に変更して実行します。

```powershell
git switch -c feature/fof2-i-scale
python "$HOME\Downloads\swift-ion-i-scale\apply_i_scale.py" .
python -m unittest discover -s tests -p test_i_scale.py -v
node --test tests/test-i-scale.mjs
git status
git diff
```

内容確認後にコミットします。必要に応じて `git add` を実行してから `git commit`、`git push` してください。既存のブランチを直接上書きしないでください。GitHub Actionsによる実環境検証後、mainへ反映してください。

適用プログラムは対象HTML/Workflowのアンカーが一致しない場合に停止します。すでに同じパッチが入っていれば変更しません。既存ファイルと名前が衝突した場合も停止します。ZIPの中身をリポジトリ全体に上書きする必要はありません。

## 最初に必要なNICTデータ

確認時点で `swift-ion-history` ブランチに `nict_observations/` のファイルは見つかりませんでした。27日中央値をすぐ出すには、NICTの自動読取15分値を最低27日分、国内4観測所について入手する必要があります。

- 公式: https://wdc.nict.go.jp/Ionosphere/en/archive/isdj_auto_txt.html
- NICTのI-scale定義: https://swc.nict.go.jp/en/knowledge/i-scale.html
- 数値を既存の正規化CSVに変換し、リポジトリの `nict_import/` に配置してください。必要な列は `station,time_utc,fof2_mhz,source`。時刻は `2026-12-13T00:00:00Z` のようにタイムゾーンを明記します。
- 観測所コードは WAKKANAI / KOKUBUNJI / YAMAGAWA / OKINAWA。
- 既存の GitHub Actions の `NICT_AUTO_SOURCE_URLS` (JSON mapping) に検証済みの公式正規化CSVのHTTPS URLを登録している場合、既存の自動取得処理をそのまま利用します。公式アーカイブの画面URLは数値APIではないので登録しないでください。新規の公式API URLやネイティブ形式のパーサーは未確認のため追加していません。利用条件や公開リポジトリでの再配布許諾を確認してください。
- 手動読取1時間値のみの場合は30分点が不足し、連続イベントを検出できません。15分自動値の00分・30分観測を使用します。欠測の補間はしません。

## 基準値・係数

- 27日間の同じUTC時刻（JSTとの対応は固定）の中央値。最低20日分が有効でなければ欠測。予報では発表時点に固定して将来の観測を使いません。過去区間は各対象時刻より前の観測を使用します。
- P = (foF2 − R)/R、Z = (P − μ)/σ。季節: NDJ（11–1月）、FMA（2–4月）、MJJ（5–7月）、ASO（8–10月）。JSTの時別24区分。
- 長期係数が未取得の場合、既存の365日観測アーカイブから各季節・時間・観測所別のP分布を計算し、30標本以上かつ分散がある場合に限り暫定係数とします。27日分だけではI-scaleが必ず出るわけではありません。NICTの1997–2014年係数とは異なるため公式指数と称しません。
- 外部で確認済みの係数を `data/input/i_scale_coefficients.csv` に配置すれば優先します。テンプレートは `i_scale_coefficients.template.txt`。列は station,season,hour_jst,mu,sigma,n,source。μ/σは割合（%ではない）単位。係数が提供されても公式と独立に検証した扱いにはなりません。

## 表示・検証

- `docs/nict_compare.html` の既存foF2グラフに白い中央値線。4地点の各パネルに正相/負相の最大値と、予報・観測由来I-scaleの色付き時間列（欠測は灰色）。既存Excelに3シート追加。別途中央値・I-scale CSVをダウンロード可能。
- 活発：Ip2以上またはIn2以上。非常に活発：Ip3/In3。30分点が5個連続（最初と最後の間隔2時間）でイベント。欠測は連続性を切断。
- 実際に未来として発表された点だけを、6時間UTC枠につき最初の1予報として保存。365日保持、観測と同一の30分UTC時刻に限定して照合。対象・地点・リード日で重複除外。実測と予報の指数は当時の凍結基準・係数で判定し、NICTが日々更新する公式観測指数とは異なり得ます。観測の到着時刻は既存アーカイブにないため、厳密な取得時刻の監査はできません。
- 一致率、±1段階、30分点単位の正相/負相検出率・空振り率を集計。0–24/24–48/48–72時間、NOAA観測Kp別（不明は別）、暫定/提供係数別。イベント単位の発生時刻誤差、NICT公式24時間予報との照合、TEC由来I-scaleは未実装。
- `docs/i_scale.json` が現在のモデルの発表時刻と一致しない場合はUIで非表示。手動ブラウザCSVの読み込みは既存機能のまま、I-scale再計算にはActions側で観測を取り込む必要があります。

## 確認したテスト

Python 6件、Node 3件の単体テストをローカルの合成データで実行。GitHubへの書込みは403のため未実行。実NICTデータでの較正・全既存テスト・Pagesデプロイ・ブラウザ描画の確認は未実施です。運用判断を目的とした検証済み予報ではありません。
