"""
get_chat_id.py — TelegramのChat IDを調べるヘルパー
使い方:
  1. BotFatherでBotを作りトークンを取得
  2. 作ったBotに何かメッセージを1回送る
  3. 下の TOKEN を自分のトークンに書き換えて実行:  python get_chat_id.py
"""
import requests

TOKEN = "ここにBotトークンを貼る"  # 例: 1234567890:AAE...

def main():
    if "ここに" in TOKEN:
        print("❌ TOKEN変数を自分のBotトークンに書き換えてください")
        return
    r = requests.get(f"https://api.telegram.org/bot{TOKEN}/getUpdates", timeout=15)
    data = r.json()
    if not data.get("ok"):
        print("❌ トークンが間違っています:", data)
        return
    results = data.get("result", [])
    if not results:
        print("⚠️ メッセージが見つかりません。先に自分のBotに何かメッセージを送ってから再実行してください。")
        return
    ids = set()
    for u in results:
        msg = u.get("message") or u.get("channel_post") or {}
        chat = msg.get("chat", {})
        if chat.get("id"):
            ids.add((chat["id"], chat.get("first_name") or chat.get("title") or ""))
    print("✅ 見つかったChat ID:")
    for cid, name in ids:
        print(f"   CHAT_ID = {cid}   ({name})")
    print("\nこの数字を GitHub Secrets の TELEGRAM_CHAT_ID に登録してください。")

if __name__ == "__main__":
    main()
