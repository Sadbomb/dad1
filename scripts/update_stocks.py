from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo
import json
from pathlib import Path

import yfinance as yf

TICKERS = ["SPY","QQQ","AAPL","MSFT","NVDA","TSLA","BABA","0700.HK","9988.HK","^HSI","000001.SS"]

NAMES = {
    "SPY":"标普500 ETF",
    "QQQ":"纳指100 ETF",
    "AAPL":"Apple",
    "MSFT":"Microsoft",
    "NVDA":"NVIDIA",
    "TSLA":"Tesla",
    "BABA":"Alibaba ADR",
    "0700.HK":"腾讯控股",
    "9988.HK":"阿里巴巴-SW",
    "^HSI":"恒生指数",
    "000001.SS":"上证指数",
}

def safe_float(x):
    try:
        if x is None:
            return None
        return float(x)
    except Exception:
        return None

def fetch_one(symbol: str) -> dict:
    try:
        t = yf.Ticker(symbol)
        hist = t.history(period="5d", interval="1d", auto_adjust=False)
        info = {}
        try:
            info = t.fast_info or {}
        except Exception:
            info = {}

        if hist is None or hist.empty:
            raise RuntimeError("empty history")

        closes = [safe_float(x) for x in hist["Close"].tolist()]
        closes = [x for x in closes if x is not None]
        latest = closes[-1]
        prev = closes[-2] if len(closes) >= 2 else safe_float(info.get("previous_close")) or latest

        change = latest - prev
        change_pct = (change / prev * 100) if prev else 0.0

        return {
            "symbol": symbol,
            "name": NAMES.get(symbol, symbol),
            "price": round(latest, 4),
            "previous": round(prev, 4),
            "change": round(change, 4),
            "changePct": round(change_pct, 4),
            "currency": str(info.get("currency") or ""),
            "ok": True,
        }
    except Exception as e:
        return {
            "symbol": symbol,
            "name": NAMES.get(symbol, symbol),
            "ok": False,
            "error": str(e),
        }

def pct(x: float) -> str:
    sign = "+" if x > 0 else ""
    return f"{sign}{x:.2f}%"

def build_summary(stocks: list[dict]) -> tuple[str, str]:
    ok = [s for s in stocks if s.get("ok")]
    failed = len(stocks) - len(ok)

    if not ok:
        return "行情读取失败", "GitHub Actions 没有成功读取行情。可能是 yfinance 临时失败，可稍后手动重新运行 workflow。"

    ups = [s for s in ok if s["changePct"] > 0.05]
    downs = [s for s in ok if s["changePct"] < -0.05]
    avg = sum(s["changePct"] for s in ok) / len(ok)
    best = max(ok, key=lambda s: s["changePct"])
    worst = min(ok, key=lambda s: s["changePct"])
    volatile = sorted([s for s in ok if abs(s["changePct"]) >= 2], key=lambda s: abs(s["changePct"]), reverse=True)

    tone = "整体偏震荡"
    if avg >= 0.6:
        tone = "整体偏强"
    elif avg <= -0.6:
        tone = "整体偏弱"

    text = f"{tone}：已读取 {len(ok)} 个标的，其中上涨 {len(ups)} 个、下跌 {len(downs)} 个，平均涨跌幅约 {pct(avg)}。"
    text += f" 表现较强的是 {best['symbol']}（{pct(best['changePct'])}），表现较弱的是 {worst['symbol']}（{pct(worst['changePct'])}）。"
    if volatile:
        text += " 波动超过 2% 的标的：" + "，".join(f"{s['symbol']} {pct(s['changePct'])}" for s in volatile[:4]) + "。"
    else:
        text += " 股票池内暂未出现超过 2% 的大幅波动。"
    if failed:
        text += f" 另有 {failed} 个标的读取失败。"
    text += " 这只是信息整理，不代表买卖建议。"
    return "今日市场摘要", text

def main() -> None:
    stocks = [fetch_one(s) for s in TICKERS]
    title, summary = build_summary(stocks)

    out = {
        "updated_at": datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M:%S"),
        "title": title,
        "summary": summary,
        "stocks": stocks,
    }

    out_path = Path("data/stocks.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

if __name__ == "__main__":
    main()
