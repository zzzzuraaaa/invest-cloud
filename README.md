# じっちゃま × GS クラウド版（A + B）

毎朝7時（日本時間）に**自動で動く**投資シグナルシステム。PCを開かなくていい。完全無料。

- **A) Webレポート** → `https://zzzzuraaaa.github.io/invest-cloud/` で毎朝更新
- **B) Telegram配信** → スマホのトークに毎朝シグナルが届く

GitHub Actions が毎朝 7:00 JST に Python を実行し、両方を自動更新します。

---

## 全体の流れ

```
GitHub Actions (毎朝7時に自動起動・無料)
  ├─ データ取得 (yfinance / FRED / CoinGecko)
  ├─ じっちゃま式 × GS式 スコアリング
  ├─ Gemini AI で市況・戦略コメント生成
  ├─ docs/index.html に書き出し → GitHub Pagesで公開【A】
  └─ Telegramに要約を配信【B】
```

---

# セットアップ手順（スマホだけでもOK・約20分）

## ステップ 1：このコードをGitHubに置く

GitHubアプリ or ブラウザで：

1. github.com → 右上「＋」→ **New repository**
2. Repository name に `invest-cloud` と入力
3. **Public** を選ぶ（Pagesを無料で使うため）
4. 「Create repository」
5. このフォルダの中身を全部アップロード
   （「uploading an existing file」リンク → ファイルをドラッグ）

> **重要**：リポジトリ名は必ず `invest-cloud` に。違う名前にするとURLとワークフロー内のPAGES_URLが合わなくなります。

---

## ステップ 2：無料APIキーを4つ取得

| キー | 取得先 | 必須？ |
|---|---|---|
| Gemini | aistudio.google.com/apikey | AI分析に必要（無くても動く） |
| FRED | fred.stlouisfed.org/docs/api/api_key.html | マクロ指標に推奨 |
| Telegram Bot | 下記参照 | B（配信）に必要 |
| NewsAPI | newsapi.org/register | ニュースに任意 |

### Telegram Botの作り方
1. Telegramで **@BotFather** を検索して開く
2. `/newbot` と送る → 名前とユーザー名を決める
3. **トークン**（`1234:AAE...`の形）が送られてくる → メモ
4. 作られたBotを開いて、何でもいいので1回メッセージを送る
5. Chat IDを調べる → `get_chat_id.py` の TOKEN を書き換えてPCで実行
   （PCがなければ、ブラウザで
   `https://api.telegram.org/botあなたのトークン/getUpdates`
   を開き、`"chat":{"id":〇〇〇` の数字を探す）

---

## ステップ 3：GitHubにキーを登録（Secrets）

リポジトリの **Settings → Secrets and variables → Actions → New repository secret**

以下を1つずつ登録（名前は完全一致で）：

| Name | Secret |
|---|---|
| `GEMINI_API_KEY` | Geminiのキー |
| `FRED_API_KEY` | FREDのキー |
| `TELEGRAM_BOT_TOKEN` | Botトークン |
| `TELEGRAM_CHAT_ID` | 調べたChat ID |
| `NEWS_API_KEY` | NewsAPIキー（任意） |

---

## ステップ 4：GitHub Pagesを有効化（A）

**Settings → Pages**
- Source: **Deploy from a branch**
- Branch: **main** / フォルダ **/docs** を選ぶ → Save

数分後、`https://zzzzuraaaa.github.io/invest-cloud/` が公開されます。

---

## ステップ 5：動作テスト

**Actions タブ → 「朝の投資シグナル」→ Run workflow**（手動実行ボタン）

- 緑のチェック ✅ が出れば成功
- Telegramにメッセージが届く
- 数分後 Pages のURLにレポートが表示される

以降は**毎朝7時に自動**で動きます。

---

## よくあるつまずき

| 症状 | 対処 |
|---|---|
| Actionが赤くなる | ログを開いてエラー箇所を確認。多くはSecrets名のタイプミス |
| Telegramが届かない | Botに1回メッセージを送ったか / Chat IDが正しいか確認 |
| Pagesが404 | Settings→Pagesで /docs を選んだか、数分待ったか確認 |
| AIコメントが空 | GEMINI_API_KEY未設定。なくてもシグナルは出る |

---

## 実行タイミングを変えたい

`.github/workflows/daily.yml` の cron を編集：
```yaml
- cron: '0 22 * * *'   # 22:00 UTC = 翌7:00 JST
```
例：6時にしたい → `0 21 * * *`（21:00 UTC = 6:00 JST）

---

## スコアリングの中身

**じっちゃま式（100点）**：EPS成長加速20 / ガイダンス20 / FRB流動性20 / セクターローテ20 / モメンタム20
**GS式（100点）**：GARP25 / クオリティ25 / リビジョン25 / モメンタム25
**統合** = じっちゃま60% + GS40%

**指数判断**：バリュエーション（200日乖離）＋トレンド＋モメンタム＋マクロ＋相対強弱
→ 今すぐ買い / 積立 / 保有継続 / 縮小 / 回避

---

## ファイル構成

```
invest-cloud/
├── .github/workflows/daily.yml   毎朝の自動実行設定
├── run.py                        メイン
├── src/
│   ├── fetch.py        データ取得
│   ├── engine.py       じっちゃま×GS スコアリング
│   ├── ai.py           Gemini AI分析
│   ├── report.py       HTMLレポート生成
│   └── telegram_send.py  Telegram配信
├── get_chat_id.py      Chat ID調べるヘルパー
├── docs/               公開レポート (自動生成)
└── requirements.txt
```
