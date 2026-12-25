import json
import os
from datetime import datetime, timedelta
from pathlib import Path

import pytest

import config
from app.session_manager import SessionManager
from config import PreferenceManager
from core.file_io import write_text_atomic
from database import FlightDatabase
from scraper_v2 import FlightResult


def test_default_max_results_is_1000(tmp_path: Path):
    pref_path = tmp_path / "prefs.json"
    prefs = PreferenceManager(filepath=str(pref_path))
    assert prefs.get_max_results() == 1000


def test_default_alert_auto_check_is_disabled(tmp_path: Path):
    pref_path = tmp_path / "prefs.json"
    prefs = PreferenceManager(filepath=str(pref_path))
    cfg = prefs.get_alert_auto_check()
    assert cfg["enabled"] is False
    assert cfg["interval_min"] == 30


def test_write_text_atomic_keeps_existing_file_when_replace_fails(
    tmp_path: Path, monkeypatch
):
    target = tmp_path / "prefs.json"
    target.write_text("old", encoding="utf-8")

    def _fail_replace(_src, _dst):
        raise OSError("replace failed")

    monkeypatch.setattr("core.file_io.os.replace", _fail_replace)

    with pytest.raises(OSError):
        write_text_atomic(str(target), "new")

    assert target.read_text(encoding="utf-8") == "old"


def test_flight_database_recovers_corrupt_db_file(tmp_path: Path):
    db_path = tmp_path / "flight_data.db"
    db_path.write_text("not sqlite", encoding="utf-8")

    db = FlightDatabase(db_path=str(db_path))
    db.add_price_history("ICN", "NRT", "20260301", 100000, "Recovered")

    backups = list(tmp_path.glob("flight_data.db.*.bak"))
    assert backups
    assert db.get_price_history("ICN", "NRT", days=365)[0].price == 100000


def test_alert_check_summary_reports_active_last_checked_and_error(tmp_path: Path):
    db = FlightDatabase(db_path=str(tmp_path / "flight_data.db"))
    alert_id = db.add_price_alert("ICN", "NRT", "20260301", None, 200000)

    db.update_alert_check(alert_id, None, last_error="boom")
    summary = db.get_alert_check_summary()

    assert summary["active_count"] == 1
    assert summary["last_checked"]
    assert summary["last_error"] == "ICN->NRT: boom"


def test_last_search_cache_limit_matches_result_policy(tmp_path: Path):
    db_path = tmp_path / "flight_data.db"
    db = FlightDatabase(db_path=str(db_path))

    search_params = {
        "origin": "ICN",
        "dest": "NRT",
        "dep": "20260301",
        "ret": "20260305",
        "adults": 1,
        "cabin_class": "ECONOMY",
    }

    results = [
        FlightResult(
            airline=f"TestAir{i}",
            price=100000 + i,
            departure_time="10:00",
            arrival_time="12:00",
        )
        for i in range(2205)
    ]

    db.save_last_search_results(search_params, results)
    _, restored_results, _, _ = db.get_last_search_results()

    assert len(restored_results) == 2000


def test_add_price_history_batch_accepts_flight_results(tmp_path: Path):
    db_path = tmp_path / "flight_data.db"
    db = FlightDatabase(db_path=str(db_path))

    dep_date = "20260301"
    results = [
        FlightResult(
            airline="A", price=210000, departure_time="10:00", arrival_time="12:00"
        ),
        FlightResult(
            airline="B", price=190000, departure_time="11:00", arrival_time="13:00"
        ),
        FlightResult(
            airline="C", price=230000, departure_time="12:00", arrival_time="14:00"
        ),
    ]

    db.add_price_history_batch("ICN", "NRT", dep_date, results)
    history = db.get_price_history("ICN", "NRT", days=365)

    assert history
    assert history[-1].price == 190000
    assert history[-1].airline == "B"


def test_last_search_metadata_fields_are_persisted(tmp_path: Path):
    db_path = tmp_path / "flight_data.db"
    db = FlightDatabase(db_path=str(db_path))

    search_params = {
        "origin": "ICN",
        "dest": "NRT",
        "dep": "20260301",
        "ret": "20260305",
        "adults": 1,
        "cabin_class": "BUSINESS",
    }
    results = [
        FlightResult(
            airline="MetaAir",
            price=222000,
            departure_time="10:00",
            arrival_time="12:00",
            benefit_price=210000,
            benefit_label="삼성카드 5% 할인 적용 시",
            confidence=0.88,
            extraction_source="international_primary",
        )
    ]
    db.save_last_search_results(search_params, results)
    restored_params, restored, _, _ = db.get_last_search_results()

    assert len(restored) == 1
    assert restored[0].confidence == 0.88
    assert restored[0].extraction_source == "international_primary"
    assert restored[0].benefit_price == 210000
    assert restored[0].benefit_label == "삼성카드 5% 할인 적용 시"
    assert restored_params["is_domestic"] is False


def test_last_search_metadata_persists_sel_domestic_route(tmp_path: Path):
    db = FlightDatabase(db_path=str(tmp_path / "flight_data.db"))
    search_params = {
        "origin": "SEL",
        "dest": "CJU",
        "dep": "20260301",
        "ret": "20260305",
        "adults": 2,
        "cabin_class": "ECONOMY",
        "is_domestic": True,
    }
    db.save_last_search_results(
        search_params,
        [
            FlightResult(
                airline="Domestic",
                price=111000,
                departure_time="10:00",
                arrival_time="11:00",
            )
        ],
    )

    restored_params, _, _, _ = db.get_last_search_results()

    assert restored_params["origin"] == "SEL"
    assert restored_params["dest"] == "CJU"
    assert restored_params["is_domestic"] is True


def test_last_search_snapshot_round_trips_extended_fields(tmp_path: Path):
    db = FlightDatabase(db_path=str(tmp_path / "flight_data.db"))
    search_params = {
        "origin": "ICN",
        "dest": "NRT",
        "dep": "20260301",
        "ret": "20260305",
        "adults": 2,
        "child": 1,
        "infant": 1,
        "cabin_class": "ECONOMY",
    }
    flight = FlightResult(
        airline="FullAir",
        price=320000,
        currency="KRW",
        departure_time="10:00",
        arrival_time="13:30",
        duration="2시간 30분",
        stops=0,
        flight_number="TW101",
        source="Interpark",
        return_departure_time="18:00",
        return_arrival_time="21:30",
        return_duration="2시간 30분",
        return_stops=0,
        is_round_trip=True,
        outbound_price=160000,
        return_price=160000,
        return_airline="FullAir",
        benefit_price=300000,
        benefit_label="카드 할인 적용 시",
        departure_airport="ICN T1",
        arrival_airport="NRT T2",
        return_departure_airport="NRT T2",
        return_arrival_airport="ICN T1",
        baggage="15kg 포함",
        return_baggage="15kg 포함",
        seat_availability=5,
        arrival_day_offset=1,
        return_arrival_day_offset=0,
        recommendation_tag="특가",
        confidence=0.92,
        extraction_source="international_primary",
    )

    db.save_last_search_results(search_params, [flight])
    restored_params, restored, _, _ = db.get_last_search_results()

    assert len(restored) == 1
    assert restored[0].to_dict() == flight.to_dict()
    assert restored_params["child"] == 1
    assert restored_params["infant"] == 1
    assert restored_params["adults"] == 2


def test_close_all_connections_allows_db_file_removal(tmp_path: Path):
    db_path = tmp_path / "flight_data.db"
    db = FlightDatabase(db_path=str(db_path))
    db.get_stats()
    db.close_all_connections()
    os.remove(db_path)
    assert not db_path.exists()


def test_close_only_closes_matching_db_path(tmp_path: Path):
    db1_path = tmp_path / "one.db"
    db2_path = tmp_path / "two.db"
    db1 = FlightDatabase(db_path=str(db1_path))
    db2 = FlightDatabase(db_path=str(db2_path))

    db1.get_stats()
    db2.get_stats()
    db1.close()

    assert db2.get_stats()["favorites"] == 0
    os.remove(db1_path)
    assert not db1_path.exists()
    assert db2_path.exists()


def test_favorite_dedup_distinguishes_different_return_legs(tmp_path: Path):
    db = FlightDatabase(db_path=str(tmp_path / "flight_data.db"))

    base = {
        "airline": "TestAir",
        "price": 250000,
        "origin": "ICN",
        "destination": "NRT",
        "departure_date": "20260320",
        "return_date": "20260324",
        "departure_time": "09:00",
        "arrival_time": "11:00",
        "stops": 0,
        "return_airline": "TestAir",
        "return_departure_time": "15:00",
        "return_arrival_time": "17:00",
        "return_stops": 0,
        "is_round_trip": True,
        "outbound_price": 120000,
        "return_price": 130000,
    }
    variant = dict(base)
    variant["return_departure_time"] = "19:00"
    variant["return_arrival_time"] = "21:00"

    assert db.is_favorite_by_entry(base) is False
    db.add_favorite(base, {"origin": "ICN"})
    assert db.is_favorite_by_entry(base) is True
    assert db.is_favorite_by_entry(variant) is False

    db.add_favorite(variant, {"origin": "ICN"})
    favorites = db.get_favorites()
    assert len(favorites) == 2


def test_legacy_favorites_table_gets_dedup_key_before_index(tmp_path: Path):
    import sqlite3

    db_path = tmp_path / "legacy_favorites.db"
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE favorites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                airline TEXT NOT NULL,
                price INTEGER NOT NULL,
                origin TEXT NOT NULL,
                destination TEXT NOT NULL,
                departure_date TEXT NOT NULL,
                return_date TEXT,
                departure_time TEXT,
                arrival_time TEXT,
                stops INTEGER DEFAULT 0,
                note TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                search_params TEXT DEFAULT '{}'
            )
            """
        )
        conn.execute(
            """
            INSERT INTO favorites (
                airline, price, origin, destination, departure_date, return_date,
                departure_time, arrival_time, stops, note, created_at, search_params
            )
            VALUES ('LegacyAir', 123000, 'ICN', 'NRT', '20260301', NULL,
                    '10:00', '12:00', 0, '', '2026-01-01 00:00:00', '{}')
            """
        )

    db = FlightDatabase(db_path=str(db_path))
    favorites = db.get_favorites()
    db.close()

    assert len(favorites) == 1
    assert favorites[0].dedup_key

    with sqlite3.connect(db_path) as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(favorites)")}
        indexes = {row[1] for row in conn.execute("PRAGMA index_list(favorites)")}

    assert "dedup_key" in columns
    assert "idx_fav_dedup_key" in indexes


def test_cleanup_old_data_removes_stale_telemetry_rows(tmp_path: Path):
    db = FlightDatabase(db_path=str(tmp_path / "flight_data.db"))

    old_time = (datetime.now() - timedelta(days=45)).strftime("%Y-%m-%d %H:%M:%S")
    recent_time = (datetime.now() - timedelta(days=5)).strftime("%Y-%m-%d %H:%M:%S")

    with db._get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO telemetry_events
            (event_time, event_type, success, error_code, route, manual_mode,
             selector_name, extraction_source, confidence, duration_ms, result_count, details_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (old_time, "old_event", 1, "", "", 0, "", "", 0.0, None, None, "{}"),
        )
        cur.execute(
            """
            INSERT INTO telemetry_events
            (event_time, event_type, success, error_code, route, manual_mode,
             selector_name, extraction_source, confidence, duration_ms, result_count, details_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (recent_time, "recent_event", 1, "", "", 0, "", "", 0.0, None, None, "{}"),
        )
        conn.commit()

    db.cleanup_old_data(days=90, telemetry_days=30)

    with db._get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT COUNT(*) FROM telemetry_events WHERE event_type = 'old_event'"
        )
        old_count = cur.fetchone()[0]
        cur.execute(
            "SELECT COUNT(*) FROM telemetry_events WHERE event_type = 'recent_event'"
        )
        recent_count = cur.fetchone()[0]

    assert old_count == 0
    assert recent_count == 1


def test_telemetry_jsonl_rolls_with_size_cap(tmp_path: Path):
    db = FlightDatabase(db_path=str(tmp_path / "flight_data.db"))
    db.telemetry_log_path = str(tmp_path / "flightbot_events.jsonl")
    db.telemetry_jsonl_max_bytes = 120
    db.telemetry_jsonl_max_files = 5

    for _ in range(20):
        db.log_telemetry_event(
            event_type="size_test",
            success=True,
            details={"blob": "x" * 200},
        )

    rolled_files = sorted(p.name for p in tmp_path.glob("flightbot_events.jsonl*"))
    assert "flightbot_events.jsonl" in rolled_files
    assert any(name.endswith(".1") for name in rolled_files)
    assert len(rolled_files) <= 5
    assert "flightbot_events.jsonl.5" not in rolled_files


def test_import_settings_trims_search_history_to_20(tmp_path: Path):
    pref_path = tmp_path / "prefs.json"
    import_path = tmp_path / "import.json"

    prefs = PreferenceManager(filepath=str(pref_path))
    big_history = [
        {
            "origin": "ICN",
            "dest": "NRT",
            "dep": f"202603{(i % 28) + 1:02d}",
            "timestamp": f"2026-03-{(i % 28) + 1:02d} 10:00",
        }
        for i in range(35)
    ]
    import_payload = {"search_history": big_history}
    import_path.write_text(
        json.dumps(import_payload, ensure_ascii=False), encoding="utf-8"
    )

    ok = prefs.import_settings(str(import_path))

    assert ok is True
    assert len(prefs.get_history()) == 20


def test_advanced_search_history_trims_to_20(tmp_path: Path):
    pref_path = tmp_path / "prefs.json"
    prefs = PreferenceManager(filepath=str(pref_path))

    for i in range(25):
        prefs.add_advanced_history(
            {
                "type": "date_range",
                "timestamp": f"2026-03-{(i % 28) + 1:02d} 10:00",
                "title": "날짜 범위",
                "params": {
                    "origin": "ICN",
                    "dest": "NRT",
                    "dep": f"202603{(i % 28) + 1:02d}",
                    "adults": 1,
                    "cabin_class": "ECONOMY",
                },
                "summary": [
                    {
                        "date": f"202603{(i % 28) + 1:02d}",
                        "min_price": 100000 + i,
                        "airline": "A",
                        "result_count": 1,
                    }
                ],
            }
        )

    history = prefs.get_advanced_history()
    assert len(history) == 20
    assert history[0]["summary"][0]["min_price"] == 100024


def test_preference_manager_normalizes_legacy_search_payloads(tmp_path: Path):
    pref_path = tmp_path / "prefs.json"
    pref_path.write_text(
        json.dumps(
            {
                "custom_presets": {"abc": "커스텀"},
                "last_search": {
                    "origin": "SEL (서울(도시))",
                    "dest": "CJU (제주)",
                    "dep": "2026-03-01",
                    "ret": "2026-03-05",
                    "adults": "2",
                    "cabin_class": "business",
                },
                "saved_profiles": {
                    "legacy": {
                        "origin": "SEL (서울(도시))",
                        "dest": "CJU (제주)",
                        "dep": "2026-03-01",
                        "ret": "2026-03-05",
                    }
                },
                "search_history": [
                    {
                        "origin": "SEL (서울(도시))",
                        "dest": "CJU (제주)",
                        "dep": "2026-03-01",
                        "ret": "2026-03-05",
                        "timestamp": "2026-03-01 10:00",
                    }
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    prefs = PreferenceManager(filepath=str(pref_path))
    last_search = prefs.get_last_search()
    profile = prefs.get_profile("legacy")
    history = prefs.get_history()

    assert prefs.preferences["schema_version"] == config.SEARCH_PARAMS_SCHEMA_VERSION
    assert last_search["origin"] == "SEL"
    assert last_search["dest"] == "CJU"
    assert last_search["dep"] == "20260301"
    assert last_search["cabin_class"] == "BUSINESS"
    assert last_search["adults"] == 2
    assert last_search["is_domestic"] is True
    assert profile["origin"] == "SEL"
    assert history[0]["origin"] == "SEL"


def test_session_manager_load_normalizes_legacy_session_payload(tmp_path: Path):
    session_path = tmp_path / "legacy_session.json"
    session_path.write_text(
        json.dumps(
            {
                "saved_at": "2026-03-19T12:00:00",
                "search_params": {
                    "origin": "SEL (서울(도시))",
                    "dest": "CJU (제주)",
                    "dep": "2026-03-01",
                    "ret": "2026-03-05",
                    "adults": "2",
                },
                "results": [
                    {
                        "airline": "Legacy",
                        "price": 123000,
                        "departure_time": "10:00",
                        "arrival_time": "11:00",
                    }
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    params, results, saved_at = SessionManager.load_session(str(session_path))

    assert params["origin"] == "SEL"
    assert params["dest"] == "CJU"
    assert params["dep"] == "20260301"
    assert params["is_domestic"] is True
    assert params["adults"] == 2
    assert saved_at == "2026-03-19T12:00:00"
    assert len(results) == 1


def test_session_manager_round_trips_benefit_fields(tmp_path: Path):
    session_path = tmp_path / "benefit_session.json"
    search_params = {
        "origin": "GMP",
        "dest": "CJU",
        "dep": "20260415",
        "is_domestic": True,
    }
    results = [
        FlightResult(
            airline="제주항공",
            price=39900,
            benefit_price=38930,
            benefit_label="삼성카드 2.5% 캐시백 적용 시",
            departure_time="06:15",
            arrival_time="07:30",
        )
    ]

    assert (
        SessionManager.save_session(str(session_path), search_params, results) is True
    )

    restored_params, restored_results, _ = SessionManager.load_session(
        str(session_path)
    )

    assert restored_params["origin"] == "GMP"
    assert len(restored_results) == 1
    assert restored_results[0].benefit_price == 38930
    assert restored_results[0].benefit_label == "삼성카드 2.5% 캐시백 적용 시"


def test_add_price_alert_persists_adults_and_default_error(tmp_path: Path):
    db = FlightDatabase(db_path=str(tmp_path / "flight_data.db"))

    db.add_price_alert("ICN", "NRT", "20260320", None, 250000, "BUSINESS", adults=3)
    alerts = db.get_all_alerts()

    assert len(alerts) == 1
    assert alerts[0].adults == 3
    assert alerts[0].child == 0
    assert alerts[0].infant == 0
    assert alerts[0].last_error == ""


def test_add_price_alert_persists_child_and_infant(tmp_path: Path):
    db = FlightDatabase(db_path=str(tmp_path / "flight_data.db"))

    db.add_price_alert(
        "ICN", "NRT", "20260320", None, 250000, "ECONOMY", adults=2, child=1, infant=1
    )
    alerts = db.get_all_alerts()

    assert len(alerts) == 1
    assert alerts[0].adults == 2
    assert alerts[0].child == 1
    assert alerts[0].infant == 1
    active = db.get_active_alerts()
    assert len(active) == 1
    assert (active[0].child, active[0].infant) == (1, 1)


def test_legacy_alert_db_migrates_child_and_infant_columns(tmp_path: Path):
    import sqlite3

    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("""
            CREATE TABLE price_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                origin TEXT NOT NULL,
                destination TEXT NOT NULL,
                departure_date TEXT NOT NULL,
                return_date TEXT,
                target_price INTEGER NOT NULL,
                cabin_class TEXT DEFAULT 'ECONOMY',
                adults INTEGER DEFAULT 1,
                is_active INTEGER DEFAULT 1,
                last_checked TEXT,
                last_price INTEGER,
                last_error TEXT DEFAULT '',
                triggered INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute(
            """INSERT INTO price_alerts
            (origin, destination, departure_date, target_price, created_at)
            VALUES ('ICN', 'NRT', '20260320', 250000, '2026-01-01 00:00:00')"""
        )
        conn.commit()
    finally:
        conn.close()

    db = FlightDatabase(db_path=str(db_path))
    alerts = db.get_all_alerts()

    assert len(alerts) == 1
    assert alerts[0].child == 0
    assert alerts[0].infant == 0
    FlightDatabase.close_all_connections()


def test_passenger_validation_error_covers_infant_and_total_rules():
    from core.search_params import passenger_validation_error

    assert passenger_validation_error(2, 1, 1) is None
    assert passenger_validation_error(1, 0, 0) is None
    infant_error = passenger_validation_error(1, 0, 2)
    assert infant_error is not None and "유아" in infant_error
    total_error = passenger_validation_error(9, 1, 0)
    assert total_error is not None and "9명" in total_error
