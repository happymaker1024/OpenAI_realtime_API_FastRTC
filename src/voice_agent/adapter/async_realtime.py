import base64                          # PCM 바이트 ↔ base64 문자열 변환용 표준 라이브러리
from typing import AsyncIterator       # async 제너레이터의 반환 타입 표기

from voice_agent.adapter.async_connection import AsyncRealtimeConnection  # 저수준 연결 '약속'
from voice_agent.domain.audio_frame import AudioFrame                     # 오디오 한 조각(2교시 값객체)
from voice_agent.domain.session_config import SessionConfig              # 세션 설정 값객체


class AsyncRealtimeSession:
    """오디오를 스트리밍하는 async Realtime 세션."""

    def __init__(self, connection: AsyncRealtimeConnection):
        # 저수준 연결(진짜 WebSocket이든 가짜든)을 주입받아 보관한다.
        self._conn = connection
        self._response_active = False   # 응답 생성 진행 중 여부

    async def open(self, config: SessionConfig) -> None:
        # 오디오 입출력 세션으로 설정한다(첫 이벤트 session.update).
        # - output_modalities=["audio"]: 음성으로 응답 (자막 delta도 함께 옴)
        # - turn_detection: 서버가 말끝을 자동 감지(VAD)
        await self._conn.send_event({          # await: 전송이 끝날 때까지 양보
            "type": "session.update",
            "session": {
                "type": "realtime",
                "model": config.model,               # 설정에서 온 모델(기본 gpt-realtime)
                "output_modalities": ["audio"],      # 음성으로 응답받기
                "audio": {
                    "input": {                       # 입력(마이크) 오디오 설정
                        "format": {"type": "audio/pcm", "rate": 24000},   # 24kHz PCM
                        "turn_detection": {"type": "semantic_vad"},       # 말끝 자동 감지
                    },
                    "output": {                      # 출력(응답) 오디오 설정
                        "format": {"type": "audio/pcm", "rate": 24000},   # rate 필수!(누락 시 오류)
                        "voice": config.voice,       # 합성 음성 종류
                    },
                },
                "instructions": "You are a helpful voice assistant. 한국어로 짧고 자연스럽게 답하세요.",
            },
        })

    async def send_audio(self, frame: AudioFrame) -> None:
        # 오디오 한 조각을 Realtime에 흘려보낸다.
        # PCM 원본 바이트 → base64 문자열로 인코딩(JSON에 담아 보내려면 문자열이어야 함).
        b64 = base64.b64encode(frame.data).decode("ascii")
        await self._conn.send_event({
            "type": "input_audio_buffer.append",   # '입력 버퍼에 오디오 조각 추가' 이벤트
            "audio": b64,                          # base64로 인코딩한 오디오
        })
        # ※ commit/response.create를 우리가 안 보내도, 서버 VAD가 말끝을 감지해 알아서 응답한다.

    async def cancel_response(self) -> None:
            """진행 중인 응답 생성을 중단하도록 서버에 요청한다."""
            await self._conn.send_event({"type": "response.cancel"})

    # event loop 처리하면서 오디오 프레임 recive 함.
    async def events(self) -> AsyncIterator[dict]:
        # 서버 이벤트를 '끝없이' 하나씩 내보내는 async 제너레이터.
        # 호출한 쪽은 `async for event in session.events():` 로 받아 쓴다.
        while True:
            yield await self._conn.recv_event()   # 이벤트 하나를 받아(await) 내보낸다(yield)

    async def close(self) -> None:
        # 내부 연결을 닫는다.
        await self._conn.close()