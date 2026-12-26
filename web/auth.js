import { initializeCaseWorkspace } from "./cases.js";

function cookieValue(name) {
  const prefix = name + "=";
  const item = document.cookie.split(";").map((value) => value.trim()).find((value) => value.startsWith(prefix));
  return item ? decodeURIComponent(item.slice(prefix.length)) : "";
}

export async function apiRequest(path, options = {}) {
  const method = String(options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});
  headers.set("Accept", "application/json");
  if (options.body !== undefined) headers.set("Content-Type", "application/json");
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    const csrf = cookieValue("pfin_csrf");
    if (csrf) headers.set("X-CSRF-Token", csrf);
  }

  const response = await fetch(path, {
    method,
    headers,
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
    credentials: "same-origin",
    cache: "no-store",
  });
  let payload = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    payload = await response.json();
  }
  if (!response.ok) {
    const message = payload && typeof payload.detail === "string"
      ? payload.detail
      : "Request failed (" + response.status + ")";
    const error = new Error(message);
    error.status = response.status;
    if (
      response.status === 401
      && path !== "/api/v1/auth/login"
      && path !== "/api/v1/auth/me"
    ) {
      window.location.reload();
    }
    throw error;
  }
  return payload;
}

export function initializeAuthentication() {
  const gate = document.querySelector("#auth-gate");
  const shell = document.querySelector("#app-shell");
  const loginForm = document.querySelector("#login-form");
  const passwordForm = document.querySelector("#password-change-form");
  const message = document.querySelector("#auth-message");
  const title = document.querySelector("#auth-gate-title");
  const loginEmail = document.querySelector("#login-email");
  const loginPassword = document.querySelector("#login-password");
  const logoutButton = document.querySelector("#logout-button");
  const showDashboardButton = document.querySelector("#show-dashboard");
  const showCasesButton = document.querySelector("#show-cases");
  const caseWorkspace = document.querySelector("#case-workspace");
  const sessionUser = document.querySelector("#session-user");

  let pendingUser = null;
  let workspaceInitialized = false;

  const setMessage = (value, kind = "info") => {
    message.textContent = value;
    message.dataset.kind = kind;
  };

  const showGate = (mode) => {
    gate.hidden = false;
    shell.hidden = true;
    passwordForm.hidden = mode !== "password";
    loginForm.hidden = mode === "password";
    title.textContent = mode === "password" ? "Change your temporary password." : "Sign in to PFIN.";
    setMessage(mode === "password"
      ? "A password change is required before you can open the workspace."
      : "Use the account provisioned by your PFIN administrator.");
  };

  const activateWorkspace = (user) => {
    pendingUser = user;
    gate.hidden = true;
    shell.hidden = false;
    shell.dataset.view = "dashboard";
    caseWorkspace.hidden = true;
    sessionUser.textContent = user.display_name + " · " + user.role;
    if (!workspaceInitialized) {
      initializeCaseWorkspace(user, apiRequest);
      workspaceInitialized = true;
    }
  };

  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const submit = loginForm.querySelector('button[type="submit"]');
    submit.disabled = true;
    setMessage("Checking sign-in details…");
    try {
      const result = await apiRequest("/api/v1/auth/login", {
        method: "POST",
        body: { email: loginEmail.value, password: loginPassword.value },
      });
      loginPassword.value = "";
      if (result.user.must_change_password) {
        pendingUser = result.user;
        showGate("password");
        document.querySelector("#current-password").focus();
      } else {
        activateWorkspace(result.user);
      }
    } catch (error) {
      setMessage(error.message || "Sign-in failed. Check the server and your account details.", "error");
    } finally {
      submit.disabled = false;
    }
  });

  passwordForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const currentPassword = document.querySelector("#current-password").value;
    const newPassword = document.querySelector("#new-password").value;
    const confirmPassword = document.querySelector("#confirm-password").value;
    if (newPassword !== confirmPassword) {
      setMessage("The new password and confirmation do not match.", "error");
      return;
    }
    const submit = passwordForm.querySelector('button[type="submit"]');
    submit.disabled = true;
    try {
      const result = await apiRequest("/api/v1/auth/password", {
        method: "POST",
        body: { current_password: currentPassword, new_password: newPassword },
      });
      passwordForm.reset();
      activateWorkspace(result.user || pendingUser);
    } catch (error) {
      setMessage(error.message || "The password could not be changed.", "error");
    } finally {
      submit.disabled = false;
    }
  });

  logoutButton.addEventListener("click", async () => {
    logoutButton.disabled = true;
    try {
      await apiRequest("/api/v1/auth/logout", { method: "POST" });
      window.location.reload();
    } catch (error) {
      setMessage(error.message || "Sign-out failed.", "error");
    } finally {
      logoutButton.disabled = false;
    }
  });

  showDashboardButton.addEventListener("click", () => {
    shell.dataset.view = "dashboard";
    caseWorkspace.hidden = true;
  });
  showCasesButton.addEventListener("click", () => {
    shell.dataset.view = "cases";
    caseWorkspace.hidden = false;
    window.dispatchEvent(new CustomEvent("pfin:cases-visible"));
  });

  apiRequest("/api/v1/auth/me")
    .then(({ user }) => {
      if (user.must_change_password) {
        pendingUser = user;
        showGate("password");
      } else {
        activateWorkspace(user);
      }
    })
    .catch((error) => {
      showGate("login");
      if (error.status !== 401) {
        setMessage("PFIN could not reach the authentication service. Check the server connection.", "error");
      }
    });
}
