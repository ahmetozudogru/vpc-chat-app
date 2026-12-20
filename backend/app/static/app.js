const loginView = document.getElementById("login-view");
const chatView = document.getElementById("chat-view");
const loginForm = document.getElementById("login-form");
const loginError = document.getElementById("login-error");
const currentUser = document.getElementById("current-user");

function showChat(username) {
  currentUser.textContent = username;
  loginView.hidden = true;
  chatView.hidden = false;
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginError.textContent = "";

  const username = document.getElementById("username").value;
  const password = document.getElementById("password").value;

  const response = await fetch("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });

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
  showChat(data.username);
});
