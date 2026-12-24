# 🚀 나만의 용돈 기입장 프로그램 만들기

## 🗂️ 미션 소개

파일에 저장하는 콘솔 가계부다. 표준 라이브러리만 쓰며, 큰 파일도 한 줄씩 처리하고(제너레이터), 저장 중 멈춰도 데이터가 깨지지 않게(원자적 교체) 만들었다.

## 📌 진행 상태

필수 기능 10가지와 보너스 4가지를 구현했고 자동 테스트 13개를 통과한다. 직접 실행해 보고 설명할 수 있게 준비하면 된다.

## 🗂️ 실행 방법

Python 3.10 이상이면 설치할 것이 없다. 저장소 루트에서 실행한다.

```bash
python -m budget_app --help          # 전체 명령
python -m budget_app add --help      # 명령별 사용법
python -m unittest                   # 자동 테스트
```

## 🗂️ 주요 명령

```bash
python -m budget_app add                                          # 대화형 입력
python -m budget_app list --limit 5
python -m budget_app search --from 2024-01-01 --to 2024-01-31 --category food --q 점심 --tag meal
python -m budget_app budget set --month 2024-01 --amount 500000
python -m budget_app summary --month 2024-01 --top 3
python -m budget_app update --id TX-000001 --amount 12000         # 옵션 방식으로 고정
python -m budget_app delete --id TX-000001
python -m budget_app category list                                # add, remove도 있음
python -m budget_app import --from examples/import.csv
python -m budget_app export --out export.csv --month 2024-01
python -m budget_app backup                                       # 보너스
python -m budget_app recurring add --day 25 --type income --category salary --amount 3000000
python -m budget_app recurring apply --month 2024-02              # 두 번 실행해도 한 번만 생성
```

실행 예시 (`examples/import.csv`를 가져온 뒤):

```text
$ python -m budget_app summary --month 2024-01
총 수입: 3,000,000원
총 지출: 215,000원
잔액: 2,785,000원
예산: 200,000원 (사용률 107.5%)
[경고] 예산을 15,000원 초과했습니다.

지출 TOP 3
1) rent 150,000원
2) food 45,000원
3) transport 20,000원
```

## 🗂️ 저장 파일

기본 위치는 `./data`이고 `--data-dir <폴더>`로 바꾼다. 형식은 JSONL(한 줄에 JSON 하나)이다.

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

## 🗂️ 폴더 구조

```text
a2-1
├── budget_app/
│   ├── cli.py         # 명령 해석, 대화형 입력
│   ├── services.py    # 업무 규칙(요약, 예산, 반복, CSV)
│   ├── storage.py     # 파일 읽기·쓰기
│   ├── models.py      # 데이터 구조와 값 검증
│   ├── decorators.py  # 오류 처리, 실행 기록
│   ├── formatter.py   # 표 정렬
│   ├── errors.py
│   └── __main__.py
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

## 🗂️ AI 활용

코드, 스크립트, 문서의 초안을 AI(Claude)로 작성했다. 제출 전에 직접 실행하고 이해한 내용으로 고친다.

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
