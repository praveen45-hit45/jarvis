
import os
import re
import shutil
import subprocess
import webbrowser
from datetime import datetime
from urllib.parse import quote_plus

from flask import Flask, render_template, request, jsonify, session
from dotenv import load_dotenv
from google import genai

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "replace-this-secret-key")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

client = genai.Client(api_key=API_KEY) if API_KEY else None

SYSTEM_PROMPT = """
You are JARVIS, a friendly personal AI assistant.
Understand and respond in English or Telugu.
If the user speaks Telugu, reply in Telugu.
Be helpful, concise and natural.
You cannot directly control the user's computer.
Never claim that you performed a computer action unless the application confirms it.
"""

def open_app(app_name):
    apps = {
        "notepad": ["notepad.exe"],
        "calculator": ["calc.exe"],
        "paint": ["mspaint.exe"],
    }

    if app_name == "chrome":
        paths = [
            os.path.expandvars(r"%PROGRAMFILES%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%PROGRAMFILES(X86)%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        ]
        path = next((p for p in paths if os.path.isfile(p)), None)
        if path:
            subprocess.Popen([path])
        else:
            webbrowser.open("https://www.google.com")
        return "Opening Chrome or your default browser."

    if app_name == "vscode":
        code = shutil.which("code")
        if code:
            subprocess.Popen([code])
            return "Opening Visual Studio Code."

        paths = [
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe"),
            os.path.expandvars(r"%PROGRAMFILES%\Microsoft VS Code\Code.exe"),
        ]
        path = next((p for p in paths if os.path.isfile(p)), None)
        if path:
            subprocess.Popen([path])
            return "Opening Visual Studio Code."
        return "VS Code was not found. Check its installation."

    command = apps.get(app_name)
    if command:
        subprocess.Popen(command)
        return f"Opening {app_name.title()}."

    return None


def handle_pc_command(message):
    text = message.lower().strip()

    # Time and date
    if text in ("time", "what time is it", "current time", "time entha", "time cheppu"):
        return f"The time is {datetime.now().strftime('%I:%M %p')}."

    if text in ("date", "today's date", "what is today's date", "today date", "date entha"):
        return f"Today is {datetime.now().strftime('%d %B %Y')}."

    # Websites
    sites = {
        "youtube": "https://www.youtube.com",
        "google": "https://www.google.com",
        "gmail": "https://mail.google.com",
        "github": "https://github.com",
        "chatgpt": "https://chatgpt.com",
    }

    match = re.fullmatch(r"(?:open|launch|start)\s+(youtube|google|gmail|github|chatgpt)", text)
    if match:
        name = match.group(1)
        webbrowser.open(sites[name])
        return f"Opening {name.title()}."

    # Search Google
    match = re.match(r"^(?:search|google search|search google)\s+(.+)$", text)
    if match:
        query = match.group(1).strip()
        webbrowser.open("https://www.google.com/search?q=" + quote_plus(query))
        return f"Searching Google for {query}."

    # Search YouTube
    match = re.match(r"^(?:youtube search|search youtube)\s+(.+)$", text)
    if match:
        query = match.group(1).strip()
        webbrowser.open("https://www.youtube.com/results?search_query=" + quote_plus(query))
        return f"Searching YouTube for {query}."

    # Allowlisted Windows apps
    match = re.fullmatch(
        r"(?:open|launch|start)\s+(notepad|calculator|calc|paint|chrome|google chrome|vs code|vscode|visual studio code)",
        text
    )
    if match:
        name = match.group(1)
        aliases = {
            "calc": "calculator",
            "google chrome": "chrome",
            "vs code": "vscode",
            "visual studio code": "vscode",
        }
        name = aliases.get(name, name)
        return open_app(name)

    return None


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "")).strip()

    if not message:
        return jsonify({"reply": "Please enter a message."}), 400

    # Execute only predefined, allowlisted actions
    try:
        action_reply = handle_pc_command(message)
    except Exception as error:
        print("PC action error:", error)
        return jsonify({"reply": "I could not complete that PC action."}), 500

    if action_reply:
        return jsonify({"reply": action_reply, "type": "action"})

    if not client:
        return jsonify({"reply": "Gemini API key is missing. Check your .env file."}), 500

    history = session.get("history", [])
    history.append({"role": "user", "text": message})
    history = history[-10:]

    conversation = []
    for item in history:
        conversation.append(f"{item['role'].upper()}: {item['text']}")

    prompt = SYSTEM_PROMPT + "\n\n" + "\n".join(conversation) + "\nASSISTANT:"

    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=prompt
        )

        reply = response.text or "Sorry, I could not generate a response."

        history.append({"role": "assistant", "text": reply})
        session["history"] = history[-10:]
        session.modified = True

        return jsonify({"reply": reply, "type": "ai"})

    except Exception as error:
        print("Gemini API error:", error)
        return jsonify({
            "reply": "Gemini connection failed. Check your internet, API key, quota and model name."
        }), 500


@app.route("/clear", methods=["POST"])
def clear():
    session.pop("history", None)
    return jsonify({"reply": "Conversation memory cleared."})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
