
import os, time, requests
import db

def _token(cfg):
    return os.environ.get(cfg["alerts"]["bot_token_env"], "")

def _chat(cfg):
    return os.environ.get("ALERT_CHAT_ID") or cfg["alerts"].get("chat_id")

def _send(cfg, text):
    tok, chat = _token(cfg), _chat(cfg)
    if not tok or not chat:
        print(f"[alert] (демо, без бота)\n{text}\n---")
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{tok}/sendMessage",
            json={"chat_id": chat, "text": text[:4000], "disable_web_page_preview": False},
            timeout=15)
    except Exception as exc:
        print(f"[alert] не отправлено: {exc}")

def fmt(con, row):
    _id, source, channel, url, text, severity, region, product, hazard, _al = row
    substance = db.substance_for(con, _id)
    icon = "🚨" if severity >= 4 else "⚠️"
    head = f"{icon} sev {severity} | {region or '—'} | {product or '—'} | {hazard or '—'}"
    if substance:
        head += f" ({substance})"
    body = (text or "")[:400]
    tail = f"\nИсточник: {channel} | {url or 'Telegram-пост'}"
    return head + "\n" + body + tail

def alert_urgent(con, cfg, row):
    if row[5] >= cfg["severity_alert"]:
        _send(cfg, fmt(con, row))
        db.mark_alerted(con, row[0])

def send_digest(con, cfg):
    rows = db.items_for_digest(con, time.time() - 24 * 3600)
    if not rows:
        return
    parts = [f"📋 Дайджест за сутки ({len(rows)} значимых событий)"]
    for row in rows[:30]:
        parts.append(fmt(con, row))
    _send(cfg, "\n\n".join(parts))
