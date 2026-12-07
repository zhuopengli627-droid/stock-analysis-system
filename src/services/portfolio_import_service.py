# -*- coding: utf-8 -*-
"""Portfolio CSV import service with extensible parser registry."""

from __future__ import annotations

import hashlib
import io
import json
import logging
from dataclasses import dataclass
from datetime import date, time
from pathlib import Path, PurePath
from typing import Any, Dict, List, Optional, Tuple
from zipfile import BadZipFile

import pandas as pd
from openpyxl.utils.exceptions import InvalidFileException

from data_provider.base import canonical_stock_code
from src.config import get_config
from src.repositories.portfolio_repo import PortfolioRepository
from src.services.portfolio_service import (
    PortfolioBusyError,
    PortfolioConflictError,
    PortfolioOversellError,
    PortfolioService,
)

logger = logging.getLogger(__name__)

REQUIRED_MAPPING_FIELDS: Tuple[str, ...] = (
    "trade_date",
    "symbol",
    "side",
    "quantity",
    "price",
)
OPTIONAL_MAPPING_FIELDS: Tuple[str, ...] = (
    "trade_time",
    "trade_uid",
    "currency",
    "commission",
    "stamp_duty",
    "transfer_fee",
    "other_fee",
    "net_cash_flow",
)
ALLOWED_MAPPING_FIELDS = frozenset((*REQUIRED_MAPPING_FIELDS, *OPTIONAL_MAPPING_FIELDS))


@dataclass(frozen=True)
class CsvParserSpec:
    """CSV parser specification for one broker."""

    broker: str
    aliases: Tuple[str, ...]
    display_name: str
    column_hints: Dict[str, Tuple[str, ...]]


DEFAULT_PARSER_SPECS: Tuple[CsvParserSpec, ...] = (
    CsvParserSpec(
        broker="northeast",
        aliases=("dongbei", "dbsec", "东北证券"),
        display_name="东北证券",
        column_hints={
            "trade_date": ("成交日期", "发生日期", "交易日期", "日期"),
            "trade_time": ("成交时间", "发生时间", "时间"),
            "symbol": ("证券代码", "股票代码", "证券编号", "代码"),
            "side": ("买卖标志", "买卖方向", "业务名称", "交易类别", "操作"),
            "quantity": ("成交数量", "成交股数", "发生数量", "数量"),
            "price": ("成交价格", "成交均价", "成交价", "均价", "价格"),
            "trade_uid": ("成交编号", "成交序号", "合同编号", "委托编号", "流水号"),
            "currency": ("币种", "货币"),
            "commission": ("佣金", "手续费"),
            "stamp_duty": ("印花税", "税费"),
            "transfer_fee": ("过户费",),
            "other_fee": ("其他费用", "其他费", "规费", "经手费"),
            "net_cash_flow": ("发生金额", "清算金额", "资金发生数", "净发生金额"),
        },
    ),
    CsvParserSpec(
        broker="huatai",
        aliases=(),
        display_name="华泰",
        column_hints={
            "trade_date": ("成交日期", "成交时间", "发生日期", "日期"),
            "symbol": ("证券代码", "股票代码", "代码"),
            "side": ("买卖标志", "买卖方向", "操作"),
            "quantity": ("成交数量", "数量", "成交股数"),
            "price": ("成交均价", "成交价格", "价格", "成交价", "均价"),
            "trade_uid": ("成交编号", "成交序号", "流水号"),
        },
    ),
    CsvParserSpec(
        broker="citic",
        aliases=("zhongxin",),
        display_name="中信",
        column_hints={
            "trade_date": ("发生日期", "成交日期", "日期"),
            "symbol": ("证券代码", "股票代码", "代码"),
            "side": ("买卖方向", "买卖标志", "业务名称"),
            "quantity": ("成交数量", "数量", "成交股数"),
            "price": ("成交价格", "成交均价", "价格", "成交价"),
            "trade_uid": ("合同编号", "成交编号", "委托编号"),
        },
    ),
    CsvParserSpec(
        broker="cmb",
        aliases=("zhaoshang", "cmbchina"),
        display_name="招商",
        column_hints={
            "trade_date": ("日期", "成交日期", "发生日期"),
            "symbol": ("证券代码", "股票代码", "代码"),
            "side": ("交易方向", "买卖方向", "买卖标志"),
            "quantity": ("成交股数", "成交数量", "数量"),
            "price": ("成交价", "成交价格", "成交均价", "均价"),
            "trade_uid": ("流水号", "成交编号", "成交序号"),
        },
    ),
)


class PortfolioImportService:
    """Parse broker CSV and commit normalized trade records with dedup."""
    _shared_parser_registry: Dict[str, CsvParserSpec] = {}
    _shared_broker_alias_map: Dict[str, str] = {}
    _shared_registry_initialized: bool = False

    def __init__(
        self,
        *,
        portfolio_service: Optional[PortfolioService] = None,
        repo: Optional[PortfolioRepository] = None,
    ):
        self.portfolio_service = portfolio_service or PortfolioService()
        self.repo = repo or PortfolioRepository()
        self._parser_registry = self.__class__._shared_parser_registry
        self._broker_alias_map = self.__class__._shared_broker_alias_map
        if not self.__class__._shared_registry_initialized:
            self._init_default_parsers()
            self.__class__._shared_registry_initialized = True

    def _init_default_parsers(self) -> None:
        for spec in DEFAULT_PARSER_SPECS:
            self.register_parser(spec)

    def register_parser(self, spec: CsvParserSpec) -> None:
        """Register or replace one broker parser spec."""
        broker = (spec.broker or "").strip().lower()
        if not broker:
            raise ValueError("broker is required")
        new_aliases = tuple(sorted({alias.strip().lower() for alias in spec.aliases if alias}))
        for alias in new_aliases:
            if alias == broker:
                raise ValueError(f"alias '{alias}' cannot be the same as broker id")
            existing_target = self._broker_alias_map.get(alias)
            if existing_target and existing_target != broker:
                raise ValueError(
                    f"alias '{alias}' already registered by broker '{existing_target}'"
                )
        for alias, target in list(self._broker_alias_map.items()):
            if target == broker and alias not in new_aliases:
                self._broker_alias_map.pop(alias, None)
        self._parser_registry[broker] = CsvParserSpec(
            broker=broker,
            aliases=new_aliases,
            display_name=spec.display_name or broker,
            column_hints=dict(spec.column_hints or {}),
        )
        for alias in self._parser_registry[broker].aliases:
            self._broker_alias_map[alias] = broker

    def list_supported_brokers(self) -> List[Dict[str, Any]]:
        """List canonical broker ids and aliases for frontend selector."""
        items: List[Dict[str, Any]] = []
        for broker in sorted(self._parser_registry.keys()):
            aliases = sorted(alias for alias, target in self._broker_alias_map.items() if target == broker)
            items.append(
                {
                    "broker": broker,
                    "aliases": aliases,
                    "display_name": self._parser_registry[broker].display_name,
                }
            )
        return items

    def parse_trade_csv(
        self,
        *,
        broker: str,
        content: bytes,
    ) -> Dict[str, Any]:
        return self.parse_trade_file(broker=broker, content=content, filename="trades.csv")

    def parse_trade_file(
        self,
        *,
        broker: str,
        content: bytes,
        filename: str,
        column_mapping: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        broker_norm = self._normalize_broker(broker)
        parser_spec = self._parser_registry[broker_norm]
        suffix = PurePath(filename).suffix.lower()
        if suffix == ".xlsx":
            df = self._read_excel(content)
        elif suffix in ("", ".csv"):
            df = self._read_csv(content)
        else:
            raise ValueError("Trade import supports CSV and XLSX files")

        df.columns = [str(column).strip() for column in df.columns]
        headers = list(df.columns)
        suggested_mapping = self._suggest_column_mapping(headers=headers, parser_spec=parser_spec)
        manual_mapping = self._validate_column_mapping(column_mapping or {}, headers=headers)
        effective_mapping = {**suggested_mapping, **manual_mapping}
        missing_required_fields = [
            field for field in REQUIRED_MAPPING_FIELDS if not effective_mapping.get(field)
        ]

        records: List[Dict[str, Any]] = []
        skipped = 0
        errors: List[str] = []
        audit_rows: List[Dict[str, Any]] = []

        if missing_required_fields:
            message = "Missing required field mappings: " + ", ".join(missing_required_fields)
            return {
                "broker": broker_norm,
                "headers": headers,
                "field_mapping": effective_mapping,
                "missing_required_fields": missing_required_fields,
                "record_count": 0,
                "skipped_count": len(df.index),
                "error_count": 1,
                "records": [],
                "errors": [message],
                "_audit_rows": [
                    self._build_audit_row(
                        row_number=int(idx) + 2,
                        row=row,
                        normalized=None,
                        validation_errors=[message],
                    )
                    for idx, row in df.iterrows()
                ],
            }

        for idx, row in df.iterrows():
            row_number = int(idx) + 2
            normalized = self._normalize_trade_row(
                row=row,
                parser_spec=parser_spec,
                field_mapping=effective_mapping,
            )
            if normalized is None:
                skipped += 1
                audit_rows.append(
                    self._build_audit_row(
                        row_number=row_number,
                        row=row,
                        normalized=None,
                        validation_errors=["Row does not contain a complete valid trade"],
                    )
                )
                continue
            try:
                # Keep a stable line-level marker so repeated imports of the same
                # file remain idempotent, while identical split fills on separate
                # CSV lines do not collapse into one dedup key.
                normalized["_source_line_number"] = row_number
                normalized["dedup_hash"] = self._build_dedup_hash(normalized)
                records.append(normalized)
                audit_rows.append(
                    self._build_audit_row(
                        row_number=row_number,
                        row=row,
                        normalized=normalized,
                        validation_errors=[],
                    )
                )
            except Exception as exc:  # pragma: no cover - defensive path
                skipped += 1
                errors.append(f"row={idx + 1}: {exc}")
                audit_rows.append(
                    self._build_audit_row(
                        row_number=row_number,
                        row=row,
                        normalized=None,
                        validation_errors=[str(exc)],
                    )
                )

        return {
            "broker": broker_norm,
            "headers": headers,
            "field_mapping": effective_mapping,
            "missing_required_fields": missing_required_fields,
            "record_count": len(records),
            "skipped_count": skipped,
            "error_count": len(errors),
            "records": records,
            "errors": errors[:20],
            "_audit_rows": audit_rows,
        }

    def commit_trade_file(
        self,
        *,
        account_id: int,
        broker: str,
        content: bytes,
        filename: str,
        column_mapping: Optional[Dict[str, str]] = None,
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        parsed = self.parse_trade_file(
            broker=broker,
            content=content,
            filename=filename,
            column_mapping=column_mapping,
        )
        missing = list(parsed.get("missing_required_fields") or [])
        if missing:
            raise ValueError("Missing required field mappings: " + ", ".join(missing))

        if dry_run:
            result = self.commit_trade_records(
                account_id=account_id,
                broker=parsed["broker"],
                records=list(parsed.get("records") or []),
                dry_run=True,
            )
            return {
                **result,
                "batch_id": None,
                "file_sha256": hashlib.sha256(content).hexdigest(),
                "batch_reused": False,
            }

        file_sha256 = hashlib.sha256(content).hexdigest()
        storage_path = self._persist_import_file(
            broker=parsed["broker"],
            file_sha256=file_sha256,
            filename=filename,
            content=content,
        )
        batch, batch_created = self.repo.get_or_create_import_batch(
            account_id=account_id,
            broker=parsed["broker"],
            import_type="trade",
            original_filename=self._safe_filename(filename),
            file_sha256=file_sha256,
            storage_path=str(storage_path),
            source="user_uploaded_broker_file",
            mapping_json=json.dumps(parsed.get("field_mapping") or {}, ensure_ascii=False, sort_keys=True),
        )

        audit_rows = list(parsed.get("_audit_rows") or [])
        created_rows = self.repo.add_import_rows(batch_id=int(batch.id), rows=audit_rows) if batch_created else []
        persisted_rows = created_rows or self.repo.list_import_rows(int(batch.id))
        import_row_ids = {int(row.row_number): int(row.id) for row in persisted_rows}

        records = []
        for item in parsed.get("records") or []:
            record = dict(item)
            line_number = int(record.get("_source_line_number") or 0)
            record["_import_batch_id"] = int(batch.id)
            record["_import_row_id"] = import_row_ids.get(line_number)
            records.append(record)

        result = self.commit_trade_records(
            account_id=account_id,
            broker=parsed["broker"],
            records=records,
            dry_run=False,
        )
        batch_status = "completed"
        if parsed["record_count"] == 0 and parsed["skipped_count"]:
            batch_status = "failed"
        elif result["failed_count"] or parsed["error_count"]:
            batch_status = "partial" if result["inserted_count"] or result["duplicate_count"] else "failed"
        summary = {
            key: result[key]
            for key in ("record_count", "inserted_count", "duplicate_count", "failed_count", "errors")
        }
        summary.update(
            parse_skipped_count=parsed["skipped_count"],
            parse_error_count=parsed["error_count"],
            parse_errors=parsed["errors"],
        )
        self.repo.update_import_batch_status(
            batch_id=int(batch.id),
            status=batch_status,
            validation_summary_json=json.dumps(summary, ensure_ascii=False, sort_keys=True),
        )
        return {
            **result,
            "batch_id": int(batch.id),
            "file_sha256": file_sha256,
            "batch_reused": not batch_created,
        }

    def commit_trade_records(
        self,
        *,
        account_id: int,
        broker: str,
        records: List[Dict[str, Any]],
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        broker_norm = self._normalize_broker(broker)

        inserted_count = 0
        duplicate_count = 0
        failed_count = 0
        errors: List[str] = []
        seen_trade_uids: set[str] = set()
        seen_dedup_hashes: set[str] = set()

        for i, record in enumerate(records):
            try:
                trade_uid = (record.get("trade_uid") or "").strip() or None
                dedup_hash = (record.get("dedup_hash") or "").strip()
                if not dedup_hash:
                    dedup_hash = self._build_dedup_hash(record)

                if trade_uid and self.repo.has_trade_uid(account_id, trade_uid):
                    duplicate_count += 1
                    continue
                dedup_hash_to_use: Optional[str] = dedup_hash or None
                if dedup_hash_to_use and self.repo.has_trade_dedup_hash(account_id, dedup_hash_to_use):
                    duplicate_count += 1
                    continue

                if dry_run:
                    if trade_uid and trade_uid in seen_trade_uids:
                        duplicate_count += 1
                        continue
                    if dedup_hash_to_use and dedup_hash_to_use in seen_dedup_hashes:
                        duplicate_count += 1
                        continue
                    inserted_count += 1
                    if trade_uid:
                        seen_trade_uids.add(trade_uid)
                    if dedup_hash_to_use:
                        seen_dedup_hashes.add(dedup_hash_to_use)
                    continue

                trade_date_value = record.get("trade_date")
                if isinstance(trade_date_value, date):
                    trade_date_obj = trade_date_value
                else:
                    trade_date_obj = date.fromisoformat(str(trade_date_value))

                trade_time = self._parse_time(record.get("trade_time"))
                trade_detail = None
                if record.get("_import_batch_id") is not None:
                    trade_detail = {
                        "trade_time": trade_time,
                        "gross_amount": record.get("gross_amount"),
                        "commission": record.get("commission"),
                        "stamp_duty": record.get("stamp_duty"),
                        "transfer_fee": record.get("transfer_fee"),
                        "other_fee": record.get("other_fee"),
                        "net_cash_flow": record.get("net_cash_flow"),
                        "broker_trade_id": trade_uid,
                        "source": f"broker_file:{broker_norm}",
                        "verification_status": "HISTORICAL_RECORD",
                        "fees_complete": bool(record.get("fees_complete")),
                        "import_batch_id": int(record["_import_batch_id"]),
                        "import_row_id": record.get("_import_row_id"),
                        "notes": "Awaiting broker statement reconciliation",
                    }

                self.portfolio_service.record_trade(
                    account_id=account_id,
                    symbol=str(record["symbol"]),
                    trade_date=trade_date_obj,
                    side=str(record["side"]),
                    quantity=float(record["quantity"]),
                    price=float(record["price"]),
                    fee=float(record.get("fee", 0.0) or 0.0),
                    tax=float(record.get("tax", 0.0) or 0.0),
                    market=record.get("market"),
                    currency=record.get("currency"),
                    trade_uid=trade_uid,
                    dedup_hash=dedup_hash_to_use,
                    note=(record.get("note") or "").strip() or f"csv_import:{broker_norm}",
                    trade_detail=trade_detail,
                )
                inserted_count += 1
            except PortfolioConflictError:
                duplicate_count += 1
            except PortfolioOversellError as exc:
                failed_count += 1
                errors.append(f"idx={i}: {exc}")
            except PortfolioBusyError as exc:
                failed_count += 1
                errors.append(f"idx={i}: portfolio_busy: {exc}")
            except Exception as exc:
                failed_count += 1
                errors.append(f"idx={i}: {exc}")

        return {
            "account_id": account_id,
            "record_count": len(records),
            "inserted_count": inserted_count,
            "duplicate_count": duplicate_count,
            "failed_count": failed_count,
            "dry_run": bool(dry_run),
            "errors": errors[:20],
        }

    def _normalize_broker(self, value: str) -> str:
        broker = (value or "").strip().lower()
        broker = self._broker_alias_map.get(broker, broker)
        if broker not in self._parser_registry:
            supported = ", ".join(sorted(self._parser_registry.keys()))
            raise ValueError(f"broker must be one of: {supported}")
        return broker

    @staticmethod
    def _suggest_column_mapping(
        *,
        headers: List[str],
        parser_spec: CsvParserSpec,
    ) -> Dict[str, str]:
        common_hints: Dict[str, Tuple[str, ...]] = {
            "trade_date": ("成交日期", "发生日期", "交易日期", "日期", "成交时间"),
            "trade_time": ("成交时间", "发生时间", "时间"),
            "symbol": ("证券代码", "股票代码", "证券编号", "代码"),
            "side": ("买卖标志", "买卖方向", "交易方向", "业务名称", "交易类别", "操作"),
            "quantity": ("成交数量", "成交股数", "发生数量", "数量"),
            "price": ("成交均价", "成交价格", "成交价", "均价", "价格"),
            "trade_uid": ("成交编号", "成交序号", "合同编号", "委托编号", "流水号"),
            "currency": ("币种", "货币"),
            "commission": ("佣金", "手续费"),
            "stamp_duty": ("印花税", "税费"),
            "transfer_fee": ("过户费",),
            "other_fee": ("其他费用", "其他费", "规费", "经手费"),
            "net_cash_flow": ("发生金额", "清算金额", "资金发生数", "净发生金额"),
        }
        normalized_headers = {header.strip().casefold(): header for header in headers}
        mapping: Dict[str, str] = {}
        for field in (*REQUIRED_MAPPING_FIELDS, *OPTIONAL_MAPPING_FIELDS):
            candidates = (
                *(parser_spec.column_hints.get(field) or ()),
                *(common_hints.get(field) or ()),
            )
            for candidate in candidates:
                matched = normalized_headers.get(candidate.strip().casefold())
                if matched:
                    mapping[field] = matched
                    break
        return mapping

    @staticmethod
    def _validate_column_mapping(
        column_mapping: Dict[str, str],
        *,
        headers: List[str],
    ) -> Dict[str, str]:
        header_set = set(headers)
        normalized: Dict[str, str] = {}
        for raw_field, raw_header in column_mapping.items():
            field = str(raw_field or "").strip()
            header = str(raw_header or "").strip()
            if not field:
                continue
            if field not in ALLOWED_MAPPING_FIELDS:
                raise ValueError(f"Unsupported import mapping field: {field}")
            if not header:
                normalized[field] = ""
                continue
            if header not in header_set:
                raise ValueError(f"Mapped column does not exist: {header}")
            normalized[field] = header
        return normalized

    @staticmethod
    def _build_audit_row(
        *,
        row_number: int,
        row: Any,
        normalized: Optional[Dict[str, Any]],
        validation_errors: List[str],
    ) -> Dict[str, Any]:
        raw = {
            str(column): (None if value is None else str(value))
            for column, value in row.to_dict().items()
        }
        raw_json = json.dumps(raw, ensure_ascii=False, sort_keys=True)
        fingerprint_payload = f"{row_number}|{raw_json}"
        return {
            "row_number": row_number,
            "row_fingerprint": hashlib.sha256(fingerprint_payload.encode("utf-8")).hexdigest(),
            "raw_row_json": raw_json,
            "normalized_json": (
                json.dumps(normalized, ensure_ascii=False, sort_keys=True, default=str)
                if normalized is not None
                else None
            ),
            "verification_status": "HISTORICAL_RECORD" if normalized is not None else "MISSING",
            "validation_errors_json": (
                json.dumps(validation_errors, ensure_ascii=False) if validation_errors else None
            ),
        }

    @staticmethod
    def _safe_filename(filename: str) -> str:
        name = PurePath(str(filename or "").replace("\\", "/")).name
        safe = "".join(character for character in name if character.isalnum() or character in "._- ").strip()
        return safe[:255] or "broker-import.csv"

    @classmethod
    def _persist_import_file(
        cls,
        *,
        broker: str,
        file_sha256: str,
        filename: str,
        content: bytes,
    ) -> Path:
        data_root = Path(get_config().database_path).expanduser().resolve().parent
        target_dir = data_root / "portfolio-imports" / broker / file_sha256
        target_dir.mkdir(parents=True, exist_ok=True)
        suffix = PurePath(cls._safe_filename(filename)).suffix.lower()
        target = target_dir / f"source{suffix or '.csv'}"
        if not target.exists():
            target.write_bytes(content)
        return target

    @staticmethod
    def _read_csv(content: bytes) -> pd.DataFrame:
        for encoding in ("utf-8-sig", "gbk", "gb18030"):
            try:
                return pd.read_csv(
                    io.BytesIO(content),
                    encoding=encoding,
                    dtype=str,
                    keep_default_na=False,
                )
            except UnicodeDecodeError:
                continue
        return pd.read_csv(io.BytesIO(content), dtype=str, keep_default_na=False)

    @staticmethod
    def _read_excel(content: bytes) -> pd.DataFrame:
        try:
            with pd.ExcelFile(io.BytesIO(content), engine="openpyxl") as workbook:
                if "成交导入" in workbook.sheet_names:
                    sheet = "成交导入"
                elif len(workbook.sheet_names) == 1:
                    sheet = workbook.sheet_names[0]
                else:
                    raise ValueError("Multi-sheet trade workbooks must include a 成交导入 sheet")
                rows = pd.read_excel(workbook, sheet_name=sheet, dtype=str, keep_default_na=False)
        except (BadZipFile, InvalidFileException, KeyError) as exc:
            raise ValueError("Invalid XLSX trade workbook") from exc

        if "账户" in rows.columns:
            accounts = {name.strip() for name in rows["账户"] if name.strip()}
            if len(accounts) > 1:
                raise ValueError("Split trades by account before importing")

        template_headers = {
            "成交数量(股)": "成交数量",
            "成交价格(元/股)": "成交价格",
            "券商成交编号": "成交编号",
            "佣金(元)": "佣金",
            "印花税(元)": "印花税",
            "过户费(元)": "过户费",
            "其他费用(元)": "其他费用",
        }
        return rows.rename(columns={
            source: target for source, target in template_headers.items() if target not in rows.columns
        })

    def _normalize_trade_row(
        self,
        *,
        row: Any,
        parser_spec: CsvParserSpec,
        field_mapping: Dict[str, str],
    ) -> Optional[Dict[str, Any]]:
        broker_hints = parser_spec.column_hints

        trade_date_raw = self._pick_mapped(
            row,
            field_mapping,
            "trade_date",
            *(broker_hints.get("trade_date") or ()),
            "成交日期",
            "发生日期",
            "日期",
            "成交时间",
        )
        trade_date_obj = self._parse_date(trade_date_raw)
        if trade_date_obj is None:
            return None

        symbol_raw = self._pick_mapped(
            row,
            field_mapping,
            "symbol",
            *(broker_hints.get("symbol") or ()),
            "证券代码",
            "股票代码",
            "代码",
        )
        symbol = canonical_stock_code(str(symbol_raw or "").strip())
        if not symbol:
            return None

        side_raw = self._pick_mapped(
            row,
            field_mapping,
            "side",
            *(broker_hints.get("side") or ()),
            "买卖标志",
            "买卖方向",
            "交易方向",
            "业务名称",
            "操作",
        )
        side = self._normalize_side(side_raw)
        if side is None:
            return None

        quantity = self._parse_float(
            self._pick_mapped(
                row,
                field_mapping,
                "quantity",
                *(broker_hints.get("quantity") or ()),
                "成交数量",
                "数量",
                "成交股数",
            )
        )
        price = self._parse_float(
            self._pick_mapped(
                row,
                field_mapping,
                "price",
                *(broker_hints.get("price") or ()),
                "成交均价",
                "成交价格",
                "价格",
                "成交价",
                "均价",
            )
        )
        if quantity is None or quantity <= 0 or price is None or price <= 0:
            return None

        commission = self._parse_float(
            self._pick_mapped(row, field_mapping, "commission", *(broker_hints.get("commission") or ()))
        )
        stamp_duty = self._parse_float(
            self._pick_mapped(row, field_mapping, "stamp_duty", *(broker_hints.get("stamp_duty") or ()))
        )
        transfer_fee = self._parse_float(
            self._pick_mapped(row, field_mapping, "transfer_fee", *(broker_hints.get("transfer_fee") or ()))
        )
        other_fee = self._parse_float(
            self._pick_mapped(row, field_mapping, "other_fee", *(broker_hints.get("other_fee") or ()))
        )
        fee = sum(value or 0.0 for value in (commission, transfer_fee, other_fee))
        tax = stamp_duty or 0.0
        fee_fields = ("commission", "stamp_duty", "transfer_fee", "other_fee")
        fees_complete = all(field_mapping.get(field) for field in fee_fields) and all(
            value is not None for value in (commission, stamp_duty, transfer_fee, other_fee)
        )

        trade_uid = self._pick_mapped(
            row,
            field_mapping,
            "trade_uid",
            *(broker_hints.get("trade_uid") or ()),
            "成交编号",
            "成交序号",
            "合同编号",
            "委托编号",
            "流水号",
        )
        currency = self._pick_mapped(
            row,
            field_mapping,
            "currency",
            *(broker_hints.get("currency") or ()),
            "币种",
            "货币",
        )
        trade_time = self._pick_mapped(
            row,
            field_mapping,
            "trade_time",
            *(broker_hints.get("trade_time") or ()),
        )
        net_cash_flow = self._parse_float(
            self._pick_mapped(
                row,
                field_mapping,
                "net_cash_flow",
                *(broker_hints.get("net_cash_flow") or ()),
            )
        )

        return {
            "trade_date": trade_date_obj,
            "trade_time": (str(trade_time).strip() if trade_time is not None else None) or None,
            "symbol": symbol,
            "side": side,
            "quantity": float(quantity),
            "price": float(price),
            "fee": float(fee),
            "tax": float(tax),
            "gross_amount": float(quantity * price),
            "commission": commission,
            "stamp_duty": stamp_duty,
            "transfer_fee": transfer_fee,
            "other_fee": other_fee,
            "net_cash_flow": net_cash_flow,
            "fees_complete": fees_complete,
            "trade_uid": (str(trade_uid).strip() if trade_uid is not None else None) or None,
            "currency": (str(currency).strip().upper() if currency is not None else None) or None,
        }

    @staticmethod
    def _pick_mapped(
        row: Any,
        field_mapping: Dict[str, str],
        canonical_field: str,
        *fallback_candidates: str,
    ) -> Any:
        mapped_column = field_mapping.get(canonical_field)
        if mapped_column:
            return PortfolioImportService._pick(row, mapped_column)
        return PortfolioImportService._pick(row, *fallback_candidates)

    @staticmethod
    def _pick(row: Any, *candidates: str) -> Any:
        for name in candidates:
            if name in row.index:
                value = row.get(name)
                if value is not None and str(value).strip() != "" and str(value).strip().lower() != "nan":
                    return value
        return None

    @staticmethod
    def _parse_float(value: Any) -> Optional[float]:
        if value is None:
            return None
        text = str(value).strip().replace(",", "")
        if not text or text.lower() == "nan":
            return None
        try:
            return float(text)
        except ValueError:
            return None

    @staticmethod
    def _parse_date(value: Any) -> Optional[date]:
        if value is None:
            return None
        text = str(value).strip()
        if not text or text.lower() == "nan":
            return None
        parsed = pd.to_datetime(text, errors="coerce")
        if pd.isna(parsed):
            return None
        return parsed.date()

    @staticmethod
    def _parse_time(value: Any) -> Optional[time]:
        if value is None:
            return None
        text = str(value).strip()
        if not text or text.lower() == "nan":
            return None
        parsed = pd.to_datetime(text, errors="coerce")
        if pd.isna(parsed):
            return None
        return parsed.time().replace(microsecond=0)

    @staticmethod
    def _normalize_side(value: Any) -> Optional[str]:
        text = str(value or "").strip().lower()
        if not text:
            return None
        compact = text.replace(" ", "")
        buy_exact = {"buy", "b", "买", "买入", "证券买入", "普通买入"}
        sell_exact = {"sell", "s", "卖", "卖出", "证券卖出", "普通卖出"}
        if compact in buy_exact:
            return "buy"
        if compact in sell_exact:
            return "sell"
        if "买入" in compact or compact.startswith("买"):
            return "buy"
        if "卖出" in compact or compact.startswith("卖"):
            return "sell"
        return None

    @staticmethod
    def _build_dedup_hash(record: Dict[str, Any]) -> str:
        payload = "|".join(
            [
                str(record.get("trade_date") or ""),
                str(record.get("symbol") or ""),
                str(record.get("side") or ""),
                f"{float(record.get('quantity', 0.0)):.8f}",
                f"{float(record.get('price', 0.0)):.8f}",
                f"{float(record.get('fee', 0.0)):.8f}",
                f"{float(record.get('tax', 0.0)):.8f}",
                str(record.get("currency") or ""),
                str(record.get("_source_line_number") or record.get("source_line_number") or ""),
            ]
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()
