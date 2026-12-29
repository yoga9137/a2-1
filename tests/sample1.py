
# list 리턴.
# list: 정말로 숫자, 문자, 딕셔너리 등이 뒤섞여 들어가는
# 예외적인 경우에만 최소한으로 사용할 것.
def get_items1() -> list:
    return [{"category": "식비", "amount": 10000},
            {"category": "월급", "amount": 20000}]

items = get_items1()
first = items[1]
print("1: ", first)
print("2: ", first.get("category"))


# list[dict] 리턴.
# 리스트 안에 들어갈 데이터의 형태가 정해져 있을 때 사용합니다.
# 타입 힌트를 쓰는 핵심 목적이 "안에 뭐가 들었는지 명확히 밝히는 것"이므로
# 가계부 과제에서는 list[dict](또는 list[BudgetItem])처럼
# 대괄호 안에 원소 타입을 꼭 적어주시는 것이 좋습니다.
def get_items2() -> list[dict]:
    return [{"category": "식비", "amount": 10000},
            {"category": "월급", "amount": 20000}]

items = get_items2()
first = items[0]
print("3: ", first)

# 에디터가 first를 dict로 정확히 인식함 -> .get() 등
# 자동완성 및 오타 검사 지원
print("4: ", first.get("category"))

"""
1:  {'category': '월급', 'amount': 20000}
2:  월급
3:  {'category': '식비', 'amount': 10000}
4:  식비
"""