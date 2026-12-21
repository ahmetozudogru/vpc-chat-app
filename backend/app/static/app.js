const loginView = document.getElementById("login-view");
const chatView = document.getElementById("chat-view");
const loginForm = document.getElementById("login-form");
const loginError = document.getElementById("login-error");
const currentUser = document.getElementById("current-user");
const logoutBtn = document.getElementById("logout-btn");
const channelList = document.getElementById("channel-list");
const channelError = document.getElementById("channel-error");
const activeChannelTitle = document.getElementById("active-channel-title");
const messageList = document.getElementById("message-list");
const chatError = document.getElementById("chat-error");
const messageForm = document.getElementById("message-form");
const messageInput = document.getElementById("message-input");

let activeChannelId = null;
let socket = null;
let reconnectTimer = null;
let manualSocketClose = false;

function getToken() {
  return localStorage.getItem("token");
}

function clearReconnectTimer() {
  if (reconnectTimer !== null) {
    clearTimeout(reconnectTimer);
    reconnectTimer = null;
  }
}

function closeSocket() {
  clearReconnectTimer();
  if (socket) {
    manualSocketClose = true;
    socket.onclose = null;
    socket.close();
    socket = null;
  }
}

function clearSession() {
  closeSocket();
  activeChannelId = null;
  localStorage.removeItem("token");
  localStorage.removeItem("username");
  channelList.textContent = "";
  channelError.textContent = "";
  messageList.textContent = "";
  chatError.textContent = "";
  activeChannelTitle.textContent = "Select a channel";
  messageForm.hidden = true;
  chatView.hidden = true;
  loginView.hidden = false;
}

function formatChannelLabel(ch) {
  return ch.name ? `${ch.name} (${ch.type})` : `Channel #${ch.id} (${ch.type})`;
}

function appendMessage(msg) {
  const li = document.createElement("li");
  const sender = msg.username || (msg.user_id ? `User #${msg.user_id}` : "System");
  const text = msg.text ?? msg.content ?? "";
  li.textContent = `${sender}: ${text}`;
  messageList.appendChild(li);
  messageList.scrollTop = messageList.scrollHeight;
}

function renderMessages(messages) {
  messageList.textContent = "";
  const items = Array.isArray(messages) ? messages : messages.messages || [];
  for (const msg of items) {
    appendMessage(msg);
  }
}

function highlightActiveChannel() {
  for (const item of channelList.querySelectorAll("li")) {
    item.classList.toggle("active", Number(item.dataset.channelId) === activeChannelId);
  }
}

async function loadMessageHistory(channelId, token) {
  chatError.textContent = "";
  let response;
  try {
    response = await fetch(`/channels/${channelId}/messages?limit=50`, {
      headers: { Authorization: `Bearer ${token}` },
    });
  } catch {
    chatError.textContent = "Network error while loading message history";
    return;
  }

  if (response.status === 401) {
    clearSession();
    return;
  }

  if (!response.ok) {
    chatError.textContent = `Failed to load messages (${response.status})`;
    return;
  }

  const data = await response.json();
  renderMessages(data);
}

function connectChannelSocket(channelId, token) {
  closeSocket();
  manualSocketClose = false;

  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const wsUrl = `${protocol}//${window.location.host}/ws`;
  const ws = new WebSocket(wsUrl);
  socket = ws;

  ws.addEventListener("open", () => {
    ws.send(JSON.stringify({ type: "auth", token }));
  });

  ws.addEventListener("message", (event) => {
    let payload;
    try {
      payload = JSON.parse(event.data);
    } catch {
      return;
    }

    if (payload.type === "ready") {
      chatError.textContent = "";
      return;
    }

    if (payload.type === "error") {
      chatError.textContent = payload.detail || payload.message || "WebSocket error";
      return;
    }

    if (
      payload.type === "message" &&
      (payload.channel_id === undefined || Number(payload.channel_id) === activeChannelId)
    ) {
      appendMessage(payload);
    }
  });

  ws.addEventListener("close", (event) => {
    if (socket === ws) {
      socket = null;
    }
    if (manualSocketClose || activeChannelId !== channelId || !getToken()) {
      return;
    }
    chatError.textContent = `WebSocket closed (${event.code}). Reconnecting...`;
    clearReconnectTimer();
    reconnectTimer = setTimeout(() => {
      if (activeChannelId === channelId && getToken()) {
        connectChannelSocket(channelId, getToken());
      }
    }, 2000);
  });
}

async function selectChannel(channel) {
  const token = getToken();
  if (!token) {
    clearSession();
    return;
  }

  activeChannelId = channel.id;
  highlightActiveChannel();
  activeChannelTitle.textContent = formatChannelLabel(channel);
  messageForm.hidden = false;
  messageList.textContent = "";

  await loadMessageHistory(channel.id, token);
  connectChannelSocket(channel.id, token);
}

function renderChannels(channels) {
  channelList.textContent = "";
  for (const ch of channels) {
    const li = document.createElement("li");
    li.dataset.channelId = String(ch.id);
    li.textContent = formatChannelLabel(ch);
    li.addEventListener("click", () => {
      selectChannel(ch);
    });
    channelList.appendChild(li);
  }
  highlightActiveChannel();
}

async function loadChannels(token) {
  channelError.textContent = "";
  let response;
  try {
    response = await fetch("/channels", {
      headers: { Authorization: `Bearer ${token}` },
    });
  } catch {
    channelError.textContent = "Network error while loading channels";
    return;
  }

  if (response.status === 401) {
    clearSession();
    return;
  }

  if (!response.ok) {
    channelError.textContent = `Failed to load channels (${response.status})`;
    return;
  }

  const channels = await response.json();
  renderChannels(channels);
}

async function showChat(username, token) {
  currentUser.textContent = username;
  loginView.hidden = true;
  chatView.hidden = false;
  await loadChannels(token);
}

async function restoreSession() {
  const token = getToken();
  if (!token) {
    return;
  }

  let response;
  try {
    response = await fetch("/auth/me", {
      headers: { Authorization: `Bearer ${token}` },
    });
  } catch {
    clearSession();
    loginError.textContent = "Network error while checking session";
    return;
  }

  if (!response.ok) {
    clearSession();
    return;
  }

  const me = await response.json();
  const username = me.username || localStorage.getItem("username") || "";
  localStorage.setItem("username", username);
  await showChat(username, token);
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginError.textContent = "";

  const username = document.getElementById("username").value;
  const password = document.getElementById("password").value;

  let response;
  try {
    response = await fetch("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
  } catch {
    loginError.textContent = "Network error while logging in";
    return;
  }

  if (!response.ok) {
    loginError.textContent =
      response.status === 401
        ? "Invalid username or password"
        : "Login failed (" + response.status + ")";
    return;
  }

  const data = await response.json();
  localStorage.setItem("token", data.access_token);
  localStorage.setItem("username", data.username);
  await showChat(data.username, data.access_token);
});

messageForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = messageInput.value.trim();
  if (!text || !activeChannelId) {
    return;
  }
  if (!socket || socket.readyState !== WebSocket.OPEN) {
    chatError.textContent = "WebSocket is not connected yet";
    return;
  }
  socket.send(
    JSON.stringify({
      type: "message",
      channel_id: activeChannelId,
      text,
    })
  );
  messageInput.value = "";
});

logoutBtn.addEventListener("click", () => {
  clearSession();
  location.reload();
});

restoreSession();
