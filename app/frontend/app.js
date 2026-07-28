const authForm = document.getElementById("auth-form");
const registerButton = document.getElementById("register-button");
const openAuthButton = document.getElementById("open-auth-button");
const closeAuthButton = document.getElementById("close-auth-button");
const authBackdrop = document.getElementById("auth-backdrop");
const authModal = document.getElementById("auth-modal");
const logoutButton = document.getElementById("logout-button");
const authStatus = document.getElementById("auth-status");
const authMeta = document.getElementById("auth-meta");
const authResult = document.getElementById("auth-result");
const heroAuthState = document.getElementById("hero-auth-state");
const sessionChip = document.getElementById("session-chip");
const answerModeCard = document.getElementById("answer-mode-card");
const uploadForm = document.getElementById("upload-form");
const chatForm = document.getElementById("chat-form");
const uploadStatus = document.getElementById("upload-status");
const chatStatus = document.getElementById("chat-status");
const answerMode = document.getElementById("answer-mode");
const uploadResult = document.getElementById("upload-result");
const answerText = document.getElementById("answer-text");
const metrics = document.getElementById("metrics");
const sourcesList = document.getElementById("sources-list");
const historyList = document.getElementById("history-list");
const sessionMeta = document.getElementById("session-meta");
const newSessionButton = document.getElementById("new-session-button");

const TOKEN_STORAGE_KEY = "ika_auth_token";
const USER_STORAGE_KEY = "ika_auth_user";

let activeSessionId = null;
let authToken = localStorage.getItem(TOKEN_STORAGE_KEY);
let currentUser = readStoredUser();

function readStoredUser() {
  const raw = localStorage.getItem(USER_STORAGE_KEY);
  if (!raw) {
    return null;
  }

  try {
    return JSON.parse(raw);
  } catch {
    localStorage.removeItem(USER_STORAGE_KEY);
    return null;
  }
}

function setStatus(element, text, variant = "") {
  element.textContent = text;
  element.className = `status-pill ${variant}`.trim();
}

function extractErrorMessage(payload, fallback) {
  if (!payload || typeof payload !== "object") {
    return fallback;
  }

  if (payload.error && payload.error.message) {
    return payload.error.message;
  }

  if (payload.detail) {
    return payload.detail;
  }

  return fallback;
}

function openAuthModal() {
  authModal.classList.remove("hidden");
  authModal.setAttribute("aria-hidden", "false");
}

function closeAuthModal() {
  authModal.classList.add("hidden");
  authModal.setAttribute("aria-hidden", "true");
}

function setAuthState(token, user) {
  authToken = token;
  currentUser = user;

  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }

  if (user) {
    localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(user));
  } else {
    localStorage.removeItem(USER_STORAGE_KEY);
  }

  renderAuthState();
}

function renderAuthState() {
  if (authToken && currentUser) {
    setStatus(authStatus, "Authenticated", "success");
    authMeta.textContent = `Logged in as ${currentUser.email}`;
    heroAuthState.textContent = "Connected";
    openAuthButton.textContent = "Switch Account";
    logoutButton.classList.remove("hidden");
    return;
  }

  setStatus(authStatus, "Guest");
  authMeta.textContent = "Not logged in.";
  heroAuthState.textContent = "Guest mode";
  openAuthButton.textContent = "Connect";
  logoutButton.classList.add("hidden");
}

function showAuthMessage(message, variant = "") {
  authResult.textContent = message;
  authResult.classList.remove("hidden");
  authResult.classList.remove("success", "warning");
  if (variant) {
    authResult.classList.add(variant);
  }
}

function clearAuthMessage() {
  authResult.textContent = "";
  authResult.classList.add("hidden");
  authResult.classList.remove("success", "warning");
}

function getAuthHeaders(extraHeaders = {}) {
  const headers = { ...extraHeaders };
  if (authToken) {
    headers.Authorization = `Bearer ${authToken}`;
  }
  return headers;
}

async function requestJson(path, options = {}) {
  const response = await fetch(path, options);
  const payload = await response.json().catch(() => null);

  if (!response.ok) {
    const errorMessage = extractErrorMessage(payload, "Request failed.");
    if (response.status === 401) {
      setAuthState(null, null);
      resetSessionState();
      openAuthModal();
      throw new Error("Authentication required. Please log in again.");
    }
    throw new Error(errorMessage);
  }

  return payload;
}

function formatSessionChip() {
  if (!activeSessionId) {
    sessionChip.textContent = "No session";
    return;
  }

  sessionChip.textContent = `${activeSessionId.slice(0, 8)}...`;
}

function renderSources(sources) {
  if (!sources.length) {
    sourcesList.innerHTML = '<p class="empty-state">No sources returned.</p>';
    return;
  }

  sourcesList.innerHTML = sources
    .map(
      (source) => `
        <article class="source-card">
          <h3>${source.filename}</h3>
          <p class="source-meta">Chunk ${source.chunk_index} · chars ${source.start_char}-${source.end_char}</p>
          <p class="source-score">Similarity score: ${source.similarity_score}</p>
        </article>
      `,
    )
    .join("");
}

function renderMetrics(items) {
  metrics.innerHTML = items.map((item) => `<div class="metric">${item}</div>`).join("");
}

function updateSessionMeta(totalMessages = null) {
  formatSessionChip();
  if (!activeSessionId) {
    sessionMeta.textContent = "No active session yet.";
    return;
  }

  sessionMeta.textContent =
    totalMessages === null
      ? `Session: ${activeSessionId}`
      : `Session: ${activeSessionId} · ${totalMessages} message${totalMessages === 1 ? "" : "s"}`;
}

function renderHistory(messages) {
  if (!messages.length) {
    historyList.innerHTML =
      '<p class="empty-state">Ask a question to start a persisted conversation.</p>';
    updateSessionMeta(0);
    return;
  }

  historyList.innerHTML = messages
    .map((message) => {
      const sourceSummary = message.sources.length
        ? message.sources.map((source) => `${source.filename}#${source.chunk_index}`).join(", ")
        : "No supporting sources";

      return `
        <article class="history-message">
          <div class="history-header">
            <p class="history-label">Message ${message.message_id}</p>
            <span class="history-time">${message.created_at}</span>
          </div>
          <p class="history-question">${message.question}</p>
          <p class="history-answer">${message.answer}</p>
          <p class="history-sources">${sourceSummary}</p>
        </article>
      `;
    })
    .join("");

  updateSessionMeta(messages.length);
}

async function loadSessionHistory() {
  if (!activeSessionId) {
    renderHistory([]);
    return;
  }

  const payload = await requestJson(`/api/v1/chat/${activeSessionId}`, {
    headers: getAuthHeaders(),
  });
  renderHistory(payload.messages);
}

function resetSessionState() {
  activeSessionId = null;
  updateSessionMeta();
  renderHistory([]);
}

function resetAnswerState() {
  setStatus(chatStatus, "Idle");
  setStatus(answerMode, "Waiting");
  answerModeCard.textContent = "Waiting";
  answerText.textContent = "Ask a question after uploading a document.";
  sourcesList.innerHTML = '<p class="empty-state">No sources yet.</p>';
  metrics.innerHTML = "";
}

function requireAuth() {
  if (authToken && currentUser) {
    return true;
  }

  setStatus(authStatus, "Login required", "warning");
  showAuthMessage("Log in from the modal before uploading or chatting.", "warning");
  openAuthModal();
  return false;
}

async function submitAuth(mode) {
  const email = document.getElementById("auth-email").value.trim();
  const password = document.getElementById("auth-password").value;

  if (!email || !password) {
    setStatus(authStatus, "Missing fields", "warning");
    showAuthMessage("Email and password are required.", "warning");
    return;
  }

  clearAuthMessage();
  setStatus(authStatus, mode === "register" ? "Registering..." : "Logging in...");

  try {
    const payload = await requestJson(`/api/v1/auth/${mode}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ email, password }),
    });

    setAuthState(payload.access_token, payload.user);
    setStatus(authStatus, mode === "register" ? "Registered" : "Logged in", "success");
    showAuthMessage(
      mode === "register"
        ? "Account created and connected successfully."
        : "Connected successfully.",
      "success",
    );
    authForm.reset();
    closeAuthModal();
  } catch (error) {
    setStatus(authStatus, "Auth failed", "warning");
    showAuthMessage(error.message, "warning");
  }
}

openAuthButton.addEventListener("click", () => {
  clearAuthMessage();
  openAuthModal();
});

closeAuthButton.addEventListener("click", closeAuthModal);
authBackdrop.addEventListener("click", closeAuthModal);

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    closeAuthModal();
  }
});

authForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  await submitAuth("login");
});

registerButton.addEventListener("click", async () => {
  await submitAuth("register");
});

logoutButton.addEventListener("click", () => {
  setAuthState(null, null);
  resetSessionState();
  setStatus(uploadStatus, "Idle");
  resetAnswerState();
  showAuthMessage("Logged out.", "success");
  openAuthModal();
});

uploadForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!requireAuth()) {
    return;
  }

  const fileInput = document.getElementById("file-input");
  const file = fileInput.files[0];
  if (!file) {
    setStatus(uploadStatus, "Select a file", "warning");
    return;
  }

  setStatus(uploadStatus, "Uploading...");
  uploadResult.classList.add("hidden");

  const formData = new FormData();
  formData.append("file", file);

  try {
    const payload = await requestJson("/api/v1/documents/upload", {
      method: "POST",
      headers: getAuthHeaders(),
      body: formData,
    });

    setStatus(
      uploadStatus,
      payload.is_duplicate ? "Duplicate indexed" : "Indexed",
      "success",
    );
    uploadResult.textContent = JSON.stringify(payload, null, 2);
    uploadResult.classList.remove("hidden");
  } catch (error) {
    setStatus(uploadStatus, "Upload failed", "warning");
    uploadResult.textContent = error.message;
    uploadResult.classList.remove("hidden");
  }
});

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!requireAuth()) {
    return;
  }

  const questionInput = document.getElementById("question-input");
  const question = questionInput.value.trim();
  const topK = Number(document.getElementById("top-k-input").value) || 4;
  const thresholdRaw = document.getElementById("score-threshold-input").value.trim();

  if (!question) {
    setStatus(chatStatus, "Question required", "warning");
    return;
  }

  setStatus(chatStatus, "Querying...");
  setStatus(answerMode, "Generating");
  answerModeCard.textContent = "Generating";
  answerText.textContent = "Working...";
  sourcesList.innerHTML = '<p class="empty-state">Searching for sources...</p>';
  metrics.innerHTML = "";

  const body = {
    question,
    top_k: topK,
  };

  if (activeSessionId) {
    body.session_id = activeSessionId;
  }

  if (thresholdRaw) {
    body.score_threshold = Number(thresholdRaw);
  }

  try {
    const payload = await requestJson("/api/v1/chat/query", {
      method: "POST",
      headers: getAuthHeaders({
        "Content-Type": "application/json",
      }),
      body: JSON.stringify(body),
    });

    activeSessionId = payload.session_id;
    setStatus(chatStatus, "Complete", "success");
    setStatus(
      answerMode,
      payload.used_fallback ? "Fallback" : "Grounded",
      payload.used_fallback ? "warning" : "success",
    );
    answerModeCard.textContent = payload.used_fallback ? "Fallback" : "Grounded";
    answerText.textContent = payload.answer;
    renderMetrics([
      `Retrieval: ${payload.retrieval_time_ms} ms`,
      `Generation: ${payload.generation_time_ms} ms`,
      `Sources: ${payload.total_sources}`,
      `Model: ${payload.llm_model_name}`,
      `Session: ${payload.session_id.slice(0, 8)}...`,
    ]);
    renderSources(payload.sources);
    await loadSessionHistory();
    questionInput.value = "";
  } catch (error) {
    setStatus(chatStatus, "Query failed", "warning");
    setStatus(answerMode, "Error", "warning");
    answerModeCard.textContent = "Error";
    answerText.textContent = error.message;
    renderSources([]);
  }
});

newSessionButton.addEventListener("click", () => {
  resetSessionState();
  resetAnswerState();
});

if (!authToken || !currentUser) {
  openAuthModal();
}

renderAuthState();
updateSessionMeta();
resetAnswerState();
