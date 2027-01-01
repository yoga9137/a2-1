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


"""
table 함수는 거래 내역(Transaction)들을 한 건씩 스트리밍으로 받아, 
미리 정해진 칸 너비(COLUMNS)에 맞춰 줄을 정렬한 표 형태의 문자열을
한 줄씩 실시간으로 생성해 내보내는(yield) 제너레이터 함수입니다.

• rows: Iterable[Transaction]: 리스트든 제너레이터든 for문으로 하나씩 꺼낼 수 있는
  Transaction 객체들의 묶음을 입력받습니다.
  
• -> Iterator[str]: 이 함수 내부에 yield가 있으므로, 실행 시 결과를 한 번에 반환하지 않고
  문자열(str)을 하나씩 내어주는 이터레이터(제너레이터)를 반환합니다.
"""
def table(rows: Iterable[Transaction]) -> Iterator[str]:
    """한 줄씩 내보낸다. 폭이 고정이라 전체를 모으지 않아도 정렬된다."""
    header = False
    for tx in rows:
        """
        첫 번째 tx를 처리할 때 딱 한 번만 실행됩니다.
        1. COLUMNS(예: [("ID", 4), ("날짜", 10), ..., ("금액", 10), ...])에서 컬럼 이름과 칸 너비를 꺼냅니다.
        2. pad(name, size, name == "금액"): 각 컬럼 이름을 정해진 너비(size)만큼 공백으로 채워 맞춥니다.
           "금액" 컬럼일 때만 True를 넘겨 오른쪽 정렬을 하고, 나머지는 왼쪽 정렬을 합니다.
        3. " | ".join(...): 칸과 칸 사이를 " | "로 이어 붙여 첫 번째 줄(헤더)을 yield로 내보냅니다.
        4. yield "-" * 68: 바로 다음 줄로 하이픈(-) 68개짜리 구분선을 내보냅니다.
        5. header = True: 깃발을 True로 바꿔 두 번째 데이터부터는 제목 줄이 다시 나오지 않게 막습니다.
        """
        if not header:
            yield " | ".join(pad(name, size, name == "금액") for name, size in COLUMNS)
            yield "-" * 68
            header = True
            
        """
        메모와 태그 합치기 (memo):
	    • tx.tags 리스트(예: ["점심", "커피"])의 각 항목 앞에  #을 붙여 " #점심 #커피" 형태로 만든 뒤
          기존 tx.memo 뒤에 이어 붙입니다.
        """
        memo = tx.memo + "".join(f" #{tag}" for tag in tx.tags)
        
        """ f"{tx.amount:,}": 금액 숫자에 천 단위 쉼표(,)를 찍어 문자열로 바꿉니다. (예: 12000 ➔ "12,000") """
        cells = (tx.id, tx.date, tx.type, tx.category, f"{tx.amount:,}", memo.strip())
        
        """
        각 칸의 너비 맞추기 및 한 줄 완성 (yield):
        • zip(cells, COLUMNS): 데이터 값(c)과 해당 컬럼의 설정(name, size)을 1:1로 짝지어 순회합니다.
        • pad(c, size, name == "금액"): 각 데이터를 정해진 폭(size)에 맞춰 공백 패딩을 넣습니다.
          (한글은 터미널에서 2칸을 차지하므로, 이를 계산해 폭을 맞춰주는 사용자 정의 함수 pad를 사용한 것입니다.)
        • .rstrip(): 맨 마지막 컬럼(메모) 오른쪽에 불필요하게 붙은 빈 공백을 잘라내어 깔끔한 한 줄을 완성하고 yield로 내보냅니다.
        """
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
