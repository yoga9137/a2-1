"""화면 출력 모양. 한글은 두 칸을 차지하므로 글자 수가 아니라 표시 폭으로 맞춘다."""
from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Iterator

from .models import Summary, Transaction

COLUMNS = (("id", 9), ("날짜", 10), ("타입", 7), ("카테고리", 12), ("금액", 13), ("메모", 0))


def width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def pad(text: str, size: int, right: bool = False) -> str:
    space = " " * max(0, size - width(text))
    return space + text if right else text + space


def table(rows: Iterable[Transaction]) -> Iterator[str]:
    """한 줄씩 내보낸다. 폭이 고정이라 전체를 모으지 않아도 정렬된다."""
    header = False
    for tx in rows:
        if not header:
            yield " | ".join(pad(name, size, name == "금액") for name, size in COLUMNS)
            yield "-" * 68
            header = True
        memo = tx.memo + "".join(f" #{tag}" for tag in tx.tags)
        cells = (tx.id, tx.date, tx.type, tx.category, f"{tx.amount:,}", memo.strip())
        yield " | ".join(pad(c, size, name == "금액") for c, (name, size) in zip(cells, COLUMNS)).rstrip()


def summary_lines(result: Summary) -> Iterator[str]:
    if result.count == 0:
        yield f"데이터 없음: {result.month}"
    else:
        yield f"총 수입: {result.income:,}원"
        yield f"총 지출: {result.expense:,}원"
        yield f"잔액: {result.balance:,}원"
    if result.budget is not None:
        yield f"예산: {result.budget:,}원 (사용률 {result.usage:.1f}%)"
        if result.expense > result.budget:
            yield f"[경고] 예산을 {result.expense - result.budget:,}원 초과했습니다."
    if result.top:
        yield f"\n지출 TOP {len(result.top)}"
        for rank, (name, amount) in enumerate(result.top, start=1):
            yield f"{rank}) {name} {amount:,}원"
