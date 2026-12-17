"""fetch.py — 全データ取得 (yfinance / FRED / CoinGecko / NewsAPI)"""
import os, time, logging
from datetime import datetime, timedelta
import yfinance as yf, pandas as pd, numpy as np, requests

logger = logging.getLogger(__name__)

ALL_TICKERS = ["VTI","QQQ","VOO","GLD","TLT","^GSPC","^IXIC","^DJI","^N225","^GDAXI","^BSESN","^VIX",
    "BTC-USD","ETH-USD","AAPL","MSFT","NVDA","GOOGL","AMZN","META","TSLA","JPM","V","MA","UNH","JNJ","XOM","AVGO","AMD"]
EARNINGS = ["AAPL","MSFT","NVDA","GOOGL","AMZN","META","TSLA","JPM","V","MA","UNH","JNJ","XOM","AVGO","AMD"]


def _tech(h):
    c, hi, lo, vol = h["Close"], h["High"], h["Low"], h["Volume"]
    cur = float(c.iloc[-1]); prev = lambda n: float(c.iloc[-n]) if len(c) >= n else cur
    d = c.diff(); g = d.clip(lower=0).rolling(14).mean(); l = (-d.clip(upper=0)).rolling(14).mean()
    rsi = 100 - 100/(1+(g/l.replace(0, np.nan)))
    e12 = c.ewm(span=12, adjust=False).mean(); e26 = c.ewm(span=26, adjust=False).mean()
    macd = e12-e26; sig = macd.ewm(span=9, adjust=False).mean(); mh = macd-sig
    s20 = float(c.rolling(20).mean().iloc[-1]); s50 = float(c.rolling(50).mean().iloc[-1])
    s200 = float(c.rolling(200).mean().iloc[-1]) if len(c) >= 200 else None
    vma = c.rolling(20).mean(); volma = vol.rolling(20).mean()
    vr = float(vol.iloc[-1]/volma.iloc[-1]) if volma.iloc[-1] > 0 else 1.0
    return {"price":cur,"pct_1d":(cur/prev(2)-1)*100,"pct_5d":(cur/prev(6)-1)*100,"pct_20d":(cur/prev(21)-1)*100,
        "pct_60d":(cur/prev(61)-1)*100,"sma20":s20,"sma50":s50,"sma200":s200,"rsi14":float(rsi.iloc[-1]),
        "macd_bullish":float(macd.iloc[-1])>float(sig.iloc[-1]),
        "macd_cross_up":(float(mh.iloc[-1])>0 and float(mh.iloc[-2])<=0) if len(mh)>1 else False,
        "above_sma200":(cur>s200) if s200 else None,"above_sma50":cur>s50,"sma20_above_sma50":s20>s50,"vol_ratio":vr}


def fetch_prices():
    res = {}
    logger.info(f"価格取得: {len(ALL_TICKERS)}銘柄")
    for sym in ALL_TICKERS:
        try:
            h = yf.Ticker(sym).history(period="1y")
            if not h.empty and len(h) >= 20: res[sym] = _tech(h)
        except Exception as ex: logger.warning(f"{sym}: {ex}")
    return res


def fetch_macro():
    key = os.getenv("FRED_API_KEY")
    if not key: logger.warning("FRED_API_KEY未設定"); return {}
    S = {"FEDFUNDS":"FFレート","T10Y2Y":"10y-2y","BAMLH0A0HYM2":"HYスプレッド","UNRATE":"失業率",
         "CPIAUCSL":"CPI","PCEPI":"PCE","ISRATIO":"在庫売上比","DCOILWTICO":"WTI原油","WALCL":"Fed資産"}
    res = {}
    for sid, lbl in S.items():
        try:
            r = requests.get("https://api.stlouisfed.org/fred/series/observations",
                params={"series_id":sid,"api_key":key,"file_type":"json","sort_order":"desc","limit":"24"}, timeout=12)
            obs = [o for o in r.json().get("observations", []) if o["value"] != "."]
            if not obs: continue
            v = lambda i: float(obs[i]["value"]) if len(obs) > i else float(obs[0]["value"])
            res[sid] = {"label":lbl,"value":v(0),"chg_mom":v(0)-v(1),"chg_3m":v(0)-v(3),"chg_12m":v(0)-v(12),"date":obs[0]["date"]}
            time.sleep(0.1)
        except Exception as ex: logger.warning(f"FRED {sid}: {ex}")
    return res


def fetch_earnings():
    res = {}
    for sym in EARNINGS:
        try:
            tk = yf.Ticker(sym); info = tk.info; hist = []
            try:
                qe = tk.quarterly_earnings
                if qe is not None and not qe.empty:
                    for idx, row in qe.head(8).iterrows():
                        rep = row.get("Reported EPS", row.get("EPS")); est = row.get("Estimated EPS")
                        sp = (float(rep)-float(est))/abs(float(est))*100 if rep and est and est != 0 else None
                        hist.append({"quarter":str(idx),"surprise_pct":sp})
            except Exception: pass
            res[sym] = {"name":info.get("longName",sym),"sector":info.get("sector",""),"market_cap":info.get("marketCap",0),
                "price":info.get("currentPrice",info.get("regularMarketPrice",0)),"pe_fwd":info.get("forwardPE"),
                "peg":info.get("pegRatio"),"rev_growth_yoy":info.get("revenueGrowth"),"earnings_growth_yoy":info.get("earningsGrowth"),
                "profit_margin":info.get("profitMargins"),"roe":info.get("returnOnEquity"),"debt_equity":info.get("debtToEquity"),
                "free_cashflow":info.get("freeCashflow"),"analyst_target":info.get("targetMeanPrice"),
                "analyst_rating":info.get("recommendationMean"),"eps_history":hist}
            time.sleep(0.2)
        except Exception as ex: logger.warning(f"決算 {sym}: {ex}")
    return res


def fetch_news():
    key = os.getenv("NEWS_API_KEY")
    if not key: return []
    arts, seen = [], set()
    frm = (datetime.now()-timedelta(days=2)).strftime("%Y-%m-%dT00:00:00")
    for q in ["Federal Reserve rates","S&P500 earnings","inflation GDP","Bitcoin crypto","Japan Nikkei"]:
        try:
            r = requests.get("https://newsapi.org/v2/everything",
                params={"q":q,"from":frm,"language":"en","sortBy":"relevancy","pageSize":4,"apiKey":key}, timeout=12)
            for a in r.json().get("articles", []):
                t = a.get("title", "")
                if t and t not in seen:
                    seen.add(t); arts.append({"title":t,"description":a.get("description",""),"source":a.get("source",{}).get("name","")})
        except Exception as ex: logger.warning(f"news: {ex}")
    return arts[:15]


def collect():
    logger.info("=== データ収集開始 ===")
    d = {"fetched_at":datetime.now().isoformat(),"price":fetch_prices(),"macro":fetch_macro(),
         "earnings":fetch_earnings(),"news":fetch_news()}
    logger.info(f"価格{len(d['price'])} マクロ{len(d['macro'])} 決算{len(d['earnings'])} ニュース{len(d['news'])}")
    return d
