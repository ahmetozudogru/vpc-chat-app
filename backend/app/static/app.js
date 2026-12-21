const loginView = document.getElementById("login-view");
const chatView = document.getElementById("chat-view");
const loginForm = document.getElementById("login-form");
const loginError = document.getElementById("login-error");
const currentUser = document.getElementById("current-user");
const logoutBtn = document.getElementById("logout-btn");
const channelList = document.getElementById("channel-list");
const channelError = document.getElementById("channel-error");

function getToken() {
  return localStorage.getItem("token");
}

function clearSession() {
  localStorage.removeItem("token");
  localStorage.removeItem("username");
  channelList.textContent = "";
  channelError.textContent = "";
  chatView.hidden = true;
  loginView.hidden = false;
}

function renderChannels(channels) {
  channelList.textContent = "";
  for (const ch of channels) {
    const li = document.createElement("li");
    const label = ch.name ? `${ch.name} (${ch.type})` : `Channel #${ch.id} (${ch.type})`;
    li.textContent = label;
    channelList.appendChild(li);
  }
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

logoutBtn.addEventListener("click", () => {
  clearSession();
});

restoreSession();
