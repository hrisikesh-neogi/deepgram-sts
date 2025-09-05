from fastapi import FastAPI, WebSocket, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import JSONResponse

import asyncio
import base64
import logging
import threading
import queue
import time
from typing import Optional

import speech_recognition as sr
import pyttsx3

from src.language_layer.orchestrator import STSOrchestrator
from src.utils import remove_md_asterisks
from src.constants.session import SESSION_ID
from src.utils.session_summary_db import save_summary, get_summary

# -----------------------------------------------------------------------------
# App & setup
# -----------------------------------------------------------------------------
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Core components
orchestrator = STSOrchestrator()
recognizer = sr.Recognizer()
engine = pyttsx3.init()

# Concurrency primitives
tts_lock = threading.Lock()
mic_lock = threading.Lock()

is_speaking = threading.Event()      # assistant is speaking via TTS
should_stop = threading.Event()      # overall session stop flag
mic_muted = threading.Event()        # mute flag (server-side)

# Queues
audio_queue: "queue.Queue[str]" = queue.Queue()  # holds text queries (transcripts)

# Thread/task handles
_audio_thread: Optional[threading.Thread] = None
_process_task: Optional[asyncio.Task] = None

# Sentinel for queue shutdown
SENTINEL = "__STOP__"

# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
class MicrophoneManager:
    """Context manager to guard the server mic (if using local STT).
    We keep this to prevent capturing while TTS is playing or when muted.
    """
    def __init__(self):
        self.mic = None
        self.source = None

    def __enter__(self):
        if is_speaking.is_set() or mic_muted.is_set() or should_stop.is_set():
            return None
        self.mic = sr.Microphone()
        self.source = self.mic.__enter__()
        return self.source

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.mic:
            self.mic.__exit__(exc_type, exc_val, exc_tb)


def listen_server_mic() -> Optional[str]:
    """Capture audio from the *server* microphone and return Google STT text.
    This path remains available, but if you're streaming client audio/Deepgram,
    you can ignore this and push transcripts via WS action 'transcript'.
    """
    if is_speaking.is_set() or mic_muted.is_set() or should_stop.is_set():
        return None
    try:
        with mic_lock:
            with MicrophoneManager() as source:
                if not source or is_speaking.is_set() or mic_muted.is_set() or should_stop.is_set():
                    return None
                logging.info("Listening for audio...")
                audio = recognizer.listen(source, phrase_time_limit=8)
                if is_speaking.is_set() or mic_muted.is_set() or should_stop.is_set():
                    return None
                return recognizer.recognize_google(audio, language="en-IN")
    except sr.WaitTimeoutError:
        return None
    except sr.UnknownValueError:
        return None
    except sr.RequestError as e:
        logging.error(f"Speech recognition error: {e}")
        return None
    except Exception as e:
        logging.error(f"Unexpected error in listen: {e}")
        return None


def speak_text(text: str) -> None:
    try:
        is_speaking.set()
        time.sleep(0.1)
        with tts_lock:
            text = remove_md_asterisks(text or "")
            engine.say(text)
            engine.runAndWait()
    except Exception as e:
        logging.error(f"TTS Error: {e}")
    finally:
        time.sleep(0.2)
        is_speaking.clear()


def get_sentiment_label(score: float) -> str:
    if score >= 0.6:
        return "Positive"
    elif score <= 0.4:
        return "Negative"
    else:
        return "Neutral"


def get_sentiment_color(score: float) -> str:
    if score >= 0.6:
        return "sentiment-positive"
    elif score <= 0.4:
        return "sentiment-negative"
    else:
        return "sentiment-neutral"


def convert_score_to_display(score: float) -> float:
    return (score - 0.5) * 2


async def process_audio(websocket: WebSocket) -> None:
    """Consumes text transcripts from audio_queue and produces assistant replies."""
    while not should_stop.is_set():
        try:
            query = audio_queue.get_nowait()
            if not query:
                continue
            if query == SENTINEL:
                break

            # stop keywords from user speech
            if query.lower().strip() in {"exit", "bye", "stop"}:
                await websocket.send_json({"role": "user", "content": query, "status": "Stopping..."})
                should_stop.set()
                break

            # User sentiment
            user_sentiment_score = orchestrator.analyze_sentiment(query)
            user_sentiment_label = get_sentiment_label(user_sentiment_score)
            user_sentiment_color = get_sentiment_color(user_sentiment_score)
            user_display_score = convert_score_to_display(user_sentiment_score)

            await websocket.send_json({
                "role": "user",
                "content": query,
                "sentiment_score": user_sentiment_score,
                "sentiment_label": user_sentiment_label,
                "sentiment_color": user_sentiment_color,
                "display_score": user_display_score,
                "status": "Processing..."
            })

            # Orchestrate
            output = orchestrator.ask(user_input=query,
                                      user_sentiment=user_sentiment_score,
                                      session_id=SESSION_ID)
            response = output['response']
            assistant_sentiment_score = output['assistant_sentiment_score']

            assistant_sentiment_label = get_sentiment_label(assistant_sentiment_score)
            assistant_sentiment_color = get_sentiment_color(assistant_sentiment_score)
            assistant_display_score = convert_score_to_display(assistant_sentiment_score)

            await websocket.send_json({
                "role": "assistant",
                "content": response,
                "sentiment_score": assistant_sentiment_score,
                "sentiment_label": assistant_sentiment_label,
                "sentiment_color": assistant_sentiment_color,
                "display_score": assistant_display_score,
                "status": "Received..."
            })

            await asyncio.sleep(0.2)
            await websocket.send_json({"status": "Speaking..."})
            speak_text(response)

        except queue.Empty:
            await asyncio.sleep(0.08)
        except Exception as e:
            logging.error(f"Error in process_audio: {e}")
            is_speaking.clear()


def audio_listener_loop() -> None:
    """Server-side mic listener loop (optional). Pushes transcripts into audio_queue."""
    while not should_stop.is_set():
        try:
            if is_speaking.is_set() or mic_muted.is_set() or should_stop.is_set():
                time.sleep(0.1)
                continue
            query = listen_server_mic()
            if query:
                audio_queue.put(query)
                logging.info(f"Received audio input: {query}")
                if query.lower().strip() in {"exit", "bye", "stop"}:
                    should_stop.set()
                    break
        except Exception as e:
            logging.error(f"Error in audio_listener_loop: {e}")
            break


# -----------------------------------------------------------------------------
# Routes
# -----------------------------------------------------------------------------
@app.get("/")
async def get(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/admin")
async def admin_dashboard(request: Request):
    """Render the admin summary dashboard."""
    try:
        summary_text = get_summary(SESSION_ID)
    except Exception:
        summary_text = ""
    return templates.TemplateResponse(
        "admin_summary.html",
        {
            "request": request,
            "summary": summary_text,
            "session_id": SESSION_ID,
            "status": "ok"
        }
    )

@app.post("/chat_summary")
async def chat_summary():
    """Generate and store summary for the session."""
    logging.info("/chat_summary endpoint hit")
    try:
        summary_text = getattr(orchestrator, "get_summary", lambda session_id: "")(SESSION_ID)
        save_summary(SESSION_ID, summary_text)
    except Exception as e:
        logging.error(f"Error generating summary: {e}")
        summary_text = ""
    return JSONResponse({"summary": summary_text, "session_id": SESSION_ID, "status": "ok"})


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket control channel.
    Expects JSON messages like {action: 'start'|'stop'|'mute'|'unmute'|'transcript'|'audio', ...}
    - 'start'   : starts the server-side mic loop (optional) and processing task
    - 'stop'    : cleanly stops everything, triggers summary, and confirms to client
    - 'mute'    : pauses server-side capture
    - 'unmute'  : resumes server-side capture
    - 'transcript': client sends a ready-made transcript string -> goes to queue
    - 'audio'   : (optional) client-streamed audio base64; here we just ignore or hook Deepgram
    """
    global _audio_thread, _process_task

    await websocket.accept()
    logging.info("WebSocket connected")

    try:
        while True:
            data = await websocket.receive_json()
            action = data.get("action")

            if action == "start":
                # Reset flags
                should_stop.clear()
                is_speaking.clear()
                mic_muted.clear()
                # Drain any residual items in queue
                try:
                    while True:
                        audio_queue.get_nowait()
                except queue.Empty:
                    pass

                # Start optional server mic thread (if you rely on local STT)
                if _audio_thread is None or not _audio_thread.is_alive():
                    _audio_thread = threading.Thread(target=audio_listener_loop, daemon=True)
                    _audio_thread.start()

                # Start processing task (async)
                loop = asyncio.get_event_loop()
                if _process_task is None or _process_task.done():
                    _process_task = loop.create_task(process_audio(websocket))

                await websocket.send_json({"status": "Listening..."})

            elif action == "transcript":
                # Client sends already-transcribed text (e.g., from Deepgram)
                text = (data.get("text") or "").strip()
                if text and not should_stop.is_set():
                    audio_queue.put(text)

            elif action == "audio":
                # Optional: handle raw audio base64 from client and forward to Deepgram here
                # We keep the hook but do not process in this example to avoid blocking.
                _ = data.get("audio")  # base64 chunk
                # If integrating Deepgram, decode and forward; on transcript callback, push to audio_queue
                # base64.b64decode(_)
                pass

            elif action == "mute":
                mic_muted.set()
                await websocket.send_json({"status": "Muted"})

            elif action == "unmute":
                mic_muted.clear()
                await websocket.send_json({"status": "Unmuted"})

            elif action == "stop":
                # Set flags first so no more inputs are accepted
                should_stop.set()
                is_speaking.clear()
                mic_muted.clear()

                # Push sentinel to terminate processor loop promptly
                try:
                    audio_queue.put_nowait(SENTINEL)
                except Exception:
                    pass

                # Wait for processing task to wrap up gracefully
                if _process_task is not None:
                    try:
                        await asyncio.wait_for(_process_task, timeout=5)
                    except asyncio.TimeoutError:
                        _process_task.cancel()
                    except Exception:
                        pass
                    finally:
                        _process_task = None

                # No reliable join for daemon thread; it will exit on flag
                _audio_thread = None

                await websocket.send_json({"status": "Stopped"})

                # Trigger summary server-side as an extra safety (frontend also POSTs)
                try:
                    _ = await chat_summary()
                except Exception as e:
                    logging.error(f"Error calling chat_summary internally: {e}")

            else:
                # Unknown action; ignore to keep loop alive
                pass

    except Exception as e:
        logging.error(f"Error in websocket_endpoint: {e}")
    finally:
        # Ensure clean shutdown
        should_stop.set()
        is_speaking.clear()
        mic_muted.clear()
        try:
            audio_queue.put_nowait(SENTINEL)
        except Exception:
            pass
        # No explicit close; FastAPI handles when we exit the context


# -----------------------------------------------------------------------------
# Dev entrypoint
# -----------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
