"""telegram_send.py — 毎朝の要約をTelegramに配信"""
import os, logging, requests
logger = logging.getLogger(__name__)

VERDICT_JA = {"STRONG_BUY":"🟢強い買い","BUY":"🟢買い","HOLD":"🟡様子見","SELL":"🔴売り","STRONG_SELL":"🔴強い売り"}
SIGNAL_JA = {"BUY_NOW":"🟢今すぐ買い","ACCUMULATE":"🟢積立","HOLD":"🟡保有継続","REDUCE":"🟠縮小","AVOID":"🔴回避"}
REGIME_JA = {"EXPANSION":"拡張局面","GROWTH_BUT_SLOWING":"成長減速","SLOWDOWN":"減速局面","CONTRACTION":"収縮局面","SEVERE_CONTRACTION":"深刻な収縮"}


SENT_ICON = {"STRONG_BUY":"🟢🟢","BUY":"🟢","NEUTRAL":"🟡","WAIT":"⏳","CAUTION":"🟠","STRONG_CAUTION":"🔴"}


def _sent_block(sent):
    L = ["*━━ センチメント(逆張り) ━━*"]
    st, bt = sent["stock"], sent["btc"]
    L.append(f"*株:* {SENT_ICON.get(st['code'],'')} {st['ja']} (スコア{st['score']:+d})")
    for v in st["parts"].values():
        if v: L.append(f"  ・{v['text']}")
    L.append(f"*BTC:* {SENT_ICON.get(bt['code'],'')} {bt['ja']} (スコア{bt['score']:+d})")
    for v in bt["parts"].values():
        if v: L.append(f"  ・{v['text']}")
    L.append("")
    return L


def build_message(mr, screening, ai, pages_url="", sent=None):
    combined = screening["combined_ranking"]
    idx = screening["index_signals"]
    L = []
    L.append("📊 *じっちゃま × GS 朝のシグナル*")
    L.append("")
    # マクロ
    rec_icon = "🔴" if mr.recession_prob_pct >= 50 else "🟡" if mr.recession_prob_pct >= 30 else "🟢"
    L.append(f"*景気:* {REGIME_JA.get(mr.regime, mr.regime)} / 後退確率 {rec_icon}{mr.recession_prob_pct:.0f}%")
    L.append(f"*FRB:* {mr.fed_stance} / *インフレ:* {mr.inflation_regime}")
    if mr.warnings:
        L.append(f"⚠️ {mr.warnings[0]}")
    L.append("")
    if sent:
        L.extend(_sent_block(sent))
    # 個別株トップ5
    L.append("*━━ 注目銘柄 TOP5 ━━*")
    for r in combined[:5]:
        L.append(f"`{r['ticker']:5s}` {VERDICT_JA.get(r['verdict'],'')} 統合*{r['combined']:.0f}* (J{r['jicchama']:.0f}/GS{r['gs']:.0f})")
    L.append("")
    # 指数シグナル
    L.append("*━━ 指数タイミング ━━*")
    for s, v in idx.items():
        L.append(f"{v['name']}: {SIGNAL_JA.get(v['signal'],'')} ({v['best_strategy']})")
    L.append("")
    # 戦略 (先頭2文のみ)
    strat = ai.get("strategy_report", "")
    if strat and not strat.startswith("["):
        snippet = strat.replace("\n", " ")[:120]
        L.append(f"💡 {snippet}...")
        L.append("")
    if pages_url:
        L.append(f"📈 [詳細レポートを見る]({pages_url})")
    return "\n".join(L)


def send(text):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        logger.warning("TELEGRAM設定なし - 配信スキップ")
        return False
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id":chat_id,"text":text,"parse_mode":"Markdown","disable_web_page_preview":False}, timeout=15)
        if r.status_code == 200:
            logger.info("Telegram配信成功")
            return True
        logger.warning(f"Telegram配信失敗: {r.status_code} {r.text[:200]}")
        return False
    except Exception as ex:
        logger.warning(f"Telegram配信エラー: {ex}")
        return False
