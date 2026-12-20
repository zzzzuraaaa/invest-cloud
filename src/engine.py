"""
engine.py
じっちゃま式 × GS式 スクリーニング + マクロ景気判定 (1ファイル統合版)
"""
import numpy as np
import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════
#  マクロ景気サイクル判定
# ═══════════════════════════════════════════════════
@dataclass
class MacroRegime:
    regime: str; recession_risk: str; recession_prob_pct: float
    yield_curve: str; credit_stress: str; employment_trend: str
    capex_cycle: str; fed_stance: str; inflation_regime: str
    risk_appetite: str; warnings: list = field(default_factory=list); regime_score: float = 0.0


def analyze_macro_regime(macro: dict, price: dict) -> MacroRegime:
    warnings = []; score = 0.0

    t10y2y = macro.get("T10Y2Y", {}).get("value", 0.5)
    if t10y2y < -0.5:
        yc = "INVERTED"; score -= 25
        warnings.append(f"⚠️ イールドカーブ逆転中({t10y2y:.2f}%): 12-18ヶ月後の景気後退と高相関")
    elif t10y2y < 0:
        yc = "FLAT_TO_INVERTED"; score -= 10
        warnings.append(f"⚠️ イールドカーブフラット化({t10y2y:.2f}%): 景気減速シグナル")
    elif t10y2y < 0.5:
        yc = "FLAT"; score -= 5
    else:
        yc = "NORMAL"; score += 10

    hy = macro.get("BAMLH0A0HYM2", {}).get("value", 4.0)
    if hy > 8.0:
        cs = "HIGH"; score -= 25; warnings.append(f"🚨 HYスプレッド急拡大({hy:.1f}%): 信用収縮・リスクオフ顕著")
    elif hy > 6.0:
        cs = "ELEVATED"; score -= 12; warnings.append(f"⚠️ HYスプレッド拡大({hy:.1f}%): 企業信用リスク上昇")
    elif hy > 4.5:
        cs = "MODERATE"; score -= 5
    else:
        cs = "LOW"; score += 8

    unemp = macro.get("UNRATE", {}); uval = unemp.get("value", 4.0); u3m = unemp.get("chg_3m", 0)
    if u3m > 0.5:
        et = "DETERIORATING"; score -= 20; warnings.append(f"🚨 失業率急上昇 +{u3m:.1f}%(3M): サームルール警戒")
    elif u3m > 0.2:
        et = "WEAKENING"; score -= 8; warnings.append(f"⚠️ 失業率上昇傾向 +{u3m:.1f}%(3M)")
    elif u3m < -0.2:
        et = "IMPROVING"; score += 10
    else:
        et = "STABLE"; score += 3

    if u3m > 0.5 and uval > 4.5:
        warnings.append("🚨 サームルール発動圏: 過去ほぼ100%の精度で景気後退を示唆"); score -= 15

    inv = macro.get("ISRATIO", {}); ival = inv.get("value", 1.4); ichg = inv.get("chg_3m", 0)
    if ival > 1.55 and ichg > 0:
        cx = "OVERINVESTMENT"; score -= 15; warnings.append(f"⚠️ 在庫/売上比率異常上昇({ival:.2f}): 設備投資過剰")
    elif ival > 1.48:
        cx = "LATE"; score -= 8; warnings.append(f"📌 在庫/売上比率高水準({ival:.2f}): 設備投資後期")
    elif ival < 1.35:
        cx = "EARLY"; score += 8
    else:
        cx = "MID"; score += 3

    ff = macro.get("FEDFUNDS", {}).get("value", 5.0); ff12 = macro.get("FEDFUNDS", {}).get("chg_12m", 0)
    if ff > 5.0: fed = "RESTRICTIVE"; score -= 10
    elif ff12 < -0.5: fed = "EASING"; score += 12
    elif ff12 > 1.0: fed = "TIGHTENING"; score -= 8
    else: fed = "NEUTRAL"

    pce = macro.get("PCEPI", {}).get("chg_12m", 2.5); cpi = macro.get("CPIAUCSL", {}).get("chg_12m", 3.0)
    inf = pce if pce else cpi
    if inf > 5.0: ir = "HIGH"; score -= 15; warnings.append(f"🚨 インフレ高止まり({inf:.1f}%): Fedタカ派圧力")
    elif inf > 3.0: ir = "ELEVATED"; score -= 5
    elif inf < 1.0: ir = "DEFLATION_RISK"; score -= 8; warnings.append("⚠️ デフレリスク")
    else: ir = "LOW"; score += 8

    vix = price.get("^VIX", {}).get("price", 20)
    if vix > 35: ra = "RISK_OFF_EXTREME"; score -= 20; warnings.append(f"🚨 VIX急騰({vix:.1f}): パニック圏")
    elif vix > 25: ra = "RISK_OFF"; score -= 10
    elif vix < 15: ra = "RISK_ON"; score += 8
    else: ra = "NEUTRAL"; score += 3

    bs = macro.get("WALCL", {}).get("chg_3m", 0)
    if bs < -200000: score -= 8; warnings.append("⚠️ FedのQT加速: 市場流動性の縮減")
    elif bs > 200000: score += 10

    if score >= 30: regime = "EXPANSION"
    elif score >= 5: regime = "GROWTH_BUT_SLOWING"
    elif score >= -20: regime = "SLOWDOWN"
    elif score >= -45: regime = "CONTRACTION"
    else: regime = "SEVERE_CONTRACTION"

    ind = [t10y2y < 0, hy > 6.0, u3m > 0.3, ival > 1.55, (inf > 4.5 and ff > 5.0), (u3m > 0.5 and uval > 4.5)]
    rp = sum(ind) / len(ind) * 100
    rr = "CRITICAL" if rp >= 70 else "HIGH" if rp >= 50 else "MODERATE" if rp >= 30 else "LOW"

    return MacroRegime(regime, rr, rp, yc, cs, et, cx, fed, ir, ra, warnings, score)


# ═══════════════════════════════════════════════════
#  じっちゃま式スコア (5軸100点)
# ═══════════════════════════════════════════════════
def score_jicchama(ticker, name, p, e, mr):
    reasons, warnings = [], []
    eps_s = guide_s = liq_s = rot_s = mom_s = 10

    # 軸1: EPS成長・加速度
    earn_g = (e.get("earnings_growth_yoy") or 0); rev_g = (e.get("rev_growth_yoy") or 0)
    eps_hist = e.get("eps_history", [])
    if earn_g > 0.30: eps_s = 20; reasons.append(f"✅ EPS急成長+{earn_g*100:.0f}%: じっちゃま式買いの核心")
    elif earn_g > 0.20: eps_s = 16; reasons.append(f"✅ EPS高成長+{earn_g*100:.0f}%")
    elif earn_g > 0.10: eps_s = 12
    elif earn_g > 0: eps_s = 6
    elif earn_g < -0.10: eps_s = 0; warnings.append(f"❌ EPS減少{earn_g*100:.0f}%: 売り条件")
    else: eps_s = 3
    if len(eps_hist) >= 2:
        sp = [h.get("surprise_pct") for h in eps_hist[:4] if h.get("surprise_pct") is not None]
        if len(sp) >= 2 and sp[0] > sp[1] and sp[0] > 5:
            eps_s = min(20, eps_s + 4); reasons.append(f"🚀 EPSサプライズ加速({sp[1]:.0f}%→{sp[0]:.0f}%)")
    if rev_g > 0 and earn_g > rev_g: eps_s = min(20, eps_s + 2); reasons.append("✅ 利益率改善中")
    elif rev_g < 0 and earn_g < 0: eps_s = max(0, eps_s - 4); warnings.append("❌ 減収減益")

    # 軸2: ガイダンス
    rating = e.get("analyst_rating"); target = e.get("analyst_target"); pnow = e.get("price") or p.get("price", 0)
    if rating:
        if rating <= 1.8: guide_s = 18; reasons.append(f"✅ アナリスト強い買い({rating:.1f})")
        elif rating <= 2.3: guide_s = 14
        elif rating >= 4.0: guide_s = 1; warnings.append(f"❌ アナリスト売り推奨({rating:.1f})")
        elif rating >= 3.5: guide_s = 4; warnings.append(f"⚠️ アナリスト弱気({rating:.1f})")
    if target and pnow and pnow > 0:
        up = (target / pnow - 1) * 100
        if up > 25: guide_s = min(20, guide_s + 4); reasons.append(f"✅ 目標株価+{up:.0f}%")
        elif up < -10: guide_s = max(0, guide_s - 4); warnings.append(f"⚠️ 目標株価割れ{up:.0f}%")

    # 軸3: FRB流動性
    if mr:
        if mr.fed_stance in ("EASING", "ACCOMMODATIVE"): liq_s += 8; reasons.append("✅ FRB緩和: 追い風")
        elif mr.fed_stance in ("TIGHTENING", "RESTRICTIVE"): liq_s -= 6; warnings.append("⚠️ FRB引締: 向かい風")
        if mr.regime == "EXPANSION": liq_s += 4
        elif "CONTRACTION" in mr.regime: liq_s -= 6; warnings.append("❌ 景気収縮局面")
        if mr.credit_stress == "HIGH": liq_s -= 6
        elif mr.credit_stress == "LOW": liq_s += 4
    liq_s = max(0, min(20, liq_s))

    # 軸4: セクターローテーション
    sector = e.get("sector", "")
    fit = {
        "EXPANSION": {"Technology":18,"Consumer Cyclical":16,"Communication Services":15,"Financial Services":14,"Industrials":13,"Energy":12,"Healthcare":10,"Consumer Defensive":7,"Utilities":5},
        "SLOWDOWN": {"Healthcare":16,"Consumer Defensive":15,"Utilities":14,"Technology":12,"Financial Services":10,"Energy":10,"Consumer Cyclical":5},
        "CONTRACTION": {"Consumer Defensive":18,"Healthcare":17,"Utilities":16,"Technology":8,"Financial Services":6,"Consumer Cyclical":3},
    }
    rk = "EXPANSION" if mr and "EXPANSION" in mr.regime else "SLOWDOWN" if mr and "SLOW" in mr.regime else "CONTRACTION" if mr and "CONTRACTION" in mr.regime else "EXPANSION"
    if sector and rk in fit and sector in fit[rk]:
        rot_s = fit[rk][sector]
        if rot_s >= 15: reasons.append(f"✅ {sector}: 現局面で有利")
        elif rot_s <= 7: warnings.append(f"⚠️ {sector}: 現局面で不利")

    # 軸5: モメンタム
    if p.get("above_sma200"): mom_s += 4
    else: mom_s -= 5; warnings.append("⚠️ 200日SMA下方")
    if p.get("macd_cross_up"): mom_s += 4; reasons.append("✅ MACDゴールデンクロス")
    elif p.get("macd_bullish"): mom_s += 2
    if p.get("pct_60d", 0) > 15: mom_s += 3; reasons.append(f"✅ 60日+{p.get('pct_60d',0):.0f}%")
    elif p.get("pct_60d", 0) < -20: mom_s -= 5
    if p.get("vol_ratio", 1) > 1.5 and p.get("pct_1d", 0) > 0: mom_s += 2; reasons.append("✅ 急増出来高で上昇")
    rsi = p.get("rsi14", 50)
    if rsi < 30: mom_s += 3
    elif rsi > 75: mom_s -= 3
    mom_s = max(0, min(20, mom_s))

    total = eps_s + guide_s + liq_s + rot_s + mom_s
    if total >= 80: v = "STRONG_BUY"; c = "EPSの成長加速とマクロ追い風が揃った。分割買い開始のタイミング。"
    elif total >= 65: v = "BUY"; c = "条件は概ね揃っている。次の決算ガイダンスを待ちつつ積み増し可。"
    elif total >= 45: v = "HOLD"; c = "方向性が定まらない。ガイダンス上方修正まで様子見が賢明。"
    elif total >= 30: v = "SELL"; c = "EPSの方向性が弱い。言い訳を聞かず早めに手を引くべき。"
    else: v = "STRONG_SELL"; c = "複数の悪化シグナルが重なる。即撤退が原則。"

    return {"ticker":ticker,"name":name,"eps_growth":eps_s,"guidance":guide_s,"liquidity":liq_s,
        "sector_rotation":rot_s,"momentum":mom_s,"total":total,"verdict":v,"reasons":reasons,
        "warnings":warnings,"jicchama_comment":c}


# ═══════════════════════════════════════════════════
#  GS式スコア (4ファクター100点)
# ═══════════════════════════════════════════════════
def score_gs(ticker, name, p, e):
    reasons, risks = [], []
    garp = quality = rev = mom = 0

    # GARP
    peg = e.get("peg"); pe_fwd = e.get("pe_fwd")
    earn_g = (e.get("earnings_growth_yoy") or 0); rev_g = (e.get("rev_growth_yoy") or 0)
    if peg is not None:
        if peg < 0.8: garp += 12; reasons.append(f"✅ PEG{peg:.2f}: 極めて割安な成長株")
        elif peg < 1.2: garp += 9; reasons.append(f"✅ PEG{peg:.2f}: 適正バリュエーション")
        elif peg < 2.0: garp += 5
        elif peg < 3.0: garp += 2
        else: risks.append(f"⚠️ PEG{peg:.2f}: バリュエーション高水準")
    if rev_g > 0.15 and earn_g > 0.15: garp += 8; reasons.append(f"✅ 売上+{rev_g*100:.0f}%/利益+{earn_g*100:.0f}%: GARP理想型")
    elif rev_g > 0.05 and earn_g > 0.05: garp += 4
    elif earn_g < 0 or rev_g < 0: garp -= 3; risks.append("❌ 成長率マイナス")
    garp = max(0, min(25, garp))

    # Quality
    roe = (e.get("roe") or 0); pm = (e.get("profit_margin") or 0); de = (e.get("debt_equity") or 0)
    fcf = (e.get("free_cashflow") or 0); mc = (e.get("market_cap") or 0)
    if roe > 0.30: quality += 8; reasons.append(f"✅ ROE{roe*100:.0f}%: 資本効率最高水準")
    elif roe > 0.15: quality += 5; reasons.append(f"✅ ROE{roe*100:.0f}%: 良好")
    elif roe > 0.08: quality += 2
    elif roe < 0: quality -= 5; risks.append("❌ ROEマイナス")
    if pm > 0.20: quality += 7; reasons.append(f"✅ 利益率{pm*100:.0f}%: 高収益性")
    elif pm > 0.10: quality += 4
    elif pm > 0.05: quality += 2
    elif pm < 0: quality -= 5; risks.append("❌ 赤字経営")
    if fcf and mc and mc > 0:
        fy = fcf / mc * 100
        if fy > 5: quality += 6; reasons.append(f"✅ FCFイールド{fy:.1f}%")
        elif fy > 2: quality += 3
        elif fy < 0: quality -= 3
    if de < 30: quality += 4; reasons.append(f"✅ D/E{de:.0f}%: 財務健全")
    elif de < 80: quality += 2
    elif de > 200: quality -= 4; risks.append(f"⚠️ 高負債D/E{de:.0f}%")
    quality = max(0, min(25, quality))

    # Revision
    eps_hist = e.get("eps_history", [])
    if eps_hist:
        sp = [h.get("surprise_pct") for h in eps_hist[:6] if h.get("surprise_pct") is not None]
        if len(sp) >= 2:
            br = sum(1 for s in sp if s > 0) / len(sp)
            ab = np.mean([s for s in sp if s > 0]) if any(s > 0 for s in sp) else 0
            if br >= 0.85 and ab > 5: rev += 12; reasons.append(f"✅ EPS連続大幅ビート(平均+{ab:.0f}%): GS最重視指標")
            elif br >= 0.70: rev += 8; reasons.append(f"✅ EPS高ビート率{br*100:.0f}%")
            elif br >= 0.50: rev += 4
            else: rev -= 4; risks.append(f"❌ EPS低ビート率{br*100:.0f}%")
            if len(sp) >= 3 and sp[0] > sp[1] > 0: rev += 5; reasons.append("🚀 EPSサプライズ加速")
    rating = e.get("analyst_rating"); target = e.get("analyst_target"); pnow = e.get("price") or p.get("price", 0)
    if rating and rating <= 2.0: rev += 6; reasons.append(f"✅ アナリスト強気({rating:.1f})")
    elif rating and rating >= 3.5: rev -= 3
    if target and pnow and pnow > 0:
        up = (target / pnow - 1) * 100
        if up > 20: rev += 7; reasons.append(f"✅ 目標株価+{up:.0f}%")
        elif up < -5: rev -= 5
    rev = max(0, min(25, rev))

    # Momentum
    if p.get("above_sma200"): mom += 6
    else: mom -= 5; risks.append("⚠️ 200日SMA下方")
    if p.get("sma20_above_sma50"): mom += 4
    pct60 = p.get("pct_60d", 0)
    if pct60 > 20: mom += 8; reasons.append(f"✅ 60日+{pct60:.0f}%: モメンタム最高")
    elif pct60 > 10: mom += 5
    elif pct60 > 0: mom += 2
    elif pct60 < -20: mom -= 6
    rsi = p.get("rsi14", 50)
    if 45 <= rsi <= 65: mom += 4; reasons.append(f"✅ RSI{rsi:.0f}: 健全圏")
    elif rsi > 75: mom -= 3
    elif rsi < 30: mom += 2
    if p.get("macd_bullish"): mom += 3
    mom = max(0, min(25, mom))

    total = garp + quality + rev + mom
    if total >= 85: b = "CONVICTION_BUY"
    elif total >= 70: b = "BUY"
    elif total >= 50: b = "NEUTRAL"
    elif total >= 35: b = "SELL"
    else: b = "CONVICTION_SELL"

    return {"ticker":ticker,"name":name,"garp_score":garp,"quality_score":quality,"revision_score":rev,
        "momentum_score":mom,"total":total,"gs_bucket":b,"reasons":reasons,"risks":risks}


# ═══════════════════════════════════════════════════
#  指数投資タイミング判断
# ═══════════════════════════════════════════════════
def score_index(ticker, name, p, mr, avg_pct60):
    s = 0; reasons, risks = [], []
    price = p.get("price", 0); sma200 = p.get("sma200")

    val = "FAIR"
    if sma200 and price and sma200 > 0:
        dev = (price / sma200 - 1) * 100
        if dev > 25: val = "VERY_EXPENSIVE"; s -= 20; risks.append(f"🔴 200日乖離+{dev:.0f}%: 調整リスク")
        elif dev > 12: val = "EXPENSIVE"; s -= 10; risks.append(f"⚠️ 200日乖離+{dev:.0f}%: 割高圏")
        elif dev > -5: val = "FAIR"; s += 8
        elif dev > -15: val = "CHEAP"; s += 15; reasons.append(f"✅ 200日{dev:.0f}%: 良い買い場")
        else: val = "VERY_CHEAP"; s += 20; reasons.append(f"🟢 200日{dev:.0f}%: 強い押し目")

    bull = sum([p.get("above_sma200",True), p.get("above_sma50",True), p.get("sma20_above_sma50",True),
                p.get("pct_60d",0) > 5, p.get("pct_20d",0) > 0])
    if bull >= 4: trend = "BULL"; s += 15; reasons.append("✅ 全トレンド指標強気")
    elif bull >= 3: trend = "BULL"; s += 8
    elif bull >= 2: trend = "NEUTRAL"; s += 2
    else: trend = "BEAR"; s -= 15; risks.append("❌ トレンド指標弱気")

    rsi = p.get("rsi14", 50); pct20 = p.get("pct_20d", 0)
    if rsi > 60 and p.get("macd_bullish") and pct20 > 3: mom = "STRONG"; s += 12
    elif rsi > 45 and pct20 > 0: mom = "MODERATE"; s += 6
    elif rsi < 35: mom = "WEAK"; s -= 5
    else: mom = "MODERATE"; s += 3

    if mr:
        if mr.recession_prob_pct > 60: s -= 20; risks.append(f"🔴 景気後退確率{mr.recession_prob_pct:.0f}%: 危険")
        elif mr.recession_prob_pct > 40: s -= 10; risks.append(f"⚠️ 景気後退確率{mr.recession_prob_pct:.0f}%")
        elif mr.recession_prob_pct < 20: s += 8; reasons.append(f"✅ 景気後退確率{mr.recession_prob_pct:.0f}%: 良好")
        if mr.fed_stance in ("EASING", "ACCOMMODATIVE"): s += 10; reasons.append("✅ FRB緩和: 指数投資に最有利")
        elif mr.fed_stance in ("TIGHTENING", "RESTRICTIVE"): s -= 8; risks.append("⚠️ FRB引締: PER圧縮リスク")

    rs = p.get("pct_60d", 0) - avg_pct60
    if rs > 10: reasons.append(f"✅ 相対強度+{rs:.0f}%: 資金流入優勢")
    elif rs < -10: risks.append(f"⚠️ 相対弱度{rs:.0f}%: 資金流出")

    s = max(-100, min(100, s))
    if s >= 40: sig = "BUY_NOW"; st = "LUMP_SUM" if s >= 60 else "ACCUMULATE"
    elif s >= 15: sig = "ACCUMULATE"; st = "DCA"
    elif s >= -10: sig = "HOLD"; st = "DCA"
    elif s >= -30: sig = "REDUCE"; st = "WAIT"
    else: sig = "AVOID"; st = "WAIT"

    return {"ticker":ticker,"name":name,"valuation":val,"trend":trend,"momentum":mom,"signal":sig,
        "signal_score":s,"best_strategy":st,"relative_strength":rs,"reasons":reasons,"risks":risks,
        "price":price,"pct_1d":p.get("pct_1d",0)}


STOCKS = ["AAPL","MSFT","NVDA","GOOGL","AMZN","META","TSLA","JPM","V","MA","UNH","JNJ","XOM","AVGO","AMD"]
INDICES = {"VTI":"VTI 米国全株","QQQ":"QQQ NASDAQ100","^GSPC":"S&P500","^N225":"日経225","^GDAXI":"DAX(ドイツ)","^BSESN":"SENSEX(インド)","BTC-USD":"Bitcoin"}


def run_screening(data, mr):
    price, earnings = data.get("price", {}), data.get("earnings", {})
    combined = []
    jmap, gmap = {}, {}
    for sym in STOCKS:
        if sym not in price: continue
        e = earnings.get(sym, {}); name = e.get("name", sym)
        j = score_jicchama(sym, name, price[sym], e, mr)
        g = score_gs(sym, name, price[sym], e)
        jmap[sym], gmap[sym] = j, g
        combined.append({"ticker":sym,"name":name,"jicchama":j["total"],"gs":g["total"],
            "combined":round(j["total"]*0.6 + g["total"]*0.4, 1),"verdict":j["verdict"],
            "gs_bucket":g["gs_bucket"],"price":price[sym].get("price",0),"pct_1d":price[sym].get("pct_1d",0)})
    combined.sort(key=lambda x: x["combined"], reverse=True)

    idx_pcts = [price[s].get("pct_60d",0) for s in INDICES if s in price and s != "BTC-USD"]
    avg60 = np.mean(idx_pcts) if idx_pcts else 0
    idx_signals = {}
    for s, n in INDICES.items():
        if s in price: idx_signals[s] = score_index(s, n, price[s], mr, avg60)

    return {"combined_ranking":combined,"jicchama_scores":jmap,"gs_scores":gmap,"index_signals":idx_signals}
