const BACKEND_URL = "http://127.0.0.1:5000";

    let mediaRecorder = null;
    let audioChunks = [];
    let isRecording = false;
    let currentStream = null;

    function appendMessage(sender, message, className, id = null) {
      const chatBox = document.getElementById("chat-box");
      const msgDiv = document.createElement("div");
      msgDiv.className = `message ${className}`;
      if (id) msgDiv.id = id;

      msgDiv.innerHTML = `
        <span class="message-label">${sender}</span>
        ${message}
      `;

      chatBox.appendChild(msgDiv);
      chatBox.scrollTop = chatBox.scrollHeight;
    }

    function removeMessage(id) {
      const el = document.getElementById(id);
      if (el) el.remove();
    }

    async function sendMessage(messageFromVoice = null) {
      const input = document.getElementById("user-input");
      const userMsg = messageFromVoice ? messageFromVoice.trim() : input.value.trim();

      if (!userMsg) return;

      appendMessage("👤 You", userMsg, "user-msg");
      input.value = "";

      appendMessage("🤖 RIMT Bot", "Typing...", "bot-msg typing", "typing-indicator");

      try {
        const response = await fetch(`${BACKEND_URL}/chat`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json"
          },
          body: JSON.stringify({ message: userMsg })
        });

        let data = {};
        try {
          data = await response.json();
        } catch {
          data = {};
        }

        removeMessage("typing-indicator");

        if (!response.ok) {
          appendMessage(
            "🤖 RIMT Bot",
            data.reply || `Server error: ${response.status}`,
            "bot-msg"
          );
          return;
        }

        appendMessage(
          "🤖 RIMT Bot",
          data.reply || "No response received.",
          "bot-msg"
        );

      } catch (error) {
        removeMessage("typing-indicator");
        appendMessage(
          "🤖 RIMT Bot",
          "Backend server band hai ya connect nahi ho raha.",
          "bot-msg"
        );
        console.error("sendMessage error:", error);
      }
    }

    async function toggleRecording() {
      const voiceBtn = document.getElementById("voice-btn");

      if (!isRecording) {
        try {
          currentStream = await navigator.mediaDevices.getUserMedia({ audio: true });
          audioChunks = [];
          mediaRecorder = new MediaRecorder(currentStream);

          mediaRecorder.ondataavailable = (event) => {
            if (event.data.size > 0) {
              audioChunks.push(event.data);
            }
          };

          mediaRecorder.onstop = async () => {
            const audioBlob = new Blob(audioChunks, { type: "audio/webm" });
            const formData = new FormData();
            formData.append("audio", audioBlob, "voice.webm");

            appendMessage("🎙️ Voice", "Processing voice...", "user-msg", "voice-processing");

            try {
              const res = await fetch(`${BACKEND_URL}/listen`, {
                method: "POST",
                body: formData
              });

              let data = {};
              try {
                data = await res.json();
              } catch {
                data = {};
              }

              removeMessage("voice-processing");

              if (!res.ok) {
                appendMessage(
                  "🤖 RIMT Bot",
                  data.recognized_text || `Voice error: ${res.status}`,
                  "bot-msg"
                );
                return;
              }

              if (data.recognized_text) {
                appendMessage("📝 Transcribed", data.recognized_text, "user-msg");

                if (data.recognized_text !== "No speech detected.") {
                  await sendMessage(data.recognized_text);
                }
              } else {
                appendMessage("🤖 RIMT Bot", "Voice transcription failed.", "bot-msg");
              }

            } catch (error) {
              removeMessage("voice-processing");
              appendMessage("🤖 RIMT Bot", "Voice transcription error.", "bot-msg");
              console.error("toggleRecording error:", error);
            } finally {
              if (currentStream) {
                currentStream.getTracks().forEach(track => track.stop());
                currentStream = null;
              }

              isRecording = false;
              voiceBtn.classList.remove("recording");
              voiceBtn.textContent = "🎙️";
            }
          };

          mediaRecorder.start();
          isRecording = true;
          voiceBtn.classList.add("recording");
          voiceBtn.textContent = "⏹";
        } catch (error) {
          appendMessage("🤖 RIMT Bot", "Microphone access allow karo.", "bot-msg");
          console.error("mic error:", error);
        }
      } else {
        if (mediaRecorder && mediaRecorder.state !== "inactive") {
          mediaRecorder.stop();
        }
      }
    }

    document.getElementById("user-input").addEventListener("keydown", function (e) {
      if (e.key === "Enter") {
        sendMessage();
      }
    });