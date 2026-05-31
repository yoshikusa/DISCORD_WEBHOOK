# 株価監視システム 人間側作業マニュアル

このマニュアルは、**人が実際に行う操作だけ**をまとめた手順書です。  
Pythonコードの実装説明ではなく、導入・設定・確認・運用に必要な作業に限定しています。

---

## 0. 事前に準備するもの

- GitHubアカウント
- 対象リポジトリへの書き込み権限
- Discordサーバーの管理権限（Webhook作成できる権限）

---

## 1. Discord Webhook を作成する

1. Discordで通知したいチャンネルを開く
2. `チャンネル編集` -> `連携サービス` -> `ウェブフック`
3. `新しいウェブフック` を作成
4. Webhook名と送信先チャンネルを設定
5. `Webhook URL` をコピーして控える

> このURLは機密情報です。公開しないでください。

---

## 2. GitHub Secrets を設定する

1. GitHubリポジトリを開く
2. `Settings` -> `Secrets and variables` -> `Actions`
3. `New repository secret` をクリック
4. 以下を入力して保存
   - Name: `DISCORD_WEBHOOK`
   - Secret: 手順1で取得したWebhook URL

---

## 3. 必要ファイルをリポジトリに配置する

**アップロード先:** [yoshikusa/DISCORD_WEBHOOK](https://github.com/yoshikusa/DISCORD_WEBHOOK)

以下が配置されていることを確認します。

- `stock-alert/stock.py`
- `stock-alert/requirements.txt`
- `.github/workflows/stock.yml`
- `使い方.txt`
- `.gitignore`

不足している場合は追加してコミットし、GitHubへpushします。

### Git に上げてはいけないファイル

- `httpsdiscord.comapiwebhooks15101703.txt`（Discord Webhook URL のローカルメモ）
- `stock-alert/cooldown.json`（実行時に自動生成）

Webhook URL は **GitHub Secrets の `DISCORD_WEBHOOK` のみ** に登録します。  
`git status` で上記ファイルが含まれていないことを確認してから push してください。

---

## 4. 初回動作確認（手動実行）

1. GitHubの `Actions` タブを開く
2. `Stock Alert` ワークフローを選択
3. `Run workflow` をクリックして手動実行
4. 実行ログを確認

確認ポイント:

- エラーで即終了していない
- 銘柄ごとのログが表示される
- 条件一致時にDiscordへ通知される

---

## 5. 定期実行の確認（5分間隔）

1. `Actions` タブで `Stock Alert` の履歴を開く
2. 5分ごとに実行が積まれているか確認
3. 失敗が続いていないか確認

---

## 6. 監視銘柄を変更する（運用作業）

1. `stock-alert/stock.py` を開く
2. `WATCHLIST` の銘柄コードを編集
3. コミットしてpush
4. 必要に応じて手動実行で結果確認

銘柄コードの例:

- 米国株: `AAPL`, `NVDA`
- 日本株: `7203.T`, `9984.T`

---

## 7. 通知が来ないときの確認手順

上から順に確認します。

1. `DISCORD_WEBHOOK` Secretが存在するか
2. Webhook URLが正しいか（再生成して再登録も有効）
3. Actions実行自体が成功しているか
4. 判定条件に一致している相場状況か
5. 同一銘柄がクールダウン時間内ではないか

---

## 8. 日常運用チェック（推奨）

毎日または週次で次を確認します。

- Actionsの失敗率（連続失敗がないか）
- Discord通知が過剰・不足していないか
- 監視銘柄が最新の運用対象と一致しているか
- 不要な銘柄の削除、新規銘柄の追加

---

## 9. 人間側の作業まとめ（最短版）

最低限これだけ実施すれば運用できます。

1. Discord Webhook作成
2. GitHub Secret `DISCORD_WEBHOOK` 登録
3. 3ファイルをpush
4. Actions手動実行で確認
5. 定期実行を監視

---

## 10. 注意事項

- Webhook URLをソースコードに直接書かない
- Webhook URLをチャットや公開資料に貼らない
- Secret更新後は手動実行で再確認する

# Python株価監視システム 実装マニュアル

## 1. 概要

このシステムは `yfinance` で株価を取得し、GitHub Actionsで5分ごとに実行して、条件一致時にDiscordへ通知します。

- 実行基盤: GitHub Actions
- 言語: Python 3.12
- 通知先: Discord Webhook
- 秘密情報管理: GitHub Secrets（`DISCORD_WEBHOOK`）
- 対応銘柄: 日本株 / 米国株
- 安定性: 1銘柄エラーでも全体停止しない

---

## 2. ディレクトリ構成

```text
stock-alert/
├─ stock.py
├─ requirements.txt
└─ IMPLEMENTATION_MANUAL.md

.github/
└─ workflows/
   └─ stock.yml
```

---

## 3. ファイル説明

### `stock-alert/stock.py`

株価監視のメインスクリプトです。以下の関数で構成されています。

- `get_stock_data()`: 株価データ取得（現在値・前日終値・出来高）
- `check_conditions()`: 判定条件チェック
- `send_discord()`: Discord通知送信
- `load_cooldown()`: クールダウン情報読み込み
- `save_cooldown()`: クールダウン情報保存

### `stock-alert/requirements.txt`

Python依存ライブラリです。

- `yfinance`
- `requests`
- `pandas`

### `.github/workflows/stock.yml`

GitHub Actionsの実行定義です。

- `schedule`: 5分ごと実行
- `workflow_dispatch`: 手動実行
- Python 3.12 環境で `python stock-alert/stock.py` を実行

---

## 4. 監視銘柄の設定

`stock-alert/stock.py` の `WATCHLIST` を編集します。

```python
WATCHLIST = [
    "NVDA",
    "AAPL",
    "MSFT",
    "9984.T",
    "7203.T",
]
```

- 米国株: `"AAPL"` 形式
- 日本株: `"7203.T"` 形式

---

## 5. 判定条件

以下の3条件を監視します。

1. 前日比 `-3%` 以下（急落）
2. 前日比 `+5%` 以上（急騰）
3. 出来高が前日平均の `2倍以上`（出来高急増）

いずれかに一致すると通知対象になります。

---

## 6. クールダウン仕様

同じ銘柄の連続通知を抑制します。

- クールダウン時間: 30分
- 保存先: `stock-alert/cooldown.json`
- 同銘柄は30分以内の再通知をスキップ

> 補足: GitHub Actionsは毎回新しい実行環境のため、ワークフローではキャッシュ機能を使って `cooldown.json` を復元/保存しています。

---

## 7. GitHub Secrets 設定

1. リポジトリの `Settings` を開く
2. `Secrets and variables` -> `Actions`
3. `New repository secret` をクリック
4. Name に `DISCORD_WEBHOOK` を入力
5. Value にDiscord Webhook URLを貼り付け
6. 保存

コード内にWebhook URLは書かず、必ずSecret経由で参照します。

---

## 8. Discord Webhook 作成手順

1. Discordの通知先チャンネルを開く
2. `チャンネル編集` -> `連携サービス` -> `ウェブフック`
3. `新しいウェブフック` を作成
4. 名前・送信先チャンネルを設定
5. Webhook URLをコピー
6. GitHub Secret `DISCORD_WEBHOOK` に登録

---

## 9. GitHub Actions 有効化手順

1. 変更をリポジトリへpush
2. GitHubの `Actions` タブを開く
3. `Stock Alert` ワークフローを選択
4. `Run workflow` で手動実行
5. ログで動作確認後、5分ごとの定期実行を確認

---

## 10. 実行ログの見方

`stock.py` はコンソールに以下を出力します。

- 銘柄
- 現在値
- 前日比
- 判定結果
- 通知送信有無
- エラー内容（発生時）

例:

```text
[LOG] NVDA | 現在値=118.22 | 前日比=-4.12% | 判定=急落検知（前日比 -3% 以下）
[INFO] NVDA: Discord通知を送信
```

---

## 11. エラー処理設計

- 各銘柄の処理を `try-except` で保護
- 1銘柄で失敗しても他銘柄の監視を継続
- エラー内容は `print` でログ出力

この設計により、部分障害時もシステム全体の停止を防ぎます。

---

## 12. ローカル確認手順（任意）

```bash
cd stock-alert
pip install -r requirements.txt
set DISCORD_WEBHOOK=https://discord.com/api/webhooks/xxxx/yyyy
python stock.py
```

PowerShellの場合:

```powershell
$env:DISCORD_WEBHOOK="https://discord.com/api/webhooks/xxxx/yyyy"
python stock.py
```

---

## 13. よくあるトラブル

### 通知が来ない

- `DISCORD_WEBHOOK` が未設定
- Webhook URLが無効
- 判定条件に一致していない
- クールダウン中

### `cooldown.json` が更新されない

- 実行ログに書き込みエラーが出ていないか確認
- Actionsキャッシュ復元/保存ステップのログ確認

### データ取得失敗

- Yahoo Finance側の一時障害
- ネットワーク要因
- ティッカー記号の誤り

---

## 14. カスタマイズ例

- 監視銘柄追加: `WATCHLIST` に追記
- 閾値変更: `check_conditions()` 内の `%` 条件を編集
- クールダウン変更: `COOLDOWN_MINUTES` を変更
- 通知文変更: `send_discord()` のメッセージ整形を編集

---

## 15. 運用チェックリスト

- [ ] `DISCORD_WEBHOOK` をSecretに登録済み
- [ ] `Actions` タブで手動実行成功
- [ ] 5分ごとのスケジュール実行が動作
- [ ] 条件一致時にDiscord通知を確認
- [ ] エラー時も他銘柄処理が継続することを確認

