"""데이터 구조와 값 검증. 파일이나 화면은 알지 못한다."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

from .errors import AppError

TYPES = ("income", "expense")


"""
parse_date 함수는 사용자가 입력한 문자열이 정확한 YYYY-MM-DD 형식의
실제 존재하는 날짜인지 2단계(정규표현식 + 달력 검증)로 확인하고,
잘못된 경우 안내 메시지와 힌트가 담긴 AppError를 발생시키는 검증 함수입니다.
"""
def parse_date(text: str) -> str:
    text = text.strip()
    """
    1. 1단계: 정규표현식(Regex)으로 형식 검사
        • re.fullmatch(r"\d{4}-\d{2}-\d{2}", text, re.ASCII): 
          문자열 전체가 숫자 4자리 - 숫자 2자리 - 숫자 2자리 패턴과 정확히 일치하는지 확인합니다.
        • re.ASCII 옵션은 아라비아 숫자(0-9)만 숫자로 인정하도록 제한합니다.
        • (왜 필요한가요?) 파이썬 버전에 따라 date.fromisoformat()이 "20270101"처럼 하이픈(-)이 없는 형태도 통과시키는 경우가 있어서,
          반드시 YYYY-MM-DD 형식을 강제하기 위해 먼저 거르는 것입니다.
          형식이 맞지 않으면 일부러 raise ValueError를 일으켜 아래 except 블록으로 보냅니다.
        
    2. 2단계: 실제 달력 날짜인지 유효성 검사
        • date.fromisoformat(text): 파이썬 표준 라이브러리 datetime.date의 기능으로, 문자열을 실제 날짜 객체로 변환해 봅니다.
        • 1단계를 통과한 "2027-02-30"(2월 30일)이나 "2027-13-01"(13월) 같은 달력에 없는 가짜 날짜가 들어오면 파이썬이 자동으로 ValueError를 발생시킵니다.
    
    3. except ValueError:
        • 1단계나 2단계 중 하나라도 실패하면 AppError를 발생시켜 사용자에게 친절한 안내 메시지를 보여주고, 힌트까지 제공합니다.
    
    4. return text:
        • 모든 검증을 통과하면 그대로 입력 문자열을 반환합니다.
    """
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


"""
parse_tags 함수는 사용자가 쉼표(,)로 구분해 입력한 태그 문자열을 쪼갠 뒤,
앞뒤 공백과 빈 항목을 제거하고, 입력한 순서를 그대로 유지한 채 중복만 깔끔하게 없애서
문자열 리스트(list[str])로 돌려주는 함수입니다.
"""
def parse_tags(text: str) -> list[str]:
    """
    • for tag in text.split(","): 1단계에서 자른 조각들을 하나씩 꺼냅니다.
    
    • if tag.strip(): 꺼낸 조각의 앞뒤 공백을 지웠을 때(strip()), 
      내용이 남아 있는 경우(참, Truthy)만 통과시킵니다.
	  " "처럼 공백만 있거나 ""처럼 빈 문자열은 .strip() 결과가 ""(거짓, Falsy)이 되므로
      자동으로 버려집니다. (엔터만 쳤을 때 빈 리스트 []가 되는 이유입니다.)
      
    • tag.strip(): 통과된 유효한 태그의 앞뒤 공백을 제거해 깔끔하게 다듬습니다.
      (예: " 커피 " ➔ "커피")
    """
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
