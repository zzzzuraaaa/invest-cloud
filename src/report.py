"""report.py — GitHub Pages用HTMLレポート生成 (docs/index.html)"""
from datetime import datetime, timezone, timedelta
from jinja2 import Template

JST = timezone(timedelta(hours=9))
V = {"STRONG_BUY":{"ja":"強い買い","c":"#00e87a","i":"▲▲"},"BUY":{"ja":"買い","c":"#4deba0","i":"▲"},
     "HOLD":{"ja":"様子見","c":"#f0c040","i":"◆"},"SELL":{"ja":"売り","c":"#ff6b85","i":"▼"},"STRONG_SELL":{"ja":"強い売り","c":"#ff3d5a","i":"▼▼"}}
REG = {"EXPANSION":{"ja":"拡張局面","c":"#00e87a"},"GROWTH_BUT_SLOWING":{"ja":"成長減速","c":"#a3e635"},
       "SLOWDOWN":{"ja":"減速局面","c":"#f0c040"},"CONTRACTION":{"ja":"収縮局面","c":"#ff6b85"},"SEVERE_CONTRACTION":{"ja":"深刻な収縮","c":"#ff3d5a"}}
SIG = {"BUY_NOW":"今すぐ買い","ACCUMULATE":"積立","HOLD":"保有継続","REDUCE":"縮小","AVOID":"回避"}
STR = {"LUMP_SUM":"一括","DCA":"積立(DCA)","WAIT":"待機","REDUCE":"縮小"}
VAL = {"VERY_CHEAP":"超割安","CHEAP":"割安","FAIR":"適正","EXPENSIVE":"割高","VERY_EXPENSIVE":"超割高"}
TR = {"BULL":"上昇","NEUTRAL":"中立","BEAR":"下降"}

TMPL = """<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>じっちゃま×GS {{date}}</title>
<link href="https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root{--void:#02040a;--panel:#0c1420;--ink:#080e18;--wire:rgba(255,255,255,0.06);--text:#c8d8ec;--dim:#4a6080;
--bright:#e8f2ff;--data:#00ccff;--gold:#f0c040;--gs:#9b87f5;--buy:#00e87a;--sell:#ff3d5a;--hold:#f0c040;
--mono:'DM Mono',monospace;--sans:'Inter',sans-serif}
*{box-sizing:border-box;margin:0;padding:0}body{background:var(--void);color:var(--text);font-family:var(--sans);font-size:14px;line-height:1.6;padding-bottom:40px}
.hdr{background:var(--ink);border-bottom:1px solid var(--data);padding:18px 20px;position:sticky;top:0;z-index:10;backdrop-filter:blur(8px);display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px}
.h-t{font-family:var(--mono);font-size:16px;font-weight:500;color:var(--gold)}
.h-s{font-family:var(--mono);font-size:9px;color:var(--dim);letter-spacing:0.14em}
.h-ts{font-family:var(--mono);font-size:12px;color:var(--data)}
.wrap{max-width:900px;margin:0 auto;padding:16px}
.reg{background:linear-gradient(135deg,#0c1420,#0a1830);border:1px solid var(--wire);border-radius:6px;padding:18px;margin-bottom:14px;position:relative;overflow:hidden}
.reg::before{content:'';position:absolute;top:0;left:0;right:0;height:3px;background:{{reg_c}}}
.reg-n{font-family:var(--mono);font-size:22px;font-weight:500;color:{{reg_c}};margin-bottom:12px}
.reg-g{display:flex;gap:22px;flex-wrap:wrap}
.rs .v{font-family:var(--mono);font-size:18px;font-weight:500;display:block}
.rs .l{font-size:10px;color:var(--dim);font-family:var(--mono)}
.card{background:var(--panel);border:1px solid var(--wire);border-radius:6px;margin-bottom:14px;overflow:hidden}
.ct{padding:11px 16px;border-bottom:1px solid var(--wire);font-family:var(--mono);font-size:10px;letter-spacing:0.12em;color:var(--dim);text-transform:uppercase}
.cb{padding:14px 16px}
.warn{padding:9px 12px;border-radius:5px;font-size:12px;margin-bottom:7px;background:rgba(240,192,64,0.05);border-left:3px solid var(--hold)}
.warn.c{background:rgba(255,61,90,0.06);border-color:var(--sell)}
.srow{display:grid;grid-template-columns:58px 1fr 44px 44px 48px 76px;gap:6px;align-items:center;padding:10px 4px;border-bottom:1px solid var(--wire);font-size:12px}
.vb{white-space:nowrap}
.srow.h{font-family:var(--mono);font-size:9px;color:var(--dim);text-transform:uppercase}
.sym{font-family:var(--mono);font-size:13px;font-weight:500;color:var(--data)}
.num{font-family:var(--mono);font-weight:500;text-align:right}
.vb{font-family:var(--mono);font-size:10px;font-weight:700;padding:3px 7px;border-radius:3px;text-align:center}
.idxg{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px}
.idx{background:var(--ink);border:1px solid var(--wire);border-radius:5px;padding:12px 14px}
.idx-n{font-family:var(--mono);font-size:11px;color:var(--data);margin-bottom:4px}
.idx-p{font-family:var(--mono);font-size:18px;font-weight:500;color:var(--bright)}
.idx-s{display:flex;justify-content:space-between;align-items:center;margin-top:8px}
.idx-tags{display:flex;gap:5px;flex-wrap:wrap;margin-top:8px}
.tag{font-family:var(--mono);font-size:9px;padding:2px 6px;border-radius:2px;border:1px solid var(--wire);color:var(--dim)}
.anl{font-size:13px;line-height:1.8;color:#cbd5e1;white-space:pre-line}
.news{padding:11px 13px;border-radius:5px;background:var(--ink);border:1px solid var(--wire);margin-bottom:8px}
.ni{font-family:var(--mono);font-size:9px;padding:2px 7px;border-radius:2px;font-weight:700}
.i-BULLISH{background:rgba(0,232,122,0.15);color:var(--buy)}.i-BEARISH{background:rgba(255,61,90,0.15);color:var(--sell)}.i-NEUTRAL{background:rgba(74,96,128,0.2);color:var(--dim)}
.nh{font-size:12px;font-weight:600;margin:4px 0}.ns{font-size:11px;color:var(--dim)}
.pos{color:var(--buy)}.neg{color:var(--sell)}
.sg{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}
.sb{background:var(--ink);border:1px solid var(--wire);border-radius:5px;padding:13px 14px}
.sb-t{font-family:var(--mono);font-size:10px;color:var(--dim);letter-spacing:0.1em}
.sb-v{font-family:var(--mono);font-size:19px;font-weight:500;margin:4px 0 2px}
.sb-s{font-family:var(--mono);font-size:10px;color:var(--dim);margin-bottom:8px}
.sp{font-size:12px;line-height:1.55;padding:5px 0;border-top:1px solid var(--wire)}
.sp-l{font-family:var(--mono);font-size:9px;padding:1px 6px;border:1px solid;border-radius:2px;margin-right:7px;white-space:nowrap}
.sn{font-size:10px;color:var(--dim);margin-top:10px;font-family:var(--mono)}
.ft{text-align:center;font-family:var(--mono);font-size:10px;color:var(--dim);margin-top:24px;line-height:1.8}
</style></head><body>
<div class="hdr"><div><div class="h-t">じっちゃま × GS</div><div class="h-s">MORNING SIGNAL</div></div>
<div style="text-align:right"><div class="h-ts">{{datetime}}</div><div class="h-s">毎朝自動更新</div></div></div>
<div class="wrap">
<div class="reg"><div class="reg-n">{{reg_ja}}</div><div class="reg-g">
<div class="rs"><span class="v" style="color:{{rec_c}}">{{rec_prob}}%</span><span class="l">景気後退確率</span></div>
<div class="rs"><span class="v">{{yc}}</span><span class="l">イールドカーブ</span></div>
<div class="rs"><span class="v">{{fed}}</span><span class="l">FRB</span></div>
<div class="rs"><span class="v">{{infl}}</span><span class="l">インフレ</span></div>
<div class="rs"><span class="v" style="color:{{vix_c}}">{{vix}}</span><span class="l">VIX</span></div>
</div></div>
{% if warnings %}<div class="card"><div class="ct">⚠ 市場警告</div><div class="cb">
{% for w in warnings %}<div class="warn {{'c' if '🚨' in w else ''}}">{{w}}</div>{% endfor %}</div></div>{% endif %}
{% if sent %}<div class="card"><div class="ct">センチメント判定(逆張り)</div><div class="cb">
<div class="sg">{% for b in sent %}<div class="sb"><div class="sb-t">{{b.title}}</div>
<div class="sb-v" style="color:{{b.c}}">{{b.ja}}</div><div class="sb-s">スコア {{b.score}}</div>
{% for p in b.parts %}<div class="sp"><span class="sp-l" style="color:{{p.c}};border-color:{{p.c}}55">{{p.label}}</span>{{p.text}}</div>{% endfor %}
</div>{% endfor %}</div>
<div class="sn">プラス=恐怖が強い(逆張りの買い場) / マイナス=楽観が強い(過熱警戒)</div></div></div>{% endif %}
<div class="card"><div class="ct">統合スクリーニング (じっちゃま60% + GS40%)</div><div class="cb">
<div class="srow h"><div>銘柄</div><div></div><div>じっちゃま</div><div>GS</div><div>統合</div><div>判定</div></div>
{% for s in stocks %}<div class="srow"><div class="sym">{{s.tk}}</div>
<div><span class="{{'pos' if s.pct>=0 else 'neg'}}" style="font-family:var(--mono);font-size:11px">{{'+' if s.pct>=0 else ''}}{{'%.1f'|format(s.pct)}}%</span> <span style="color:var(--dim);font-size:10px">${{'%.0f'|format(s.price)}}</span></div>
<div class="num" style="color:var(--gold)">{{s.j}}</div><div class="num" style="color:var(--gs)">{{s.gs}}</div>
<div class="num" style="color:var(--data);font-size:14px">{{s.c}}</div>
<div><span class="vb" style="background:{{s.vc}}18;color:{{s.vc}};border:1px solid {{s.vc}}40">{{s.vi}} {{s.vja}}</span></div></div>{% endfor %}
</div></div>
<div class="card"><div class="ct">市況総括</div><div class="cb"><div class="anl">{{market_overview}}</div></div></div>
<div class="card"><div class="ct">指数投資タイミング判断</div><div class="cb"><div class="idxg">
{% for i in indices %}<div class="idx"><div class="idx-n">{{i.name}}</div><div class="idx-p">{{i.price}}</div>
<span class="{{'pos' if i.pct>=0 else 'neg'}}" style="font-family:var(--mono);font-size:11px">{{'+' if i.pct>=0 else ''}}{{'%.2f'|format(i.pct)}}%</span>
<div class="idx-s"><span style="font-family:var(--mono);font-size:9px;color:var(--dim)">シグナル</span><span style="font-family:var(--mono);font-size:13px;font-weight:600;color:{{i.sc}}">{{i.sja}}</span></div>
<div class="idx-tags"><span class="tag">{{i.trend}}</span><span class="tag">{{i.val}}</span><span class="tag">{{i.strat}}</span></div></div>{% endfor %}
</div></div></div>
{% if news %}<div class="card"><div class="ct">投資関連ニュース</div><div class="cb">
{% for n in news %}<div class="news"><span class="ni i-{{n.impact}}">{{n.impact}}</span> <span style="font-family:var(--mono);font-size:9px;color:var(--dim)">{{n.source|default('')}}</span>
<div class="nh">{{n.headline}}</div><div class="ns">{{n.summary}}</div></div>{% endfor %}</div></div>{% endif %}
<div class="card"><div class="ct">長期投資戦略レポート</div><div class="cb"><div class="anl">{{strategy_report}}</div></div></div>
<div class="ft">じっちゃま × GS 朝のシグナル — {{datetime}}<br>データ: yfinance / FRED / CoinGecko ・ AI: Gemini<br>情報提供目的のみ。投資判断は自己責任で。</div>
</div></body></html>"""


SENT_C = {"STRONG_BUY":"#00e87a","BUY":"#4deba0","NEUTRAL":"#f0c040","WAIT":"#00ccff","CAUTION":"#ff9040","STRONG_CAUTION":"#ff3d5a"}


def _sent_ctx(sent):
    if not sent: return None
    out = []
    for key, title in (("stock","株式"),("btc","ビットコイン")):
        x = sent[key]
        out.append({"title":title,"ja":x["ja"],"c":SENT_C.get(x["code"],"#4a6080"),"score":f"{x['score']:+d}",
                    "parts":[{"label":v["label"],"text":v["text"],
                              "c":"#00e87a" if v["pts"]>0 else "#ff3d5a" if v["pts"]<0 else "#4a6080"}
                             for v in x["parts"].values() if v]})
    return out


def fmt(v, d=2):
    if v is None: return "N/A"
    return f"{v:,.0f}" if v > 1000 else f"{v:,.{d}f}"


def build_and_write(data, mr, screening, ai, path="docs/index.html", sent=None):
    price = data.get("price", {})
    rc = REG.get(mr.regime, {"ja":mr.regime,"c":"#4a6080"})
    rec_c = "#ff3d5a" if mr.recession_risk in ("HIGH","CRITICAL") else "#f0c040" if mr.recession_risk == "MODERATE" else "#00e87a"
    ja = {"NORMAL":"正常","FLAT":"フラット","FLAT_TO_INVERTED":"逆転気味","INVERTED":"逆転","EASING":"利下げ",
          "NEUTRAL":"中立","TIGHTENING":"引締","RESTRICTIVE":"制限的","LOW":"低位","ELEVATED":"高止まり","HIGH":"高","DEFLATION_RISK":"デフレ懸念"}
    vix = price.get("^VIX", {}).get("price", 18)
    stocks = [{"tk":r["ticker"],"name":r["name"],"j":f"{r['jicchama']:.0f}","gs":f"{r['gs']:.0f}","c":f"{r['combined']:.0f}",
        "price":r["price"],"pct":r["pct_1d"],**{k:V.get(r["verdict"],V["HOLD"])[v] for k,v in [("vja","ja"),("vc","c"),("vi","i")]}} for r in screening["combined_ranking"]]
    sc = {"BUY_NOW":"#00e87a","ACCUMULATE":"#4deba0","HOLD":"#f0c040","REDUCE":"#ff9040","AVOID":"#ff3d5a"}
    indices = [{"name":v["name"],"price":fmt(v["price"]),"pct":v["pct_1d"],"sja":SIG.get(v["signal"],v["signal"]),
        "sc":sc.get(v["signal"],"#4a6080"),"trend":TR.get(v["trend"],v["trend"]),"val":VAL.get(v["valuation"],v["valuation"]),
        "strat":STR.get(v["best_strategy"],v["best_strategy"])} for v in screening["index_signals"].values()]
    now = datetime.now(JST)
    ctx = {"date":f"{now:%Y-%m-%d}","datetime":f"{now:%Y年%m月%d日 %H:%M} JST","reg_ja":rc["ja"],"reg_c":rc["c"],
        "rec_prob":f"{mr.recession_prob_pct:.0f}","rec_c":rec_c,"yc":ja.get(mr.yield_curve,mr.yield_curve),
        "fed":ja.get(mr.fed_stance,mr.fed_stance),"infl":ja.get(mr.inflation_regime,mr.inflation_regime),
        "vix":f"{vix:.1f}","vix_c":"#ff3d5a" if vix>25 else "#00e87a" if vix<15 else "#f0c040",
        "warnings":mr.warnings,"stocks":stocks,"indices":indices,"news":ai.get("news_analysis",[]),
        "market_overview":ai.get("market_overview",""),"strategy_report":ai.get("strategy_report",""),
        "sent":_sent_ctx(sent)}
    html = Template(TMPL).render(**ctx)
    open(path, "w", encoding="utf-8").write(html)
    return path
