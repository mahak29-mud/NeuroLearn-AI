import os
import time
import requests

from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=True)

MODEL_NAME = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)

FALLBACK_MODEL = "gemini-3.8-flash"


def ask_gemini(prompt):

    key = os.getenv("GEMINI_API_KEY", "").strip()

    if not key:
        return "Gemini API key is not configured."

    models = list(dict.fromkeys([
        MODEL_NAME,
        FALLBACK_MODEL
    ]))

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": key
    }

    payload = {
        "systemInstruction": {
            "parts": [{
                "text": (
                    "You are NeuroLearn AI Mentor, a friendly "
                    "professional teacher. Explain concepts in "
                    "simple English with examples."
                )
            }]
        },
        "contents": [{
            "parts": [{
                "text": prompt[:12000]
            }]
        }],
        "generationConfig": {
            "temperature": 0.4,
            "maxOutputTokens": 1200
        }
    }

    for model in models:

        url = (
            "https://generativelanguage.googleapis.com/v1beta/"
            f"models/{model}:generateContent"
        )

        for attempt in range(2):

            try:
                print(f"Trying Gemini model: {model}")

                response = requests.post(
                    url,
                    headers=headers,
                    json=payload,
                    timeout=(15, 90)
                )

                if response.status_code in [429, 500, 502, 503, 504]:
                    print(
                        f"Gemini temporarily unavailable: "
                        f"{response.status_code}"
                    )

                    if attempt == 0:
                        time.sleep(3)
                        continue

                    break

                if not response.ok:
                    print("Gemini HTTP Error:", response.status_code)
                    print("Gemini Details:", response.text[:1000])
                    break

                data = response.json()

                candidates = data.get("candidates", [])

                if candidates:
                    parts = candidates[0].get(
                        "content", {}
                    ).get("parts", [])

                    answer = "".join(
                        part.get("text", "")
                        for part in parts
                    )

                    if answer:
                        return answer

                return "Gemini returned an empty response."

            except requests.exceptions.Timeout:
                print("Gemini request timed out.")

                if attempt == 0:
                    time.sleep(3)

            except requests.exceptions.RequestException as e:
                print("Gemini connection error:", repr(e))
                break

    return (
        "NeuroLearn AI Mentor is temporarily unavailable. "
        "Please try again in a few moments."
    )