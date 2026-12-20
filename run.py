"""
run.py — メイン実行 (GitHub Actionsから毎朝呼ばれる)
  1. データ取得  2. マクロ判定+スクリーニング  3. AI分析
  4. HTMLレポート → docs/index.html (GitHub Pages公開)
  5. Telegram配信
"""
import os, sys, json, logging
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("run")
Path("docs").mkdir(exist_ok=True)


def main():
    use_ai = "--no-ai" not in sys.argv
    JST = timezone(timedelta(hours=9))
    logger.info(f"=== 朝のシグナル生成 {datetime.now(JST):%Y-%m-%d %H:%M JST} ===")

    from fetch import collect
    data = collect()
    if len(data.get("price", {})) < 3:
        logger.error("データ取得失敗"); sys.exit(1)

    from engine import analyze_macro_regime, run_screening
    mr = analyze_macro_regime(data.get("macro", {}), data.get("price", {}))
    screening = run_screening(data, mr)
    logger.info(f"景気:{mr.regime} 後退確率:{mr.recession_prob_pct:.0f}% 警告:{len(mr.warnings)}")

    import sentiment, pro_indicators
    pro = pro_indicators.analyze(pro_indicators.collect())
    sent = sentiment.analyze(sentiment.collect(), data.get("price", {}), pro)
    logger.info(f"センチメント 株:{sent['stock']['ja']}({sent['stock']['score']:+d}) BTC:{sent['btc']['ja']}({sent['btc']['score']:+d})")

    if use_ai and os.getenv("GEMINI_API_KEY"):
        from ai import run_all
        ai = run_all(data, mr, screening, sent)
    else:
        ai = {"market_overview":_rule_overview(mr, screening),
              "strategy_report":_rule_strategy(mr), "news_analysis":[]}

    from report import build_and_write
    build_and_write(data, mr, screening, ai, "docs/index.html", sent)
    logger.info("レポート生成: docs/index.html")

    # JSONも保存 (履歴/デバッグ用)
    _save_json(mr, screening, sent)

    # Telegram配信
    from telegram_send import build_message, send
    pages_url = os.getenv("PAGES_URL", "")
    msg = build_message(mr, screening, ai, pages_url, sent)
    send(msg)

    print("\n" + "="*50)
    print(f"✅ 完了 — 景気:{mr.regime} 後退確率:{mr.recession_prob_pct:.0f}%")
    for r in screening["combined_ranking"][:5]:
        print(f"  {r['ticker']:6s} 統合{r['combined']:.0f} {r['verdict']}")
    print("="*50)


def _save_json(mr, screening, sent):
    def rd(o): return {k:getattr(o,k) for k in vars(o)}
    out = {"generated_at":datetime.now().isoformat(),"macro_regime":rd(mr),
        "combined_ranking":screening["combined_ranking"],"index_signals":screening["index_signals"],"sentiment":sent}
    Path("docs/data").mkdir(exist_ok=True)
    json.dump(out, open("docs/data/latest.json","w",encoding="utf-8"), ensure_ascii=False, indent=2, default=str)


def _rule_overview(mr, sr):
    top = sr["combined_ranking"][:3]
    return (f"景気局面は{mr.regime}、景気後退確率{mr.recession_prob_pct:.0f}%。FRB{mr.fed_stance}、インフレ{mr.inflation_regime}、信用{mr.credit_stress}。"
            f"上位銘柄は{', '.join(r['ticker'] for r in top)}。" + ("警告: " + "; ".join(mr.warnings) if mr.warnings else ""))

def _rule_strategy(mr):
    if mr.recession_prob_pct > 50:
        return "景気後退リスクが高い局面。守りを固め、ディフェンシブ資産(GLD/TLT)の比率を高めることを検討。"
    if mr.fed_stance in ("EASING","ACCOMMODATIVE"):
        return "FRB緩和局面は指数投資に有利。VTI/QQQ積立を継続しつつ、押し目での一括投資も選択肢。"
    return "中立的な環境。DCA(定期積立)を継続し、景気サイクルの変化を注視。"


if __name__ == "__main__":
    main()
