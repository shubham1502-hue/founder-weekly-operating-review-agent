from __future__ import annotations

import csv
import io
import math
import re
from datetime import date
from urllib.parse import urlparse
from dataclasses import dataclass
from pathlib import Path
from urllib.request import urlopen


@dataclass(frozen=True)
class WeeklyMetrics:
    week: str
    mrr: float
    new_mrr: float
    expansion_mrr: float
    churn_mrr: float
    active_customers: int
    new_customers: int
    churned_customers: int
    activation_rate: float
    pipeline_value: float
    cash_balance: float
    burn: float
    runway_months: float
    support_tickets_open: int
    nps: float
    product_issues_open: int

    @property
    def net_new_mrr(self) -> float:
        return self.new_mrr + self.expansion_mrr - self.churn_mrr

    @property
    def gross_new_mrr(self) -> float:
        return self.new_mrr + self.expansion_mrr


def _float(row: dict[str, str], key: str) -> float:
    return float(row[key])


def _int(row: dict[str, str], key: str) -> int:
    value = float(row[key])
    if not math.isfinite(value) or value < 0 or not value.is_integer():
        raise ValueError(f"Invalid nonnegative whole count: {key}")
    return int(value)


def load_metrics(path: Path) -> list[WeeklyMetrics]:
    with path.open(newline="", encoding="utf-8") as handle:
        return parse_metrics_csv(handle)


def load_metrics_from_url(url: str, expected_start=None, expected_end=None) -> list[WeeklyMetrics]:
    if not expected_start or not expected_end:
        raise ValueError("Published inputs require expected first and last weeks.")
    if urlparse(url).scheme != "https":
        raise ValueError("Published input must use HTTPS.")
    with urlopen(url, timeout=20) as response:
        payload = response.read().decode("utf-8-sig")
    rows = parse_metrics_csv(io.StringIO(payload))
    validate_weeks(rows, expected_start, expected_end)
    return rows


def parse_metrics_csv(handle) -> list[WeeklyMetrics]:
    reader = csv.DictReader(handle, strict=True)
    fields = reader.fieldnames or []
    if len(set(fields)) != len(fields):
        raise ValueError('Duplicate CSV headers.')
    rows = list(reader)

    if len(rows) < 2:
        raise ValueError("At least two weeks of metrics are required.")

    required = set(WeeklyMetrics.__dataclass_fields__)
    missing = required - set(rows[0])
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(sorted(missing))}")

    if any(None in row or any(not (row.get(k) or '').strip() for k in required) for row in rows):
        raise ValueError('Missing required metric or unexpected extra CSV value.')
    metrics = [
        WeeklyMetrics(
            week=row["week"],
            mrr=_float(row, "mrr"),
            new_mrr=_float(row, "new_mrr"),
            expansion_mrr=_float(row, "expansion_mrr"),
            churn_mrr=_float(row, "churn_mrr"),
            active_customers=_int(row, "active_customers"),
            new_customers=_int(row, "new_customers"),
            churned_customers=_int(row, "churned_customers"),
            activation_rate=_float(row, "activation_rate"),
            pipeline_value=_float(row, "pipeline_value"),
            cash_balance=_float(row, "cash_balance"),
            burn=_float(row, "burn"),
            runway_months=_float(row, "runway_months"),
            support_tickets_open=_int(row, "support_tickets_open"),
            nps=_float(row, "nps"),
            product_issues_open=_int(row, "product_issues_open"),
        )
        for row in rows
    ]
    validate_weeks(metrics)
    return metrics


def week_date(value):
    if not re.fullmatch(r"[0-9]{4}-W[0-9]{2}", value):
        raise ValueError("Use ISO week YYYY-Www.")
    year, week = map(int, value.split("-W"))
    return date.fromisocalendar(year, week, 1)


def validate_weeks(rows, expected_start=None, expected_end=None):
    if len(rows) < 2:
        raise ValueError("At least two weeks of metrics are required.")
    dates = [week_date(row.week) for row in rows]
    if any((b-a).days != 7 for a, b in zip(dates, dates[1:])):
        raise ValueError("Weeks must be consecutive, unique and oldest to newest.")
    if (expected_start is None) != (expected_end is None):
        raise ValueError("Supply both expected weeks.")
    if expected_start is not None and (dates[0] != week_date(expected_start) or dates[-1] != week_date(expected_end)):
        raise ValueError("Input does not match expected reporting window.")
    for row in rows:
        for name in WeeklyMetrics.__dataclass_fields__:
            if name == "week":
                continue
            v = getattr(row, name)
            if not math.isfinite(v) or (name != "nps" and v < 0):
                raise ValueError(f"Invalid metric: {name}")
        if not 0 <= row.activation_rate <= 1 or not -100 <= row.nps <= 100:
            raise ValueError("Invalid activation or NPS range.")
