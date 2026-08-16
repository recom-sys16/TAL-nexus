# TAL Nexus

**Made by Recom Sys Ltd · Founded by Aryan G.**

TAL Nexus is a consent-first AI assistant with a Mac desktop app, a web chatbot, and a local API server.

---

## 📦 What's Included

| File / Folder | Description |
|---|---|
| `TalAI.py` | **Mac desktop app** (Tkinter) with AI Chat, Notch AI, Face ID, Neural Core, Devices, Website, Password, and Audit |
| `api_server.py` | **Local API server** that connects to Google Gemini for real AI answers |
| `tal-website/index.html` | **Web version** — Password-protected web chatbot with voice, neural network visualization, and admin manual |
| `guardian_ssl.py` | SSL context helper for macOS Python |
| `prototypes/` | Early design prototypes (not part of the main product) |
| `.env` | API keys and configuration (do not share) |
| `.env.example` | Template for API keys |

---

## 🚀 Quick Start

### 1. Run the Mac App
```bash
cd outputs
python3 TalAI.py
```
Or double-click **`Run Tal AI.command`**.

### 2. Run the API Server (for real AI answers)
```bash
cd outputs
python3 api_server.py
```
Or double-click **`Run Tal AI API.command`**.

The server runs at `http://127.0.0.1:8787/chat`.

### 3. Open the Website
```bash
cd outputs
open tal-website/index.html
```
Or double-click **`Open Tal AI Website.command`**.

---

## 🔑 API Key Setup

1. Get a Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey)
2. Edit `outputs/.env`:
    ```
    GEMINI_API_KEY=your_key_here
    TAL_AI_MODEL=gemini-flash-latest
    TAL_API_PORT=8787
    ```
3. Restart the API server.

> **Note:** The model `gemini-flash-latest` is the current recommended model. Older models like `gemini-2.5-flash` may no longer be available.

---

## 🌐 Website Features

- **Password gate** — default password: `guardian`
- **Voice chat** — browser speech recognition and speech synthesis
- **Neural network visualization** — live feed-forward network that classifies intent
- **Admin manual** — password-protected operator guide
- **Settings** — change password and AI backend endpoint

> **Note:** The web version is password-only. Face ID and Mac-specific features are not included. The website stores all data locally in the browser.

---

## 🖥️ Mac App Features

- **AI Chat** — Ask real questions using Google Gemini or local safe mode
- **Notch AI** — Floating compact assistant for the Mac notch area
- **Face ID** — Enroll and manage appearances (simulated)
- **Neural Core** — Visible AI reasoning pipeline
- **Devices** — Toggle approved smart-home systems
- **Website** — Quick access to open the web chatbot
- **Password** — Change the local app password
- **Audit** — Visible history of unlocks, AI questions, Face ID changes, and device toggles

---

## 🔒 Security & Privacy

- All settings and passwords are stored locally (Mac app: `~/Library/Application Support/TalAI/`; website: browser `localStorage`)
- The API key is stored in `outputs/.env` and is never shared
- TAL Nexus refuses stealth, evasion, malware, credential theft, and unauthorized access by design
- Audit logs remain visible and cannot be skipped

---

## 🛠️ Tech Stack

| Component | Technology |
|---|---|
| Mac App | Python 3, Tkinter |
| API Server | Python 3, `http.server`, OpenAI SDK (Gemini endpoint) |
| Website | HTML, CSS, JavaScript (no frameworks) |
| Neural Network | Pure JavaScript feed-forward network with backpropagation |

---

## 📁 Project Structure

```
outputs/
├── TalAI.py              # Mac desktop app
├── api_server.py         # Local API server
├── guardian_ssl.py       # SSL helper
├── tal-website/
│   └── index.html        # Web chatbot
├── prototypes/           # Early design prototypes
│   ├── tal-ai.html
│   └── tal-open.html
├── .env                  # API keys (keep private)
├── .env.example          # API key template
├── Run Tal AI.command    # Launch Mac app
├── Run Tal AI API.command # Launch API server
└── Open Tal AI Website.command # Open website
```
