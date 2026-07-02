import asyncio

from fastrtc import AsyncStreamHandler
from websockets.exceptions import ConnectionClosed

from voice_agent.adapter.async_realtime import AsyncRealtimeSession
from voice_agent.adapter.async_websocket import AsyncWebSocketConnection
from voice_agent.adapter.transcript import extract_transcript_delta, extract_error_message
from voice_agent.domain.audio_frame import AudioFrame
from voice_agent.domain.session_config import SessionConfig


class RealtimeVoiceHandler(AsyncStreamHandler):
    """마이크 오디오를 Realtime으로 흘려보내고, 응답 자막을 터미널에 출력한다."""

    def __init__(self):
        # 입력 오디오를 24kHz로 받아 Realtime의 24kHz PCM에 맞춘다.
        super().__init__(input_sample_rate=24000)
        self._session: AsyncRealtimeSession | None = None

    def copy(self) -> "RealtimeVoiceHandler":
        # 접속자마다 새 핸들러 인스턴스
        return RealtimeVoiceHandler()

    async def start_up(self) -> None:
        # Realtime에 연결하고 오디오 세션을 연 뒤, 이벤트 읽기 루프를 돈다.
        # (start_up은 스트림당 한 번 호출되며, 여기서 계속 이벤트를 읽어도 된다.)
        config = SessionConfig()
        conn = await AsyncWebSocketConnection.connect(model=config.model)
        self._session = AsyncRealtimeSession(connection=conn)
        await self._session.open(config)
        print("[연결됨] Realtime 세션 시작", flush=True)
        await self._read_events()

    async def _read_events(self) -> None:
        # 자막·오류를 헬퍼로 판정하고, 핸들러는 출력만 맡는다.
        try:
            async for event in self._session.events():
                text = extract_transcript_delta(event)
                if text:
                    print(text, end="", flush=True)
                    continue
                error = extract_error_message(event)
                if error:
                    print(f"\n[오류] {error}", flush=True)
                elif event.get("type") == "response.done":
                    print(flush=True)   # 한 응답이 끝나면 줄바꿈
        except ConnectionClosed:
            # 중지/새로고침 등으로 세션이 닫히면 조용히 종료 (정상 상황)
            print("[종료] 세션이 닫혔습니다", flush=True)

    async def receive(self, frame) -> None:
        # FastRTC가 마이크 프레임이 올 때마다 호출한다.
        # frame = (sample_rate, numpy 배열) 튜플.
        if self._session is None:
            return   # 아직 연결 준비 전이면 조용히 건너뜀
        sample_rate, array = frame
        # numpy 오디오 배열을 Realtime이 원하는 'PCM16 바이트'로 변환한다:
        #   .squeeze()        : (1, N) 같은 불필요한 차원을 없애 1차원으로
        #   .astype("<i2")    : 리틀엔디언 16비트 정수(int16)로 형변환 ("<"=리틀엔디언, "i2"=2바이트 정수)
        #   .tobytes()        : 숫자 배열을 실제 바이트열로
        pcm = array.squeeze().astype("<i2").tobytes()
        # AudioFrame(도메인 값객체)에 담아 세션으로 보낸다.
        await self._session.send_audio(AudioFrame(sample_rate=sample_rate, data=pcm))

    async def emit(self):
        # ⚠️ 중요: emit은 반드시 await로 이벤트 루프에 '양보'해야 한다.
        # 그냥 return None 하면 루프가 굶어 start_up의 연결까지 멈춘다(FastRTC 함정).
        # 5교시엔 재생하지 않으므로 잠깐 sleep 후 None을 반환한다. (재생은 6교시)
        await asyncio.sleep(0.02)
        return None

    async def shutdown(self) -> None:
        if self._session is not None:
            await self._session.close()