"""
Content Health Monitor
======================
Tracks the "trusted content collection" — every asset's compliance score,
review-by date, and freshness. Flags overdue assets and produces exportable
audit reports (CSV/JSON), mirroring how enterprise content teams run
quarterly content audits.
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from core.compliance import ComplianceReport

COLLECTION_FILE = "content_collection.json"


@dataclass
class ContentRecord:
    asset_id: str
    asset_name: str
    content_type: str
    compliance_score: int
    last_reviewed: str          # ISO date
    review_cycle_days: int = 90
    owner: str = "unassigned"
    channel: str = "web"
    notes: str = ""

    @property
    def review_by(self) -> date:
        last = date.fromisoformat(self.last_reviewed)
        return last + timedelta(days=self.review_cycle_days)

    @property
    def days_until_review(self) -> int:
        return (self.review_by - date.today()).days

    @property
    def health_status(self) -> str:
        if self.days_until_review < 0:
            return "OVERDUE"
        if self.days_until_review <= 14:
            return "DUE SOON"
        if self.compliance_score < 70:
            return "LOW SCORE"
        return "HEALTHY"

    def to_dict(self) -> dict:
        return {
            "asset_id": self.asset_id,
            "asset_name": self.asset_name,
            "content_type": self.content_type,
            "compliance_score": self.compliance_score,
            "last_reviewed": self.last_reviewed,
            "review_by": self.review_by.isoformat(),
            "days_until_review": self.days_until_review,
            "health_status": self.health_status,
            "review_cycle_days": self.review_cycle_days,
            "owner": self.owner,
            "channel": self.channel,
            "notes": self.notes,
        }


class ContentCollection:
    """In-memory collection with JSON persistence (swap for a DB later)."""

    def __init__(self) -> None:
        self.records: list[ContentRecord] = []

    # -- persistence -------------------------------------------------------
    def save(self, path: str = COLLECTION_FILE) -> None:
        data = [r.to_dict() for r in self.records]
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    @classmethod
    def load(cls, path: str = COLLECTION_FILE) -> "ContentCollection":
        col = cls()
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            for d in data:
                d.pop("review_by", None)
                d.pop("days_until_review", None)
                d.pop("health_status", None)
                col.records.append(ContentRecord(**d))
        except FileNotFoundError:
            pass
        return col

    # -- operations ---------------------------------------------------------
    def register_from_report(self, report: ComplianceReport, content_type: str = "blog-post",
                             owner: str = "unassigned", channel: str = "web",
                             review_cycle_days: int = 90) -> ContentRecord:
        """Add an audited asset to the collection."""
        rec = ContentRecord(
            asset_id=f"A-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            asset_name=report.content_name,
            content_type=content_type,
            compliance_score=report.score,
            last_reviewed=date.today().isoformat(),
            review_cycle_days=review_cycle_days,
            owner=owner,
            channel=channel,
        )
        self.records.append(rec)
        return rec

    def summary(self) -> dict:
        if not self.records:
            return {"total": 0}
        scores = [r.compliance_score for r in self.records]
        statuses = [r.health_status for r in self.records]
        return {
            "total": len(self.records),
            "avg_score": round(sum(scores) / len(scores), 1),
            "overdue": statuses.count("OVERDUE"),
            "due_soon": statuses.count("DUE SOON"),
            "low_score": statuses.count("LOW SCORE"),
            "healthy": statuses.count("HEALTHY"),
        }

    # -- exports -------------------------------------------------------------
    def export_csv(self) -> str:
        buf = io.StringIO()
        if not self.records:
            return ""
        writer = csv.DictWriter(buf, fieldnames=list(self.records[0].to_dict().keys()))
        writer.writeheader()
        for r in self.records:
            writer.writerow(r.to_dict())
        return buf.getvalue()

    def export_json(self) -> str:
        return json.dumps([r.to_dict() for r in self.records], indent=2)
