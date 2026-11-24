"""Portfolio evidence schema and migration seed validation tests."""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest

from pydantic import ValidationError
from sqlalchemy import inspect, select

from src.schemas.portfolio_migration import PortfolioMigrationSeed
from src.storage import (
    DatabaseManager,
    DatabaseSchemaMigration,
    PORTFOLIO_EVIDENCE_SCHEMA_VERSION,
)


def _minimal_seed() -> dict:
    return {
        "metadata": {
            "title": "test seed",
            "schema_version": "1.0",
            "data_cutoff_date": "2026-11-23",
        },
        "account": {
            "ref": "account-1",
            "broker_name": "东北证券",
            "market": "cn",
            "currency": "CNY",
            "verification_status": "MISSING",
        },
        "instruments": [
            {
                "ref": "SSE:688347",
                "symbol": "688347",
                "exchange": "SSE",
                "name": "华虹宏力",
                "asset_type": "stock",
                "verification_status": "USER_CONFIRMED",
            }
        ],
        "position_snapshots": [
            {
                "ref": "position-1",
                "snapshot_date": "2026-11-23",
                "account_ref": "account-1",
                "instrument_ref": "SSE:688347",
                "quantity": 800,
                "broker_cost_price": 184.7125,
                "source": "user_note",
                "verification_status": "USER_CONFIRMED",
            }
        ],
        "trade_candidates": [],
        "journals": [],
    }


class TestPortfolioEvidenceSchema(unittest.TestCase):
    def tearDown(self) -> None:
        DatabaseManager.reset_instance()

    def test_fresh_database_creates_additive_evidence_tables(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "portfolio-evidence.db")
            manager = DatabaseManager(db_url=f"sqlite:///{path}")
            try:
                inspector = inspect(manager._engine)

                expected = {
                    "portfolio_account_profiles",
                    "portfolio_instruments",
                    "portfolio_import_batches",
                    "portfolio_import_rows",
                    "portfolio_trade_details",
                    "portfolio_position_snapshot_evidence",
                }
                self.assertTrue(expected.issubset(set(inspector.get_table_names())))

                detail_columns = {
                    column["name"]: column for column in inspector.get_columns("portfolio_trade_details")
                }
                for name in ("commission", "stamp_duty", "transfer_fee", "other_fee"):
                    self.assertTrue(detail_columns[name]["nullable"])

                snapshot_columns = {
                    column["name"]
                    for column in inspector.get_columns("portfolio_position_snapshot_evidence")
                }
                self.assertIn("broker_cost_amount", snapshot_columns)

                with manager.get_session() as session:
                    migration = session.execute(
                        select(DatabaseSchemaMigration).where(
                            DatabaseSchemaMigration.version == PORTFOLIO_EVIDENCE_SCHEMA_VERSION
                        )
                    ).scalar_one_or_none()
                self.assertIsNotNone(migration)
            finally:
                DatabaseManager.reset_instance()

    def test_position_evidence_allows_unknown_quantity(self) -> None:
        seed = _minimal_seed()
        seed["position_snapshots"][0].update(
            quantity=None,
            verification_status="MISSING",
            missing_fields=["quantity"],
        )
        parsed = PortfolioMigrationSeed.model_validate(seed)
        self.assertIsNone(parsed.position_snapshots[0].quantity)

    def test_legacy_trade_survives_additive_schema_upgrade(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "legacy-portfolio.db")
            connection = sqlite3.connect(path)
            try:
                connection.executescript(
                    """
                    CREATE TABLE portfolio_accounts (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        owner_id VARCHAR(64),
                        name VARCHAR(64) NOT NULL,
                        broker VARCHAR(64),
                        market VARCHAR(8) NOT NULL,
                        base_currency VARCHAR(8) NOT NULL,
                        is_active BOOLEAN NOT NULL,
                        created_at DATETIME,
                        updated_at DATETIME
                    );
                    CREATE TABLE portfolio_trades (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        account_id INTEGER NOT NULL,
                        trade_uid VARCHAR(128),
                        symbol VARCHAR(16) NOT NULL,
                        market VARCHAR(8) NOT NULL,
                        currency VARCHAR(8) NOT NULL,
                        trade_date DATE NOT NULL,
                        side VARCHAR(8) NOT NULL,
                        quantity FLOAT NOT NULL,
                        price FLOAT NOT NULL,
                        fee FLOAT,
                        tax FLOAT,
                        note VARCHAR(255),
                        dedup_hash VARCHAR(64),
                        created_at DATETIME
                    );
                    CREATE TABLE portfolio_position_snapshot_evidence (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        snapshot_date DATE NOT NULL,
                        account_id INTEGER NOT NULL,
                        broker_cost_price FLOAT,
                        source VARCHAR(64) NOT NULL,
                        verification_status VARCHAR(24) NOT NULL
                    );
                    INSERT INTO portfolio_accounts
                        (id, name, broker, market, base_currency, is_active)
                    VALUES (1, 'Existing', 'Demo', 'cn', 'CNY', 1);
                    INSERT INTO portfolio_trades
                        (id, account_id, trade_uid, symbol, market, currency,
                         trade_date, side, quantity, price, fee, tax, note)
                    VALUES
                        (1, 1, 'legacy-1', '600519', 'cn', 'CNY',
                         '2026-11-01', 'buy', 10, 100, 5, 0, 'keep-me');
                    """
                )
                connection.commit()
            finally:
                connection.close()

            manager = DatabaseManager(db_url=f"sqlite:///{path}")
            try:
                with manager._engine.connect() as connection:
                    row = connection.exec_driver_sql(
                        "SELECT trade_uid, note FROM portfolio_trades WHERE id = 1"
                    ).one()
                self.assertEqual(tuple(row), ("legacy-1", "keep-me"))
                self.assertIn(
                    "portfolio_position_snapshot_evidence",
                    inspect(manager._engine).get_table_names(),
                )
                snapshot_columns = {
                    column["name"]
                    for column in inspect(manager._engine).get_columns(
                        "portfolio_position_snapshot_evidence"
                    )
                }
                self.assertIn("broker_cost_amount", snapshot_columns)
            finally:
                DatabaseManager.reset_instance()

    def test_unknown_instrument_reference_is_rejected(self) -> None:
        seed = _minimal_seed()
        seed["position_snapshots"][0]["instrument_ref"] = "SSE:000000"
        with self.assertRaisesRegex(ValidationError, "unknown instrument refs"):
            PortfolioMigrationSeed.model_validate(seed)

    def test_trade_without_any_date_evidence_is_rejected(self) -> None:
        seed = _minimal_seed()
        seed["trade_candidates"] = [
            {
                "ref": "trade-1",
                "account_ref": "account-1",
                "instrument_ref": "SSE:688347",
                "side": "buy",
                "quantity": 1,
                "price": 1,
                "source": "user_note",
                "verification_status": "MISSING",
            }
        ]
        with self.assertRaisesRegex(ValidationError, "trade_date or trade_date_text is required"):
            PortfolioMigrationSeed.model_validate(seed)


if __name__ == "__main__":
    unittest.main()
