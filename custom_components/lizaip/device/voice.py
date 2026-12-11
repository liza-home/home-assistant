"""Voice runs: the remote's microphone into Home Assistant's Assist (PROTOCOL.md §14).

Home Assistant starts and stops every run; the remote only records on command.
Audio arrives as binary frames on the device's own WebSocket and is fed to the
preferred Assist pipeline, which stops after the intent: the remote has no
speaker, so it only gets ``voice_event`` status for its display.

Only PCM (signed 16-bit little-endian, mono, 16 kHz) is decoded for now, which
is exactly what Assist takes, so nothing is transcoded.

Assist is imported where it is used: it pulls in conversation (and hassil),
which only a running Home Assistant has.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Callable, Coroutine, Mapping
from contextvars import ContextVar
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Final

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr

from ..const import DOMAIN
from ..shared.firmware import firmware_allows
from ..shared.logs import device_logger
from .protocol import (
    ERR_CONFLICT,
    ERR_LOCKED,
    ERR_NOT_FOUND,
    LizaIPProtocol,
    ProtocolError,
    fire_and_forget,
)

if TYPE_CHECKING:
    from homeassistant.components.assist_pipeline import PipelineEvent

    from .connection import LizaIPConnection

_LOGGER = logging.getLogger(__name__)

#: What Home Assistant can decode, sent in ``hello`` (§14.1).
HA_VOICE: Final[Mapping[str, tuple[Any, ...]]] = MappingProxyType(
    {"codecs": ("pcm",), "sample_rates": (16000,)},
)


def hello_voice() -> dict[str, list[Any]]:
    """HA_VOICE as the JSON object ``hello`` carries."""
    return {key: list(values) for key, values in HA_VOICE.items()}

#: Oldest firmware whose voice support Home Assistant uses (§14.1).
VOICE_MIN_FIRMWARE: Final = "11.6.0"

#: The static key whose press starts a run when its page assigns it nothing (§12).
VOICE_BUTTON: Final = "button_voice"

MAX_MS: Final = 15000
START_TIMEOUT: Final = 5.0
LISTEN_TIMEOUT: Final = 5.0
AUDIO_IDLE_TIMEOUT: Final = 5.0
STOP_TIMEOUT: Final = 2.0
STT_TIMEOUT: Final = 10.0
INTENT_TIMEOUT: Final = 30.0
RUN_TIMEOUT: Final = 60.0

SAMPLE_WIDTH: Final = 2

#: ``voice_event`` error codes the remote knows (§14.3).
ERROR_NO_TEXT: Final = "stt-no-text-recognized"
ERROR_STT: Final = "stt-failed"
ERROR_INTENT: Final = "intent-failed"
ERROR_TIMEOUT: Final = "timeout"
ERROR_CANCELLED: Final = "cancelled"

#: The button whose press is running, so its release can end the run it started.
pressing_button: ContextVar[str | None] = ContextVar("lizaip_pressing_button", default=None)


def _preferences(caps: Any, key: str) -> list[Any]:
    value = caps.get(key) if isinstance(caps, dict) else None
    return value if isinstance(value, list) else []


def negotiate(device_caps: Any) -> tuple[str, int] | None:
    """The device's most preferred codec and rate HA decodes, or ``None`` (§14.1)."""
    codec = next((c for c in _preferences(device_caps, "codecs") if c in HA_VOICE["codecs"]), None)
    rate = next(
        (r for r in _preferences(device_caps, "sample_rates") if r in HA_VOICE["sample_rates"]),
        None,
    )
    return (codec, rate) if codec is not None and rate is not None else None


def device_error_code(code: str) -> str:
    """Map an Assist pipeline error code to one the remote knows."""
    if code in (ERROR_NO_TEXT, ERROR_TIMEOUT, ERROR_CANCELLED):
        return code
    return ERROR_INTENT if code.startswith("intent-") else ERROR_STT


class VoiceRun:
    """One recording, from ``start_voice`` until the pipeline is done."""

    def __init__(
        self,
        session: VoiceSession,
        stream_id: int,
        context: Context,
        hold_button: str | None,
    ) -> None:
        self._session = session
        self._logger = session.logger
        self.stream_id = stream_id
        self.context = context
        self.hold_button = hold_button
        self._queue: asyncio.Queue[bytes | None] = asyncio.Queue()
        self._carry = b""
        self.started = False
        self.listening = False
        self.audio_ended = False
        self.done = False
        self._stop_sent = False
        self._stop_pending = False
        self._stt_done = False
        self._step_timer: asyncio.TimerHandle | None = None
        self._run_timer: asyncio.TimerHandle | None = None
        self._task: asyncio.Task[None] | None = None
        # Lock is FIFO, so messages to the remote go out in the order queued.
        self._tx_lock = asyncio.Lock()
        self._last_audio = 0.0

    # ── Audio in ──────────────────────────────────────────────────────────

    def feed(self, payload: bytes) -> None:
        if self.audio_ended or self.done:
            return
        data = self._carry + payload
        cut = len(data) - len(data) % SAMPLE_WIDTH
        data, self._carry = data[:cut], data[cut:]
        if data:
            self._queue.put_nowait(data)
        self._last_audio = asyncio.get_running_loop().time()

    async def audio(self) -> AsyncIterator[bytes]:
        while (chunk := await self._queue.get()) is not None:
            yield chunk

    def end_audio(self) -> None:
        """No more audio follows (§14.2): the pipeline may finish speech-to-text."""
        if self.audio_ended:
            return
        self.audio_ended = True
        self._queue.put_nowait(None)
        if not self.done and not self._stt_done:
            self.listening = False
            self._arm(STT_TIMEOUT)

    # ── Lifecycle ─────────────────────────────────────────────────────────

    def begin(self, pipeline: Callable[[VoiceRun], Coroutine[Any, Any, None]]) -> None:
        """The remote is recording: start the pipeline and the timers."""
        self.started = True
        loop = asyncio.get_running_loop()
        self._run_timer = loop.call_later(RUN_TIMEOUT, self.fail, ERROR_TIMEOUT)
        self._arm(LISTEN_TIMEOUT)
        self._task = asyncio.create_task(pipeline(self), name="lizaip voice run")
        self._session.register_task(self._task)
        if self._stop_pending:
            self.request_stop()

    def request_stop(self, *, cancel: bool = False) -> None:
        """End the recording; with *cancel* also abandon the run."""
        if self.done:
            return
        if cancel:
            self._send(self._stop(cancel=True))
            self._send(self._event({"stage": "error", "code": ERROR_CANCELLED}))
            self._close()
            return
        if not self.started:
            self._stop_pending = True
            return
        self._send(self._stop(cancel=False))

    def fail(self, code: str, message: str = "") -> None:
        """Report *code* to the remote and end the run (§14.5)."""
        if self.done:
            return
        self._logger.info("Voice run failed: %s %s", code, message)
        self._send(self._event({"stage": "error", "code": code, "message": message}))
        if not self.audio_ended:
            self._send(self._stop(cancel=True))
        self._close()

    def abort(self) -> None:
        """End the run without telling the remote: it is gone, or knows already."""
        self._close()

    def finish(self) -> None:
        """The pipeline is done; make sure the remote is no longer recording."""
        if self.done:
            return
        if not self.audio_ended:
            self._send(self._stop(cancel=False))
        self._close()

    def _close(self) -> None:
        self.done = True
        for timer in (self._step_timer, self._run_timer):
            if timer is not None:
                timer.cancel()
        if not self.audio_ended:
            self._queue.put_nowait(None)
        task = self._task
        if task is not None and not task.done() and task is not asyncio.current_task():
            task.cancel()
        self._session.run_ended(self)

    def _arm_idle(self) -> None:
        """Time out once no audio came for AUDIO_IDLE_TIMEOUT; frames only stamp a time."""
        self._last_audio = asyncio.get_running_loop().time()
        self._arm_idle_check(AUDIO_IDLE_TIMEOUT)

    def _arm_idle_check(self, seconds: float) -> None:
        if self._step_timer is not None:
            self._step_timer.cancel()
        self._step_timer = asyncio.get_running_loop().call_later(seconds, self._idle_check)

    def _idle_check(self) -> None:
        if self.done or not self.listening or self._stt_done:
            return
        left = self._last_audio + AUDIO_IDLE_TIMEOUT - asyncio.get_running_loop().time()
        if left > 0:
            self._arm_idle_check(left)
        else:
            self.fail(ERROR_TIMEOUT)

    def _arm(self, seconds: float) -> None:
        if self._step_timer is not None:
            self._step_timer.cancel()
        self._step_timer = asyncio.get_running_loop().call_later(
            seconds, self.fail, ERROR_TIMEOUT,
        )

    # ── Pipeline events ───────────────────────────────────────────────────

    def on_pipeline_event(self, event: PipelineEvent) -> None:
        from homeassistant.components import assist_pipeline

        if self.done:
            return
        kind = event.type
        data = event.data or {}
        if kind == assist_pipeline.PipelineEventType.STT_START:
            self.listening = True
            self._arm_idle()
            self._send(self._event({"stage": "listening"}))
        elif kind == assist_pipeline.PipelineEventType.STT_VAD_END:
            self.listening = False
            self._arm(STT_TIMEOUT)
            self._send(self._event({"stage": "speech_end"}))
            self._send(self._stop(cancel=False))
        elif kind == assist_pipeline.PipelineEventType.STT_END:
            self._stt_done = True
            self.listening = False
            self._arm(INTENT_TIMEOUT)
            text = (data.get("stt_output") or {}).get("text")
            self._logger.debug("Voice run heard: %r", text)
        elif kind == assist_pipeline.PipelineEventType.ERROR:
            self.fail(device_error_code(str(data.get("code", ""))), str(data.get("message", "")))
        elif kind in (
            assist_pipeline.PipelineEventType.INTENT_END,
            assist_pipeline.PipelineEventType.RUN_END,
        ):
            self.finish()

    # ── Messages out ──────────────────────────────────────────────────────

    def _send(self, coro: Coroutine[Any, Any, None]) -> None:
        async def _serial() -> None:
            async with self._tx_lock:
                try:
                    await coro
                except (ConnectionError, RuntimeError) as err:
                    self._logger.debug("Voice message not sent: %s", err)

        fire_and_forget(_serial())

    async def _event(self, data: dict[str, Any]) -> None:
        await self._session.protocol.send_event("voice_event", data)

    async def _stop(self, *, cancel: bool) -> None:
        """Send ``stop_voice``; its answer, or none within 2 s, is the end of audio."""
        if self._stop_sent:
            return
        self._stop_sent = True
        try:
            await self._session.protocol.send_request(
                "stop_voice", {"cancel": cancel},
                timeout=STOP_TIMEOUT, wait_while_silent=False,
            )
        except ProtocolError as err:
            if err.code != ERR_NOT_FOUND:
                self._logger.debug("stop_voice: %s", err)
        self.end_audio()


class VoiceSession:
    """Voice for one remote: what it can record, and its run, if any."""

    def __init__(self, connection: LizaIPConnection, entry: ConfigEntry) -> None:
        self._connection = connection
        self._entry = entry
        self.logger = device_logger(_LOGGER, entry)
        self.device_caps: Any = None
        self.run: VoiceRun | None = None
        self._last_stream_id = 0

    @property
    def protocol(self) -> LizaIPProtocol:
        return self._connection.protocol

    @property
    def available(self) -> bool:
        return negotiate(self.device_caps) is not None

    def register_task(self, task: asyncio.Task[Any]) -> None:
        self._connection.register_aux_task(task)

    def run_ended(self, run: VoiceRun) -> None:
        if self.run is run:
            self.run = None

    # ── From the connection ───────────────────────────────────────────────

    def set_device_caps(self, voice: Any, firmware: Any) -> None:
        """Take the ``voice`` object of a ``hello`` (absent: the remote cannot record).

        Firmware older than VOICE_MIN_FIRMWARE, or of unknown version, gets no voice.
        """
        if not firmware_allows(firmware, minimum=VOICE_MIN_FIRMWARE):
            voice = None
        self.device_caps = voice if isinstance(voice, dict) else None

    def feed(self, frame: bytes) -> None:
        """A binary frame: one ``stream_id`` byte, then audio (§14.2)."""
        run = self.run
        if run is None or not frame or frame[0] != run.stream_id:
            return
        run.feed(frame[1:])

    def on_voice_stopped(self, data: dict[str, Any]) -> None:
        run = self.run
        if run is None:
            return
        if data.get("reason") == "error":
            self.logger.info("The remote stopped recording after an error")
            run.end_audio()
            run.abort()
        else:
            run.end_audio()

    def on_release(self, button_key: str) -> None:
        """A released key ends the run its press started (hold-to-talk)."""
        run = self.run
        if run is not None and run.hold_button == button_key:
            run.request_stop()

    def on_disconnect(self) -> None:
        if self.run is not None:
            self.run.abort()

    # ── Starting and stopping ─────────────────────────────────────────────

    def _next_stream_id(self) -> int:
        self._last_stream_id = self._last_stream_id % 255 + 1
        return self._last_stream_id

    async def async_start(
        self, hass: HomeAssistant, context: Context, *, hold_button: str | None = None,
    ) -> None:
        """Have the remote record, and feed what it hears to Assist."""
        if not self._connection.ready:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_connected")
        choice = negotiate(self.device_caps)
        if choice is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="voice_unsupported",
            )
        if self.run is not None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="voice_busy")
        # An after_dependency only: without Assist loaded there is no pipeline.
        if "assist_pipeline" not in hass.config.components:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="voice_no_pipeline",
            )
        from homeassistant.components import assist_pipeline

        try:
            assist_pipeline.async_get_pipeline(hass)
        except assist_pipeline.PipelineNotFound as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="voice_no_pipeline",
            ) from err

        codec, rate = choice
        run = VoiceRun(self, self._next_stream_id(), context, hold_button)
        # Registered before the request, so audio right behind the answer is kept.
        self.run = run
        try:
            await self.protocol.send_request(
                "start_voice",
                {"stream_id": run.stream_id, "codec": codec, "sample_rate": rate, "max_ms": MAX_MS},
                timeout=START_TIMEOUT, wait_while_silent=False,
            )
        except ProtocolError as err:
            run.abort()
            key = {ERR_CONFLICT: "voice_busy", ERR_LOCKED: "voice_locked"}.get(
                err.code, "voice_start_failed",
            )
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key=key,
                translation_placeholders={"error": str(err)},
            ) from err
        if run.done:
            return
        self.logger.debug("Voice run %d started (%s, %d Hz)", run.stream_id, codec, rate)
        run.begin(lambda r: self._pipeline(hass, r, rate))

    def stop(self, *, cancel: bool = False) -> None:
        if self.run is not None:
            self.run.request_stop(cancel=cancel)

    async def _pipeline(self, hass: HomeAssistant, run: VoiceRun, rate: int) -> None:
        from homeassistant.components import assist_pipeline, stt

        device = dr.async_get(hass).async_get_device(
            identifiers={(DOMAIN, self._entry.entry_id)},
        )
        try:
            await assist_pipeline.async_pipeline_from_audio_stream(
                hass,
                context=run.context,
                event_callback=run.on_pipeline_event,
                stt_metadata=stt.SpeechMetadata(
                    # The pipeline replaces it with its own language.
                    language="",
                    format=stt.AudioFormats.WAV,
                    codec=stt.AudioCodecs.PCM,
                    bit_rate=stt.AudioBitRates.BITRATE_16,
                    sample_rate=stt.AudioSampleRates(rate),
                    channel=stt.AudioChannels.CHANNEL_MONO,
                ),
                stt_stream=run.audio(),
                device_id=device.id if device is not None else None,
                end_stage=assist_pipeline.PipelineStage.INTENT,
            )
        except asyncio.CancelledError:
            raise
        except Exception as err:  # any pipeline failure ends the run
            self.logger.exception("Voice pipeline failed")
            run.fail(ERROR_STT, str(err))
        run.finish()
