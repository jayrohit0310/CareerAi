import os
import json
import ssl
import base64
import warnings
import urllib.request
from ml.common.gemini_client import get_gemini_api_key


def _guess_mime_type(file_path: str) -> str:
    ext = os.path.splitext(file_path)[1].lower()
    mapping = {
        ".webm": "audio/webm",
        ".ogg": "audio/ogg",
        ".opus": "audio/ogg",
        ".mp4": "audio/mp4",
        ".m4a": "audio/mp4",
        ".wav": "audio/wav",
        ".mp3": "audio/mp3",
    }
    return mapping.get(ext, "audio/webm")


def _transcribe_with_gemini_rest(audio_file_path: str, api_key: str) -> str:
    """
    Sends audio bytes inline via Gemini REST generateContent API using current
    multimodal models (gemini-2.5-flash, gemini-2.0-flash) without Files API overhead.
    """
    with open(audio_file_path, "rb") as f:
        audio_bytes = f.read()

    if not audio_bytes or len(audio_bytes) < 100:
        return ""

    b64_audio = base64.b64encode(audio_bytes).decode("utf-8")
    mime_type = _guess_mime_type(audio_file_path)

    prompt = (
        "You are an expert audio transcriber. Accurately transcribe ONLY the actual spoken words "
        "in this audio recording word-for-word into plain text. "
        "Do NOT invent, summarize, or add anything that was not spoken. "
        "If the recording is silent or has no recognizable speech, return an empty string."
    )

    payload = json.dumps({
        "contents": [{
            "parts": [
                {"text": prompt},
                {"inline_data": {"mime_type": mime_type, "data": b64_audio}}
            ]
        }],
        "generationConfig": {
            "temperature": 0.0,
            "maxOutputTokens": 1200
        }
    }).encode("utf-8")

    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    for model_name in ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-2.0-flash-lite"]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "CareerCraft-AI/1.0"
            }
        )
        try:
            with urllib.request.urlopen(req, context=ctx, timeout=20) as response:
                result = json.loads(response.read().decode("utf-8"))
                candidates = result.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts and "text" in parts[0]:
                        text = parts[0]["text"].strip()
                        if text:
                            return text
        except Exception as e:
            print(f"Gemini REST audio transcription ({model_name}) notice: {e}")
            continue

    return ""


def transcribe_audio(audio_file_path: str) -> str:
    """
    Transcribes recorded candidate speech using Google Gemini multimodal models,
    OpenAI Whisper API, or local Whisper if installed.
    Never returns hardcoded/fake demo text when speech is unrecognized.
    """
    if not audio_file_path or not os.path.exists(audio_file_path):
        return ""

    # 1. Attempt transcription using Gemini REST inline_data (current models)
    gemini_key = get_gemini_api_key()
    if gemini_key and gemini_key != "your_gemini_api_key_here":
        transcript = _transcribe_with_gemini_rest(audio_file_path, gemini_key)
        if transcript:
            return transcript

        # Fallback to google-generativeai SDK if REST failed
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                import google.generativeai as genai
                genai.configure(api_key=gemini_key)
                mime_type = _guess_mime_type(audio_file_path)
                audio_file = genai.upload_file(path=audio_file_path, mime_type=mime_type)
                for model_name in ["gemini-2.5-flash", "gemini-2.0-flash"]:
                    try:
                        model = genai.GenerativeModel(model_name)
                        prompt = (
                            "Transcribe the candidate's spoken words word-for-word. "
                            "Output ONLY the exact words spoken, or an empty string if silent."
                        )
                        response = model.generate_content([prompt, audio_file])
                        text = (response.text or "").strip()
                        if text:
                            return text
                    except Exception:
                        continue
        except Exception as e:
            print(f"Gemini SDK audio transcription notice: {e}")

    # 2. Attempt transcription using OpenAI Whisper API
    openai_key = os.environ.get("OPENAI_API_KEY")
    if openai_key and openai_key != "your_openai_api_key_here":
        try:
            from openai import OpenAI
            client = OpenAI(api_key=openai_key)
            with open(audio_file_path, "rb") as f:
                transcript_resp = client.audio.transcriptions.create(
                    model="whisper-1",
                    file=f
                )
                if transcript_resp and transcript_resp.text:
                    return transcript_resp.text.strip()
        except Exception as e:
            print(f"OpenAI whisper transcription notice: {e}")

    # 3. Attempt local whisper if installed
    try:
        import whisper
        model = whisper.load_model("base")
        result = model.transcribe(audio_file_path)
        text = result.get("text", "").strip()
        if text:
            return text
    except Exception:
        pass

    # Return empty string instead of fake demo text so UI never inserts fabricated answers
    return ""
