"""
J.A.R.V.I.S. — Voice module
Handles speech-to-text (listening), text-to-speech (speaking),
and responsive background wake-word detection ("Jarvis").
Uses native Windows SAPI.SpVoice with COM threading and pyttsx3 fallback.
"""

import threading
import queue
import time
import re

try:
    import pythoncom
    import win32com.client
    HAS_WIN32COM = True
except ImportError:
    HAS_WIN32COM = False

try:
    import pyttsx3
    HAS_PYTTSX3 = True
except ImportError:
    HAS_PYTTSX3 = False

try:
    import speech_recognition as sr
    HAS_SR = True
except ImportError:
    HAS_SR = False


def clean_text_for_speech(text: str) -> str:
    """
    Sanitize text so the voice synthesizer speaks smoothly without reading
    out markdown, emojis, URLs, or asterisks.
    """
    if not text:
        return ""

    # Remove URLs
    text = re.sub(r'https?://\S+|www\.\S+', '', text)
    # Remove markdown links [text](url) -> text
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    # Remove bold, italics, code formatting
    text = re.sub(r'[*_`#~]', '', text)
    # Remove bullet points and list markers at line start
    text = re.sub(r'^\s*[-•*+]\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^\s*\d+\.\s+', '', text, flags=re.MULTILINE)
    # Remove emojis and high unicode symbols
    text = re.sub(r'[^\x00-\x7F]+', ' ', text)
    # Clean up whitespace
    text = re.sub(r'\s+', ' ', text).strip()

    return text


class VoiceEngine:
    """Thread-safe, crash-proof voice engine for speaking, listening, and wake-word monitoring."""

    def __init__(self):
        self._tts_queue = queue.Queue()
        self.is_speaking = False
        self.is_listening = False
        self.wake_word_enabled = False
        self._wake_thread = None

        # Start dedicated speech worker thread
        self._tts_thread = threading.Thread(target=self._tts_worker, daemon=True)
        self._tts_thread.start()

        # Shared microphone and speech recognizer
        if HAS_SR:
            self.mic = sr.Microphone()
            self.recognizer = sr.Recognizer()
            self.recognizer.dynamic_energy_threshold = True
            self.recognizer.pause_threshold = 0.8

            # Calibrate to ambient noise floor on startup in a quick thread
            threading.Thread(target=self._calibrate_noise, daemon=True).start()
        else:
            self.mic = None
            self.recognizer = None

    def _calibrate_noise(self):
        """Measure the ambient noise of the room once at startup."""
        if not HAS_SR or not self.mic:
            return
        try:
            with self.mic as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=0.8)
                print(f"[Voice] Mic calibrated. Noise threshold: {self.recognizer.energy_threshold:.1f}")
        except Exception as e:
            print(f"[Voice] Noise calibration warning: {e}")
            self.recognizer.energy_threshold = 300

    # ── Text-to-Speech Worker ───────────────────────────────────────

    def _tts_worker(self):
        """Worker thread that executes TTS calls safely via SAPI.SpVoice."""
        self._speaker = None

        if HAS_WIN32COM:
            try:
                pythoncom.CoInitialize()
                self._speaker = win32com.client.Dispatch("SAPI.SpVoice")
                voices = self._speaker.GetVoices()
                for i in range(voices.Count):
                    desc = voices.Item(i).GetDescription().lower()
                    if "david" in desc or ("male" in desc and "female" not in desc):
                        self._speaker.Voice = voices.Item(i)
                        break
                self._speaker.Rate = 2  # Snappy, responsive speech rate
                self._speaker.Volume = 100
            except Exception as e:
                print(f"[Voice] SAPI init warning: {e}")
                self._speaker = None

        while True:
            text = self._tts_queue.get()
            if text is None:
                break

            cleaned = clean_text_for_speech(text)
            if not cleaned:
                continue

            self.is_speaking = True

            spoken = False
            if self._speaker is not None:
                try:
                    # SVSFPurgeBeforeInput (2) ensures previous queued speech is cancelled immediately
                    self._speaker.Speak(cleaned, 2)
                    spoken = True
                except Exception as e:
                    print(f"[Voice] SAPI speak error: {e}")
                    try:
                        pythoncom.CoInitialize()
                        self._speaker = win32com.client.Dispatch("SAPI.SpVoice")
                        self._speaker.Rate = 2
                        self._speaker.Speak(cleaned, 2)
                        spoken = True
                    except Exception:
                        self._speaker = None

            if not spoken and HAS_PYTTSX3:
                try:
                    engine = pyttsx3.init()
                    engine.setProperty("rate", 195)
                    engine.say(cleaned)
                    engine.runAndWait()
                    spoken = True
                except Exception as e:
                    print(f"[Voice] pyttsx3 fallback error: {e}")

            self.is_speaking = False

    def stop_speaking(self):
        """Immediately interrupts and halts any active speech output."""
        # Clear out any queued text
        while not self._tts_queue.empty():
            try:
                self._tts_queue.get_nowait()
            except Exception:
                break

        if self._speaker is not None:
            try:
                # SVSFPurgeBeforeInput (2) with empty string halts active SAPI speech instantly
                self._speaker.Speak("", 2)
            except Exception:
                pass
        self.is_speaking = False

    def speak(self, text: str, interrupt_previous: bool = True):
        """Queue text to be spoken aloud. By default interrupts previous speech to focus on new prompt."""
        if interrupt_previous:
            self.stop_speaking()
        if text:
            self._tts_queue.put(text)

    # ── Speech-to-Text (Command Listening) ──────────────────────────

    def listen(self, timeout: int = 8, phrase_limit: int = 15) -> str:
        """
        Listen to the microphone for an intentional command and return transcribed text.
        """
        if not HAS_SR or not self.mic:
            return ""

        self.is_listening = True
        try:
            with self.mic as source:
                # Brief ambient adjust to keep threshold accurate
                self.recognizer.adjust_for_ambient_noise(source, duration=0.3)
                audio = self.recognizer.listen(
                    source, timeout=timeout, phrase_time_limit=phrase_limit
                )
            text = self.recognizer.recognize_google(audio)
            return text.strip()
        except sr.WaitTimeoutError:
            return ""
        except sr.UnknownValueError:
            return ""
        except sr.RequestError as e:
            print(f"[Voice] Recognition error: {e}")
            return "[Error: Speech service unreachable]"
        except Exception as e:
            print(f"[Voice] Mic error: {e}")
            return ""
        finally:
            self.is_listening = False

    # ── Wake-Word Background Listener ───────────────────────────────

    def start_wake_word_listener(self, on_wake_callback):
        """
        Start monitoring for the wake word 'Jarvis' continuously in the background.
        on_wake_callback is called with the full heard text when 'Jarvis' is detected.
        """
        if not HAS_SR or not self.mic:
            return

        self.wake_word_enabled = True
        if self._wake_thread is None or not self._wake_thread.is_alive():
            self._wake_thread = threading.Thread(
                target=self._wake_word_loop,
                args=(on_wake_callback,),
                daemon=True
            )
            self._wake_thread.start()
            print("[Voice] Background wake-word listener started.")

    def stop_wake_word_listener(self):
        """Stop background wake-word monitoring."""
        self.wake_word_enabled = False
        print("[Voice] Background wake-word listener stopped.")

    def _wake_word_loop(self, callback):
        """
        Continuously samples ambient audio looking for the wake word.
        Uses calibrated threshold to guarantee sensitive detection of normal speaking voice.
        """
        wake_recognizer = sr.Recognizer()
        # Set threshold dynamically based on ambient calibration (defaulting to ~300)
        base_thresh = getattr(self.recognizer, 'energy_threshold', 300)
        wake_recognizer.energy_threshold = max(200, min(base_thresh, 500))
        wake_recognizer.dynamic_energy_threshold = True
        wake_recognizer.dynamic_energy_adjustment_damping = 0.15
        wake_recognizer.pause_threshold = 0.6

        # Common variants and phonetic misspellings that Google Speech might transcribe
        wake_variants = (
            "jarvis",
            "javis",
            "jarves",
            "jarviss",
            "hey jarvis",
            "hi jarvis",
            "hello jarvis",
            "ok jarvis",
            "travis",   # Frequent misinterpretation when said quickly
            "service",  # Frequent misinterpretation in noisy backgrounds
        )

        while self.wake_word_enabled:
            # If Jarvis is actively talking or listening to a full user command, wait
            if self.is_speaking or self.is_listening:
                time.sleep(0.3)
                continue

            try:
                with self.mic as source:
                    audio = wake_recognizer.listen(source, timeout=2.5, phrase_time_limit=3.5)

                if not self.wake_word_enabled or self.is_speaking or self.is_listening:
                    continue

                phrase = wake_recognizer.recognize_google(audio).lower()
                print(f"[WakeWord Loop Heard]: '{phrase}'")

                # Check if any wake variant is in the phrase
                is_hit = False
                for v in wake_variants:
                    # For generic words like 'service', only trigger if it sounds like a prompt
                    if v == "service":
                        if phrase.startswith("service") or "at your service" in phrase:
                            is_hit = True
                            break
                    elif v in phrase:
                        is_hit = True
                        break

                if is_hit:
                    print(f"[WakeWord Match!]: '{phrase}'")
                    # Pause wake listening while handling
                    self.is_listening = True
                    try:
                        callback(phrase)
                    finally:
                        # Yield to give the callback time to speak/listen
                        time.sleep(0.5)
                        self.is_listening = False

            except sr.WaitTimeoutError:
                continue
            except sr.UnknownValueError:
                continue
            except Exception as e:
                # Brief sleep on hardware/network hiccups
                time.sleep(0.4)

    def shutdown(self):
        """Shutdown worker threads."""
        self.wake_word_enabled = False
        self._tts_queue.put(None)
