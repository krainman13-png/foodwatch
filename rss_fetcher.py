
import time
import feedparser
import classifier
import db

def fetch_one(con, cfg, url: str):
    try:
        feed = feedparser.parse(url)
    except Exception:
        return 0
    new = 0
    for e in feed.entries[:30]:
        text = f'{e.get("title", "")}. {e.get("summary", "")}'
        if not classifier.prefilter(text):
            continue
        parsed = classifier.classify(cfg, text)
        if not parsed.get("is_food_safety"):
            continue
        item = {"source": "rss", "channel": url, "url": e.get("link"),
                "text": text[:4000], "published_at": str(e.get("published", "")),
                "region": parsed.get("region"), "product": parsed.get("product"),
                "hazard": parsed.get("hazard"), "substance": parsed.get("substance"),
                "entity": parsed.get("entity"), "severity": parsed.get("severity", 1),
                "raw_json": db.json_dumps(parsed)}
        if db.save_item(con, item):
            new += 1
    return new

def poll_all(con, cfg):
    total = 0
    for url in cfg["sources"].get("rss", []):
        total += fetch_one(con, cfg, url)
        time.sleep(2)
    return total
