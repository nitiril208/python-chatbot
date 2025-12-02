// static/script.js

// ====================== SOCKET.IO SETUP ======================
const socket = io();

// ====================== DOM ELEMENTS ======================
const messagesEl = document.getElementById("chatMessages");
const inputEl = document.getElementById("messageInput");
const sendBtn = document.getElementById("sendBtn");

const userStatusEl = document.getElementById("userStatus");
const loginUsernameEl = document.getElementById("loginUsername");
const loginPasswordEl = document.getElementById("loginPassword");
const loginBtnEl = document.getElementById("loginBtn");
const logoutBtnEl = document.getElementById("logoutBtn");
const loginErrorEl = document.getElementById("loginError");

// ====================== AUTH STATE ======================
let userToken = localStorage.getItem("userToken") || null;
let userRole = localStorage.getItem("userRole") || null;
let username = localStorage.getItem("username") || null;

function updateUserUI() {
  if (userToken && userRole === "user" && username) {
    userStatusEl.textContent = `Logged in as: ${username}`;
    loginUsernameEl.value = "";
    loginPasswordEl.value = "";
    loginUsernameEl.disabled = true;
    loginPasswordEl.disabled = true;
    loginBtnEl.disabled = true;
    logoutBtnEl.style.display = "inline-block";
  } else {
    userStatusEl.textContent = "Guest mode (no login)";
    loginUsernameEl.disabled = false;
    loginPasswordEl.disabled = false;
    loginBtnEl.disabled = false;
    logoutBtnEl.style.display = "none";
    userToken = null;
    userRole = null;
    username = null;
  }
}

updateUserUI();

// ====================== CHAT UI HELPERS ======================
function appendMessage(text, sender) {
  const div = document.createElement("div");
  div.classList.add("message", sender);
  div.textContent = text;
  messagesEl.appendChild(div);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

// ====================== SEND MESSAGE ======================
function sendMessage() {
  const text = inputEl.value.trim();
  if (!text) return;

  // Append user message instantly
  appendMessage(text, "user");
  inputEl.value = "";
  inputEl.focus();

  // Build payload for WebSocket
  const payload = { message: text };
  if (userToken && userRole === "user") {
    payload.token = userToken;
  }

  socket.emit("user_message", payload);
}

// ====================== RECEIVE BOT REPLIES ======================
socket.on("bot_reply", (data) => {
  if (!data || !data.reply) return;
  appendMessage(data.reply, "bot");
});

// ====================== EVENTS ======================
sendBtn.addEventListener("click", sendMessage);

inputEl.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
});

// ====================== USER LOGIN (for personalized chat) ======================
async function handleLogin() {
  loginErrorEl.textContent = "";

  const usernameVal = loginUsernameEl.value.trim();
  const passwordVal = loginPasswordEl.value.trim();

  if (!usernameVal || !passwordVal) {
    loginErrorEl.textContent = "Enter username & password.";
    return;
  }

  try {
    const res = await fetch("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: usernameVal, password: passwordVal }),
    });

    const data = await res.json();

    if (!res.ok || data.error) {
      loginErrorEl.textContent = data.error || "Login failed.";
      return;
    }

    // Expect { token, role, username }
    userToken = data.token;
    userRole = data.role;
    username = data.username;

    localStorage.setItem("userToken", userToken);
    localStorage.setItem("userRole", userRole);
    localStorage.setItem("username", username);

    updateUserUI();
  } catch (err) {
    console.error(err);
    loginErrorEl.textContent = "Network error.";
  }
}

function handleLogout() {
  localStorage.removeItem("userToken");
  localStorage.removeItem("userRole");
  localStorage.removeItem("username");
  userToken = null;
  userRole = null;
  username = null;
  updateUserUI();
}

loginBtnEl.addEventListener("click", handleLogin);
logoutBtnEl.addEventListener("click", handleLogout);
