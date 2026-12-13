SWIFT-ION NICT foF2取得・診断追加（2026-12-14）

GitHubに置くファイル（3つ）:
  scripts/fetch_nict_fof2.py        新規
  tests/test_nict_auto_fetch.py    新規
  .github/workflows/pages.yml      上書き（最後）

既存のI-scale追加済み pages.yml（blob 57bae115afc77b73a5c48836b732aa5aa3c5aef6）を基に変更。既存の予報モデルと365日履歴は変更しません。
Actions → Build and publish SWIFT-ION → Run workflow。
公開後、docs/nict_auto_fetch_status.json は Pages の /SWIFT-ION/nict_auto_fetch_status.json で確認できます。

初期動作: NICT公式の自動読取15分値アーカイブをChromiumで開き、公開されている観測所名と年月が明確なテキストファイルリンクを探します。32日分を対象とし、明記されたfoF2 MHz・UTC/JSTの列がある形式のみ受理します。取得したCSVを既存のNICTブリッジへ渡します。
この環境では実際の数値ファイルURL・ネイティブ形式の確認ができませんでした。ページに直接リンクがない場合や未知の形式の場合はデータを出力せず、診断を残します。実際のNICTデータを取得できることはまだ保証されません。

状態: DATA_AVAILABLE=全4地点で1件以上取得（27日分の充足を保証しない） / PARTIAL=一部取得 / AWAITING_VERIFIED_NUMERIC_SOURCE=未取得。
各地点の valid_rows, days_with_data, first_utc, last_utc, errors を確認してください。32日分の対象期間に十分な同時刻の観測がある場合に既存の27日中央値処理が動きます（最低20日）。
公式μ・σが未入手の場合は既存の暫定統計処理が必要とする観測履歴が貯まるまでI-scaleは未判定です。中央値と偏差率は係数なしでも計算可能です。

公式の直接数値ファイルURLが確認できた場合のみ、任意でGitHub Actions secret NICT_AUTO_ARCHIVE_URLS に観測所ID→URL（またはURL配列）のJSONオブジェクトを指定できます。URLはwdc.nict.go.jp / wdc-cloud.nict.go.jp のHTTPSのみ。既存 NICT_AUTO_SOURCE_URLS は従来どおりです。
未知形式のファイルを入手した場合はそのヘッダーと数行のサンプルでパーサーを確定してください。自動取得と公開再配布はNICTの利用条件を確認してください。
NICT公式: https://wdc.nict.go.jp/Ionosphere/en/archive/isdj_auto_txt.html
利用条件: https://wdc.nict.go.jp/wdc-top/policy.html

検証: 合成データによるPython単体テスト9件合格、YAML構文・ステップ順序確認済み。実サイト接続・GitHub Actions実行は未検証です。
