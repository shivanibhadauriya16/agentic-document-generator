from dotenv import load_dotenv
from pathlib import Path
import os
from groq import Groq
import re

env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)

API_TIMEOUT = 60  # seconds
API_KEY = os.getenv("GROQ_API_KEY")
DEFAULT_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

client = Groq(api_key=API_KEY, timeout=API_TIMEOUT) if API_KEY else None


def critic_agent(topic: str, document: str, model: str = None):
    if client is None:
        return {
            "STATUS": "rejected",
            "SCORE": 0,
            "MISSING": "GROQ_API_KEY environment variable is not set",
            "FEEDBACK": "Missing API key configuration. Please set GROQ_API_KEY in your .env file.",
        }

    model = model or DEFAULT_MODEL

    instruction = (
        "You are a strict senior reviewer and editor.\n"
        "Evaluate the following document about '" + topic + "' carefully based on:\n"
        "1. Completeness\n"
        "2. Clarity\n"
        "3. Depth of knowledge\n"
        "4. Realism\n"
        "5. Structure\n"
        "6. Relevance to the topic\n\n"
        "Scoring Rules:\n"
        "- 90-100 = excellent\n"
        "- 75-89 = good but improvable\n"
        "- 50-74 = weak\n"
        "- below 50 = poor\n\n"
        "Reject if:\n"
        "- key aspects of the topic are missing\n"
        "- explanations are vague\n"
        "- arguments or details are weak\n"
        "- the structure is poor\n\n"
        "Respond EXACTLY in this format:\n"
        "STATUS: approved OR rejected\n"
        "SCORE: number out of 100\n"
        "MISSING: missing aspects or none\n"
        "FEEDBACK: detailed improvement feedback\n"
    )

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": instruction},
                {"role": "user", "content": document},
            ],
            timeout=API_TIMEOUT,
        )
        raw = response.choices[0].message.content
    except Exception as exc:
        return {
            "STATUS": "rejected",
            "SCORE": 0,
            "MISSING": "Upstream API failure",
            "FEEDBACK": f"Groq API call failed: {exc}",
        }

    return _parse_critique(raw)


def _parse_critique(raw: str) -> dict:
    """Parse the critic agent's free-text response into a structured dict."""
    status = "rejected"
    score = 0
    missing = "none"
    feedback = raw

    for line in raw.splitlines():
        line = line.strip()
        if line.lower().startswith("status:"):
            val = line.split(":", 1)[1].strip().lower()
            if "approved" in val:
                status = "approved"
            else:
                status = "rejected"
        elif line.lower().startswith("score:"):
            try:
                score = int(line.split(":", 1)[1].strip())
                score = max(0, min(100, score))
            except (ValueError, IndexError):
                pass
        elif line.lower().startswith("missing:"):
            missing = line.split(":", 1)[1].strip()
        elif line.lower().startswith("feedback:"):
            feedback = line.split(":", 1)[1].strip() or raw

    return {
        "STATUS": status,
        "SCORE": score,
        "MISSING": missing,
        "FEEDBACK": feedback,
    }
