
"""
FoodWatch — мониторинг нарушений в пищевой продукции по ЕАЭС.

Локально (бесконечный цикл):  python -m foodwatch.main
Облако GitHub Actions (один проход):  python -m foodwatch.main --once
"""
import asyncio, time, sys, os
import yaml
import db
import rss_fetcher
import tg_fetcher
import alerts

def load_cfg():
    # конфиг ищем рядом и на уровень выше (в Actions запуск из корня репозитория)
    for p in ("config.yaml", os.path.join(os.path.dirname(os.getcwd()), "config.yaml"),
              os.path.join(os.path.dirname(__file__), "..", "config.yaml")):
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                cfg = yaml.safe_load(f)
            # пути — относительно каталога с конфигом
            base = os.path.dirname(os.path.abspath(p))
            cfg["db_path"] = os.path.join(base, cfg.get("db_path", "food_monitor.db"))
            return cfg
    raise FileNotFoundError("config.yaml не найден")

def one_pass(cfg, con):
    n1 = rss_fetcher.poll_all(con, cfg)
    n2 = tg_fetcher.poll_channels(con, cfg)
    print(f"[{time.strftime('%H:%M:%S')}] новых записей: rss={n1}, tg={n2}")

    # срочные алерты: новые значимые записи
    since = time.time() - 30 * 60
    for row in db.items_for_digest(con, since):
        if row[5] >= cfg["severity_alert"] and not row[9]:
            alerts.alert_urgent(con, cfg, row)

    # суточный дайджест — в заданный час UTC
    day = time.strftime("%Y-%m-%d", time.gmtime())
    con.execute("INSERT OR IGNORE INTO digest_log(day, sent_at) VALUES (?, ?)", (day, 0))
    con.commit()
    sent = con.execute("SELECT sent_at FROM digest_log WHERE day=?", (day,)).fetchone()[0]
    if not sent and time.gmtime().tm_hour == cfg["alerts"]["digest_hour_utc"]:
        alerts.send_digest(con, cfg)
        con.execute("UPDATE digest_log SET sent_at=? WHERE day=?", (time.time(), day))
        con.commit()

async def run():
    cfg = load_cfg()
    con = db.connect(cfg["db_path"])
    if "--once" in sys.argv:
        try:
            one_pass(cfg, con)
        finally:
            con.close()
        return
    print("FoodWatch запущен. Ctrl+C для остановки.")
    while True:
        try:
            one_pass(cfg, con)
        except Exception as exc:
            print(f"Ошибка цикла: {exc}", file=sys.stderr)
        await asyncio.sleep(cfg["poll_interval_min"] * 60)

if __name__ == "__main__":
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        print("Остановлено.")
