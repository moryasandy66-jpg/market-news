"""Fetches market news from RSS feeds and stores it as JSON.
General news: kept for 24h. Watchlist stock news: kept forever."""
import json, time, calendar, datetime as dt, urllib.parse, pathlib
import feedparser

ROOT = pathlib.Path(__file__).parent
DATA = ROOT / "data"
UA = "Mozilla/5.0 (compatible; PersonalNewsReader/1.0)"

# (source, category, url). Categories: markets / macro / geo
GENERAL_FEEDS = [
    ("Moneycontrol", "markets", "https://www.moneycontrol.com/rss/latestnews.xml"),
    ("Moneycontrol", "markets", "https://www.moneycontrol.com/rss/marketreports.xml"),
    ("Moneycontrol", "macro",   "https://www.moneycontrol.com/rss/economy.xml"),
    ("Economic Times", "markets", "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms"),
    ("Economic Times", "macro",   "https://economictimes.indiatimes.com/news/economy/rssfeeds/1373380680.cms"),
    ("Mint", "markets", "https://www.livemint.com/rss/markets"),
    ("Mint", "macro",   "https://www.livemint.com/rss/economy"),
    ("Times of India", "macro", "https://timesofindia.indiatimes.com/rssfeeds/1898055.cms"),
    ("Times of India", "geo",   "https://timesofindia.indiatimes.com/rssfeeds/296589292.cms"),
    ("Yahoo Finance", "markets", "https://finance.yahoo.com/news/rssindex"),
    ("BBC", "macro", "http://feeds.bbci.co.uk/news/business/rss.xml"),
    ("BBC", "geo",   "http://feeds.bbci.co.uk/news/world/rss.xml"),
    ("Google News", "geo",   "https://news.google.com/rss/search?q=geopolitics+OR+war+OR+sanctions+OR+%22trade+war%22&hl=en-IN&gl=IN&ceid=IN:en"),
    ("Google News", "macro", "https://news.google.com/rss/search?q=RBI+OR+inflation+OR+%22Federal+Reserve%22+OR+crude+oil+OR+rupee&hl=en-IN&gl=IN&ceid=IN:en"),
]

def parse(url):
    try:
        return feedparser.parse(url, agent=UA).entries
    except Exception as e:
        print("feed failed", url, e)
        return []

def ts(entry):
    t = entry.get("published_parsed") or entry.get("updated_parsed")
    return calendar.timegm(t) if t else int(time.time())

def item(entry, source, category):
    src = source
    # Google News titles end with " - Publisher"
    if source.startswith("Google News") and entry.get("source", {}).get("title"):
        src = f"Google News · {entry['source']['title']}"
    return {
        "title": entry.get("title", "").strip(),
        "link": entry.get("link", ""),
        "source": src,
        "category": category,
        "ts": ts(entry),
        "summary": "",
    }

def load(path, default):
    try:
        return json.loads(path.read_text())
    except Exception:
        return default

def main():
    DATA.mkdir(exist_ok=True)
    now = int(time.time())
    cutoff = now - 24 * 3600

    # ---- General news (24h window)
    news = {n["link"]: n for n in load(DATA / "news.json", [])}
    for source, cat, url in GENERAL_FEEDS:
        for e in parse(url):
            it = item(e, source, cat)
            if it["title"] and it["link"]:
                news.setdefault(it["link"], it)
    kept = sorted((n for n in news.values() if n["ts"] >= cutoff), key=lambda n: -n["ts"])
    (DATA / "news.json").write_text(json.dumps(kept, ensure_ascii=False))

    # ---- Watchlist stock news (kept forever)
    watch = load(ROOT / "watchlist.json", [])
    stocks = load(DATA / "stocks.json", {})
    for s in watch:
        sym, name = s["symbol"].upper(), s["name"]
        existing = {n["link"]: n for n in stocks.get(sym, [])}
        q = urllib.parse.quote(f'"{name}" (stock OR shares OR results OR order OR board)')
        feeds = [
            ("Google News", f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"),
            ("Yahoo Finance", f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={sym}.NS&region=IN&lang=en-IN"),
            ("Yahoo Finance", f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={sym}.BO&region=IN&lang=en-IN"),
        ]
        for source, url in feeds:
            for e in parse(url):
                it = item(e, source, "stock")
                if it["title"] and it["link"]:
                    existing.setdefault(it["link"], it)
        stocks[sym] = sorted(existing.values(), key=lambda n: -n["ts"])
        stocks[sym] = stocks[sym]
    # keep data of removed stocks too (history is never deleted)
    (DATA / "stocks.json").write_text(json.dumps(stocks, ensure_ascii=False))
    (DATA / "meta.json").write_text(json.dumps({"updated": now}))
    print(f"general={len(kept)} stocks={ {k: len(v) for k, v in stocks.items()} }")

if __name__ == "__main__":
    main()

