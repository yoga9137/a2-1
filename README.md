# 🚀 나만의 용돈 기입장 프로그램 만들기

## 🗂️ 미션 소개

> Python으로 파일 입출력 기반의 가계부 콘솔 프로그램을 구현하는 과제입니다.

> 터미널에서 명령어를 입력해 내역을 추가하고(add), 목록을 조회하며(list), 특정 조건으로 검색하고(search), 월별 요약과 카테고리 리포트를 출력하고(summary), 데이터를 내보내고(export), 기존 파일을 가져오는(import) 기능을 구현합니다.  

> 데이터는 프로그램 종료 후에도 유지되도록 JSONL 또는 CSV 파일로 영구 저장합니다.  
또한, 저장 파일을 한 번에 모두 읽지 않고 _**제너레이터**_ 로 스트리밍 처리하며,
_**데코레이터**_ 로 공통 기능(예외 처리, 실행 로그, 실행 시간 측정 등)을 분리합니다.  

> _**타입 힌트**_ 를 적용해 함수와 데이터 구조의 계약을 명확히 하고, 모듈 분리로 유지보수 가능한 구조로 설계합니다. Python 표준 라이브러리만 사용하여 만듭니다.

## 📌 진행 상태

필수 기능 10가지 기능이 정상 동작하고, 보너스 과제를 구현합니다.

## 🗂️ 실행 방법

Python 3.10 이상이면 되고, 저장소 루트에서 실행합니다.

```bash
# Python 버전 확인.
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 --version
Python 3.12.3

# 사용할 수 있는 전체 명령어 보기.(--help).
# 상위 폴더에서 -m 옵션(모듈 실행)으로 실행해야 합니다.
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app --help
usage: python -m budget_app [-h] [--data-dir DATA_DIR] <command> ...

파일 기반 콘솔 가계부

positional arguments:
  <command>
    add                거래를 대화형으로 추가한다
    list               최신순 목록
    search             조건 검색
    summary            월별 요약
    update             지정한 항목만 수정한다(옵션 방식)
    delete             거래 삭제
    budget             월 예산
    category           카테고리 관리
    export             CSV로 내보내기
    import             CSV에서 가져오기
    backup             저장 파일 백업(보너스)
    recurring          반복 내역(보너스)

options:
  -h, --help           show this help message and exit
  --data-dir DATA_DIR  저장 폴더 (기본: ./data)

# 개별 명령어 사용방법 보기.(예:add).
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app add -help
usage: python -m budget_app add [-h] [--data-dir DATA_DIR]

거래를 대화형으로 추가한다

options:
  -h, --help           show this help message and exit
  --data-dir DATA_DIR  저장 폴더 (기본: ./data)
```

## 🗂️ 주요 명령

실행 예시 (`examples/import.csv`를 가져온 뒤)

```bash
# 1. 거래 추가(add).대화형 입력.
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app add
날짜(YYYY-MM-DD): 2028-15-27
[오류] 날짜 형식이 올바르지 않습니다 (YYYY-MM-DD).
[힌트] 예: 2024-01-15
날짜(YYYY-MM-DD): 2028-12-27
타입(income/expense): expense
카테고리(food, transport, rent, salary, etc, game): game
금액(양수): 50000
메모(선택): LOL
태그(쉼표로 구분, 없으면 엔터): 게 임비
[저장 완료] id=TX-000011

# 2. 거래 목록(list).
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app list --limit 3
id        | 날짜       | 타입    | 카테고리     |          금액 | 메모
--------------------------------------------------------------------
TX-000011 | 2028-12-27 | expense | game         |        50,000 | LOL #임비
TX-000001 | 2026-12-28 | expense | food         |        12,000 | 짬뽕 #점심식비
TX-000002 | 2026-12-27 | income  | salary       |       300,000 | 강사비 #초등학교

# 3. 거래 검색(search).
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app search --from 2026-01-01 --to 2026-12-31 --category food --q 점심 --tag meal
데이터 없음
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app search --from 2026-01-01 --to 2026-12-31 --category food
id        | 날짜       | 타입    | 카테고리     |          금액 | 메모
--------------------------------------------------------------------
TX-000001 | 2026-12-28 | expense | food         |        12,000 | 짬뽕 #점심식비
TX-000010 | 2026-12-15 | expense | food         |        45,000 | 장보기, 과일 #meal #home
TX-000006 | 2026-12-15 | expense | food         |        45,000 | 장보기, 과일 #meal #home

# 4. 월별 요약(summary).
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app summary --month 2026-12 --top 3
총 수입: 6,300,000원
총 지출: 442,000원
잔액: 5,858,000원

지출 TOP 3
1) rent 300,000원
2) food 102,000원
3) transport 40,000원

# 5. 예산 설정/조회(budget).
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app budget set --month 2026-12 --amount 3000000
[저장 완료] 2026-12 예산 3,000,000원
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app summary --month 2026-12 --top 3
총 수입: 6,300,000원
총 지출: 442,000원
잔액: 5,858,000원
예산: 3,000,000원 (사용률 14.7%)

지출 TOP 3
1) rent 300,000원
2) food 102,000원
3) transport 40,000원

# 6. 카테고리 관리(category).(add,list,remove).
python -m budget_app category list                                
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app category list
- food
- transport
- rent
- salary
- etc
- game
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app category add
카테고리명: 취미 
[저장 완료] category=취미
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app category remove
카테고리명: game
[오류] 사용 중인 카테고리는 삭제할 수 없습니다: game
[힌트] search --category game 로 찾아 update 로 카테고리를 먼저 바꾸세요.
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app category remove
카테고리명: etc
[삭제 완료] category=etc

# 7. 거래 수정(update).(id는 대소문자 구분, 옵션 방식으로 고정).
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app update --id tx-000007 --memo 12월급여
[오류] 없는 데이터입니다: tx-000007
[힌트] python -m budget_app list 로 id를 확인하세요.
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app update --id TX-000007 --memo 12월급여
[수정 완료] id=TX-000007
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app list
id        | 날짜       | 타입    | 카테고리     |          금액 | 메모
--------------------------------------------------------------------
TX-000011 | 2028-12-27 | expense | game         |        50,000 | LOL #임비
TX-000001 | 2026-12-28 | expense | food         |        12,000 | 짬뽕 #점심식비
TX-000002 | 2026-12-27 | income  | salary       |       300,000 | 강사비 #초등학교
TX-000010 | 2026-12-15 | expense | food         |        45,000 | 장보기, 과일 #meal #home
TX-000006 | 2026-12-15 | expense | food         |        45,000 | 장보기, 과일 #meal #home
TX-000009 | 2026-12-12 | expense | transport    |        20,000 | 교통카드 충전
TX-000005 | 2026-12-12 | expense | transport    |        20,000 | 교통카드 충전
TX-000008 | 2026-12-05 | expense | rent         |       150,000 | 월세 #fixed
TX-000004 | 2026-12-05 | expense | rent         |       150,000 | 월세 #fixed
TX-000007 | 2026-12-01 | income  | salary       |     3,000,000 | 12월급여

# 8. 거래 삭제(delete).
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app delete --id TX-000004
[삭제 완료] id=TX-000004
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app list
id        | 날짜       | 타입    | 카테고리     |          금액 | 메모
--------------------------------------------------------------------
TX-000011 | 2028-12-27 | expense | game         |        50,000 | LOL #임비
TX-000001 | 2026-12-28 | expense | food         |        12,000 | 짬뽕 #점심식비
TX-000002 | 2026-12-27 | income  | salary       |       300,000 | 강사비 #초등학교
TX-000010 | 2026-12-15 | expense | food         |        45,000 | 장보기, 과일 #meal #home
TX-000006 | 2026-12-15 | expense | food         |        45,000 | 장보기, 과일 #meal #home
TX-000009 | 2026-12-12 | expense | transport    |        20,000 | 교통카드 충전
TX-000005 | 2026-12-12 | expense | transport    |        20,000 | 교통카드 충전
TX-000008 | 2026-12-05 | expense | rent         |       150,000 | 월세 #fixed
TX-000007 | 2026-12-01 | income  | salary       |     3,000,000 | 12월급여

# 9. 가져오기/내보내기(import/export).
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app import --from ./examples/import.csv 
[완료] imported=6, skipped=0
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app export --out ./examples/export.csv --month 2026-12
[완료] examples/export.csv (6 records)
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ ls -l ./examples/
total 8
-rw-r--r-- 1 jmhwang jmhwang 360 Dec 28 18:24 export.csv
-rw-r--r-- 1 jmhwang jmhwang 360 Dec 28 18:21 import.csv

# 10. 추가 조건(최종 결과물의 필수 구성).

# 1) 데이터는 3개 이상 파일로 영구 저장됨.
jmhwang@DESKTOP-G3J6LO3:~/a2-1/data$ ls -l
total 20
-rw-r--r-- 1 jmhwang jmhwang 2617 Dec 28 17:44 budget.log
-rw------- 1 jmhwang jmhwang   40 Dec 28 16:48 budgets.jsonl
-rw------- 1 jmhwang jmhwang  127 Dec 28 17:35 categories.jsonl
-rw------- 1 jmhwang jmhwang   13 Dec 28 16:39 sequence.jsonl
-rw------- 1 jmhwang jmhwang 1292 Dec 28 17:43 transactions.jsonl

# 2) README.md에 실행 방법, 저장 파일 위치/형식, 주요 명령 예시,
# import/export CSV 파일의 스키마가 포함되어 있습니다.
```

## 🗂️ 저장 파일 위치 및 형식

기본 위치는 `./data`이고 `--data-dir <폴더>`로 바꾼다. 형식은 JSONL(한 줄에 JSON 하나) 입니다.

| 파일 | 내용 |
| --- | --- |
| `transactions.jsonl` | 거래. 항상 날짜 오름차순으로 유지 |
| `categories.jsonl` | 카테고리. 비어 있으면 기본 5종(food, transport, rent, salary, etc) 자동 생성 |
| `budgets.jsonl` | 월별 예산 |
| `recurring.jsonl` | 반복 내역 규칙 |
| `sequence.jsonl` | 마지막 거래 번호. 지운 번호를 다시 쓰지 않기 위함 |
| `budget.log` | 실행 기록과 예상 못한 오류 |

### CSV 형식 (UTF-8, 첫 줄은 헤더)

| 열 | 필수 | 설명 |
| --- | --- | --- |
| date | Y | YYYY-MM-DD |
| type | Y | income / expense |
| category | Y | 등록된 카테고리 |
| amount | Y | 양의 정수 |
| memo | N | 문자열 |
| tags | N | 쉼표로 구분 |

가져올 때 잘못된 행은 이유를 알리고 건너뛴다. 같은 파일을 두 번 가져오면 두 번 등록된다.

`examples/import.csv`의 마지막 행(`2026-12-99`)은 건너뛰기를 확인하려고 일부러 넣은 잘못된 날짜다. 위의 실행 예시는 이 행을 넣기 전의 기록이고, 지금 가져오면 아래처럼 나온다.

```text
$ python3 -m budget_app import --from examples/import.csv
[건너뜀] 8행: 날짜 형식이 올바르지 않습니다 (YYYY-MM-DD).
[완료] imported=6, skipped=1
```

## 🗂️ 보너스 과제.

```bash
# 1) 백업 기능.
# backup 실행 시 타임스탬프가 포함된 백업 파일을 생성.
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app backup
[완료] data/backups/20261228-182813-004158

# 2) 반복 내역 기능.
# 월급/월세처럼 반복되는 내역을 등록하고, 특정 월에 자동 생성.
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app recurring add --day 25 --type expense --category salary --amount 150000
[저장 완료] id=RC-001

# 특정 월에 자동 생성.(두 번 실행해도 한 번만 생성).
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app recurring apply --month 2026-11 
[완료] 2026-11 반복 내역 1건 생성
jmhwang@DESKTOP-G3J6LO3:~/a2-1$ python3 -m budget_app list
id        | 날짜       | 타입    | 카테고리     |          금액 | 메모
--------------------------------------------------------------------
TX-000001 | 2026-12-28 | expense | food         |        12,000 | 짬뽕 #점심식비
TX-000002 | 2026-12-27 | income  | salary       |       300,000 | 강사비 #초등학교
TX-000003 | 2026-12-15 | expense | food         |        45,000 | 장보기, 과일 #meal #home
TX-000004 | 2026-12-12 | expense | transport    |        20,000 | 교통카드 충전
TX-000005 | 2026-12-10 | expense | rent         |       250,000 | 월세 #자취방
TX-000006 | 2026-12-01 | income  | salary       |     3,000,000 | 12월급여
TX-000007 | 2026-11-25 | expense | etc          |       150,000 | #recurring:RC-001
```

## 🗂️ 폴더 구조

```text
a2-1
├── budget_app/
│   ├── cli.py          # 명령 해석, 대화형 입력(실제 main)
│   ├── services.py     # 업무 규칙(요약, 예산, 반복, CSV)
│   ├── storage.py      # 파일 읽기·쓰기
│   ├── models.py       # 데이터 구조와 값 검증
│   ├── decorators.py   # 오류 처리, 실행 기록
│   ├── formatter.py    # 표 정렬
│   ├── errors.py       # 오류, 힌트 보여줌
│   └── __main__.py     # main 실행.
│
├── examples/import.csv
└── tests/test_budget_app.py
```

## 🗂️ 종료 코드

| 코드 | 의미 |
| --- | --- |
| 0 | 정상 |
| 1 | 처리 중 오류(없는 id, 파일 문제 등) |
| 2 | 명령 형식 오류 |
| 130 | 입력 도중 중단 |

## 🗂️ 평가 때 설명할 내용

**Q. 계층마다 책임이 무엇인가?**

`models`는 값이 올바른지, `storage`는 파일에 어떻게 쓰는지, `services`는 업무 규칙, `cli`는 사용자와의 대화만 맡는다. 저장 형식을 바꾸면 `storage.py`만 고치면 된다.

**Q. 제너레이터로 스트리밍하는 이유는?**

`yield`는 값을 하나 내보내고 멈췄다가 다음 요청 때 이어 간다. `read_jsonl_reversed`는 파일 끝에서부터 8KB씩 읽어 `list --limit 5`면 끝부분만 읽고 멈춘다. 그래서 파일이 커져도 메모리가 거의 늘지 않는다.

**Q. 정렬하지 않는데 어떻게 최신순인가?**

쓸 때 항상 날짜순을 지킨다. `rewrite`가 기존 파일과 새 거래를 `heapq.merge`로 합쳐 저장하므로 읽을 때는 뒤에서부터 읽기만 하면 된다. 대신 추가할 때마다 파일을 다시 쓰는 O(n) 비용이 든다.

**Q. 저장 도중 프로그램이 꺼지면?**

`write_atomic`이 임시 파일에 모두 쓴 다음 `os.replace`로 한 번에 바꾼다. 결과는 옛 파일 아니면 새 파일이고, 반쯤 쓰인 파일은 생기지 않는다.

**Q. 데코레이터로 무엇을 분리했는가?**

`handle_errors`는 예외를 "원인 + 힌트"와 종료 코드로 바꾸고, `log_execution`은 실행 시간을 기록한다. 모든 명령 함수에 같은 코드를 반복하지 않아도 된다.

**Q. 타입 힌트의 이점은?**

`search(self, filters: Filters) -> Iterator[Transaction]`만 봐도 무엇을 넣고 무엇을 받는지 안다. 결과가 리스트가 아니라 한 번만 순회할 수 있는 값이라는 점도 드러난다.

## 🗂️ IT 전문 용어 정리

이 미션에 나오는 용어를 처음 보는 사람도 이해할 수 있게 풀어 썼다.

| 용어 | 설명 |
| --- | --- |
| CLI | Command Line Interface. 마우스 대신 명령어를 입력해 쓰는 프로그램 방식이다. |
| 모듈 | 관련된 코드를 모아 둔 파일이다. 나눠 두면 고칠 곳을 찾기 쉽다. |
| JSONL | 한 줄에 JSON 데이터를 하나씩 적는 파일 형식이다. 파일 전체를 읽지 않고 한 줄씩 처리하기 좋다. |
| CSV | 값을 쉼표로 구분해 적는 표 형식의 텍스트 파일이다. 엑셀에서도 열 수 있다. |
| CRUD | Create(등록), Read(조회), Update(수정), Delete(삭제)의 앞 글자다. 데이터를 다루는 기본 네 가지 동작을 뜻한다. |
| 제너레이터 | 값을 한꺼번에 만들지 않고 필요할 때 하나씩 내보내는 파이썬 함수다. `yield`를 쓰며 메모리를 적게 쓴다. |
| 스트리밍 처리 | 데이터를 전부 불러오지 않고 조금씩 흘려보내며 처리하는 방식이다. 큰 파일도 적은 메모리로 다룰 수 있다. |
| 데코레이터 | 함수의 코드를 고치지 않고 앞뒤에 기능을 덧붙이는 파이썬 문법이다. `@이름`을 함수 위에 붙여 쓴다. |
| 타입 힌트 | 변수와 함수가 어떤 종류의 값을 주고받는지 적어 두는 표시다. 읽기 쉬워지고 편집기가 실수를 미리 찾아 준다. |
| dataclass | 여러 값을 묶는 클래스를 짧게 만들 수 있게 해 주는 파이썬 기능이다. |
| 원자적 교체 | 작업이 전부 끝나거나 전혀 일어나지 않게 하는 방법이다. 새 파일을 다 쓴 뒤 한 번에 바꿔치기해 중간에 깨지는 일을 막는다. |
| 종료 코드 | 프로그램이 끝나면서 남기는 숫자다. 0은 정상, 0이 아닌 값은 오류를 뜻한다. |

<br>
<br>

# 🚀 파이썬 가계부 콘솔 프로그램 핵심 개념 정리

세 가지 핵심 요구사항(**제너레이터 스트리밍 처리**, **데코레이터 공통 기능 분리**, **타입 힌트 계약 명시**)은 실무에서도 코드 품질과 성능을 높이기 위해 가장 중요하게 다루는 파이썬 패턴입니다.


## 🗂️ 1. 제너레이터로 스트리밍 처리하기

> **"책을 통째로 외우지 않고, 한 줄씩 손가락으로 짚어가며 읽기"**

* **왜 쓰나요?**
  * 보통 `f.readlines()`로 파일을 읽으면 가계부 내역이 100만 건일 때 **100만 건을 한꺼번에 메모리(RAM)에 올립니다.** 데이터가 커지면 프로그램이 느려지거나 뻗을 수 있습니다.

* **어떻게 동작하나요?**
  * `return` 대신 **`yield`** 키워드를 사용하면, 요청할 때마다 파일에서 **딱 1줄씩만 읽어 반환하고 잠시 멈춥니다.** 메모리를 거의 쓰지 않아 대용량 파일도 가볍게 처리할 수 있습니다.

```python
import json
from typing import Iterator

#######################################
# 제너레이터(yield) 사용 예시.
######################################## 

# 출력값으로 딕셔너리(dict)들을 하나씩 꺼낼 수 있는 반복자(Iterator)객체를 반환.
def read_budget_stream(filepath: str) -> Iterator[dict]:
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            # 전체를 리스트에 담지 않고, 한 줄씩 파싱해서 즉시 전달(yield).
            # 즉, 변환된 dict 1개를 호출한 쪽(for문)에 즉시 건네주고, 다음 줄 요청이 올 때까지 여기서 잠시 멈춥니다.
            yield json.loads(line.strip())

# 사용할 때: 한 줄씩 꺼내서 '식비'만 필터링
for item in read_budget_stream("budget.jsonl"):
    if item["category"] == "식비":
        print(item)

#######################################
# 일반함수(return) 사용 예시.
#######################################
def read_budget_all(filepath: str) -> list[dict]:
    items = []  # 1. 모든 데이터를 담을 빈 리스트 생성 (메모리 차지 시작)
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            # 2. 파일 끝까지 읽으면서 리스트에 전부 쌓아둠
            items.append(json.loads(line.strip()))
            
    # 3. 파일 읽기가 완전히 끝난 뒤, 전체 리스트를 한 번에 반환
    return items

# 사용할 때: 이미 메모리에 다 올라온 전체 리스트를 순회하며 출력
all_items = read_budget_all("budget.jsonl")
for item in all_items:
    if item["category"] == "식비":
        print(item)
```

## 🗂️ 2. 데코레이터로 공통 기능 분리하기

> **데코레이터(Decorator)는 기존 함수의 코드를 직접 수정하지 않고, 함수 실행 전후에 공통 기능(로그 기록, 에러 처리, 시간 측정 등)을 '포장지'처럼 감싸서 덧붙이는 파이썬 문법입니다.**

* **왜 쓰나요?**
  * `add`, `list`, `search`, `summary` 등 모든 기능마다 `try-except`(에러 처리)나 `time.time()`(실행 시간 측정) 코드를 똑같이 복사해서 넣으면 코드가 지저분해집니다.

* **어떻게 동작하나요?**
  * 공통 기능을 함수로 따로 만들어 두고, 원래 함수 위에 **`@데코레이터이름`** 딱 한 줄만 붙이면 실행 전후에 알아서 부가 기능을 수행해 줍니다.

1. 쉬운 비유: 선물 포장지 🎁

• 알맹이(원래 함수): add_budget() (가계부 내역을 파일에 저장하는 핵심 기능)

• 포장지(데코레이터): @log_execution (함수가 시작될 때와 끝날 때 로그를 남기는 기능)

선물 내용물(가계부 저장 로직)은 전혀 건드리지 않은 채, 겉에 포장지(@log_execution)만 씌워서 기능이 업그레이드된 새로운 함수를 만드는 원리입니다.

2. 데코레이터가 없다면 생기는 문제 (Before)

가계부의 add, search, summary 기능마다 실행 로그와 에러 처리를 넣으려면 똑같은 코드를 매번 복사·붙여넣기 해야 합니다.

```python
# 나쁜 예: 핵심 로직보다 부가 코드(try-except, print)가 더 길고 중복됨
def add_item(item: dict):
    print("[LOG] add_item 시작")
    try:
        # 실제 핵심 로직 (단 1줄)
        save_to_file(item)
    except Exception as e:
        print(f"[ERROR] 오류 발생: {e}")
    print("[LOG] add_item 종료")

def search_item(keyword: str):
    print("[LOG] search_item 시작")
    try:
        # 실제 핵심 로직
        find_in_file(keyword)
    except Exception as e:
        print(f"[ERROR] 오류 발생: {e}")
    print("[LOG] search_item 종료")
```

3. 데코레이터로 분리한 후 (After)

공통 기능을 decorators.py 같은 곳에 한 번만 만들어 두고, 필요한 함수 위에 @데코레이터이름만 붙입니다.

```python
import functools

# 1. 데코레이터 정의 (공통 포장지 만들기)
def handle_and_log(func):
    @functools.wraps(func)  # 원래 함수의 이름과 설명을 유지해주는 안전장치
    def wrapper(*args, **kwargs):
        print(f"[LOG] '{func.__name__}' 실행 시작")
        try:
            # 원래 함수 실행 (전달받은 인자 *args, **kwargs를 그대로 넘겨줌)
            result = func(*args, **kwargs)
            print(f"[LOG] '{func.__name__}' 실행 완료")
            return result
        except Exception as e:
            print(f"[ERROR] '{func.__name__}' 실행 중 오류: {e}")
            return None
    return wrapper

# 2. 데코레이터 적용 (핵심 로직만 깔끔하게 남음)
@handle_and_log
def add_item(item: dict):
    save_to_file(item)

@handle_and_log
def search_item(keyword: str):
    find_in_file(keyword)
```

## 🗂️ 3. 타입 힌트로 함수와 데이터 구조의 계약 명확히 하기

> **"택배 상자 겉면에 '취급주의 / 유리컵 2개'라고 명확히 적어두는 라벨"**

* **왜 쓰나요?**
  * 파이썬은 변수에 아무 타입이나 넣을 수 있어 편리하지만, 나중에 코드를 다시 볼 때 *"이 함수에 `amount`를 숫자로 넣어야 하나, 문자로 넣어야 하나?"* 헷갈리기 쉽습니다.

* **어떻게 동작하나요?**
  * **매개변수와 반환값의 자료형(`int`, `str` 등)**, 그리고 가계부 한 건이 어떤 모양인지(**`TypedDict`나 `dataclass`**) 코드에 명시해 두는 약속(계약)입니다. 에디터(VS Code 등)가 자동완성과 오타 검사를 해줘 실수를 크게 줄여줍니다.

```python
from typing import TypedDict

# 1. 데이터 구조의 계약: 가계부 한 줄은 반드시 이 키와 타입을 가짐
class budgetItem(TypedDict):
    date: str       # 예: "2026-12-29"
    category: str   # 예: "식비"
    amount: int     # 예: 12000 (문자열이 아닌 정수임을 명시)

# 2. 함수의 계약: budgetItem을 받아서 성공 여부(bool)를 돌려줌
def add_item(item: budgetItem) -> bool:
    # item["amount"]가 int라는 확신을 가지고 바로 계산 가능
    if item["amount"] <= 0:
        return False
    return True
```

## 💡 세 가지가 합쳐지면 어떻게 보이나요?

가계부 검색 함수 하나를 작성할 때 세 가지 개념이 아래처럼 깔끔하게 어우러집니다.

```python
@handle_errors      # 2. 데코레이터: 에러 나면 알아서 잡아줌
@measure_time       # 2. 데코레이터: 검색 속도 자동 측정
def search_by_category(filepath: str, target: str) -> Iterator[budgetItem]:  # 3. 타입 힌트
    for item in read_budget_stream(filepath):  # 1. 제너레이터: 한 줄씩 스트리밍
        if item["category"] == target:
            yield item
```

## 🗂️ AI 활용

코드, 스크립트, 문서의 초안을 AI(Claude)로 작성했습니다.
