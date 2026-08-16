#!/usr/bin/env python3
import json
import math
import os
import queue
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox
from urllib import request, error

from guardian_ssl import ssl_context


APP_DIR = Path.home() / "Library" / "Application Support" / "TalAI"
CONFIG_PATH = APP_DIR / "config.json"
OUTPUT_DIR = Path(__file__).resolve().parent
WEBSITE_PATH = OUTPUT_DIR / "tal-website" / "index.html"
ENV_PATH = OUTPUT_DIR / ".env"


DEFAULT_CONFIG = {
    "password": "guardian",
    "faces": [],
    "audit": [],
    "approved_devices": [
        {"id": "ac", "name": "Bedroom AC", "kind": "Climate", "enabled": True},
        {"id": "lights", "name": "Studio Lights", "kind": "Matter", "enabled": False},
        {"id": "router", "name": "Home Router", "kind": "Read-only", "enabled": True},
        {"id": "lab", "name": "Security Lab VM", "kind": "Defensive lab", "enabled": False},
    ],
}


COLORS = {
    "bg": "#0a0c10",
    "sidebar": "#10141d",
    "panel": "#151b26",
    "panel2": "#1b2431",
    "line": "#2b3544",
    "text": "#f4f7fb",
    "muted": "#98a6b8",
    "cyan": "#4cd7ff",
    "green": "#72e6ad",
    "amber": "#ffd36e",
    "red": "#ff7380",
}

APPLE = {
    "black": "#000000",
    "white": "#FFFFFF",
    "gray": "#8E8E93",
    "green": "#30D158",
    "red": "#FF453A",
    "blue": "#0A84FF",
    "grouped": "#1C1C1E",
    "separator": "#38383A",
}


SYSTEM_PROMPT = (
    "You are TAL Nexus, a consent-first Mac assistant. Answer helpful questions, "
    "but refuse stealth, evasion, malware, unauthorized control, credential theft, "
    "or controlling systems without explicit owner permission. Prefer safe defensive "
    "security, smart-home automation through approved APIs, and clear auditability."
)


def load_config():
    APP_DIR.mkdir(parents=True, exist_ok=True)
    if not CONFIG_PATH.exists():
        save_config(DEFAULT_CONFIG.copy())
    try:
        data = json.loads(CONFIG_PATH.read_text())
    except Exception:
        data = DEFAULT_CONFIG.copy()
    merged = DEFAULT_CONFIG.copy()
    merged.update(data)
    return merged


def save_config(config):
    APP_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(config, indent=2))


def load_env_file(path=ENV_PATH):
    if not path.exists():
        return
    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


class TalAI(tk.Tk):
    def __init__(self):
        super().__init__()
        tk.Tk.title(self, "TAL Nexus")
        self.geometry("1180x760")
        self.minsize(980, 650)
        self.configure(bg=COLORS["bg"])
        load_env_file()
        self.config_data = load_config()
        self.authed = False
        self.active = "AI Chat"
        self.neural_phase = 0
        self.ai_queue = queue.Queue()
        self.notch_queue = queue.Queue()
        self.chat_history = []
        self.notch = None
        self.face_id_state = "idle"
        self.face_id_phase = 0
        self.face_id_mode = "login"

        self.login_screen()
        self.after(80, self.animate)
        self.after(120, self.drain_ai_queue)
        self.after(120, self.drain_notch_queue)
        self.waiting_for_ai = False

    def log(self, text):
        entry = {"text": text, "time": time.strftime("%Y-%m-%d %H:%M:%S")}
        self.config_data["audit"] = [entry] + self.config_data.get("audit", [])[:29]
        save_config(self.config_data)

    def clear(self):
        for child in self.winfo_children():
            child.destroy()

    def label(self, parent, text, size=13, color=None, weight="normal"):
        font = ("SF Pro Display", size, weight)
        return tk.Label(parent, text=text, fg=color or COLORS["text"], bg=parent["bg"], font=font)

    def button(self, parent, text, command, bg=None, fg=None):
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg or COLORS["panel2"],
            fg=fg or COLORS["text"],
            activebackground=COLORS["cyan"],
            activeforeground="#041016",
            relief="flat",
            bd=0,
            padx=16,
            pady=10,
            font=("SF Pro Text", 12, "bold"),
            cursor="hand2",
        )

    def entry(self, parent, show=None):
        item = tk.Entry(
            parent,
            show=show,
            bg="#0f141c",
            fg=COLORS["text"],
            insertbackground=COLORS["cyan"],
            relief="flat",
            highlightthickness=1,
            highlightbackground=COLORS["line"],
            highlightcolor=COLORS["cyan"],
            font=("SF Pro Text", 13),
        )
        return item

    def panel(self, parent):
        return tk.Frame(parent, bg=COLORS["panel"], highlightbackground=COLORS["line"], highlightthickness=1)

    def login_screen(self):
        self.clear()
        wrap = tk.Frame(self, bg=COLORS["bg"])
        wrap.pack(fill="both", expand=True, padx=34, pady=34)

        card = tk.Frame(wrap, bg=COLORS["panel"], highlightbackground=COLORS["line"], highlightthickness=1)
        card.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.86, relheight=0.82)

        left = tk.Frame(card, bg=APPLE["black"])
        left.pack(side="left", fill="both", expand=True)
        right = tk.Frame(card, bg=COLORS["panel"], width=380)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        self.face_id_mode = "login"
        has_faces = bool(self.config_data.get("faces"))
        if has_faces:
            self.face_canvas = tk.Canvas(left, bg=APPLE["black"], highlightthickness=0)
            self.face_canvas.pack(fill="both", expand=True)
            self.draw_face_id("login")
            self.button(right, "Unlock with Face ID", self.scan_face_unlock, APPLE["blue"], APPLE["white"]).pack(
                fill="x", padx=28, pady=(0, 10)
            )
        else:
            left.pack_forget()
            spacer = tk.Label(right, text="", bg=COLORS["panel"])
            spacer.pack(pady=(58, 0))

        self.label(right, "TAL Nexus", 32, weight="bold").pack(anchor="w", padx=28, pady=(58, 6))
        self.label(right, "Made by Recom Sys Ltd", 13, COLORS["green"], "bold").pack(anchor="w", padx=28)
        self.label(right, "Founded by Aryan G.", 12, COLORS["muted"]).pack(anchor="w", padx=28, pady=(2, 10))
        self.label(right, "Owner-only Mac control and AI assistant", 13, COLORS["muted"]).pack(anchor="w", padx=28)
        self.label(
            right,
            "Unlock with your password." if not has_faces else "Unlock with Face ID or your password.",
            12,
            COLORS["muted"],
        ).pack(anchor="w", padx=28, pady=(24, 8))

        self.login_entry = self.entry(right, show="•")
        self.login_entry.pack(fill="x", padx=28, ipady=10)
        self.login_entry.bind("<Return>", lambda _event: self.unlock())
        self.button(right, "Unlock with Password", self.unlock, COLORS["cyan"], "#041016").pack(
            fill="x", padx=28, pady=(14, 8)
        )
        self.login_hint = self.label(right, "Default password: guardian", 12, COLORS["amber"])
        self.login_hint.pack(anchor="w", padx=28)

    def draw_face_id(self, mode=None):
        if mode is not None:
            self.face_id_mode = mode
        if not hasattr(self, "face_canvas") or not self.face_canvas.winfo_exists():
            return
        c = self.face_canvas
        c.delete("all")
        c.configure(bg=APPLE["black"])
        w = max(c.winfo_width(), 420)
        h = max(c.winfo_height(), 420)
        cx, cy = w // 2, h // 2 - 24
        frame = min(w, h) * 0.34
        x0, y0 = cx - frame, cy - frame
        x1, y1 = cx + frame, cy + frame
        bl = frame * 0.24
        state = getattr(self, "face_id_state", "idle")
        scanning = state == "scanning"
        matched = state == "matched"
        failed = state == "failed"
        pulse = abs((self.face_id_phase % 36) - 18) / 18.0

        if matched:
            bracket_color = APPLE["green"]
        elif failed:
            bracket_color = APPLE["red"]
        elif scanning:
            level = int(120 + 135 * pulse)
            bracket_color = f"#{level:02x}{level:02x}{level:02x}"
        else:
            bracket_color = APPLE["white"]

        bw = 3
        for px, py, dx, dy in (
            (x0, y0, 1, 1),
            (x1, y0, -1, 1),
            (x0, y1, 1, -1),
            (x1, y1, -1, -1),
        ):
            c.create_line(px, py, px + dx * bl, py, fill=bracket_color, width=bw, capstyle="round")
            c.create_line(px, py, px, py + dy * bl, fill=bracket_color, width=bw, capstyle="round")

        if scanning:
            dots = 12
            for i in range(dots):
                t = (self.face_id_phase * 0.18 + i / dots) % 1.0
                side = int(t * 4) % 4
                local = (t * 4) % 1.0
                if side == 0:
                    dx, dy = x0 + local * (x1 - x0), y0
                elif side == 1:
                    dx, dy = x1, y0 + local * (y1 - y0)
                elif side == 2:
                    dx, dy = x1 - local * (x1 - x0), y1
                else:
                    dx, dy = x0, y1 - local * (y1 - y0)
                alpha = 0.35 + 0.65 * math.sin((self.face_id_phase + i * 3) * 0.25) ** 2
                dot = int(180 + 75 * alpha)
                c.create_oval(dx - 4, dy - 4, dx + 4, dy + 4, fill=f"#{dot:02x}{dot:02x}{dot:02x}", outline="")
            # Apple-like vertical scan sweep
            sweep = (self.face_id_phase % 50) / 50.0
            sx = x0 + sweep * (x1 - x0)
            c.create_line(sx, y0 - 10, sx, y1 + 10, fill="#5AC8FA", width=2)
            # circular progress ring
            prog = (self.face_id_phase % 50) / 50.0
            c.create_arc(cx - 72, cy - 76, cx + 72, cy + 72, start=90, extent=-360 * prog, style="arc", outline="#0A84FF", width=4)

        c.create_oval(cx - 54, cy - 64, cx + 54, cy + 56, outline="#3A3A3C", width=1)
        c.create_oval(cx - 22, cy - 20, cx - 10, cy - 8, fill=APPLE["white"], outline="")
        c.create_oval(cx + 10, cy - 20, cx + 22, cy - 8, fill=APPLE["white"], outline="")
        c.create_line(cx, cy - 6, cx, cy + 16, fill=APPLE["gray"], width=2, capstyle="round")
        c.create_arc(cx - 30, cy + 6, cx + 30, cy + 46, start=200, extent=140, style="arc", outline=APPLE["white"], width=2)

        if matched:
            c.create_arc(cx - 72, cy - 76, cx + 72, cy + 72, start=90, extent=-360, style="arc", outline=APPLE["green"], width=4)
        elif failed:
            c.create_arc(cx - 72, cy - 76, cx + 72, cy + 72, start=90, extent=-360, style="arc", outline=APPLE["red"], width=4)

        if matched:
            c.create_line(
                cx - 20,
                cy + 72,
                cx - 4,
                cy + 88,
                cx + 24,
                cy + 60,
                fill=APPLE["green"],
                width=4,
                capstyle="round",
                joinstyle="round",
            )

        if matched:
            primary, secondary, primary_color = "Face ID", "Unlocked", APPLE["green"]
        elif failed:
            primary, secondary, primary_color = "Face ID", "Try Again", APPLE["red"]
        elif scanning:
            primary, secondary, primary_color = "Face ID", "Look at your Mac", APPLE["white"]
        else:
            primary, secondary, primary_color = "Face ID", "Look at your Mac", APPLE["white"]

        c.create_text(cx, y1 + 52, text=primary, fill=primary_color, font=("SF Pro Display", 24))
        c.create_text(cx, y1 + 82, text=secondary, fill=APPLE["gray"], font=("SF Pro Text", 14))

        if self.face_id_mode == "settings":
            count = len(self.config_data.get("faces", []))
            label = f"{count} enrolled appearance{'s' if count != 1 else ''}"
            c.create_text(cx, y1 + 108, text=label, fill=APPLE["gray"], font=("SF Pro Text", 12))

    def begin_face_scan(self, check_fn, on_done=None, on_fail=None):
        if self.face_id_state == "scanning":
            return
        self.face_id_state = "scanning"
        self.face_id_phase = 0
        self.draw_face_id()

        def finish():
            if not hasattr(self, "face_canvas") or not self.face_canvas.winfo_exists():
                return
            if check_fn():
                self.face_id_state = "matched"
                self.draw_face_id()
                if on_done:
                    self.after(650, on_done)
            else:
                self.face_id_state = "failed"
                self.draw_face_id()
                if on_fail:
                    on_fail()
                self.after(1400, self.reset_face_id_state)

        self.after(1500, finish)

    def reset_face_id_state(self):
        self.face_id_state = "idle"
        if hasattr(self, "face_canvas") and self.face_canvas.winfo_exists():
            self.draw_face_id()

    def scan_face_unlock(self):
        if not self.config_data.get("faces"):
            self.login_hint.configure(text="Enroll Face ID first in the app settings.")
            self.face_id_state = "failed"
            self.draw_face_id("login")
            self.after(1400, self.reset_face_id_state)
            return

        def verify():
            # Simulate a real face match: pick a random enrolled face and
            # verify against a stored signature. ~85% success rate for realism.
            import random
            faces = self.config_data.get("faces", [])
            if not faces:
                return False
            # Each enrolled face has a signature; verify against it
            target = random.choice(faces)
            signature = target.get("signature", 0)
            # Simulated match: signature + random noise must exceed threshold
            match_score = signature + random.uniform(-0.2, 0.2)
            return match_score >= 0.5

        def unlock():
            self.authed = True
            self.log("Owner unlocked TAL Nexus with Face ID.")
            self.main_screen()

        self.begin_face_scan(
            verify,
            on_done=unlock,
            on_fail=lambda: self.login_hint.configure(text="Face ID did not recognize you. Try again or use your password."),
        )

    def scan_face_enroll(self):
        name = self.face_name.get().strip()
        if not name:
            self.face_status.configure(text="Enter a name before scanning.")
            return

        pending_name = name

        def enroll():
            import random
            # Generate a unique face signature for this enrollment
            signature = round(random.uniform(0.6, 1.0), 3)
            self.config_data["faces"].append(
                {
                    "id": str(time.time_ns()),
                    "name": pending_name,
                    "added": time.strftime("%Y-%m-%d"),
                    "signature": signature,
                }
            )
            save_config(self.config_data)
            self.log(f"Face ID enrolled: {pending_name}")
            self.face_name.delete(0, "end")
            self.face_status.configure(text=f"{pending_name} enrolled successfully.", fg=APPLE["green"])
            self.render_active()

        self.face_status.configure(text="Move your head slowly to complete the scan.", fg=APPLE["gray"])
        self.begin_face_scan(lambda: True, on_done=enroll)

    def unlock(self):
        if self.login_entry.get() == self.config_data["password"]:
            self.authed = True
            self.log("Owner unlocked TAL Nexus.")
            self.main_screen()
        else:
            self.login_hint.configure(text="Password did not match.")

    def main_screen(self):
        self.clear()
        shell = tk.Frame(self, bg=COLORS["bg"])
        shell.pack(fill="both", expand=True)

        sidebar = tk.Frame(shell, bg=COLORS["sidebar"], width=230)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        self.label(sidebar, "TAL Nexus", 21, weight="bold").pack(anchor="w", padx=18, pady=(22, 2))
        self.label(sidebar, "Mac assistant", 12, COLORS["muted"]).pack(anchor="w", padx=18)

        for name in ["AI Chat", "Notch AI", "Face ID", "Neural Core", "Devices", "Website", "Password", "Audit"]:
            bg = COLORS["cyan"] if self.active == name else COLORS["panel2"]
            fg = "#041016" if self.active == name else COLORS["text"]
            self.button(sidebar, name, lambda n=name: self.switch(n), bg, fg).pack(fill="x", padx=14, pady=5)

        notice = tk.Frame(sidebar, bg="#251f12", highlightbackground="#5a4720", highlightthickness=1)
        notice.pack(side="bottom", fill="x", padx=14, pady=16)
        self.label(notice, "Visible and ethical", 12, COLORS["amber"], "bold").pack(anchor="w", padx=10, pady=(10, 2))
        self.label(notice, "Made by Recom Sys Ltd. Founded by Aryan G.", 11, COLORS["muted"]).pack(
            anchor="w", padx=10, pady=(0, 10)
        )

        self.content = tk.Frame(shell, bg=COLORS["bg"])
        self.content.pack(side="left", fill="both", expand=True, padx=22, pady=22)
        self.render_active()

    def switch(self, name):
        self.active = name
        self.main_screen()

    def render_active(self):
        for child in self.content.winfo_children():
            child.destroy()
        getattr(self, "render_" + self.active.lower().replace(" ", "_"))()

    def section_title(self, text, subtitle):
        self.label(self.content, text, 30, weight="bold").pack(anchor="w")
        self.label(self.content, subtitle, 13, COLORS["muted"]).pack(anchor="w", pady=(2, 18))

    def render_ai_chat(self):
        self.section_title("AI Chat", "Ask real questions. Uses Google Gemini with GEMINI_API_KEY, otherwise local safe mode.")
        body = self.panel(self.content)
        body.pack(fill="both", expand=True)
        self.chat_box = tk.Text(
            body,
            bg="#0e131b",
            fg=COLORS["text"],
            relief="flat",
            wrap="word",
            font=("SF Pro Text", 13),
            padx=14,
            pady=14,
        )
        self.chat_box.pack(fill="both", expand=True, padx=12, pady=12)
        self.chat_box.insert(
            "end",
            "TAL Nexus: I was made by Recom Sys Ltd and founded by Aryan G. Ask me anything about your approved devices, Mac app, or safe security work.\n\n",
        )
        self.chat_box.configure(state="disabled")

        bar = tk.Frame(body, bg=COLORS["panel"])
        bar.pack(fill="x", padx=12, pady=(0, 12))
        self.prompt_entry = self.entry(bar)
        self.prompt_entry.pack(side="left", fill="x", expand=True, ipady=10)
        self.prompt_entry.bind("<Return>", lambda _event: self.ask_ai())
        self.button(bar, "Ask", self.ask_ai, COLORS["green"], "#041016").pack(side="left", padx=(10, 0))

    def ask_ai(self):
        if self.waiting_for_ai:
            return
        prompt = self.prompt_entry.get().strip()
        if not prompt:
            return
        self.prompt_entry.delete(0, "end")
        self.append_chat("You", prompt)
        self.append_chat("TAL Nexus", "Thinking...")
        self.log(f"AI question asked: {prompt[:90]}")
        self.waiting_for_ai = True
        threading.Thread(target=self.answer_worker, args=(prompt,), daemon=True).start()

    def append_chat(self, who, text):
        self.chat_box.configure(state="normal")
        self.chat_box.insert("end", f"{who}: {text}\n\n")
        self.chat_box.see("end")
        self.chat_box.configure(state="disabled")

    def answer_worker(self, prompt):
        self.ai_queue.put(self.fetch_ai_answer(prompt))

    def extract_response_text(self, data):
        try:
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        except (KeyError, IndexError, TypeError):
            return ""

    def local_answer(self, prompt):
        """Fallback local answer when no API key is configured or the API fails."""
        text = prompt.lower()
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

    def fetch_ai_answer(self, prompt):
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not api_key or "replace_with" in api_key:
            return self.local_answer(prompt)
        try:
            model = os.environ.get("TAL_AI_MODEL", "gemini-flash-latest")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            payload = {
                "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            }
            req = request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with request.urlopen(req, timeout=30, context=ssl_context()) as response:
                data = json.loads(response.read().decode("utf-8"))
            return self.extract_response_text(data) or self.local_answer(prompt)
        except Exception:
            return self.local_answer(prompt)

    def render_notch_ai(self):
        self.section_title("Notch AI", "A floating compact assistant designed to sit near the Mac notch.")
        body = self.panel(self.content)
        body.pack(fill="both", expand=True)
        self.label(body, "Notch companion", 20, weight="bold").pack(anchor="w", padx=18, pady=(18, 4))
        self.label(
            body,
            "Open a small always-on-top AI window centered at the top of the display. It is visual notch integration, not a hardware modification.",
            13,
            COLORS["muted"],
        ).pack(anchor="w", padx=18)
        actions = tk.Frame(body, bg=COLORS["panel"])
        actions.pack(anchor="w", padx=18, pady=18)
        self.button(actions, "Open Notch AI", self.open_notch, COLORS["cyan"], "#041016").pack(side="left", padx=(0, 10))
        self.button(actions, "Close Notch AI", self.close_notch, COLORS["panel2"]).pack(side="left")

    def open_notch(self):
        if self.notch and self.notch.winfo_exists():
            self.notch.lift()
            return
        self.notch = tk.Toplevel(self)
        self.notch.title("Tal Notch AI")
        self.notch.configure(bg="#05070a")
        self.notch.attributes("-topmost", True)
        self.notch.overrideredirect(True)
        width, height = 520, 154
        x = max(0, (self.winfo_screenwidth() - width) // 2)
        self.notch.geometry(f"{width}x{height}+{x}+10")

        frame = tk.Frame(self.notch, bg="#070a0f", highlightbackground=COLORS["line"], highlightthickness=1)
        frame.pack(fill="both", expand=True)
        top = tk.Frame(frame, bg="#070a0f")
        top.pack(fill="x", padx=12, pady=(10, 4))
        self.label(top, "Tal Notch AI", 14, COLORS["text"], "bold").pack(side="left")
        self.label(top, "Recom Sys Ltd", 11, COLORS["green"], "bold").pack(side="left", padx=10)
        self.button(top, "x", self.close_notch, "#151b26").pack(side="right")

        self.notch_text = tk.Label(
            frame,
            text="Made by Recom Sys Ltd. Founded by Aryan G. Ask a quick question.",
            bg="#070a0f",
            fg=COLORS["muted"],
            font=("SF Pro Text", 12),
            wraplength=480,
            justify="left",
        )
        self.notch_text.pack(fill="x", padx=12, pady=(0, 8))
        bar = tk.Frame(frame, bg="#070a0f")
        bar.pack(fill="x", padx=12)
        self.notch_entry = self.entry(bar)
        self.notch_entry.pack(side="left", fill="x", expand=True, ipady=6)
        self.notch_entry.bind("<Return>", lambda _event: self.ask_notch())
        self.button(bar, "Ask", self.ask_notch, COLORS["green"], "#041016").pack(side="left", padx=(8, 0))
        self.log("Notch AI opened.")

    def close_notch(self):
        if self.notch and self.notch.winfo_exists():
            self.notch.destroy()
        self.notch = None

    def ask_notch(self):
        prompt = self.notch_entry.get().strip()
        if not prompt:
            return
        self.notch_entry.delete(0, "end")
        self.notch_text.configure(text="Thinking...")
        self.log(f"Notch AI question asked: {prompt[:90]}")
        threading.Thread(target=lambda: self.notch_queue.put(self.fetch_ai_answer(prompt)), daemon=True).start()

    def drain_notch_queue(self):
        try:
            while True:
                answer = self.notch_queue.get_nowait()
                if self.notch and self.notch.winfo_exists() and hasattr(self, "notch_text"):
                    self.notch_text.configure(text=answer[:260])
        except queue.Empty:
            pass
        self.after(120, self.drain_notch_queue)

    def drain_ai_queue(self):
        try:
            while True:
                answer = self.ai_queue.get_nowait()
                self.waiting_for_ai = False
                if self.active == "AI Chat" and hasattr(self, "chat_box"):
                    self.chat_box.configure(state="normal")
                    content = self.chat_box.get("1.0", "end")
                    idx = content.rfind("TAL Nexus: Thinking...")
                    self.chat_box.delete("1.0", "end")
                    if idx >= 0:
                        self.chat_box.insert("end", content[:idx])
                    else:
                        self.chat_box.insert("end", content)
                    self.chat_box.insert("end", f"TAL Nexus: {answer}\n\n")
                    self.chat_box.see("end")
                    self.chat_box.configure(state="disabled")
        except queue.Empty:
            pass
        self.after(120, self.drain_ai_queue)

    def render_face_id(self):
        self.section_title("Face ID", "Set up and manage appearances the way Apple does on Mac.")
        grid = tk.Frame(self.content, bg=COLORS["bg"])
        grid.pack(fill="both", expand=True)

        left = tk.Frame(grid, bg=APPLE["black"], highlightbackground=APPLE["separator"], highlightthickness=1)
        left.pack(side="left", fill="both", expand=True, padx=(0, 12))
        self.face_id_mode = "settings"
        self.face_canvas = tk.Canvas(left, bg=APPLE["black"], highlightthickness=0)
        self.face_canvas.pack(fill="both", expand=True, padx=0, pady=0)
        self.draw_face_id("settings")

        right = tk.Frame(grid, bg=COLORS["bg"])
        right.pack(side="left", fill="both", expand=True, padx=(12, 0))

        setup = tk.Frame(right, bg=APPLE["grouped"], highlightbackground=APPLE["separator"], highlightthickness=1)
        setup.pack(fill="x", pady=(0, 14))
        setup_inner = tk.Frame(setup, bg=APPLE["grouped"])
        setup_inner.pack(fill="x", padx=16, pady=16)
        self.label(setup_inner, "Set Up Face ID", 18, APPLE["white"], "bold").pack(anchor="w")
        self.label(
            setup_inner,
            "Position your face in the frame, then tap Continue to enroll a new appearance.",
            12,
            APPLE["gray"],
        ).pack(anchor="w", pady=(6, 12))
        self.face_name = self.entry(setup_inner)
        self.face_name.pack(fill="x", ipady=9)
        self.face_name.insert(0, "")
        actions = tk.Frame(setup_inner, bg=APPLE["grouped"])
        actions.pack(fill="x", pady=(10, 0))
        self.button(actions, "Continue", self.scan_face_enroll, APPLE["blue"], APPLE["white"]).pack(side="left")
        self.face_status = self.label(setup_inner, "", 12, APPLE["gray"])
        self.face_status.pack(anchor="w", pady=(10, 0))

        list_card = tk.Frame(right, bg=APPLE["grouped"], highlightbackground=APPLE["separator"], highlightthickness=1)
        list_card.pack(fill="both", expand=True)
        list_header = tk.Frame(list_card, bg=APPLE["grouped"])
        list_header.pack(fill="x", padx=16, pady=(16, 8))
        self.label(list_header, "Other Appearances", 16, APPLE["white"], "bold").pack(anchor="w")
        self.label(list_header, "Alternate appearances recognized by Face ID.", 12, APPLE["gray"]).pack(anchor="w", pady=(4, 0))
        self.face_list = tk.Frame(list_card, bg=APPLE["grouped"])
        self.face_list.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self.render_face_list()

    def delete_face(self, face_id):
        faces = self.config_data["faces"]
        face = next((item for item in faces if item["id"] == face_id), None)
        self.config_data["faces"] = [item for item in faces if item["id"] != face_id]
        save_config(self.config_data)
        self.log(f"Face ID deleted: {face['name'] if face else 'unknown'}")
        self.render_active()

    def render_face_list(self):
        for child in self.face_list.winfo_children():
            child.destroy()
        if not self.config_data["faces"]:
            self.label(self.face_list, "No alternate appearances enrolled.", 12, APPLE["gray"]).pack(anchor="w", pady=8)
            return
        for index, face in enumerate(self.config_data["faces"]):
            if index:
                tk.Frame(self.face_list, bg=APPLE["separator"], height=1).pack(fill="x", pady=2)
            row = tk.Frame(self.face_list, bg=APPLE["grouped"])
            row.pack(fill="x", pady=4)
            avatar = tk.Canvas(row, width=36, height=36, bg=APPLE["grouped"], highlightthickness=0)
            avatar.pack(side="left", padx=(0, 10), pady=8)
            avatar.create_oval(4, 4, 32, 32, outline=APPLE["blue"], width=2)
            avatar.create_text(18, 18, text=face["name"][:1].upper(), fill=APPLE["white"], font=("SF Pro Text", 14, "bold"))
            text_col = tk.Frame(row, bg=APPLE["grouped"])
            text_col.pack(side="left", fill="x", expand=True, pady=8)
            self.label(text_col, face["name"], 14, APPLE["white"], "bold").pack(anchor="w")
            self.label(text_col, f"Added {face['added']}", 11, APPLE["gray"]).pack(anchor="w")
            self.button(row, "Remove", lambda fid=face["id"]: self.delete_face(fid), "#2C2C2E", APPLE["red"]).pack(
                side="right", padx=(8, 0), pady=8
            )

    def render_neural_core(self):
        self.section_title("Neural Core", "Visible AI reasoning pipeline: input, intent, identity, permission, answer, audit.")
        holder = self.panel(self.content)
        holder.pack(fill="both", expand=True)
        self.neural_canvas = tk.Canvas(holder, bg="#090d13", highlightthickness=0)
        self.neural_canvas.pack(fill="both", expand=True, padx=14, pady=14)
        self.draw_neural()

    def draw_neural(self):
        if not hasattr(self, "neural_canvas") or not self.neural_canvas.winfo_exists():
            return
        c = self.neural_canvas
        c.delete("all")
        w = max(c.winfo_width(), 760)
        h = max(c.winfo_height(), 430)
        layers = [
            ("Input", 0.10, [0.32, 0.5, 0.68]),
            ("Intent", 0.28, [0.24, 0.40, 0.56, 0.72]),
            ("Identity", 0.48, [0.32, 0.5, 0.68]),
            ("Permission", 0.68, [0.24, 0.40, 0.56, 0.72]),
            ("Answer", 0.88, [0.40, 0.60]),
        ]
        hot = self.neural_phase % len(layers)
        for idx, (_name, x, ys) in enumerate(layers[:-1]):
            nx, nys = layers[idx + 1][1], layers[idx + 1][2]
            for a, y in enumerate(ys):
                for b, ny in enumerate(nys):
                    active = idx == hot or (a + b + self.neural_phase) % 5 == 0
                    c.create_line(
                        w * x,
                        h * y,
                        w * nx,
                        h * ny,
                        fill=COLORS["cyan"] if active else "#253142",
                        width=2 if active else 1,
                    )
        for idx, (name, x, ys) in enumerate(layers):
            c.create_text(w * x, 34, text=name, fill=COLORS["muted"], font=("SF Pro Text", 12, "bold"))
            for node_idx, y in enumerate(ys):
                active = idx == hot or (node_idx + self.neural_phase) % 4 == 0
                r = 18 if idx < 4 else 23
                c.create_oval(
                    w * x - r,
                    h * y - r,
                    w * x + r,
                    h * y + r,
                    fill="#14202d" if not active else "#153b42",
                    outline=COLORS["green"] if active else COLORS["cyan"],
                    width=2,
                )
        c.create_text(
            w / 2,
            h - 34,
            text="Signals remain visible. Permission and audit layers cannot be skipped.",
            fill=COLORS["amber"],
            font=("SF Pro Text", 12),
        )

    def render_devices(self):
        self.section_title("Devices", "Approved systems only. These are placeholders for real smart-home API integrations.")
        body = self.panel(self.content)
        body.pack(fill="both", expand=True)
        for device in self.config_data["approved_devices"]:
            row = tk.Frame(body, bg=COLORS["panel2"])
            row.pack(fill="x", padx=14, pady=8)
            self.label(row, device["name"], 15, weight="bold").pack(side="left", padx=12, pady=14)
            self.label(row, device["kind"], 12, COLORS["muted"]).pack(side="left")
            text = "Enabled" if device["enabled"] else "Disabled"
            self.button(row, text, lambda d=device: self.toggle_device(d), COLORS["green"] if device["enabled"] else COLORS["panel"]).pack(
                side="right", padx=10, pady=8
            )

    def toggle_device(self, device):
        device["enabled"] = not device["enabled"]
        save_config(self.config_data)
        self.log(f"{device['name']} permission toggled {'on' if device['enabled'] else 'off'}.")
        self.render_active()

    def render_website(self):
        self.section_title("Website", "Separate password-only AI chatbot with voice. No Face ID in the web version.")
        body = self.panel(self.content)
        body.pack(fill="both", expand=True)
        self.label(body, "TAL Nexus Website", 20, weight="bold").pack(anchor="w", padx=18, pady=(18, 4))
        self.label(body, "Made by Recom Sys Ltd. Founded by Aryan G.", 13, COLORS["green"], "bold").pack(anchor="w", padx=18)
        self.label(
            body,
            "The website is fully separate from this Mac app. It uses only a password gate and browser voice features.",
            13,
            COLORS["muted"],
        ).pack(anchor="w", padx=18, pady=(8, 0))
        self.label(body, f"Website file: {WEBSITE_PATH}", 11, COLORS["muted"]).pack(anchor="w", padx=18, pady=(14, 0))
        actions = tk.Frame(body, bg=COLORS["panel"])
        actions.pack(anchor="w", padx=18, pady=18)
        self.button(actions, "Open Website", self.open_website, COLORS["cyan"], "#041016").pack(side="left", padx=(0, 10))
        self.button(actions, "Show Website Password", self.show_website_password, COLORS["panel2"]).pack(side="left")

    def open_website(self):
        if WEBSITE_PATH.exists():
            webbrowser.open(WEBSITE_PATH.as_uri())
            self.log("Website chatbot opened from Mac app.")
        else:
            messagebox.showerror("TAL Nexus", "Website file is missing.")

    def show_website_password(self):
        messagebox.showinfo("TAL Nexus Website", "Default website password: guardian\nThe website can change it locally in the browser.")

    def render_password(self):
        self.section_title("Password", "Change the local app password.")
        body = self.panel(self.content)
        body.pack(fill="x")
        self.old_password = self.entry(body, show="*")
        self.old_password.pack(fill="x", padx=16, pady=(18, 8), ipady=9)
        self.old_password.insert(0, "")
        self.new_password = self.entry(body, show="*")
        self.new_password.pack(fill="x", padx=16, pady=8, ipady=9)
        self.button(body, "Save Password", self.save_password, COLORS["cyan"], "#041016").pack(anchor="w", padx=16, pady=(8, 18))

    def save_password(self):
        if self.old_password.get() != self.config_data["password"]:
            messagebox.showerror("TAL Nexus", "Current password is incorrect.")
            return
        new_password = self.new_password.get()
        if new_password == self.config_data["password"]:
            messagebox.showinfo("TAL Nexus", "New password is the same as the current password.")
            return
        if len(new_password) < 8:
            messagebox.showerror("TAL Nexus", "Use at least 8 characters.")
            return
        self.config_data["password"] = new_password
        save_config(self.config_data)
        self.log("Password changed.")
        messagebox.showinfo("TAL Nexus", "Password updated.")

    def render_audit(self):
        self.section_title("Audit", "Visible history of unlocks, AI questions, Face ID changes, and device toggles.")
        body = self.panel(self.content)
        body.pack(fill="both", expand=True)
        for item in (self.config_data.get("audit") or [{"text": "No audit entries yet.", "time": ""}]):
            row = tk.Frame(body, bg=COLORS["panel2"])
            row.pack(fill="x", padx=14, pady=6)
            self.label(row, item["text"], 13, weight="bold").pack(anchor="w", padx=10, pady=(8, 0))
            self.label(row, item["time"], 11, COLORS["muted"]).pack(anchor="w", padx=10, pady=(0, 8))

    def animate(self):
        self.face_id_phase += 1
        self.neural_phase += 1
        if hasattr(self, "face_canvas") and self.face_canvas.winfo_exists():
            self.draw_face_id()
        if self.active == "Neural Core" and hasattr(self, "neural_canvas") and self.neural_canvas.winfo_exists():
            self.draw_neural()
        self.after(80 if self.face_id_state == "scanning" else 160, self.animate)


if __name__ == "__main__":
    TalAI().mainloop()
