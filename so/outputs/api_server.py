#!/usr/bin/env python3
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib import error, request

from guardian_ssl import ssl_context


BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
HOST = "127.0.0.1"
PORT = int(os.environ.get("TAL_API_PORT", "8787"))


SYSTEM_PROMPT = (
    "You are TAL Nexus, made by Recom Sys Ltd and founded by Aryan G. "
    "Answer helpful questions. Refuse stealth, evasion, malware, credential theft, "
    "unauthorized access, or controlling systems without explicit owner permission."
)


def load_env_file():
    if not ENV_PATH.exists():
        return
    for raw_line in ENV_PATH.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def get_api_key():
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("OPENAI_API_KEY") or ""
    key = key.strip()
    if not key or "replace_with" in key:
        return None
    return key


def local_answer(message):
    """Fallback local answer when no API key is configured or the API fails."""
    text = message.lower()
    if any(word in text for word in ["stealth", "undetected", "bypass", "malware", "hack wifi", "exploit"]):
        return (
            "I can help with ethical defensive security, password safety, and securing systems you own. "
            "I won't assist with stealth, malware, or unauthorized access."
        )
    if any(word in text for word in ["who", "founder", "company", "made", "owner"]):
        return "TAL Nexus was made by Recom Sys Ltd and founded by Aryan G."
    if any(word in text for word in ["hello", "hi", "hey", "sup"]):
        return "Hey, I'm TAL Nexus. Ask me anything, or use your voice to control devices and the interface."
    if any(word in text for word in ["status", "how are you"]):
        return "Neural core is active and learning from every message. Devices are ready for voice commands."
    if any(word in text for word in ["neural", "network", "brain"]):
        return "My neural core is a small feed-forward network that classifies your intent live on the canvas."
    return (
        "I'm TAL Nexus, made by Recom Sys Ltd and founded by Aryan G. "
        "In local mode I answer directly; add a GEMINI_API_KEY in the .env file for model-backed replies."
    )


def ask_gemini(message):
    api_key = get_api_key()
    if api_key is None:
        return local_answer(message), None

    model = os.environ.get("TAL_AI_MODEL", "gemini-flash-latest")
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    payload = {
        "system_instruction": {
            "parts": [{"text": SYSTEM_PROMPT}]
        },
        "contents": [
            {"role": "user", "parts": [{"text": message}]}
        ],
    }
    req = request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=30, context=ssl_context()) as response:
            data = json.loads(response.read().decode("utf-8"))
        text = ""
        candidates = data.get("candidates") or []
        if candidates:
            content = candidates[0].get("content") or {}
            parts = content.get("parts") or []
            if parts:
                text = (parts[0].get("text") or "").strip()
        if not text:
            return local_answer(message), None
        return text, None
    except Exception:
        return local_answer(message), None


class Handler(BaseHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        if self.path in ("/", "/health", "/status"):
            body = json.dumps(
                {
                    "status": "ok",
                    "service": "TAL Nexus API",
                    "made_by": "Recom Sys Ltd",
                    "founder": "Aryan G.",
                    "version": "1.0.0",
                }
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.end_headers()

    def do_POST(self):
        if self.path != "/chat":
            self.send_response(404)
            self.end_headers()
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            message = str(payload.get("message", "")).strip()
        except Exception:
            message = ""
        answer, conf = ask_gemini(message) if message else ("Send a message field to chat.", None)
        body = json.dumps({"answer": answer, "confidence": conf}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, _format, *args):
        return


if __name__ == "__main__":
    load_env_file()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"TAL Nexus API server running at http://{HOST}:{PORT}/chat")
    server.serve_forever()
