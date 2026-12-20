"""ai.py — Gemini (無料) による市況・戦略・ニュース分析"""
import os, json, logging
from datetime import datetime
logger = logging.getLogger(__name__)

import time
import requests

_KEY = os.getenv("GEMINI_API_KEY")
_URL = "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
# 上から順に試す。"-latest" はGoogleが新モデルに自動で差し替える別名なので、
# モデルが引退しても止まらない。
MODELS = ["gemini-flash-latest", "gemini-2.5-flash", "gemini-flash-lite-latest"]

SYS = """あなたはじっちゃま(広瀬隆雄)式とゴールドマン・サックス式の投資分析に精通したシニア投資ストラテジストです。
EPS成長の加速とガイダンス方向を最重視(じっちゃま式)、GARP・ROE品質・アナリストリビジョンで定量評価(GS式)。
長期投資家向けに、数値を引用しながら簡潔に、断定的に。リスクも必ず提示。日本語で。"""


def _call(model, prompt, mx):
    body = {"system_instruction": {"parts": [{"text": SYS}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            # 新しいモデルは考える分も出力枠を使うので多めに取る(無料枠内)
            "generationConfig": {"maxOutputTokens": max(mx * 6, 4096)}}
    r = requests.post(_URL.format(m=model), params={"key": _KEY}, json=body, timeout=120)
    if r.status_code != 200:
        try: msg = r.json().get("error", {}).get("message", r.text[:200])
        except Exception: msg = r.text[:200]
        raise RuntimeError(f"{r.status_code} {msg}")
    cands = r.json().get("candidates") or []
    parts = (cands[0].get("content") or {}).get("parts", []) if cands else []
    text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
    if not text:
        reason = cands[0].get("finishReason") if cands else "応答なし"
        raise RuntimeError(f"空の応答 ({reason})")
    return text


def _gen(prompt, mx=800):
    if not _KEY: return "[GEMINI_API_KEY未設定]"
    errors = []
    for model in MODELS:
        for attempt in range(2):
            try:
                text = _call(model, prompt, mx)
                logger.info(f"Gemini OK: {model}")
                return text
            except Exception as ex:
                err = str(ex)
                errors.append(f"{model}: {err}")
                logger.warning(f"Gemini {model} 失敗: {err}")
                if err.startswith("429") and attempt == 0:
                    time.sleep(30)   # 無料枠の回数制限 → 少し待って再挑戦
                    continue
                break                # モデルが無い等 → 次のモデルへ
    return "[AI分析エラー: " + " / ".join(errors)[:300] + "]"


def market_overview(mr, price, top, sent=None):
    sp = price.get("^GSPC", {}); nk = price.get("^N225", {}); vix = price.get("^VIX", {}); btc = price.get("BTC-USD", {})
    ts = "\n".join(f"- {r['ticker']}: {r['verdict']} 統合{r['combined']:.0f}" for r in top[:6])
    p = f"""本日({datetime.now():%Y年%m月%d日})の投資環境を400字以内で総括。
景気:{mr.regime} 後退確率:{mr.recession_prob_pct:.0f}% イールドカーブ:{mr.yield_curve} 信用:{mr.credit_stress}
Fed:{mr.fed_stance} インフレ:{mr.inflation_regime} 警告:{'; '.join(mr.warnings) or 'なし'}
S&P500:{sp.get('price','N/A')}({sp.get('pct_1d',0):.1f}%) 日経:{nk.get('price','N/A')} VIX:{vix.get('price','N/A')} BTC:${btc.get('price',0):,.0f}
上位:{ts}
センチメント(逆張り): 株={_sent_line(sent, "stock")} / BTC={_sent_line(sent, "btc")}
構成: 1.景気サイクル位置と環境 2.注意すべきリスク1つ 3.長期投資家への今週のポイント"""
    return _gen(p, 1000)


def strategy(mr, combined, idx):
    core = "\n".join(f"- {r['ticker']}: {r['verdict']}({r['combined']:.0f})" for r in combined[:6])
    isig = "\n".join(f"- {v['name']}: {v['signal']}" for v in list(idx.values())[:5])
    p = f"""長期投資戦略レポートを350字で。
景気:{mr.regime}/後退確率{mr.recession_prob_pct:.0f}% Fed:{mr.fed_stance} インフレ:{mr.inflation_regime} 信用:{mr.credit_stress}
個別株:{core}
指数:{isig}
構成: 1.最適ポートフォリオ方向性(VTI/QQQ/BTC/GOLD配分) 2.今後3-6ヶ月の最大テールリスク 3.今取るべき具体的アクション"""
    return _gen(p, 1000)


def news_impact(news):
    if not news: return []
    txt = "\n".join(f"{i+1}.[{a['source']}] {a['title']}: {a.get('description','')}" for i, a in enumerate(news[:12]))
    p = f"""以下を長期投資家(VTI/QQQ/BTC保有)視点で評価。影響大の上位5件をJSON形式のみで:
{txt}
{{"articles":[{{"headline":"見出し30字","summary":"要約60字","impact":"BULLISH/BEARISH/NEUTRAL","affected_assets":["VTI"],"importance":1-5}}]}}
JSONのみ。マークダウン記号なし。"""
    t = _gen(p, 1000).replace("```json","").replace("```","").strip()
    try: return json.loads(t).get("articles", [])
    except Exception: return []


def _sent_line(sent, key):
    if not sent: return "不明"
    x = sent[key]
    return f"{x['ja']}({x['score']:+d}) " + " / ".join(v["text"] for v in x["parts"].values() if v)


def run_all(data, mr, screening, sent=None):
    logger.info("AI分析開始...")
    combined = screening["combined_ranking"]
    return {"market_overview":market_overview(mr, data["price"], combined, sent),
        "strategy_report":strategy(mr, combined, screening["index_signals"]),
        "news_analysis":news_impact(data.get("news", []))}
