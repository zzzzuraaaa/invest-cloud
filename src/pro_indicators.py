"""
pro_indicators.py — プロが見る2指標
  1. ネット流動性 = FRB総資産 − 財務省口座(TGA) − リバースレポ
     (FREDの公開CSVから取得。APIキー不要)
  2. GSリスク選好指標(RAI)の近似版
     ゴールドマンの本物は非公開(27指標)。公開データで同じ考え方を再現:
     「リスク資産 ÷ 安全資産」の3ヶ月変化を過去2年と比べたZスコアを平均し、
     それをさらに過去2年で標準化。-2以下=総悲観(買い場)、+1以上=過熱。
"""
import io
import logging
import numpy as np
import pandas as pd
import requests

logger = logging.getLogger(__name__)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

# ── ネット流動性 ──
# FREDの単位: WALCL・WTREGEN は百万ドル、RRPONTSYD は十億ドル → すべて十億ドルにそろえる
LIQ_SERIES = {"WALCL": 1 / 1000, "WTREGEN": 1 / 1000, "RRPONTSYD": 1.0}


def _fred_csv(series_id):
    r = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv",
                     params={"id": series_id}, headers=UA, timeout=20)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = ["date", "value"]
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df.dropna().set_index("date")["value"]


def fetch_net_liquidity():
    """週次(水曜)のネット流動性 [十億ドル] の系列を返す"""
    try:
        s = {k: _fred_csv(k) * f for k, f in LIQ_SERIES.items()}
        weekly = s["WALCL"].index[s["WALCL"].index >= s["WALCL"].index.max() - pd.Timedelta(days=400)]
        tga = s["WTREGEN"].reindex(weekly, method="ffill")
        rrp = s["RRPONTSYD"].reindex(weekly, method="ffill").fillna(0)
        net = (s["WALCL"].reindex(weekly) - tga - rrp).dropna()
        return net
    except Exception as ex:
        logger.warning(f"ネット流動性取得失敗: {ex}")
        return None


def judge_net_liquidity(net):
    if net is None or len(net) < 14:
        return None
    cur = float(net.iloc[-1])
    chg4 = (cur / float(net.iloc[-5]) - 1) * 100
    chg13 = (cur / float(net.iloc[-14]) - 1) * 100
    lvl = f"{cur/1000:.2f}兆ドル"
    trend = f"(3ヶ月{chg13:+.1f}%、直近4週{chg4:+.1f}%)"
    if chg13 >= 3:
        pts, label, msg = 2, "流動性 急拡大", "市場にお金が流れ込んでいる → 株・BTCの追い風"
    elif chg13 >= 1:
        pts, label, msg = 1, "流動性 拡大", "お金の量は増加傾向 → 追い風"
    elif chg13 <= -3:
        pts, label, msg = -2, "流動性 急縮小", "市場からお金が抜けている → 向かい風"
    elif chg13 <= -1:
        pts, label, msg = -1, "流動性 縮小", "お金の量は減少傾向 → やや向かい風"
    else:
        pts, label, msg = 0, "流動性 横ばい", "お金の量はほぼ横ばい"
    if pts > 0 and chg4 < -1:
        msg += "。ただし直近は減り始め"
    elif pts < 0 and chg4 > 1:
        msg += "。ただし直近は戻り始め"
    return {"pts": pts, "label": label, "text": f"ネット流動性 {lvl}{trend}: {msg}",
            "value": cur, "chg13": chg13, "chg4": chg4}


# ── GSリスク選好指標(RAI)近似 ──
# (名前, リスク側, 安全側)  安全側が None のものは符号反転して使う
RAI_COMPONENTS = [
    ("小型株/大型株", "IWM", "SPY"),
    ("新興国/先進国", "EEM", "EFA"),
    ("豪ドル/円", "AUDJPY=X", None),
    ("景気敏感/生活必需", "XLY", "XLP"),
    ("ハイイールド債/国債", "HYG", "IEF"),
    ("銅/金", "HG=F", "GC=F"),
    ("株/長期債", "SPY", "TLT"),
    ("VIX(反転)", "^VIX", "INVERT"),
]
RET_WIN = 63     # 3ヶ月の変化を見る
Z_WIN = 504      # 過去2年と比べる


def fetch_rai_prices():
    try:
        import yfinance as yf
        tickers = sorted({t for _, a, b in RAI_COMPONENTS for t in (a, b) if t and t != "INVERT"})
        df = yf.download(tickers, period="5y", auto_adjust=True, progress=False)["Close"]
        return df.ffill()
    except Exception as ex:
        logger.warning(f"RAI用価格取得失敗: {ex}")
        return None


def _rolling_z(x, win=Z_WIN):
    m = x.rolling(win, min_periods=win // 2).mean()
    sd = x.rolling(win, min_periods=win // 2).std()
    return (x - m) / sd


def compute_rai(px):
    """戻り値: (RAI系列, 各要素の最新Zスコア dict)"""
    zs = {}
    for name, a, b in RAI_COMPONENTS:
        if a not in px:
            continue
        if b == "INVERT":
            x = -px[a]                                  # VIXは水準を反転(低いほどリスクオン)
        elif b is None:
            x = np.log(px[a]).diff(RET_WIN)
        elif b in px:
            x = np.log(px[a] / px[b]).diff(RET_WIN)
        else:
            continue
        z = _rolling_z(x).clip(-4, 4)
        if z.dropna().empty:
            continue
        zs[name] = z
    if len(zs) < 4:
        return None, {}
    comp = pd.DataFrame(zs).mean(axis=1, skipna=True)
    rai = _rolling_z(comp).dropna()
    latest = {k: float(v.dropna().iloc[-1]) for k, v in zs.items() if not v.dropna().empty}
    return rai, latest


def judge_rai(rai, comps):
    if rai is None or len(rai) < 15:
        return None
    cur = float(rai.iloc[-1])
    chg = cur - float(rai.iloc[-11])
    drivers = sorted(comps.items(), key=lambda kv: kv[1])
    weak = "・".join(k for k, v in drivers[:2] if v < -0.5)
    strong = "・".join(k for k, v in drivers[::-1][:2] if v > 0.5)
    why = (f"弱い:{weak}" if weak else "") + (" / " if weak and strong else "") + (f"強い:{strong}" if strong else "")
    base = f"GSリスク選好(近似) {cur:+.2f}(2週間で{chg:+.2f})"
    if cur <= -2:
        pts, label, msg = 2, "総悲観", "ゴールドマンが押し目買いとする水準"
    elif cur <= -1:
        pts, label, msg = 1, "リスク回避", "悲観が強い → 買い寄り"
    elif cur >= 1.5:
        pts, label, msg = -2, "極端な過熱", "全員が強気 → この先のリターンは伸びにくい"
    elif cur >= 1:
        pts, label, msg = -1, "過熱", "楽観が広がっている → 警戒"
    else:
        pts, label, msg = 0, "中立", "リスク選好は平常"
    return {"pts": pts, "label": label,
            "text": f"{base}: {msg}" + (f"({why})" if why else ""),
            "value": cur, "chg2w": chg, "components": comps}


def collect():
    return {"net_liq": fetch_net_liquidity(), "rai_px": fetch_rai_prices()}


def analyze(raw):
    rai, comps = (None, {})
    if raw.get("rai_px") is not None:
        try:
            rai, comps = compute_rai(raw["rai_px"])
        except Exception as ex:
            logger.warning(f"RAI計算失敗: {ex}")
    return {"net_liquidity": judge_net_liquidity(raw.get("net_liq")),
            "rai": judge_rai(rai, comps)}
