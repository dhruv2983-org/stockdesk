import json
import time
from dataclasses import asdict
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

import services.api.views.service as views_service
from main import app, api_app
from packages.auth import Identity
from packages.nse import Constituent
from services.api.auth.service import Session

KEYS = {"AAA": "TEST|AAA", "BBB": "TEST|BBB", "CCC": "TEST|CCC"}


@pytest.fixture
def env(monkeypatch):
    with TestClient(app) as client:
        c = api_app.state.container
        run = client.portal.call

        async def mk_user(n):
            uid = await c.auth._users.upsert(Identity("test", f"u{n}", f"Tester {n}"))
            sid = f"test-session-{n}"
            await c.cache.set(f"session:{sid}", json.dumps(asdict(Session(uid, f"Tester {n}", "test", "tok"))), ttl=300)
            return uid, sid

        run(c.instruments.upsert_many, [(k, "NSE", "NSE_EQ", s, f"{s} Ltd", f"ISIN{s}") for s, k in KEYS.items()])
        uid1, sid1 = run(mk_user, 1)
        uid2, sid2 = run(mk_user, 2)

        async def fake_constituents(index_id):   # NSE order: BBB first; MISSING isn't an Upstox instrument
            return [Constituent("BBB", "ISINBBB", ""), Constituent("AAA", "ISINAAA", ""),
                    Constituent("CCC", "ISINCCC", ""), Constituent("MISSING", "ISINNONE", "")]
        monkeypatch.setattr(views_service, "fetch_constituents", fake_constituents)

        start = date(2024, 1, 1)
        closes = [10.0] * 30 + [5.0] * 10 + [20.0] * 5

        async def fake_closes(token, key, days):
            return [(start + timedelta(days=i), v) for i, v in enumerate(closes)]

        async def fake_ltp(token, keys):
            return {k: 12.5 for k in keys}

        candle_calls = []

        async def fake_quote(token, key):
            return {"ltp": 100.0, "open": 98.0, "high": 101.0, "low": 97.0, "prev_close": 99.0, "volume": 12345}

        async def fake_candles(token, key, interval, days, to=None):
            candle_calls.append((interval, days, to))
            n = 400 if interval == "day" else 20
            return [{"time": str(date.today() - timedelta(days=n - i)) if interval == "day" else 1_700_000_000 + i * 60,
                     "open": 90 + i % 7, "high": 120 + (i == 100) * 30, "low": 60 - (i == 399) * 10,
                     "close": 95 + i % 5, "volume": 1000} for i in range(n)]
        monkeypatch.setattr(c.moving_average._market, "daily_closes", fake_closes)
        monkeypatch.setattr(c.moving_average._market, "ltp", fake_ltp)
        monkeypatch.setattr(c.moving_average._market, "quote", fake_quote)
        monkeypatch.setattr(c.moving_average._market, "candles", fake_candles)

        c.candle_calls = candle_calls                      # exposed to tests
        yield client, c, {"u1": {"sd_session": sid1}, "u2": {"sd_session": sid2}}

        async def cleanup():
            await c.db.pool.execute("DELETE FROM users WHERE provider='test'")
            await c.db.pool.execute("DELETE FROM instruments WHERE instrument_key LIKE 'TEST|%'")
            await c.cache.delete(f"session:{sid1}")
            await c.cache.delete(f"session:{sid2}")
        run(cleanup)


def test_auth_gate_and_providers(env):
    client, _, _ = env
    assert client.get("/api/views").status_code == 401
    assert client.get("/api/auth/me").status_code == 401
    assert [p["name"] for p in client.get("/api/auth/providers").json()] == ["upstox"]
    bad = client.get("/api/auth/upstox/callback?code=x&state=forged", follow_redirects=False)
    assert bad.status_code == 422                                   # CSRF state must match
    assert client.get("/").status_code == 200 and "API_BASE" in client.get("/config.js").text


def test_view_lifecycle_and_ranking(env):
    client, _, ck = env
    r = client.post("/api/views/import", json={"index": "nifty50", "name": "My view"}, cookies=ck["u1"])
    assert r.status_code == 200 and r.json()["imported"] == 3 and r.json()["skipped"] == ["MISSING"]
    vid = r.json()["id"]
    assert client.post("/api/views/import", json={"index": "nifty50", "name": "My view"}, cookies=ck["u1"]).status_code == 409

    rows = client.get(f"/api/analysis/moving-average/{vid}", cookies=ck["u1"]).json()["rows"]
    assert [x["symbol"] for x in rows] == ["BBB", "AAA", "CCC"]      # default = index order

    keys = [KEYS["CCC"], KEYS["BBB"], KEYS["AAA"]]
    assert client.put(f"/api/views/{vid}/order", json={"instrument_keys": keys}, cookies=ck["u1"]).status_code == 200
    assert client.put(f"/api/views/{vid}/order", json={"instrument_keys": keys[:2]}, cookies=ck["u1"]).status_code == 422
    rows = client.get(f"/api/analysis/moving-average/{vid}", cookies=ck["u1"]).json()["rows"]
    assert [(x["rank"], x["symbol"]) for x in rows] == [(1, "CCC"), (2, "BBB"), (3, "AAA")]

    assert client.delete(f"/api/views/{vid}/stocks", params={"instrument_key": KEYS["BBB"]}, cookies=ck["u1"]).status_code == 200
    assert client.post(f"/api/views/{vid}/stocks", json={"instrument_key": KEYS["BBB"]}, cookies=ck["u1"]).status_code == 200
    rows = client.get(f"/api/analysis/moving-average/{vid}", cookies=ck["u1"]).json()["rows"]
    assert [x["symbol"] for x in rows] == ["CCC", "AAA", "BBB"]      # re-added stock goes to the bottom

    assert client.patch(f"/api/views/{vid}", json={"name": "Renamed"}, cookies=ck["u1"]).status_code == 200
    assert client.get(f"/api/analysis/moving-average/{vid}", cookies=ck["u2"]).status_code == 404   # not their view
    assert client.delete(f"/api/views/{vid}", cookies=ck["u2"]).status_code == 404
    assert client.delete(f"/api/views/{vid}", cookies=ck["u1"]).status_code == 200


def test_moving_average_table(env):
    client, _, ck = env
    vid = client.post("/api/views/import", json={"index": "nifty50", "name": "MA"}, cookies=ck["u1"]).json()["id"]
    first = client.get(f"/api/analysis/moving-average/{vid}", cookies=ck["u1"]).json()
    assert first["pending"] in (0, 3)
    for _ in range(50):                                              # background compute finishes
        data = client.get(f"/api/analysis/moving-average/{vid}", cookies=ck["u1"]).json()
        if data["pending"] == 0:
            break
        time.sleep(0.1)
    assert data["pending"] == 0
    r = data["rows"][0]
    assert r["status"] == "ok" and r["ma"]["5"] == 20.0              # last five closes are all 20
    assert r["golden"]["short"] == 3 and r["death"]["short"] is None
    assert r["last_cross"] == {"date": "2024-02-11", "type": "golden", "pair": "5/20"}   # bar 42 of 45
    assert r["ma"]["200"] is None                                    # only 45 bars: MA200 unavailable
    assert client.get(f"/api/analysis/moving-average/{vid}/spot", cookies=ck["u1"]).json()[KEYS["BBB"]] == 12.5


K = KEYS["BBB"]


def test_stock_detail_and_candles(env):
    client, _, ck = env
    d = client.get("/api/stocks/detail", params={"instrument_key": K}, cookies=ck["u1"]).json()
    assert d["instrument"]["symbol"] == "BBB"
    assert d["quote"]["ltp"] == 100.0 and d["quote"]["change"] == 1.0 and d["quote"]["change_pct"] == 1.01
    assert d["year"] == {"high": 150, "low": 50}                       # bar 100 high, bar 399 low; older bars fall outside 52 weeks
    assert d["moving_average"]["status"] == "ok" and d["moving_average"]["ma"]["5"] is not None
    assert client.get("/api/stocks/detail", params={"instrument_key": "NOPE"}, cookies=ck["u1"]).status_code == 404
    assert client.get("/api/stocks/detail", params={"instrument_key": K}).status_code == 401
    assert client.get("/api/stocks/candles", params={"instrument_key": K, "interval": "5minute"}, cookies=ck["u1"]).status_code == 422
    assert len(client.get("/api/stocks/candles", params={"instrument_key": K, "interval": "30minute"}, cookies=ck["u1"]).json()) == 20
    assert client.get("/api/stocks/quote", params={"instrument_key": K}, cookies=ck["u1"]).json()["ltp"] == 100.0


def test_candles_page_backwards_and_clamp_range(env):
    client, c, ck = env
    c.candle_calls.clear()
    get = lambda **p: client.get("/api/stocks/candles", params={"instrument_key": K, **p}, cookies=ck["u1"])  # noqa: E731
    assert get(interval="1minute", days=500, to="2025-03-14").status_code == 200
    assert c.candle_calls[-1] == ("1minute", 30, date(2025, 3, 14))     # clamped to Upstox's 1-month limit, end date kept
    assert get(interval="30minute", days=999).status_code == 200 and c.candle_calls[-1] == ("30minute", 90, None)
    assert get(interval="day").status_code == 200 and c.candle_calls[-1] == ("day", 730, None)
    assert get(interval="day", to="not-a-date").status_code == 422


def order(client, ck, **kw):
    body = {"instrument_key": K, "side": "BUY", "quantity": 10, **kw}
    return client.post("/api/orders", json=body, cookies=ck)


def test_paper_orders_and_risk_caps(env):
    client, _, ck = env
    t = client.get("/api/orders/ticket", cookies=ck["u1"]).json()
    assert t["mode"] == "paper" and t["available_margin"] is None
    r = order(client, ck["u1"])
    assert r.status_code == 200 and r.json()["status"] == "FILLED" and float(r.json()["fill_price"]) == 100.0
    assert order(client, ck["u1"], side="SELL", quantity=20).status_code == 400        # only 10 held
    assert order(client, ck["u1"], side="SELL", quantity=5).status_code == 200
    assert order(client, ck["u1"], side="SELL", quantity=20, product="I").status_code == 200   # intraday may short
    assert order(client, ck["u1"], quantity=9999).json()["error"] == "risk_rejected"
    assert order(client, ck["u1"], quantity=501).status_code == 400                    # qty cap 500
    assert order(client, ck["u1"], order_type="LIMIT").status_code == 422              # LIMIT needs a price
    assert order(client, ck["u1"], order_type="LIMIT", price=90, quantity=1).json()["fill_price"] is not None
    hist = client.get("/api/orders", params={"instrument_key": K}, cookies=ck["u1"]).json()
    assert [h["side"] for h in hist][:2] == ["BUY", "SELL"] and len(hist) == 4
    assert client.get("/api/orders", params={"instrument_key": K}, cookies=ck["u2"]).json() == []   # per-user


def test_live_orders_need_confirmation_and_sync_status(env, monkeypatch):
    client, c, ck = env
    monkeypatch.setattr(c.orders._cfg, "mode", "live")
    placed = []

    async def fake_place(token, **kw):
        placed.append(kw)
        return "ORD1"

    async def fake_book(token):
        return [{"order_id": "ORD1", "status": "complete", "average_price": 99.5, "status_message": "done"}]

    async def fake_margin(token):
        return 12345.6
    monkeypatch.setattr(c.orders._api, "place", fake_place)
    monkeypatch.setattr(c.orders._api, "order_book", fake_book)
    monkeypatch.setattr(c.orders._api, "available_margin", fake_margin)

    assert client.get("/api/orders/ticket", cookies=ck["u1"]).json()["available_margin"] == 12345.6
    assert order(client, ck["u1"]).status_code == 400 and not placed                  # no confirm -> nothing sent
    r = order(client, ck["u1"], confirm=True)
    assert r.status_code == 200 and r.json()["status"] == "PLACED" and r.json()["broker_order_id"] == "ORD1"
    assert placed[0]["instrument_key"] == K and placed[0]["side"] == "BUY"
    h = client.get("/api/orders", params={"instrument_key": K}, cookies=ck["u1"]).json()[0]
    assert (h["status"], float(h["fill_price"])) == ("COMPLETE", 99.5)

    from packages.core.errors import BrokerError

    async def boom(token, **kw):
        raise BrokerError("rejected by exchange")
    monkeypatch.setattr(c.orders._api, "place", boom)
    assert order(client, ck["u1"], confirm=True).status_code == 502
    top = client.get("/api/orders", params={"instrument_key": K}, cookies=ck["u1"]).json()[0]
    assert top["status"] == "REJECTED" and top["message"] == "rejected by exchange"
