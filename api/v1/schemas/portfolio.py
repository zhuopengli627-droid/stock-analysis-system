# -*- coding: utf-8 -*-
"""Portfolio API schemas."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class PortfolioAccountCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    broker: Optional[str] = Field(None, max_length=64)
    market: Literal["cn", "hk", "us", "jp", "kr", "tw"] = "cn"
    base_currency: str = Field("CNY", min_length=3, max_length=8)
    owner_id: Optional[str] = Field(None, max_length=64)


class PortfolioAccountUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=64)
    broker: Optional[str] = Field(None, max_length=64)
    market: Optional[Literal["cn", "hk", "us", "jp", "kr", "tw"]] = None
    base_currency: Optional[str] = Field(None, min_length=3, max_length=8)
    owner_id: Optional[str] = Field(None, max_length=64)
    is_active: Optional[bool] = None


class PortfolioAccountItem(BaseModel):
    id: int
    owner_id: Optional[str] = None
    name: str
    broker: Optional[str] = None
    market: str
    base_currency: str
    is_active: bool
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class PortfolioAccountListResponse(BaseModel):
    accounts: List[PortfolioAccountItem] = Field(default_factory=list)


class PortfolioTradeCreateRequest(BaseModel):
    account_id: int
    symbol: str = Field(..., min_length=1, max_length=16)
    trade_date: date
    side: Literal["buy", "sell"]
    quantity: float = Field(..., gt=0)
    price: float = Field(..., gt=0)
    fee: float = Field(0.0, ge=0)
    tax: float = Field(0.0, ge=0)
    market: Optional[Literal["cn", "hk", "us", "jp", "kr", "tw"]] = None
    currency: Optional[str] = Field(None, min_length=3, max_length=8)
    trade_uid: Optional[str] = Field(None, max_length=128)
    note: Optional[str] = Field(None, max_length=255)


class PortfolioCashLedgerCreateRequest(BaseModel):
    account_id: int
    event_date: date
    direction: Literal["in", "out"]
    amount: float = Field(..., gt=0)
    currency: Optional[str] = Field(None, min_length=3, max_length=8)
    note: Optional[str] = Field(None, max_length=255)


class PortfolioCorporateActionCreateRequest(BaseModel):
    account_id: int
    symbol: str = Field(..., min_length=1, max_length=16)
    effective_date: date
    action_type: Literal["cash_dividend", "split_adjustment"]
    market: Optional[Literal["cn", "hk", "us", "jp", "kr", "tw"]] = None
    currency: Optional[str] = Field(None, min_length=3, max_length=8)
    cash_dividend_per_share: Optional[float] = Field(None, ge=0)
    split_ratio: Optional[float] = Field(None, gt=0)
    note: Optional[str] = Field(None, max_length=255)


class PortfolioEventCreatedResponse(BaseModel):
    id: int


class PortfolioDeleteResponse(BaseModel):
    deleted: int


class PortfolioTradeListItem(BaseModel):
    id: int
    account_id: int
    trade_uid: Optional[str] = None
    symbol: str
    market: str
    currency: str
    trade_date: str
    side: str
    quantity: float
    price: float
    fee: float
    tax: float
    note: Optional[str] = None
    created_at: Optional[str] = None


class PortfolioTradeListResponse(BaseModel):
    items: List[PortfolioTradeListItem] = Field(default_factory=list)
    total: int
    page: int
    page_size: int


class PortfolioTradeJournalCreateRequest(BaseModel):
    account_id: int
    symbol: str = Field(..., min_length=1, max_length=16)
    journal_date: date
    side: Literal["buy", "sell"]
    reason: str = Field(..., min_length=1, max_length=4000)
    planned_trade: bool = True
    emotion_state: Optional[str] = Field(None, max_length=64)
    chased_price: bool = False
    plan_deviation: Optional[str] = Field(None, max_length=2000)
    post_review: Optional[str] = Field(None, max_length=4000)


class PortfolioTradeJournalItem(PortfolioTradeJournalCreateRequest):
    id: int
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class PortfolioTradeJournalPerformanceGroup(BaseModel):
    sample_count: int
    win_rate_pct: Optional[float] = None
    total_realized_pnl: float


class PortfolioTradeJournalPerformance(BaseModel):
    available: bool
    data_quality: str
    methodology: str
    currency: Optional[str] = None
    reason: Optional[str] = None
    realized_trade_count: int
    evaluated_trade_count: int
    win_count: int
    loss_count: int
    breakeven_count: int
    win_rate_pct: Optional[float] = None
    average_win: Optional[float] = None
    average_loss: Optional[float] = None
    profit_loss_ratio: Optional[float] = None
    total_realized_pnl: float
    matched_journal_count: int
    ambiguous_journal_count: int
    unmatched_journal_count: int
    non_realized_journal_count: int
    planned: PortfolioTradeJournalPerformanceGroup
    unplanned: PortfolioTradeJournalPerformanceGroup


class PortfolioTradeJournalSummary(BaseModel):
    total: int
    planned_count: int
    unplanned_count: int
    chased_count: int
    sample_sufficient: bool
    sample_warning: Optional[str] = None
    unavailable_metrics: List[str] = Field(default_factory=list)
    performance: PortfolioTradeJournalPerformance


class PortfolioTradeJournalListResponse(BaseModel):
    items: List[PortfolioTradeJournalItem] = Field(default_factory=list)
    total: int
    page: int
    page_size: int
    summary: PortfolioTradeJournalSummary


class PortfolioCashLedgerListItem(BaseModel):
    id: int
    account_id: int
    event_date: str
    direction: str
    amount: float
    currency: str
    note: Optional[str] = None
    created_at: Optional[str] = None


class PortfolioCashLedgerListResponse(BaseModel):
    items: List[PortfolioCashLedgerListItem] = Field(default_factory=list)
    total: int
    page: int
    page_size: int


class PortfolioCorporateActionListItem(BaseModel):
    id: int
    account_id: int
    symbol: str
    market: str
    currency: str
    effective_date: str
    action_type: str
    cash_dividend_per_share: Optional[float] = None
    split_ratio: Optional[float] = None
    note: Optional[str] = None
    created_at: Optional[str] = None


class PortfolioCorporateActionListResponse(BaseModel):
    items: List[PortfolioCorporateActionListItem] = Field(default_factory=list)
    total: int
    page: int
    page_size: int


class PortfolioPositionItem(BaseModel):
    symbol: str
    market: str
    currency: str
    quantity: float
    avg_cost: float
    total_cost: float
    last_price: float
    market_value_base: float
    unrealized_pnl_base: float
    unrealized_pnl_pct: Optional[float] = None
    valuation_currency: str
    price_source: str = "unknown"
    price_provider: Optional[str] = None
    price_date: Optional[str] = None
    price_stale: bool = False
    price_available: bool = True
    data_quality: str = "ok"
    limitations: List[str] = Field(default_factory=list)


class PortfolioPositionAnalysisRequest(BaseModel):
    account_id: Optional[int] = Field(None, description="Optional account id; required when a symbol is held in multiple accounts")
    analysis_phase: Literal["auto", "premarket", "intraday", "postmarket"] = "auto"
    force: bool = Field(False, description="Force refresh analysis inputs without bypassing duplicate in-flight tasks")


class PortfolioDiagnosisEvidenceItem(BaseModel):
    code: str
    message: str
    source: str


class PortfolioPositionDiagnosisResponse(BaseModel):
    account_id: int
    account_name: str
    symbol: str
    status: Literal["stable", "attention", "risk_triggered", "data_incomplete"]
    valid_date: str
    generation_mode: Literal["deterministic_rules"] = "deterministic_rules"
    strategy_profile: Dict[str, Any] = Field(default_factory=dict)
    facts: Dict[str, Any] = Field(default_factory=dict)
    calculations: Dict[str, Any] = Field(default_factory=dict)
    thresholds: Dict[str, float] = Field(default_factory=dict)
    supporting_evidence: List[PortfolioDiagnosisEvidenceItem] = Field(default_factory=list)
    opposing_evidence: List[PortfolioDiagnosisEvidenceItem] = Field(default_factory=list)
    risk_triggers: List[PortfolioDiagnosisEvidenceItem] = Field(default_factory=list)
    watch_items: List[PortfolioDiagnosisEvidenceItem] = Field(default_factory=list)
    missing_data: List[str] = Field(default_factory=list)


class PortfolioStrategyProfileRequest(BaseModel):
    buy_thesis: Optional[str] = Field(None, max_length=4000)
    target_holding_period: Optional[str] = Field(None, max_length=128)
    invalidation_condition: Optional[str] = Field(None, max_length=2000)
    risk_budget_pct: Optional[float] = Field(None, ge=0, le=100)
    position_limit_pct: Optional[float] = Field(None, ge=0, le=100)
    add_conditions: Optional[str] = Field(None, max_length=2000)
    reduce_conditions: Optional[str] = Field(None, max_length=2000)


class PortfolioStrategyProfileItem(PortfolioStrategyProfileRequest):
    id: int
    account_id: int
    symbol: str
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class PortfolioAccountSnapshot(BaseModel):
    account_id: int
    account_name: str
    owner_id: Optional[str] = None
    broker: Optional[str] = None
    market: str
    base_currency: str
    as_of: str
    cost_method: str
    total_cash: float
    total_market_value: float
    total_market_value_aggregate: Optional[float] = Field(
        None, description="Account market value converted into the parent snapshot currency"
    )
    total_equity: float
    realized_pnl: float
    unrealized_pnl: float
    fee_total: float
    tax_total: float
    fx_stale: bool
    data_quality: str = "ok"
    limitations: List[str] = Field(default_factory=list)
    positions: List[PortfolioPositionItem] = Field(default_factory=list)


class PortfolioSnapshotResponse(BaseModel):
    as_of: str
    cost_method: str
    currency: str
    account_count: int
    total_cash: float
    total_market_value: float
    total_equity: float
    realized_pnl: float
    unrealized_pnl: float
    fee_total: float
    tax_total: float
    fx_stale: bool
    data_quality: str = "ok"
    limitations: List[str] = Field(default_factory=list)
    accounts: List[PortfolioAccountSnapshot] = Field(default_factory=list)


class PortfolioReviewCreateRequest(BaseModel):
    account_id: Optional[int] = None
    review_date: Optional[date] = None
    cost_method: Literal["fifo", "avg"] = "fifo"
    include_realtime: bool = False


class PortfolioReviewItem(BaseModel):
    id: int
    account_id: Optional[int] = None
    review_date: str
    version: int
    cost_method: str
    generation_mode: str
    data_quality: str
    created_at: Optional[str] = None
    payload: Optional[Dict[str, Any]] = None
    markdown: Optional[str] = None


class PortfolioReviewListResponse(BaseModel):
    items: List[PortfolioReviewItem] = Field(default_factory=list)
    total: int
    page: int
    page_size: int


class PortfolioReviewVerificationRequest(BaseModel):
    as_of: Optional[date] = None


class PortfolioReviewVerificationItem(BaseModel):
    id: int
    review_id: int
    as_of: str
    status: Literal[
        "verified_true",
        "verified_false",
        "pending",
        "insufficient_data",
        "not_automatable",
    ]
    method: str
    details: Dict[str, Any] = Field(default_factory=dict)
    created_at: Optional[str] = None


class PortfolioReviewVerificationListResponse(BaseModel):
    items: List[PortfolioReviewVerificationItem] = Field(default_factory=list)


class PortfolioImportTradeItem(BaseModel):
    trade_date: str
    trade_time: Optional[str] = None
    symbol: str
    side: Literal["buy", "sell"]
    quantity: float
    price: float
    fee: float
    tax: float
    gross_amount: Optional[float] = None
    commission: Optional[float] = None
    stamp_duty: Optional[float] = None
    transfer_fee: Optional[float] = None
    other_fee: Optional[float] = None
    net_cash_flow: Optional[float] = None
    fees_complete: bool = False
    trade_uid: Optional[str] = None
    dedup_hash: str
    currency: Optional[str] = None


class PortfolioImportParseResponse(BaseModel):
    broker: str
    headers: List[str] = Field(default_factory=list)
    field_mapping: Dict[str, str] = Field(default_factory=dict)
    missing_required_fields: List[str] = Field(default_factory=list)
    record_count: int
    skipped_count: int
    error_count: int
    records: List[PortfolioImportTradeItem] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)


class PortfolioImportCommitResponse(BaseModel):
    account_id: int
    record_count: int
    inserted_count: int
    duplicate_count: int
    failed_count: int
    dry_run: bool
    batch_id: Optional[int] = None
    file_sha256: Optional[str] = None
    batch_reused: bool = False
    errors: List[str] = Field(default_factory=list)


class PortfolioImportBrokerItem(BaseModel):
    broker: str
    aliases: List[str] = Field(default_factory=list)
    display_name: Optional[str] = None


class PortfolioImportBrokerListResponse(BaseModel):
    brokers: List[PortfolioImportBrokerItem] = Field(default_factory=list)


class PortfolioFxRefreshResponse(BaseModel):
    as_of: str
    account_count: int
    refresh_enabled: bool
    disabled_reason: Optional[str] = None
    pair_count: int
    updated_count: int
    stale_count: int
    error_count: int


class PortfolioDecisionSignalRiskItem(BaseModel):
    account_id: Optional[int] = None
    symbol: str
    market: str
    signal: Dict[str, Any] = Field(default_factory=dict)


class PortfolioDecisionSignalRiskBlock(BaseModel):
    available: bool = True
    total: int = 0
    actions: Dict[str, int] = Field(default_factory=dict)
    items: List[PortfolioDecisionSignalRiskItem] = Field(default_factory=list)


class PortfolioRiskResponse(BaseModel):
    as_of: str
    account_id: Optional[int] = None
    cost_method: str
    currency: str
    thresholds: Dict[str, Any] = Field(default_factory=dict)
    concentration: Dict[str, Any] = Field(default_factory=dict)
    sector_concentration: Dict[str, Any] = Field(default_factory=dict)
    drawdown: Dict[str, Any] = Field(default_factory=dict)
    stop_loss: Dict[str, Any] = Field(default_factory=dict)
    decision_signal_risk: PortfolioDecisionSignalRiskBlock = Field(default_factory=PortfolioDecisionSignalRiskBlock)
