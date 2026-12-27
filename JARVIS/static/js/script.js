
const chatBox = document.getElementById("chatBox");
const input = document.getElementById("messageInput");
const sendBtn = document.getElementById("sendBtn");
const micBtn = document.getElementById("micBtn");
const clearBtn = document.getElementById("clearBtn");
const wakeBtn = document.getElementById("wakeBtn");
const stopBtn = document.getElementById("stopBtn");
const language = document.getElementById("language");
const statusText = document.getElementById("statusText");

let wakeMode = false;
let recognition = null;
let recognitionRunning = false;

function addMessage(text, type) {
    const element = document.createElement("div");
    element.className = "message " + type;
    element.textContent = text;
    chatBox.appendChild(element);
    chatBox.scrollTop = chatBox.scrollHeight;
}

function speak(text) {
    if (!("speechSynthesis" in window)) return;

    window.speechSynthesis.cancel();

    if (recognition && recognitionRunning) {
        try { recognition.stop(); } catch {}
    }

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = /[\u0C00-\u0C7F]/.test(text) ? "te-IN" : "en-IN";
    utterance.rate = 1;
    utterance.onend = () => {
        if (wakeMode) startRecognition();
    };

    window.speechSynthesis.speak(utterance);
}

async function sendMessage(messageOverride = null) {
    const message = (messageOverride ?? input.value).trim();
    if (!message) return;

    addMessage(message, "user");
    input.value = "";
    sendBtn.disabled = true;
    statusText.textContent = "JARVIS is thinking...";

    try {
        const response = await fetch("/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message })
        });

        const data = await response.json();
        if (!response.ok) throw new Error(data.reply || "Request failed");

        addMessage(data.reply, "bot");
        statusText.textContent = "Ready.";
        speak(data.reply);

    } catch (error) {
        addMessage("Error: " + error.message, "bot");
        statusText.textContent = "Connection problem.";
        if (wakeMode) startRecognition();
    } finally {
        sendBtn.disabled = false;
        input.focus();
    }
}

sendBtn.addEventListener("click", () => sendMessage());

input.addEventListener("keydown", event => {
    if (event.key === "Enter") sendMessage();
});

clearBtn.addEventListener("click", async () => {
    try {
        await fetch("/clear", { method: "POST" });
        chatBox.innerHTML = "";
        addMessage("Memory cleared. How can I help you?", "bot");
        window.speechSynthesis?.cancel();
        statusText.textContent = "Conversation memory cleared.";
    } catch {
        statusText.textContent = "Could not clear memory.";
    }
});

const SpeechRecognition =
    window.SpeechRecognition || window.webkitSpeechRecognition;

if (SpeechRecognition) {
    recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;

    recognition.onstart = () => {
        recognitionRunning = true;
        statusText.textContent = wakeMode ? "Listening for Hey JARVIS..." : "Listening...";
    };

    recognition.onresult = event => {
        const spoken = event.results[event.results.length - 1][0].transcript.trim();

        if (wakeMode) {
            const normalized = spoken.toLowerCase();
            const wakeMatch = normalized.match(/hey\s+jarvis[\s,]*(.*)/i);

            if (!wakeMatch) {
                statusText.textContent = "Waiting for Hey JARVIS...";
                return;
            }

            const command = wakeMatch[1].trim();

            if (command) {
                sendMessage(command);
            } else {
                speak("Yes, I am listening.");
            }
        } else {
            input.value = spoken;
            sendMessage();
        }
    };

    recognition.onerror = event => {
        statusText.textContent = "Microphone: " + event.error;
    };

    recognition.onend = () => {
        recognitionRunning = false;
        if (wakeMode && !window.speechSynthesis?.speaking) {
            setTimeout(startRecognition, 700);
        }
    };

    function startRecognition() {
        if (!recognition || recognitionRunning || !wakeMode) return;

        try {
            recognition.lang = language.value;
            recognition.start();
        } catch (error) {
            statusText.textContent = "Could not start microphone. Try again.";
        }
    }

    micBtn.addEventListener("click", () => {
        wakeMode = false;
        try {
            recognition.lang = language.value;
            recognition.start();
        } catch {
            statusText.textContent = "Microphone is already active.";
        }
    });

    wakeBtn.addEventListener("click", () => {
        wakeMode = !wakeMode;
        wakeBtn.textContent = wakeMode
            ? "Disable Hey JARVIS mode"
            : "Enable Hey JARVIS mode";

        if (wakeMode) {
            startRecognition();
        } else {
            try { recognition.stop(); } catch {}
            statusText.textContent = "Wake-word mode disabled.";
        }
    });

    stopBtn.addEventListener("click", () => {
        wakeMode = false;
        wakeBtn.textContent = "Enable Hey JARVIS mode";
        try { recognition.stop(); } catch {}
        window.speechSynthesis?.cancel();
        statusText.textContent = "Voice stopped.";
    });

} else {
    micBtn.disabled = true;
    wakeBtn.disabled = true;
    statusText.textContent = "Speech recognition is not supported. Use Chrome.";
    stopBtn.addEventListener("click", () => {
        window.speechSynthesis?.cancel();
    });
}
