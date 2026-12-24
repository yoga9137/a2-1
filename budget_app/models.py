"""데이터 구조와 값 검증. 파일이나 화면은 알지 못한다."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

from .errors import AppError

TYPES = ("income", "expense")


def parse_date(text: str) -> str:
    text = text.strip()
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text, re.ASCII):
            raise ValueError
        date.fromisoformat(text)
    except ValueError:
        raise AppError("날짜 형식이 올바르지 않습니다 (YYYY-MM-DD).", "예: 2024-01-15") from None
    return text


def parse_month(text: str) -> str:
    text = text.strip()
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", text, re.ASCII) or text.startswith("0000"):
        raise AppError("월 형식이 올바르지 않습니다 (YYYY-MM).", "예: 2024-01")
    return text


def parse_type(text: str) -> str:
    text = text.strip().lower()
    if text not in TYPES:
        raise AppError(f"허용되지 않은 타입입니다: {text or '(빈 값)'}", "income 또는 expense 를 입력하세요.")
    return text


def parse_amount(text: str) -> int:
    text = text.strip()
    if not re.fullmatch(r"\d{1,15}", text, re.ASCII) or int(text) <= 0:
        raise AppError("금액은 1 이상의 정수여야 합니다.", "쉼표 없이 숫자만 입력하세요. 예: 15000")
    return int(text)


def parse_name(text: str) -> str:
    text = text.strip()
    if not text or re.search(r"[\s,|]", text):
        raise AppError("카테고리명이 올바르지 않습니다.", "공백, 쉼표, | 없이 한 글자 이상 입력하세요. 예: food")
    return text


def parse_tags(text: str) -> list[str]:
    """쉼표로 나누고, 빈 태그와 중복을 없앤다(순서 유지)."""
    return list(dict.fromkeys(tag.strip() for tag in text.split(",") if tag.strip()))


@dataclass(frozen=True)
class Transaction:
    """거래 한 건. frozen이라 수정은 항상 새 객체를 만들어 교체한다."""

    id: str
    type: str
    date: str
    amount: int
    category: str
    memo: str
    tags: list[str]

    @property
    def sort_key(self) -> tuple[str, int]:
        """날짜순, 같은 날이면 등록순."""
        return self.date, int(self.id.removeprefix("TX-"))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Recurring:
    """매달 반복되는 거래의 규칙."""

    id: str
    day: int
    type: str
    amount: int
    category: str
    memo: str


@dataclass(frozen=True)
class Filters:
    """검색 조건. None은 '상관없음'."""

    date_from: str | None = None
    date_to: str | None = None
    category: str | None = None
    type: str | None = None
    keyword: str | None = None
    tag: str | None = None

    def __post_init__(self) -> None:
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise AppError("시작 날짜가 종료 날짜보다 늦습니다.", "--from 과 --to 의 순서를 확인하세요.")

    def match(self, tx: Transaction) -> bool:
        # YYYY-MM-DD는 문자열로 비교해도 날짜 순서와 같다
        return (
            (self.date_from is None or tx.date >= self.date_from)
            and (self.date_to is None or tx.date <= self.date_to)
            and (self.category is None or tx.category == self.category)
            and (self.type is None or tx.type == self.type)
            and (self.keyword is None or self.keyword.lower() in tx.memo.lower())
            and (self.tag is None or self.tag in tx.tags)
        )


@dataclass(frozen=True)
class Summary:
    """월별 요약 결과."""

    month: str
    count: int
    income: int
    expense: int
    top: list[tuple[str, int]]
    budget: int | None

    @property
    def balance(self) -> int:
        return self.income - self.expense

    @property
    def usage(self) -> float | None:
        return None if self.budget is None else self.expense / self.budget * 100
