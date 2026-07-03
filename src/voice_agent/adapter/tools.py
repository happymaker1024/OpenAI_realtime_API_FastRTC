import json                                  # 결과를 JSON 문자열로 만들기 위해
from datetime import datetime                # 실제 현재 시각을 얻기 위해

from voice_agent.domain.tool_spec import ToolSpec   # 도구 명세(2교시 값객체)
from voice_agent.adapter.safe_math import safe_calculate   # 파일 위쪽 import에 추가
from voice_agent.domain.tool_guard import check_required   # 파일 위쪽 import에 추가


def get_current_time() -> str:
    """지금 시각을 사람이 읽는 문자열로 돌려준다(예: '오후 3시 12분')."""
    now = datetime.now()                     # 실행 순간의 실제 시각
    return now.strftime("%p %I시 %M분")       # %p=오전/오후, %I=12시간제 시, %M=분

_WEEKDAY_NAMES = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"]


def get_current_date() -> str:
    """지금 날짜를 사람이 읽는 문자열로 돌려준다(예: '7월 2일 금요일')."""
    now = datetime.now()                     # 실행 순간의 실제 시각
    weekday = _WEEKDAY_NAMES[now.weekday()]  # datetime.weekday(): 월=0 ... 일=6
    return now.strftime(f"%m월 %d일 {weekday}")


def get_weather(city: str) -> str:
    """(데모) 주어진 도시의 날씨를 돌려준다. 실제 API 대신 고정 문구를 쓴다."""
    # 실제 서비스라면 여기서 날씨 API를 호출한다(선택 미션에서 교체).
    return f"{city}의 날씨는 맑고 기온은 22도입니다. (데모 데이터)"

def calculate(expression: str) -> str:
    """수식을 안전하게 계산해 결과를 문자열로 돌려준다."""
    value = safe_calculate(expression)       # 허용 안 된 식이면 여기서 ValueError
    # 3.0처럼 정수로 떨어지면 소수점을 떼서 깔끔하게(11.0 → "11").
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value)

# 이름 → 실제 함수 로 이어주는 표. run_tool이 여기서 함수를 찾아 부른다.
TOOL_HANDLERS = {
    "get_current_time": get_current_time,
    "get_current_date": get_current_date,
    "get_weather": get_weather,
    "calculate": calculate,                  # ← 추가
}


# 모델에게 알려줄 '도구 명세' 목록. name/description/parameters로 구성.
#  - description: 모델이 '언제 이 도구를 쓸지' 판단하는 근거.
#  - parameters: 입력 형식(여기선 property 이름 → 타입).
TOOL_SPECS = [
    ToolSpec(
        name="get_current_time",
        description="현재 시각을 알려준다. 사용자가 지금 몇 시인지 물을 때 사용.",
        parameters={},                       # 입력 없음
    ),
    ToolSpec(
        name="get_current_date",
        description="현재 날짜와 요일을 알려준다. 사용자가 오늘 몇일이야 라고 물을 때 사용.",
        parameters={},   # 월, 일, 요일 
    ),
    ToolSpec(
        name="get_weather",
        description="특정 도시의 현재 날씨를 알려준다. 날씨를 물을 때 사용.",
        parameters={"city": {"type": "string"}},   # city: 문자열 하나
    ),
        # ... get_current_time, get_weather (8교시) ...
    ToolSpec(
        name="calculate",
        description="사칙연산 수식을 계산한다. 사용자가 계산을 요청할 때 사용.",
        parameters={"expression": {"type": "string"}},
    ),
]

# 이름 → 명세. 검증(check_required)에 쓴다.
_SPEC_BY_NAME = {spec.name: spec for spec in TOOL_SPECS}

def run_tool(name: str, arguments: dict) -> str:
    """이름으로 함수를 찾아 arguments로 실행하고, 결과를 JSON 문자열로 돌려준다."""
    handler = TOOL_HANDLERS.get(name)        # 이름에 해당하는 함수 찾기
    if handler is None:                      # 없으면 에러를 담아 안전하게 반환
        return json.dumps({"error": f"unknown tool: {name}"}, ensure_ascii=False)
        # 🛡️ 가드레일: 실행 전에 필수 인자를 검증한다.
    spec = _SPEC_BY_NAME.get(name)
    if spec is not None:
        errors = check_required(spec, arguments)
        if errors:                                       # 하나라도 위반이면
            return json.dumps({"error": "; ".join(errors)}, ensure_ascii=False)

    try:
        result = handler(**arguments)
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        return json.dumps({"error": str(exc)}, ensure_ascii=False)
    return json.dumps({"result": result}, ensure_ascii=False)