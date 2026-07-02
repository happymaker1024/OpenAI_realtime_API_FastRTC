from dataclasses import dataclass   # 데이터 보관용 클래스를 짧게 정의하는 표준 도구
from enum import Enum               # 정해진 선택지만 허용하는 '열거형'을 만드는 표준 도구

from voice_agent.domain.audio_frame import AudioFrame  # 같은 도메인 안의 값객체를 가져온다

class Role(str, Enum):
    """발화 주체: 사용자 또는 어시스턴트."""
    USER = "user"
    ASSISTANT = "assistant"


@dataclass(frozen=True)
class Turn:
    """대화의 한 턴(발화 한 번)."""
    role: Role  # 발화 주체
    text: str   # 발화 내용

    # audio: 음성 데이터가 있을 수도(AudioFrame), 없을 수도(None) 있다.
    # 기본값 None 을 줬으므로 audio 를 생략하면 자동으로 '없음' 처리된다.
    # ※ 기본값 있는 필드(audio)는 기본값 없는 필드(role, text) '뒤에' 와야 한다(파이썬 규칙).
    audio: AudioFrame | None = None
