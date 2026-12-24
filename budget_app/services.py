"""업무 규칙. 입력 방법(CLI)과 저장 방법(파일)을 이어 준다."""
from __future__ import annotations

import calendar
import csv
from collections import Counter
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

from . import storage
from .errors import AppError
from .models import (Filters, Recurring, Summary, Transaction, parse_amount, parse_date, parse_tags,
                     parse_type)

CSV_FIELDS = ("date", "type", "category", "amount", "memo", "tags")


def month_range(month: str) -> tuple[str, str]:
    year, number = map(int, month.split("-"))
    return f"{month}-01", f"{month}-{calendar.monthrange(year, number)[1]:02d}"


class BudgetService:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.transactions = storage.TransactionRepository(folder)
        self.categories = storage.CategoryStore(folder)
        self.budgets = storage.BudgetStore(folder)
        self.recurring = storage.RecurringStore(folder)

    # ---- 거래 ----
    def require_category(self, name: str) -> str:
        name = name.strip()
        names = self.categories.all()
        if name not in names:
            raise AppError(f"등록되지 않은 카테고리입니다: {name or '(빈 값)'}",
                           f"사용 가능: {', '.join(names)} / 추가: python -m budget_app category add")
        return name

    def add(self, date: str, type: str, category: str, amount: int, memo: str = "",
            tags: list[str] | None = None) -> Transaction:
        self.require_category(category)
        tx = Transaction(self.transactions.next_ids(1)[0], type, date, amount, category, memo, tags or [])
        self.transactions.rewrite(insert=[tx])
        return tx

    def search(self, filters: Filters) -> Iterator[Transaction]:
        """조건에 맞는 거래를 최신순으로 하나씩 내보낸다."""
        return filter(filters.match, self.transactions.newest_first())

    def find(self, tx_id: str) -> Transaction:
        for tx in self.transactions.newest_first():
            if tx.id == tx_id:
                return tx
        raise AppError(f"없는 데이터입니다: {tx_id}", "python -m budget_app list 로 id를 확인하세요.")

    def update(self, tx_id: str, changes: dict[str, Any]) -> Transaction:
        if not changes:
            raise AppError("수정할 항목이 없습니다.", "--date, --type, --category, --amount, --memo, --tags 중 하나 이상을 쓰세요.")
        current = self.find(tx_id)
        if "category" in changes:
            self.require_category(changes["category"])
        updated = replace(current, **changes)
        self.transactions.rewrite(remove_id=tx_id, insert=[updated])
        return updated

    def delete(self, tx_id: str) -> None:
        self.find(tx_id)
        self.transactions.rewrite(remove_id=tx_id)

    # ---- 요약과 예산 ----
    def summary(self, month: str, top: int) -> Summary:
        start, end = month_range(month)
        income = expense = count = 0
        by_category: Counter[str] = Counter()
        for tx in self.search(Filters(date_from=start)):
            if tx.date > end:
                continue
            count += 1
            if tx.type == "income":
                income += tx.amount
            else:
                expense += tx.amount
                by_category[tx.category] += tx.amount
        ranking = sorted(by_category.items(), key=lambda item: (-item[1], item[0]))[:top]
        return Summary(month, count, income, expense, ranking, self.budgets.all().get(month))

    # ---- 카테고리 ----
    def add_category(self, name: str) -> None:
        names = self.categories.all()
        if name in names:
            raise AppError(f"이미 있는 카테고리입니다: {name}", "category list 로 목록을 확인하세요.")
        self.categories.save([*names, name])

    def remove_category(self, name: str) -> None:
        """사용 중이면 삭제를 막는다. 마지막 하나도 지울 수 없다."""
        names = self.categories.all()
        if name not in names:
            raise AppError(f"없는 카테고리입니다: {name}", "category list 로 목록을 확인하세요.")
        if next(self.search(Filters(category=name)), None) or any(r.category == name for r in self.recurring.all()):
            raise AppError(f"사용 중인 카테고리는 삭제할 수 없습니다: {name}",
                           f"search --category {name} 로 찾아 update 로 카테고리를 먼저 바꾸세요.")
        if len(names) == 1:
            raise AppError("마지막 카테고리는 삭제할 수 없습니다.", "다른 카테고리를 먼저 추가하세요.")
        self.categories.save(n for n in names if n != name)

    # ---- CSV ----
    def export_csv(self, path: Path, filters: Filters) -> int:
        count = 0
        with path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(CSV_FIELDS)
            for tx in self.search(filters):
                writer.writerow([tx.date, tx.type, tx.category, tx.amount, tx.memo, ",".join(tx.tags)])
                count += 1
        return count

    def import_csv(self, path: Path) -> tuple[int, list[str]]:
        """올바른 행만 한 번에 저장하고, 건너뛴 행은 이유를 돌려준다."""
        drafts: list[dict[str, Any]] = []
        skipped: list[str] = []
        try:
            with path.open(encoding="utf-8-sig", newline="") as file:
                reader = csv.DictReader(file)
                missing = [f for f in CSV_FIELDS[:4] if f not in (reader.fieldnames or [])]
                if missing:
                    raise AppError(f"CSV에 필수 열이 없습니다: {', '.join(missing)}",
                                   f"첫 줄을 {','.join(CSV_FIELDS)} 로 맞추세요.")
                for row in reader:
                    try:
                        drafts.append({
                            "date": parse_date(row["date"] or ""),
                            "type": parse_type(row["type"] or ""),
                            "category": self.require_category(row["category"] or ""),
                            "amount": parse_amount(row["amount"] or ""),
                            "memo": (row.get("memo") or "").strip(),
                            "tags": parse_tags(row.get("tags") or ""),
                        })
                    except AppError as error:
                        skipped.append(f"{reader.line_num}행: {error}")
        except (UnicodeDecodeError, csv.Error):
            raise AppError("CSV를 읽을 수 없습니다.", "UTF-8로 저장한 CSV인지 확인하세요.") from None
        self._insert_many(drafts)
        return len(drafts), skipped

    def _insert_many(self, drafts: list[dict[str, Any]]) -> list[Transaction]:
        if not drafts:
            return []
        ids = self.transactions.next_ids(len(drafts))
        created = [Transaction(id=tx_id, **draft) for tx_id, draft in zip(ids, drafts)]
        self.transactions.rewrite(insert=created)
        return created

    # ---- 반복 내역 ----
    def add_recurring(self, day: int, type: str, category: str, amount: int, memo: str) -> Recurring:
        self.require_category(category)
        rules = self.recurring.all()
        number = max((int(r.id.removeprefix("RC-")) for r in rules), default=0) + 1
        rule = Recurring(f"RC-{number:03d}", day, type, amount, category, memo)
        self.recurring.save([*rules, rule])
        return rule

    def remove_recurring(self, rule_id: str) -> None:
        rules = self.recurring.all()
        kept = [r for r in rules if r.id != rule_id]
        if len(kept) == len(rules):
            raise AppError(f"없는 데이터입니다: {rule_id}", "recurring list 로 id를 확인하세요.")
        self.recurring.save(kept)

    def apply_recurring(self, month: str) -> list[Transaction]:
        """규칙대로 그 달의 거래를 만든다. 두 번 실행해도 중복 생성하지 않는다.

        만든 거래에 'recurring:RC-001' 태그를 붙여 이미 만들었는지 확인한다.
        31일 규칙은 그 달의 마지막 날로 맞춘다.
        """
        start, end = month_range(month)
        done = {tag for tx in self.search(Filters(date_from=start, date_to=end)) for tag in tx.tags}
        drafts = []
        for rule in self.recurring.all():
            tag = f"recurring:{rule.id}"
            if tag not in done:
                drafts.append({"date": min(f"{month}-{rule.day:02d}", end), "type": rule.type,
                               "category": rule.category, "amount": rule.amount, "memo": rule.memo, "tags": [tag]})
        return self._insert_many(drafts)
