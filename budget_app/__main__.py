"""python -m budget_app 으로 실행되는 진입점."""
import sys

# 현재 파일과 같은 폴더(패키지)에 있는 cli.py 파일에서 main이라는 함수를 가져옵니다.
# 상위 폴더에서 -m 옵션(모듈 실행)으로 실행해야 합니다. (python -m budget_app)
from .cli import main

"""
main() 함수가 끝나면서 반환하는 값(보통 정상 종료면 0, 오류면 1 등 숫자)을
sys.exit(...)에 넘겨, 터미널에 "이 프로그램이 정상적으로 끝났는지, 에러로 끝났는지"
알려주며 프로세스를 종료합니다.
"""
sys.exit(main())
