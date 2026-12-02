
import re, html, time
import requests
import classifier
import db

MSG_RE = re.compile(r'class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', re.S)
TAG_RE = re.compile(r"<[^>]+>")

def _clean(fragment: str) -> str:
    txt = TAG_RE.sub(" ", fragment)
    return html.unescape(re.sub(r"\s+", " ", txt)).strip()

def poll_channels(con, cfg):
    """Читает публичные каналы через веб-превью t.me/s/<канал>. Без авторизации и api_id."""
    new = 0
    for ch in cfg["telegram"].get("channels", []):
        name = ch.lstrip("@")
        try:
            r = requests.get(f"https://t.me/s/{name}", timeout=15,
                             headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code != 200:
                print(f"[tg] {ch}: HTTP {r.status_code} — канал недоступен или закрыт")
                continue
            for frag in MSG_RE.findall(r.text):
                text = _clean(frag)
                if len(text) < 20:
                    continue
                if not classifier.prefilter(text):
                    continue
                parsed = classifier.classify(cfg, text)
                if not parsed.get("is_food_safety"):
                    continue
                item = {"source": "tg", "channel": ch, "url": None,
                        "text": text[:4000], "published_at": None,
                        "region": parsed.get("region"), "product": parsed.get("product"),
                        "hazard": parsed.get("hazard"), "substance": parsed.get("substance"),
                        "entity": parsed.get("entity"), "severity": parsed.get("severity", 1),
                        "raw_json": db.json_dumps(parsed)}
                if db.save_item(con, item):
                    new += 1
        except Exception as exc:
            print(f"[tg] ошибка канала {ch}: {exc}")
        time.sleep(1)
    return new
