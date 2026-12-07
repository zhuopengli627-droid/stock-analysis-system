import type { DecisionSignalItem } from './decisionSignals';

export type PortfolioCostMethod = 'fifo' | 'avg';
export type PortfolioSide = 'buy' | 'sell';
export type PortfolioCashDirection = 'in' | 'out';
export type PortfolioCorporateActionType = 'cash_dividend' | 'split_adjustment';

export interface PortfolioAccountItem {
  id: number;
  ownerId?: string | null;
  name: string;
  broker?: string | null;
  market: 'cn' | 'hk' | 'us' | 'jp' | 'kr' | 'tw';
  baseCurrency: string;
  isActive: boolean;
  createdAt?: string | null;
  updatedAt?: string | null;
}

export interface PortfolioAccountListResponse {
  accounts: PortfolioAccountItem[];
}

export interface PortfolioAccountCreateRequest {
  name: string;
  broker?: string;
  market: 'cn' | 'hk' | 'us' | 'jp' | 'kr' | 'tw';
  baseCurrency: string;
  ownerId?: string;
}

export interface PortfolioPositionItem {
  symbol: string;
  market: string;
  currency: string;
  quantity: number;
  avgCost: number;
  totalCost: number;
  lastPrice: number;
  marketValueBase: number;
  unrealizedPnlBase: number;
  unrealizedPnlPct?: number | null;
  valuationCurrency: string;
  priceSource?: 'realtime_quote' | 'history_close' | 'missing' | string;
  priceProvider?: string | null;
  priceDate?: string | null;
  priceStale?: boolean;
  priceAvailable?: boolean;
  dataQuality?: 'ok' | 'partial' | string;
  limitations?: string[];
}

export interface PortfolioPositionAnalysisRequest {
  accountId?: number;
  analysisPhase?: 'auto' | 'premarket' | 'intraday' | 'postmarket';
  force?: boolean;
}

export interface PortfolioDiagnosisEvidenceItem {
  code: string;
  message: string;
  source: string;
}

export interface PortfolioPositionDiagnosisResponse {
  accountId: number;
  accountName: string;
  symbol: string;
  status: 'stable' | 'attention' | 'risk_triggered' | 'data_incomplete';
  validDate: string;
  generationMode: 'deterministic_rules';
  strategyProfile: Record<string, unknown>;
  facts: Record<string, unknown>;
  calculations: Record<string, unknown>;
  thresholds: Record<string, number>;
  supportingEvidence: PortfolioDiagnosisEvidenceItem[];
  opposingEvidence: PortfolioDiagnosisEvidenceItem[];
  riskTriggers: PortfolioDiagnosisEvidenceItem[];
  watchItems: PortfolioDiagnosisEvidenceItem[];
  missingData: string[];
}

export interface PortfolioStrategyProfilePayload {
  buyThesis?: string | null;
  targetHoldingPeriod?: string | null;
  invalidationCondition?: string | null;
  riskBudgetPct?: number | null;
  positionLimitPct?: number | null;
  addConditions?: string | null;
  reduceConditions?: string | null;
}

export interface PortfolioStrategyProfileItem extends PortfolioStrategyProfilePayload {
  id: number;
  accountId: number;
  symbol: string;
  createdAt?: string | null;
  updatedAt?: string | null;
}

export interface PortfolioAccountSnapshot {
  accountId: number;
  accountName: string;
  ownerId?: string | null;
  broker?: string | null;
  market: string;
  baseCurrency: string;
  asOf: string;
  costMethod: PortfolioCostMethod;
  totalCash: number;
  totalMarketValue: number;
  /** Account market value converted into the parent snapshot currency. */
  totalMarketValueAggregate?: number | null;
  totalEquity: number;
  realizedPnl: number;
  unrealizedPnl: number;
  feeTotal: number;
  taxTotal: number;
  fxStale: boolean;
  dataQuality?: 'ok' | 'partial' | string;
  limitations?: string[];
  positions: PortfolioPositionItem[];
}

export interface PortfolioSnapshotResponse {
  asOf: string;
  costMethod: PortfolioCostMethod;
  currency: string;
  accountCount: number;
  totalCash: number;
  totalMarketValue: number;
  totalEquity: number;
  realizedPnl: number;
  unrealizedPnl: number;
  feeTotal: number;
  taxTotal: number;
  fxStale: boolean;
  dataQuality?: 'ok' | 'partial' | string;
  limitations?: string[];
  accounts: PortfolioAccountSnapshot[];
}

export interface PortfolioConcentrationItem {
  symbol: string;
  marketValueBase: number;
  weightPct: number;
  isAlert: boolean;
}

export interface PortfolioSectorConcentrationItem {
  sector: string;
  marketValueBase: number;
  weightPct: number;
  symbolCount: number;
  isAlert: boolean;
}

export interface PortfolioDrawdownBlock {
  seriesPoints: number;
  maxDrawdownPct: number;
  currentDrawdownPct: number;
  alert: boolean;
  fxStale: boolean;
}

export interface PortfolioStopLossItem {
  accountId: number;
  symbol: string;
  avgCost: number;
  lastPrice: number;
  lossPct: number;
  nearThresholdPct: number;
  isTriggered: boolean;
}

export interface PortfolioDecisionSignalRiskItem {
  accountId?: number | null;
  symbol: string;
  market: string;
  signal: Partial<DecisionSignalItem>;
}

export interface PortfolioDecisionSignalRiskBlock {
  available: boolean;
  total: number;
  actions: {
    sell?: number;
    reduce?: number;
    alert?: number;
    [key: string]: number | undefined;
  };
  items: PortfolioDecisionSignalRiskItem[];
}

export interface PortfolioRiskResponse {
  asOf: string;
  accountId?: number | null;
  costMethod: PortfolioCostMethod;
  currency: string;
  thresholds: Record<string, number>;
  concentration: {
    totalMarketValue: number;
    topWeightPct: number;
    alert: boolean;
    topPositions: PortfolioConcentrationItem[];
  };
  sectorConcentration: {
    totalMarketValue: number;
    topWeightPct: number;
    alert: boolean;
    topSectors: PortfolioSectorConcentrationItem[];
    coverage: Record<string, number>;
    errors: string[];
  };
  drawdown: PortfolioDrawdownBlock;
  stopLoss: {
    nearAlert: boolean;
    triggeredCount: number;
    nearCount: number;
    items: PortfolioStopLossItem[];
  };
  decisionSignalRisk?: PortfolioDecisionSignalRiskBlock;
}

export interface PortfolioTradeCreateRequest {
  accountId: number;
  symbol: string;
  tradeDate: string;
  side: PortfolioSide;
  quantity: number;
  price: number;
  fee?: number;
  tax?: number;
  market?: 'cn' | 'hk' | 'us' | 'jp' | 'kr' | 'tw';
  currency?: string;
  tradeUid?: string;
  note?: string;
}

export interface PortfolioCashLedgerCreateRequest {
  accountId: number;
  eventDate: string;
  direction: PortfolioCashDirection;
  amount: number;
  currency?: string;
  note?: string;
}

export interface PortfolioCorporateActionCreateRequest {
  accountId: number;
  symbol: string;
  effectiveDate: string;
  actionType: PortfolioCorporateActionType;
  market?: 'cn' | 'hk' | 'us' | 'jp' | 'kr' | 'tw';
  currency?: string;
  cashDividendPerShare?: number;
  splitRatio?: number;
  note?: string;
}

export interface PortfolioEventCreatedResponse {
  id: number;
}

export interface PortfolioDeleteResponse {
  deleted: number;
}

export interface PortfolioTradeListItem {
  id: number;
  accountId: number;
  tradeUid?: string | null;
  symbol: string;
  market: string;
  currency: string;
  tradeDate: string;
  side: PortfolioSide;
  quantity: number;
  price: number;
  fee: number;
  tax: number;
  note?: string | null;
  createdAt?: string | null;
}

export interface PortfolioTradeListResponse {
  items: PortfolioTradeListItem[];
  total: number;
  page: number;
  pageSize: number;
}

export interface PortfolioTradeJournalPayload {
  accountId: number;
  symbol: string;
  journalDate: string;
  side: PortfolioSide;
  reason: string;
  plannedTrade: boolean;
  emotionState?: string | null;
  chasedPrice: boolean;
  planDeviation?: string | null;
  postReview?: string | null;
}

export interface PortfolioTradeJournalItem extends PortfolioTradeJournalPayload {
  id: number;
  createdAt?: string | null;
  updatedAt?: string | null;
}

export interface PortfolioTradeJournalSummary {
  total: number;
  plannedCount: number;
  unplannedCount: number;
  chasedCount: number;
  sampleSufficient: boolean;
  sampleWarning?: string | null;
  unavailableMetrics: string[];
  performance: PortfolioTradeJournalPerformance;
}

export interface PortfolioTradeJournalPerformanceGroup {
  sampleCount: number;
  winRatePct?: number | null;
  totalRealizedPnl: number;
}

export interface PortfolioTradeJournalPerformance {
  available: boolean;
  dataQuality: string;
  methodology: 'fifo_sell_execution' | string;
  currency?: string | null;
  reason?: string | null;
  realizedTradeCount: number;
  evaluatedTradeCount: number;
  winCount: number;
  lossCount: number;
  breakevenCount: number;
  winRatePct?: number | null;
  averageWin?: number | null;
  averageLoss?: number | null;
  profitLossRatio?: number | null;
  totalRealizedPnl: number;
  matchedJournalCount: number;
  ambiguousJournalCount: number;
  unmatchedJournalCount: number;
  nonRealizedJournalCount: number;
  planned: PortfolioTradeJournalPerformanceGroup;
  unplanned: PortfolioTradeJournalPerformanceGroup;
}

export interface PortfolioTradeJournalListResponse {
  items: PortfolioTradeJournalItem[];
  total: number;
  page: number;
  pageSize: number;
  summary: PortfolioTradeJournalSummary;
}

export interface PortfolioCashLedgerListItem {
  id: number;
  accountId: number;
  eventDate: string;
  direction: PortfolioCashDirection;
  amount: number;
  currency: string;
  note?: string | null;
  createdAt?: string | null;
}

export interface PortfolioCashLedgerListResponse {
  items: PortfolioCashLedgerListItem[];
  total: number;
  page: number;
  pageSize: number;
}

export interface PortfolioCorporateActionListItem {
  id: number;
  accountId: number;
  symbol: string;
  market: string;
  currency: string;
  effectiveDate: string;
  actionType: PortfolioCorporateActionType;
  cashDividendPerShare?: number | null;
  splitRatio?: number | null;
  note?: string | null;
  createdAt?: string | null;
}

export interface PortfolioCorporateActionListResponse {
  items: PortfolioCorporateActionListItem[];
  total: number;
  page: number;
  pageSize: number;
}

export interface PortfolioImportTradeItem {
  tradeDate: string;
  tradeTime?: string | null;
  symbol: string;
  side: PortfolioSide;
  quantity: number;
  price: number;
  fee: number;
  tax: number;
  grossAmount?: number | null;
  commission?: number | null;
  stampDuty?: number | null;
  transferFee?: number | null;
  otherFee?: number | null;
  netCashFlow?: number | null;
  feesComplete?: boolean;
  tradeUid?: string | null;
  dedupHash: string;
  currency?: string | null;
}

export interface PortfolioReviewCreateRequest {
  accountId?: number;
  reviewDate?: string;
  costMethod?: PortfolioCostMethod;
  includeRealtime?: boolean;
}

export interface PortfolioReviewItem {
  id: number;
  accountId?: number | null;
  reviewDate: string;
  version: number;
  costMethod: PortfolioCostMethod;
  generationMode: string;
  dataQuality: string;
  createdAt?: string | null;
  payload?: Record<string, unknown> | null;
  markdown?: string | null;
}

export interface PortfolioReviewListResponse {
  items: PortfolioReviewItem[];
  total: number;
  page: number;
  pageSize: number;
}

export type PortfolioReviewVerificationStatus =
  | 'verified_true'
  | 'verified_false'
  | 'pending'
  | 'insufficient_data'
  | 'not_automatable';

export interface PortfolioReviewVerificationItem {
  id: number;
  reviewId: number;
  asOf: string;
  status: PortfolioReviewVerificationStatus;
  method: string;
  details: Record<string, unknown>;
  createdAt?: string | null;
}

export interface PortfolioReviewVerificationListResponse {
  items: PortfolioReviewVerificationItem[];
}

export interface PortfolioImportParseResponse {
  broker: string;
  headers?: string[];
  fieldMapping?: Record<string, string>;
  missingRequiredFields?: string[];
  recordCount: number;
  skippedCount: number;
  errorCount: number;
  records: PortfolioImportTradeItem[];
  errors: string[];
}

export interface PortfolioImportCommitResponse {
  accountId: number;
  recordCount: number;
  insertedCount: number;
  duplicateCount: number;
  failedCount: number;
  dryRun: boolean;
  batchId?: number | null;
  fileSha256?: string | null;
  batchReused?: boolean;
  errors: string[];
}

export interface PortfolioImportBrokerItem {
  broker: string;
  aliases: string[];
  displayName?: string;
}

export interface PortfolioImportBrokerListResponse {
  brokers: PortfolioImportBrokerItem[];
}

export interface PortfolioFxRefreshResponse {
  asOf: string;
  accountCount: number;
  refreshEnabled?: boolean;
  disabledReason?: string | null;
  pairCount: number;
  updatedCount: number;
  staleCount: number;
  errorCount: number;
}
