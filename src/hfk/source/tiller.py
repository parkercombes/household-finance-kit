"""Read Tiller workbooks into the normalized ledger model."""

from __future__ import annotations

import datetime as dt
import fnmatch
import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import openpyxl

from hfk.ledger import Account, BalanceRow, Category, Ledger, Transaction, money
from hfk.ledger.models import CATEGORY_TYPES

REQUIRED_COLUMNS = {
    "Transactions": ("Date", "Description", "Category", "Amount", "Account"),
    "Categories": ("Category", "Group", "Type"),
    "Balance History": ("Date", "Account", "Balance"),
}
REQUIRED_SHEETS = tuple(REQUIRED_COLUMNS)
# Tiller writes "Hide" in Categories.Hide From Reports; the others are tolerated spellings.
HIDDEN_TRUE = frozenset({"hide", "hidden", "true", "yes", "y", "1", "x"})
HIDDEN_FALSE = frozenset({"", "show", "false", "no", "n", "0"})
# How many runs of uncategorized rows one error names before it counts the rest (ADR-0024).
UNCATEGORIZED_RUNS = 20


class TillerFormatError(ValueError):
    """Raised when a workbook cannot be read as the expected Tiller format."""


def find_workbook(data_dir: str | Path, pattern: str = "Tiller*.xls*") -> Path:
    """Return the newest non-lock workbook matching ``pattern`` in ``data_dir``."""

    candidates = find_workbooks(data_dir, pattern)
    if not candidates:
        raise TillerFormatError(
            f"Missing Tiller workbook: directory={Path(data_dir)}, pattern={pattern}"
        )
    return candidates[0]


def workbook_sort_key(path: Path) -> tuple[int, float]:
    """Newest-wins order: the highest ``vN`` in the name, then modification time."""

    return (_version_number(path.name), path.stat().st_mtime)


def find_workbooks(data_dir: str | Path, pattern: str = "Tiller*.xls*") -> tuple[Path, ...]:
    """Every non-lock workbook matching ``pattern`` in ``data_dir``, newest first."""

    directory = Path(data_dir)
    try:
        entries = tuple(directory.iterdir())
    except OSError:
        entries = ()

    pattern_lower = pattern.lower()
    candidates = [
        entry
        for entry in entries
        if entry.is_file()
        and not entry.name.startswith("~$")
        and fnmatch.fnmatchcase(entry.name.lower(), pattern_lower)
    ]
    return tuple(sorted(candidates, key=workbook_sort_key, reverse=True))


def read_tiller(path: str | Path) -> Ledger:
    """Read a Tiller workbook file without modifying it."""

    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        transactions = _read_transactions(workbook)
        balances = _read_balances(workbook)
        return Ledger(
            transactions=transactions,
            categories=_read_categories(workbook),
            balances=balances,
            accounts=_accounts(transactions, balances),
        )
    finally:
        workbook.close()


def workbook_sheet_names(path: str | Path) -> tuple[str, ...]:
    """The workbook's sheet names in tab order, read without modifying it."""

    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        return tuple(workbook.sheetnames)
    finally:
        workbook.close()


@dataclass(frozen=True)
class SheetRows:
    """One optional sheet as raw cells keyed by header name, read without modifying it.

    ``headers`` lists the row-1 header names in sheet order (first occurrence
    wins); each row is ``(row_number, {header: value})`` with all-blank rows
    skipped. Cell values are whatever openpyxl returns with ``data_only=True``;
    the caller validates them.
    """

    path: Path
    sheet: str
    headers: tuple[str, ...]
    rows: tuple[tuple[int, dict[str, Any]], ...]


def read_optional_sheet(path: str | Path, sheet_name: str) -> SheetRows | None:
    """Read one sheet by header name, or return ``None`` when the workbook lacks it."""

    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        if sheet_name not in workbook.sheetnames:
            return None
        row_iter = workbook[sheet_name].iter_rows(values_only=True)
        headers = _headers(next(row_iter, ()))
        rows = tuple(
            (
                row_number,
                {header: (row[index] if index < len(row) else None) for header, index in headers.items()},
            )
            for row_number, row in enumerate(row_iter, start=2)
            if not _blank_row(tuple(row[index] for index in headers.values() if index < len(row)))
        )
        return SheetRows(path=Path(path), sheet=sheet_name, headers=tuple(headers), rows=rows)
    finally:
        workbook.close()


def _accounts(
    transactions: tuple[Transaction, ...], balances: tuple[BalanceRow, ...]
) -> tuple[Account, ...]:
    """Derive accounts from the rows that mention them; first non-empty metadata wins."""

    seen: dict[str, dict[str, str | None]] = {}
    rows: list[tuple[str, str | None, str | None]] = [
        (row.account, row.account_id, row.institution) for row in transactions
    ]
    rows.extend((row.account, row.account_id, row.institution) for row in balances)
    for name, account_id, institution in rows:
        entry = seen.setdefault(name, {"account_id": None, "institution": None})
        if entry["account_id"] is None and account_id:
            entry["account_id"] = account_id
        if entry["institution"] is None and institution:
            entry["institution"] = institution
    return tuple(
        Account(name=name, account_id=entry["account_id"], institution=entry["institution"])
        for name, entry in sorted(seen.items())
    )


def load_ledger(path_or_dir: str | Path) -> Ledger:
    """Read a workbook path, or locate and read a workbook inside a directory."""

    path = Path(path_or_dir)
    if path.is_dir():
        path = find_workbook(path)
    return read_tiller(path)


def _read_transactions(workbook: Any) -> tuple[Transaction, ...]:
    rows = []
    uncategorized: list[int] = []
    for row_number, row, headers in _data_rows(workbook, "Transactions"):
        if _cell(row, headers, "Category") in (None, ""):
            # ADR-0024: name every such row in one error, not only the first.
            uncategorized.append(row_number)
            continue
        rows.append(
            Transaction(
                date=_date_value(row, headers, "Transactions", row_number, "Date"),
                description=_required_text(
                    row, headers, "Transactions", row_number, "Description"
                ),
                category=_required_text(row, headers, "Transactions", row_number, "Category"),
                amount=_money_value(row, headers, "Transactions", row_number, "Amount"),
                account=_required_text(row, headers, "Transactions", row_number, "Account"),
                transaction_id=_optional_text(row, headers, "Transaction ID"),
                account_id=_optional_text(row, headers, "Account ID"),
                institution=_optional_text(row, headers, "Institution"),
                full_description=_optional_text(row, headers, "Full Description"),
            )
        )
    if uncategorized:
        raise TillerFormatError(
            "Transactions with no category yet: sheet=Transactions, column=Category, "
            f"count={len(uncategorized)}, rows={_row_list(uncategorized)}, "
            "fix=give each of these transactions a category in your Tiller spreadsheet, "
            "then download it again"
        )
    return tuple(rows)


def _row_list(row_numbers: list[int]) -> str:
    """Ascending row numbers as runs, like ``2-40, 44``, cut at ``UNCATEGORIZED_RUNS``."""

    runs: list[tuple[int, int]] = []
    for number in row_numbers:
        if runs and number == runs[-1][1] + 1:
            runs[-1] = (runs[-1][0], number)
        else:
            runs.append((number, number))
    shown = runs[:UNCATEGORIZED_RUNS]
    text = ", ".join(str(first) if first == last else f"{first}-{last}" for first, last in shown)
    left_out = sum(last - first + 1 for first, last in runs[UNCATEGORIZED_RUNS:])
    if left_out:
        text += f" and {left_out} more"
    return text


def _read_categories(workbook: Any) -> tuple[Category, ...]:
    rows = []
    for row_number, row, headers in _data_rows(workbook, "Categories"):
        category_type = _required_text(row, headers, "Categories", row_number, "Type")
        if category_type not in CATEGORY_TYPES:
            expected = ", ".join(sorted(CATEGORY_TYPES))
            raise TillerFormatError(
                "Invalid Tiller category type: "
                f"sheet=Categories, row={row_number}, column=Type, "
                f"value={category_type!r}, expected={expected}"
            )

        rows.append(
            Category(
                name=_required_text(row, headers, "Categories", row_number, "Category"),
                group=_required_text(row, headers, "Categories", row_number, "Group"),
                type=category_type,
                hidden=_hidden_flag(row, headers, "Categories", row_number, "Hide From Reports"),
            )
        )
    return tuple(rows)


def _read_balances(workbook: Any) -> tuple[BalanceRow, ...]:
    rows = []
    for row_number, row, headers in _data_rows(workbook, "Balance History"):
        rows.append(
            BalanceRow(
                date=_date_value(row, headers, "Balance History", row_number, "Date"),
                account=_required_text(row, headers, "Balance History", row_number, "Account"),
                balance=_optional_money_value(
                    row, headers, "Balance History", row_number, "Balance"
                ),
                account_id=_optional_text(row, headers, "Account ID"),
                institution=_optional_text(row, headers, "Institution"),
                account_type=_optional_text(row, headers, "Type"),
                account_class=_optional_text(row, headers, "Class"),
                account_status=_optional_text(row, headers, "Account Status"),
            )
        )
    return tuple(rows)


def _data_rows(workbook: Any, sheet_name: str) -> tuple[tuple[int, tuple[Any, ...], dict[str, int]], ...]:
    if sheet_name not in workbook.sheetnames:
        raise TillerFormatError(
            f"Missing required Tiller sheet: sheet={sheet_name}, "
            f"fix=restore the {sheet_name} sheet from your Tiller workbook"
        )

    sheet = workbook[sheet_name]
    row_iter = sheet.iter_rows(values_only=True)
    header_row = next(row_iter, ())
    headers = _headers(header_row)
    _require_columns(sheet_name, headers)
    return tuple(
        (row_number, tuple(row), headers)
        for row_number, row in enumerate(row_iter, start=2)
        if not _blank_row(row)
    )


def _headers(row: tuple[Any, ...]) -> dict[str, int]:
    headers: dict[str, int] = {}
    for index, value in enumerate(row):
        if value is None or value == "":
            continue
        header = str(value)
        if header not in headers:
            headers[header] = index
    return headers


def _require_columns(sheet_name: str, headers: dict[str, int]) -> None:
    for column in REQUIRED_COLUMNS[sheet_name]:
        if column not in headers:
            raise TillerFormatError(
                f"Missing required Tiller column: sheet={sheet_name}, column={column}, "
                f"fix=restore the {column} column in the {sheet_name} sheet"
            )


def _cell(row: tuple[Any, ...], headers: dict[str, int], column: str) -> Any:
    index = headers.get(column)
    if index is None or index >= len(row):
        return None
    return row[index]


def _date_value(
    row: tuple[Any, ...],
    headers: dict[str, int],
    sheet_name: str,
    row_number: int,
    column: str,
) -> dt.date:
    value = _cell(row, headers, column)
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str) and value.strip():
        parsed = _parse_date_string(value.strip())
        if parsed is not None:
            return parsed

    raise TillerFormatError(
        "Unparseable Tiller date: "
        f"sheet={sheet_name}, row={row_number}, column={column}, value={value!r}"
    )


def _parse_date_string(value: str) -> dt.date | None:
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        pass

    try:
        return dt.datetime.fromisoformat(value).date()
    except ValueError:
        pass

    for pattern in (r"^(\d{1,2})/(\d{1,2})/(\d{4})$", r"^(\d{4})/(\d{1,2})/(\d{1,2})$"):
        match = re.match(pattern, value)
        if match is None:
            continue
        first, second, third = (int(group) for group in match.groups())
        if pattern.startswith("^(\\d{4})"):
            year, month, day = first, second, third
        else:
            month, day, year = first, second, third
        try:
            return dt.date(year, month, day)
        except ValueError:
            continue
    return None


def _money_value(
    row: tuple[Any, ...],
    headers: dict[str, int],
    sheet_name: str,
    row_number: int,
    column: str,
) -> Decimal:
    value = _cell(row, headers, column)
    try:
        return money(value)
    except ValueError as exc:
        raise TillerFormatError(
            "Unparseable Tiller amount: "
            f"sheet={sheet_name}, row={row_number}, column={column}, value={value!r}"
        ) from exc


def _optional_money_value(
    row: tuple[Any, ...],
    headers: dict[str, int],
    sheet_name: str,
    row_number: int,
    column: str,
) -> Decimal | None:
    value = _cell(row, headers, column)
    if value is None or value == "":
        return None
    try:
        return money(value)
    except ValueError as exc:
        raise TillerFormatError(
            "Unparseable Tiller amount: "
            f"sheet={sheet_name}, row={row_number}, column={column}, value={value!r}"
        ) from exc


def _required_text(
    row: tuple[Any, ...],
    headers: dict[str, int],
    sheet_name: str,
    row_number: int,
    column: str,
) -> str:
    value = _cell(row, headers, column)
    if value is None or value == "":
        raise TillerFormatError(
            f"Missing required Tiller value: sheet={sheet_name}, row={row_number}, "
            f"column={column}, fix=restore the cell value"
        )
    return str(value)


def _optional_text(row: tuple[Any, ...], headers: dict[str, int], column: str) -> str | None:
    value = _cell(row, headers, column)
    if value is None or value == "":
        return None
    return str(value)


def _blank_row(row: tuple[Any, ...]) -> bool:
    return all(value is None or value == "" for value in row)


def _hidden_flag(
    row: tuple[Any, ...],
    headers: dict[str, int],
    sheet_name: str,
    row_number: int,
    column: str,
) -> bool:
    value = _cell(row, headers, column)
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, Decimal)) and value in (0, 1):
        return value == 1

    text = str(value).strip().lower()
    if text in HIDDEN_TRUE:
        return True
    if text in HIDDEN_FALSE:
        return False
    raise TillerFormatError(
        "Unrecognised Tiller hide flag: "
        f"sheet={sheet_name}, row={row_number}, column={column}, value={value!r}, "
        f"expected one of Hide, Show, TRUE, FALSE, or blank"
    )


def _version_number(name: str) -> int:
    versions = [int(match) for match in re.findall(r"v(\d+)", name, flags=re.IGNORECASE)]
    if not versions:
        return -1
    return max(versions)
