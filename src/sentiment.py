"""
sentiment.py — 逆張りセンチメント判定
  株式: CNN Fear & Greed / VIX (急騰→ピークアウト) / プットコールレシオ
  BTC : Crypto Fear & Greed (alternative.me) + BTCトレンド
どれか取れなくても、取れた指標だけで判定する。
"""
import logging
import requests

logger = logging.getLogger(__name__)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}

# ── 判定しきい値 (変えたい時はここだけ触る) ──
VIX_SPIKE = 30          # この値を超えた急騰を「恐怖のピーク候補」とみなす
VIX_PEAKOUT = 0.80      # ピークから20%以上下げたら「ピークアウト」
VIX_LOOKBACK = 20       # 何営業日さかのぼってピークを探すか
VIX_COMPLACENT = 13     # これ未満は楽観しすぎ
PC_FEAR, PC_FEAR_X = 0.95, 1.05   # プットコール: 以上で恐怖 → 買い寄り
PC_GREED, PC_GREED_X = 0.70, 0.60 # 以下で楽観 → 警戒


# ═══════════ データ取得 ═══════════
def fetch_cnn_fear_greed():
    """CNN Fear & Greed 指数とその中のプットコールレシオ (5日平均) を取得"""
    try:
        r = requests.get("https://production.dataviz.cnn.io/index/fearandgreed/graphdata",
                         headers=UA, timeout=15)
        r.raise_for_status()
        j = r.json()
        fg = j.get("fear_and_greed", {})
        pc = None
        pc_data = (j.get("put_call_options") or {}).get("data") or []
        if pc_data:
            pc = float(pc_data[-1].get("y"))
        return {"score": float(fg.get("score")), "rating": fg.get("rating", ""),
                "prev_week": fg.get("previous_1_week"), "put_call": pc}
    except Exception as ex:
        logger.warning(f"CNN Fear&Greed取得失敗: {ex}")
        return None


def fetch_crypto_fear_greed():
    """Crypto Fear & Greed (alternative.me) — 直近7日分"""
    try:
        r = requests.get("https://api.alternative.me/fng/?limit=7", headers=UA, timeout=15)
        r.raise_for_status()
        d = r.json().get("data", [])
        if not d:
            return None
        return {"value": int(d[0]["value"]), "label": d[0].get("value_classification", ""),
                "week_ago": int(d[-1]["value"])}
    except Exception as ex:
        logger.warning(f"Crypto Fear&Greed取得失敗: {ex}")
        return None


def fetch_vix_history():
    """VIXの直近3ヶ月の終値リスト"""
    try:
        import yfinance as yf
        h = yf.Ticker("^VIX").history(period="3mo")
        return [float(x) for x in h["Close"].dropna().tolist()]
    except Exception as ex:
        logger.warning(f"VIX履歴取得失敗: {ex}")
        return []


def collect():
    return {"cnn": fetch_cnn_fear_greed(), "crypto": fetch_crypto_fear_greed(),
            "vix_hist": fetch_vix_history()}


# ═══════════ 個別指標の判定 (+ = 買い寄り / − = 警戒) ═══════════
def judge_vix(hist):
    if len(hist) < 6:
        return None
    cur = hist[-1]
    window = hist[-VIX_LOOKBACK:]
    peak = max(window)
    five_ago = hist[-6]
    falling = cur < five_ago
    if peak >= VIX_SPIKE and cur <= peak * VIX_PEAKOUT and falling:
        return {"pts": 2, "label": "ピークアウト",
                "text": f"VIXが{peak:.1f}まで急騰後、{cur:.1f}まで低下 → 恐怖のピーク通過(買いシグナル)"}
    if cur >= VIX_SPIKE and not falling:
        return {"pts": -1, "label": "パニック進行中",
                "text": f"VIX {cur:.1f}でまだ上昇中 → 底は未確認。ピークアウト待ち"}
    if cur >= VIX_SPIKE:
        return {"pts": 1, "label": "高止まり・低下中",
                "text": f"VIX {cur:.1f}。下げ始めたがピークから20%未満の低下"}
    if cur < VIX_COMPLACENT:
        return {"pts": -1, "label": "楽観しすぎ",
                "text": f"VIX {cur:.1f}と低すぎる → 油断の水準(急落リスク)"}
    if cur >= 20:
        return {"pts": 0, "label": "やや警戒", "text": f"VIX {cur:.1f}。不安はあるがパニックではない"}
    return {"pts": 0, "label": "平常", "text": f"VIX {cur:.1f}。平常レンジ"}


def judge_put_call(pc):
    if pc is None:
        return None
    if pc >= PC_FEAR_X:
        return {"pts": 2, "label": "極端な弱気", "text": f"プットコール {pc:.2f}: 下落ヘッジが殺到 → 逆張り買い"}
    if pc >= PC_FEAR:
        return {"pts": 1, "label": "弱気", "text": f"プットコール {pc:.2f}: 弱気が多い → 買い寄り"}
    if pc <= PC_GREED_X:
        return {"pts": -2, "label": "極端な楽観", "text": f"プットコール {pc:.2f}: コール買いが過熱 → 強い警戒"}
    if pc <= PC_GREED:
        return {"pts": -1, "label": "楽観", "text": f"プットコール {pc:.2f}: 楽観が多い → 警戒"}
    return {"pts": 0, "label": "中立", "text": f"プットコール {pc:.2f}: 中立"}


def judge_fear_greed(score, fear_x=25, fear=45, greed=55, greed_x=75, name="Fear & Greed"):
    if score is None:
        return None
    if score <= fear_x:
        return {"pts": 2, "label": "極度の恐怖", "text": f"{name} {score:.0f}: 極度の恐怖 → 逆張り買い"}
    if score <= fear:
        return {"pts": 1, "label": "恐怖", "text": f"{name} {score:.0f}: 恐怖 → 買い寄り"}
    if score >= greed_x:
        return {"pts": -2, "label": "極度の強欲", "text": f"{name} {score:.0f}: 極度の強欲 → 強い警戒"}
    if score >= greed:
        return {"pts": -1, "label": "強欲", "text": f"{name} {score:.0f}: 強欲 → 警戒"}
    return {"pts": 0, "label": "中立", "text": f"{name} {score:.0f}: 中立"}


def _verdict(total):
    if total >= 4: return "STRONG_BUY", "強い買い(逆張り)"
    if total >= 2: return "BUY", "買い寄り"
    if total <= -4: return "STRONG_CAUTION", "強い警戒(過熱)"
    if total <= -2: return "CAUTION", "警戒"
    return "NEUTRAL", "中立"


# ═══════════ 総合判定 ═══════════
def analyze(sent, price, pro=None):
    pro = pro or {}
    cnn = sent.get("cnn") or {}
    # ── 株式センチメント ──
    parts = {
        "vix": judge_vix(sent.get("vix_hist") or []),
        "put_call": judge_put_call(cnn.get("put_call")),
        "fear_greed": judge_fear_greed(cnn.get("score")),
        "rai": pro.get("rai"),
        "net_liquidity": pro.get("net_liquidity"),
    }
    used = {k: v for k, v in parts.items() if v}
    total = sum(v["pts"] for v in used.values())
    code, ja = _verdict(total)
    # 恐怖は強いがVIXがまだ上昇中 → 買いは保留 (落ちるナイフはつかまない)
    if parts["vix"] and parts["vix"]["label"] == "パニック進行中" and total > 0:
        code, ja = "WAIT", "買い準備(VIXピークアウト待ち)"
    stock = {"code": code, "ja": ja, "score": total, "parts": parts,
             "n_used": len(used), "fg_score": cnn.get("score"),
             "put_call": cnn.get("put_call"),
             "vix": (sent.get("vix_hist") or [None])[-1]}

    # ── BTC センチメント (Crypto F&G + トレンド) ──
    cr = sent.get("crypto") or {}
    b = price.get("BTC-USD", {})
    bparts = {"crypto_fg": judge_fear_greed(cr.get("value"), 20, 40, 60, 80, "Crypto F&G"),
              "net_liquidity": pro.get("net_liquidity")}
    if b:
        if b.get("above_sma200") and b.get("pct_60d", 0) > 0:
            bparts["trend"] = {"pts": 1, "label": "上昇トレンド",
                               "text": f"BTCは200日線の上、60日{b.get('pct_60d',0):+.0f}% → 地合い良好"}
        elif b.get("above_sma200") is False:
            bparts["trend"] = {"pts": -1, "label": "下降トレンド",
                               "text": f"BTCは200日線の下、60日{b.get('pct_60d',0):+.0f}% → 地合い弱い"}
        else:
            bparts["trend"] = {"pts": 0, "label": "もみ合い", "text": "BTCトレンドは方向感なし"}
    bused = {k: v for k, v in bparts.items() if v}
    btotal = sum(v["pts"] for v in bused.values())
    bcode, bja = _verdict(btotal + (1 if btotal >= 2 else 0))
    btc = {"code": bcode, "ja": bja, "score": btotal, "parts": bparts, "n_used": len(bused),
           "fg_value": cr.get("value"), "fg_label": cr.get("label"),
           "price": b.get("price"), "pct_1d": b.get("pct_1d")}
    return {"stock": stock, "btc": btc,
            "rai_components": (pro.get("rai") or {}).get("components", {})}
