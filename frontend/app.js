const loginView = document.getElementById("login-view");
const chatView = document.getElementById("chat-view");
const loginForm = document.getElementById("login-form");
const authSubmitBtn = document.getElementById("auth-submit-btn");
const authToggleBtn = document.getElementById("auth-toggle-btn");
const loginStatus = document.getElementById("login-status");
let authMode = "login";

function setAuthMode(mode) {
  authMode = mode;
  loginError.textContent = "";
  if (mode === "register") {
    authSubmitBtn.textContent = "Create account";
    authToggleBtn.textContent = "Already have an account? Log in";
    const pwdEl = document.getElementById("password");
    if (pwdEl) pwdEl.autocomplete = "new-password";
  } else {
    authSubmitBtn.textContent = "Log in";
    authToggleBtn.textContent = "Create an account";
    const pwdEl = document.getElementById("password");
    if (pwdEl) pwdEl.autocomplete = "current-password";
  }
}

if (authToggleBtn) {
  authToggleBtn.addEventListener("click", () => {
    loginStatus.textContent = "";
    setAuthMode(authMode === "login" ? "register" : "login");
  });
}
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

function createChannelIcon(type) {
  const svgNS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "2");
  svg.classList.add("channel-icon");

  if (type === "direct") {
    const circle = document.createElementNS(svgNS, "circle");
    circle.setAttribute("cx", "12");
    circle.setAttribute("cy", "8");
    circle.setAttribute("r", "4");
    const pathEl = document.createElementNS(svgNS, "path");
    pathEl.setAttribute("d", "M4 20c0-4 3.6-7 8-7s8 3 8 7");
    svg.append(circle, pathEl);
  } else {
    const p1 = document.createElementNS(svgNS, "path");
    p1.setAttribute("d", "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2");
    const c1 = document.createElementNS(svgNS, "circle");
    c1.setAttribute("cx", "9");
    c1.setAttribute("cy", "7");
    c1.setAttribute("r", "4");
    const p2 = document.createElementNS(svgNS, "path");
    p2.setAttribute("d", "M22 21v-2a4 4 0 0 0-3-3.87");
    const p3 = document.createElementNS(svgNS, "path");
    p3.setAttribute("d", "M16 3.13a4 4 0 0 1 0 7.75");
    svg.append(p1, c1, p2, p3);
  }
  return svg;
}

function formatMessageTime(isoString) {
  if (!isoString) return "";
  const d = new Date(isoString);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleString("tr-TR", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function appendMessage(msg) {
  const li = document.createElement("li");
  li.classList.add("message-row");

  const sender = msg.username || (msg.user_id ? `User #${msg.user_id}` : "System");
  const current = localStorage.getItem("username");
  if (current && sender === current) {
    li.classList.add("own");
  }

  const meta = document.createElement("div");
  meta.classList.add("message-meta");

  const authorEl = document.createElement("span");
  authorEl.classList.add("message-author");
  authorEl.textContent = sender;

  const timeEl = document.createElement("time");
  timeEl.classList.add("message-time");
  timeEl.textContent = formatMessageTime(msg.created_at);

  meta.append(authorEl, timeEl);

  const textEl = document.createElement("div");
  textEl.classList.add("message-text");
  textEl.textContent = msg.text ?? msg.content ?? "";

  li.append(meta, textEl);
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
  resetGroupHeader(channel.type === "group");
  document.getElementById("add-member-status").textContent = "";
  messageList.textContent = "";

  await loadMessageHistory(channel.id, token);
  connectChannelSocket(channel.id, token);
}

async function leaveOrCloseChannel(ch) {
  const token = getToken();
  if (!token) {
    clearSession();
    return;
  }

  let response;
  try {
    response = await fetch(`/channels/${ch.id}/members/me`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${token}` },
    });
  } catch {
    channelError.textContent = "Network error while leaving channel";
    return;
  }

  if (response.status === 401) {
    clearSession();
    return;
  }

  if (!response.ok) {
    channelError.textContent = `Failed to update channel (${response.status})`;
    return;
  }

  if (activeChannelId === ch.id) {
    closeSocket();
    activeChannelId = null;
    messageList.textContent = "";
    activeChannelTitle.textContent = "Select a channel";
    messageForm.hidden = true;
    resetGroupHeader(false);
  }

  await loadChannels(token);
}

function renderChannels(channels) {
  channelList.textContent = "";
  for (const ch of channels) {
    const li = document.createElement("li");
    li.classList.add("channel-item");
    li.dataset.channelId = String(ch.id);

    const left = document.createElement("div");
    left.classList.add("channel-item-left");

    const icon = createChannelIcon(ch.type);
    const label = document.createElement("span");
    label.textContent = ch.name || `Channel #${ch.id}`;
    left.append(icon, label);

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.classList.add("channel-close-btn");
    closeBtn.title = ch.type === "direct" ? "Close DM" : "Leave group";
    closeBtn.textContent = "×";
    closeBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      confirmLeave(ch);
    });

    li.append(left, closeBtn);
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
  resetGroupHeader(false);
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
    if (authMode === "register") {
      if (loginStatus) loginStatus.textContent = "";
      let regRes;
      try {
        regRes = await fetch("/auth/register", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ username, password }),
        });
      } catch {
        loginError.textContent = "Network error while registering";
        return;
      }

      if (regRes.status === 409) {
        loginError.textContent = "Username already exists";
        return;
      }
      if (!regRes.ok) {
        loginError.textContent = `Registration failed (${regRes.status})`;
        return;
      }

      const pwdEl = document.getElementById("password");
      if (pwdEl) pwdEl.value = "";
      setAuthMode("login");
      if (loginStatus) loginStatus.textContent = "Account created. You can log in now.";
      return;
    }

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

const dmForm = document.getElementById("dm-form");
const dmUsername = document.getElementById("dm-username");

dmForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const token = getToken();
  if (!token) {
    clearSession();
    return;
  }

  channelError.textContent = "";
  let response;
  try {
    response = await fetch("/channels/direct", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ username: dmUsername.value.trim() }),
    });
  } catch {
    channelError.textContent = "Network error while opening DM";
    return;
  }

  if (response.status === 401) {
    clearSession();
    return;
  }

  const data = await response.json();
  if (!response.ok) {
    channelError.textContent = typeof data.detail === "string" ? data.detail : `Failed to open DM (${response.status})`;
    return;
  }

  dmForm.reset();
  document.getElementById("new-chat").open = false;
  await loadChannels(token);
  await selectChannel({ id: data.id, type: data.type, name: data.with });
});

const groupForm = document.getElementById("group-form");
const groupName = document.getElementById("group-name");

groupForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const token = getToken();
  if (!token) {
    clearSession();
    return;
  }

  channelError.textContent = "";
  let response;
  try {
    response = await fetch("/channels", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ name: groupName.value.trim() }),
    });
  } catch {
    channelError.textContent = "Network error while creating group";
    return;
  }

  if (response.status === 401) {
    clearSession();
    return;
  }

  if (!response.ok) {
    channelError.textContent = `Failed to create group (${response.status})`;
    return;
  }

  const data = await response.json();
  groupForm.reset();
  document.getElementById("new-chat").open = false;
  await loadChannels(token);
  await selectChannel(data);
});

const typeButtons = {
  direct: document.getElementById("pick-dm"),
  group: document.getElementById("pick-group"),
};

function pickChatType(type) {
  dmForm.hidden = type !== "direct";
  groupForm.hidden = type !== "group";
  for (const [key, button] of Object.entries(typeButtons)) {
    button.classList.toggle("selected", key === type);
  }
  (type === "direct" ? dmUsername : groupName).focus();
}

for (const [key, button] of Object.entries(typeButtons)) {
  button.prepend(createChannelIcon(key));
  button.addEventListener("click", () => pickChatType(key));
}

const addMemberForm = document.getElementById("add-member-form");
const memberUsername = document.getElementById("member-username");
const addMemberStatus = document.getElementById("add-member-status");

addMemberForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const token = getToken();
  if (!token) {
    clearSession();
    return;
  }

  let response;
  try {
    response = await fetch(`/channels/${activeChannelId}/members`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ username: memberUsername.value.trim() }),
    });
  } catch {
    addMemberStatus.textContent = "Network error";
    return;
  }

  if (response.status === 401) {
    clearSession();
    return;
  }

  const data = await response.json();
  if (!response.ok) {
    addMemberStatus.textContent = typeof data.detail === "string" ? data.detail : `Failed (${response.status})`;
    return;
  }

  addMemberForm.reset();
  addMemberStatus.textContent = `${data.username} added`;
});

function resetGroupHeader(isGroup) {
  document.getElementById("group-actions").hidden = !isGroup;
  document.getElementById("add-member-form").hidden = true;
  document.getElementById("member-list").hidden = true;
}

const memberList = document.getElementById("member-list");

document.getElementById("toggle-add-member").addEventListener("click", () => {
  memberList.hidden = true;
  addMemberForm.hidden = !addMemberForm.hidden;
  addMemberStatus.textContent = "";
  if (!addMemberForm.hidden) memberUsername.focus();
});

document.getElementById("toggle-members").addEventListener("click", async () => {
  addMemberForm.hidden = true;
  if (!memberList.hidden) {
    memberList.hidden = true;
    return;
  }

  const channelId = activeChannelId;
  let response;
  try {
    response = await fetch(`/channels/${channelId}/members`, {
      headers: { Authorization: `Bearer ${getToken()}` },
    });
  } catch {
    chatError.textContent = "Network error while loading members";
    return;
  }

  if (response.status === 401) {
    clearSession();
    return;
  }

  if (!response.ok) {
    chatError.textContent = `Failed to load members (${response.status})`;
    return;
  }

  const members = await response.json();
  if (channelId !== activeChannelId) return;

  memberList.textContent = "";
  for (const member of members) {
    const li = document.createElement("li");
    li.textContent = member.username;
    memberList.append(li);
  }
  memberList.hidden = false;
});

const confirmDialog = document.getElementById("confirm-dialog");

function confirmLeave(ch) {
  if (ch.type !== "group") {
    leaveOrCloseChannel(ch);
    return;
  }
  document.getElementById("confirm-text").textContent =
    `Leave "${ch.name}"? If you created this group, it closes for everyone.`;
  confirmDialog.returnValue = "cancel";
  confirmDialog.onclose = () => {
    if (confirmDialog.returnValue === "ok") leaveOrCloseChannel(ch);
  };
  confirmDialog.showModal();
}
