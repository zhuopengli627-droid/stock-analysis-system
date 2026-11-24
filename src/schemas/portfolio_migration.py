"""Validation models for reviewable, local-only portfolio migration seeds."""

from __future__ import annotations

from datetime import date, time
from decimal import Decimal
from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class VerificationStatus(str, Enum):
    USER_CONFIRMED = "USER_CONFIRMED"
    HISTORICAL_RECORD = "HISTORICAL_RECORD"
    BROKER_VERIFIED = "BROKER_VERIFIED"
    ESTIMATED = "ESTIMATED"
    CONFLICTED = "CONFLICTED"
    MISSING = "MISSING"


class StrictSeedModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SeedMetadata(StrictSeedModel):
    title: str
    schema_version: Literal["1.0"] = "1.0"
    data_cutoff_date: date
    created_from: list[str] = Field(default_factory=list)
    migration_policy: list[str] = Field(default_factory=list)


class AccountSeed(StrictSeedModel):
    ref: str
    broker_name: str
    market: str
    currency: str
    account_type: Optional[str] = None
    verification_status: VerificationStatus
    missing_fields: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class InstrumentSeed(StrictSeedModel):
    ref: str
    symbol: str
    exchange: str
    name: str
    asset_type: Literal["stock", "etf"]
    currency: str = "CNY"
    status: Literal["active", "inactive", "candidate"] = "active"
    verification_status: VerificationStatus
    notes: list[str] = Field(default_factory=list)


class PositionSnapshotSeed(StrictSeedModel):
    ref: str
    snapshot_date: date
    account_ref: str
    instrument_ref: Optional[str] = None
    candidate_instrument_refs: list[str] = Field(default_factory=list)
    raw_symbol: Optional[str] = None
    raw_name: Optional[str] = None
    quantity: Optional[Decimal] = Field(None, ge=0)
    available_quantity: Optional[Decimal] = Field(None, ge=0)
    broker_cost_price: Optional[Decimal] = Field(None, ge=0)
    broker_cost_amount: Optional[Decimal] = Field(None, ge=0)
    market_price: Optional[Decimal] = Field(None, ge=0)
    market_value: Optional[Decimal] = None
    unrealized_pnl: Optional[Decimal] = None
    source: str
    verification_status: VerificationStatus
    missing_fields: list[str] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class TradeCandidateSeed(StrictSeedModel):
    ref: str
    account_ref: str
    instrument_ref: str
    trade_date: Optional[date] = None
    trade_date_text: Optional[str] = None
    trade_time: Optional[time] = None
    side: Literal["buy", "sell"]
    quantity: Optional[Decimal] = Field(None, gt=0)
    price: Optional[Decimal] = Field(None, gt=0)
    gross_amount: Optional[Decimal] = None
    commission: Optional[Decimal] = Field(None, ge=0)
    stamp_duty: Optional[Decimal] = Field(None, ge=0)
    transfer_fee: Optional[Decimal] = Field(None, ge=0)
    other_fee: Optional[Decimal] = Field(None, ge=0)
    net_cash_flow: Optional[Decimal] = None
    broker_trade_id: Optional[str] = None
    source: str
    verification_status: VerificationStatus
    missing_fields: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def require_some_date_evidence(self) -> "TradeCandidateSeed":
        if self.trade_date is None and not self.trade_date_text:
            raise ValueError("trade_date or trade_date_text is required")
        return self


class JournalSeed(StrictSeedModel):
    ref: str
    account_ref: str
    instrument_ref: str
    journal_date: date
    entry_thesis: Optional[str] = None
    market_context: Optional[str] = None
    invalidation_condition: Optional[str] = None
    actual_action: Optional[str] = None
    emotion_before: Optional[str] = None
    emotion_after: Optional[str] = None
    mistakes: list[str] = Field(default_factory=list)
    lessons: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    source: str
    verification_status: VerificationStatus


class PortfolioMigrationSeed(StrictSeedModel):
    metadata: SeedMetadata
    account: AccountSeed
    instruments: list[InstrumentSeed] = Field(default_factory=list)
    position_snapshots: list[PositionSnapshotSeed] = Field(default_factory=list)
    trade_candidates: list[TradeCandidateSeed] = Field(default_factory=list)
    journals: list[JournalSeed] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_references(self) -> "PortfolioMigrationSeed":
        account_ref = self.account.ref
        instrument_refs = {item.ref for item in self.instruments}
        if len(instrument_refs) != len(self.instruments):
            raise ValueError("instrument refs must be unique")

        records = [*self.position_snapshots, *self.trade_candidates, *self.journals]
        if any(item.account_ref != account_ref for item in records):
            raise ValueError("all records must reference the seed account")

        referenced: set[str] = set()
        for item in self.position_snapshots:
            if item.instrument_ref:
                referenced.add(item.instrument_ref)
            referenced.update(item.candidate_instrument_refs)
        referenced.update(item.instrument_ref for item in self.trade_candidates)
        referenced.update(item.instrument_ref for item in self.journals)
        unknown = sorted(referenced - instrument_refs)
        if unknown:
            raise ValueError(f"unknown instrument refs: {', '.join(unknown)}")
        return self
