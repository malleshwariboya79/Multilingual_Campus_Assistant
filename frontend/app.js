const API = "/api";
const $ = (id) => document.getElementById(id);
const state = {
  token: localStorage.getItem("ca_token"),
  user: null,
  mode: "text",
  recorder: null,
  chunks: [],
};
const QUICK = ["Where is the library?", "Canteen timings", "How do I get a bonafide certificate?", "Campus Wi-Fi login", "Lab timings"];

// Small DOM helper: h("p", {textContent: "..."}, child)
const h = (tag, props = {}, ...kids) => {
  const el = document.createElement(tag);
  Object.assign(el, props);
  kids.forEach((k) => el.append(k));
  return el;
};

// ---------- API ----------
async function api(path, { method = "GET", body, form, raw = false } = {}) {
  const headers = {};
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  let payload;
  if (form) payload = form;
  else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  const r = await fetch(API + path, { method, headers, body: payload });
  if (raw) {
    if (!r.ok) throw new Error("Request failed");
    return r;
  }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    if (r.status === 401 && state.token) logout();
    const d = data.detail;
    throw new Error(Array.isArray(d) ? d[0].msg : d || "Something went wrong");
  }
  return data;
}

// ---------- Theme ----------
function setTheme(t) {
  document.documentElement.dataset.theme = t;
  localStorage.setItem("ca_theme", t);
}
setTheme(localStorage.getItem("ca_theme") || "light");
$("themeBtn").onclick = () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");

// ---------- Screens ----------
function showAuth() {
  $("authScreen").classList.remove("hidden");
  $("appScreen").classList.add("hidden");
}
function showApp() {
  $("authScreen").classList.add("hidden");
  $("appScreen").classList.remove("hidden");
}

// ---------- Auth ----------
document.querySelectorAll(".tab").forEach((tab) => {
  tab.onclick = () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t === tab));
    $("loginForm").classList.toggle("hidden", tab.dataset.tab !== "login");
    $("signupForm").classList.toggle("hidden", tab.dataset.tab !== "signup");
    $("authError").textContent = "";
  };
});

async function runAuth(path, body) {
  $("authError").textContent = "";
  try {
    const data = await api(path, { method: "POST", body });
    state.token = data.token;
    state.user = data.user;
    localStorage.setItem("ca_token", data.token);
    enterApp();
  } catch (err) {
    $("authError").textContent = err.message;
  }
}

$("loginForm").onsubmit = (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  runAuth("/auth/login", { email: f.get("email"), password: f.get("password") });
};
$("signupForm").onsubmit = (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  runAuth("/auth/signup", { name: f.get("name"), email: f.get("email"), password: f.get("password") });
};
$("logoutBtn").onclick = logout;
$("newChatBtn").onclick = resetChat;

function logout() {
  state.token = null;
  state.user = null;
  localStorage.removeItem("ca_token");
  showAuth();
}

function enterApp() {
  showApp();
  $("userBox").textContent = state.user ? `👤 ${state.user.name}` : "Guest mode · history not saved";
  resetChat();
  if (state.user) loadHistory();
  else $("historyList").replaceChildren(h("li", { className: "empty", textContent: "Log in to save your chat history" }));
}

// ---------- Chat rendering ----------
const scrollDown = () => { const c = $("chat"); c.scrollTop = c.scrollHeight; };

function userBubble(text) {
  const row = h("div", { className: "row user" }, h("div", { className: "bubble", textContent: text }));
  $("chat").append(row);
  scrollDown();
}

function botBubble(text, lang = "en") {
  const bubble = h("div", { className: "bubble" }, h("p", { textContent: text, lang }));
  $("chat").append(h("div", { className: "row bot" }, h("div", { className: "avatar", textContent: "🎓" }), bubble));
  scrollDown();
  return bubble;
}

function typingRow() {
  const row = h("div", { className: "row bot" },
    h("div", { className: "avatar", textContent: "🎓" }),
    h("div", { className: "bubble typing" }, h("span"), h("span"), h("span")));
  $("chat").append(row);
  scrollDown();
  return row;
}

function renderAnswer(data, latency) {
  const bubble = botBubble(data.answer, data.lang);
  if ($("speakOn").checked) speak(data.answer, data.lang, bubble);
  bubble.append(ratingRow(data, latency));
}

function resetChat() {
  $("chat").replaceChildren();
  botBubble("வணக்கம்! · నమస్కారం! · Hello! 👋 Ask me about classrooms, timetables, labs, library, canteen, events or academic procedures.");
}

async function speak(text, lang, bubble) {
  try {
    const r = await api("/speak", { method: "POST", body: { text, lang }, raw: true });
    const audio = h("audio", { controls: true, src: URL.createObjectURL(await r.blob()) });
    bubble.append(audio);
    audio.play().catch(() => {});
  } catch { /* speech is optional */ }
}

// Rating row used for the user study
function ratingRow(data, latency) {
  const correct = h("select", {},
    h("option", { value: "Yes", textContent: "Correct ✔" }),
    h("option", { value: "No", textContent: "Wrong ✘" }));
  const rating = h("select", {}, ...[5, 4, 3, 2, 1].map((n) => h("option", { value: String(n), textContent: `⭐ ${n}/5` })));
  const save = h("button", { className: "ghost", textContent: "Log for study" });
  const status = h("span");

  save.onclick = async () => {
    save.disabled = true;
    try {
      await api("/rate", {
        method: "POST",
         body: {
          participant: $("participant").value.trim(),
          mode: data.mode, language: data.lang, query: data.query, matched_id: data.matched_id,
          latency_s: latency, correct: correct.value, rating: Number(rating.value),
        },
      });
      status.textContent = "✓ Logged";
    } catch (e) {
      status.textContent = "Failed: " + e.message;
      save.disabled = false;
    }
  };
  return h("div", { className: "rate" }, correct, rating, save, status);
}

// ---------- Text questions ----------
async function askText(query) {
  userBubble(query);
  const pending = typingRow();
  const t0 = Date.now();
  try {
    const data = await api("/ask", { method: "POST", body: { query, language: $("language").value } });
    pending.remove();
    renderAnswer(data, (Date.now() - t0) / 1000);
    if (state.user) loadHistory();
  } catch (err) {
    pending.remove();
    botBubble(err.message);
  }
}

$("textForm").onsubmit = (e) => {
  e.preventDefault();
  const q = $("textInput").value.trim();
  if (!q) return;
  $("textInput").value = "";
  askText(q);
};

$("chips").replaceChildren(...QUICK.map((q) => h("button", { className: "chip", type: "button", textContent: q, onclick: () => askText(q) })));

document.querySelectorAll(".mode-toggle button").forEach((btn) => {
  btn.onclick = () => {
    state.mode = btn.dataset.mode;
    document.querySelectorAll(".mode-toggle button").forEach((b) => b.classList.toggle("active", b === btn));
    $("textForm").classList.toggle("hidden", state.mode !== "text");
    $("voiceBar").classList.toggle("hidden", state.mode !== "voice");
  };
});

// ---------- Chat history (sidebar) ----------
async function loadHistory() {
  try {
    const items = await api("/history");
    if (!items.length) {
      $("historyList").replaceChildren(h("li", { className: "empty", textContent: "No questions yet" }));
      return;
    }
    $("historyList").replaceChildren(...items.map((it) =>
      h("li", { className: "hist", onclick: () => showExchange(it) },
        h("div", { className: "hq", textContent: (it.mode === "voice" ? "🎤 " : "") + it.query }),
        h("div", { className: "hm", textContent: it.created_at }))));
  } catch { /* history is optional */ }
}

function showExchange(it) {
  $("chat").replaceChildren();
  userBubble((it.mode === "voice" ? "🎤 " : "") + it.query);
  botBubble(it.answer, it.lang);
}

$("clearHistBtn").onclick = async () => {
  if (!state.user || !confirm("Clear all your chat history?")) return;
  await api("/history", { method: "DELETE" });
  loadHistory();
};

// ---------- Voice questions ----------
// Browsers record WebM/MP4. The backend needs 16 kHz mono WAV, so we convert here.
async function toWav(blob) {
  const ctx = new AudioContext();
  const decoded = await ctx.decodeAudioData(await blob.arrayBuffer());
  await ctx.close();

  const rate = 16000;
  const offline = new OfflineAudioContext(1, Math.ceil(decoded.duration * rate), rate);
  const src = offline.createBufferSource();
  src.buffer = decoded;
  src.connect(offline.destination);
  src.start();
  const rendered = await offline.startRendering();
  return encodeWav(rendered.getChannelData(0), rate);
}

function encodeWav(samples, rate) {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  const write = (off, s) => { for (let i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i)); };
  write(0, "RIFF");
  view.setUint32(4, 36 + samples.length * 2, true);
  write(8, "WAVE");
  write(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, rate, true);
  view.setUint32(28, rate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  write(36, "data");
  view.setUint32(40, samples.length * 2, true);
  let off = 44;
  for (let i = 0; i < samples.length; i++, off += 2) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(off, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return new Blob([buffer], { type: "audio/wav" });
}

const micBtn = $("micBtn");
micBtn.onclick = async () => {
  // Second tap stops recording
  if (state.recorder && state.recorder.state === "recording") {
    state.recorder.stop();
    return;
  }

  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  } catch {
    $("micStatus").textContent = "Microphone permission denied.";
    return;
  }

  state.chunks = [];
  const rec = new MediaRecorder(stream);
  state.recorder = rec;
  rec.ondataavailable = (e) => { if (e.data.size) state.chunks.push(e.data); };

  rec.onstop = async () => {
    stream.getTracks().forEach((t) => t.stop());
    micBtn.classList.remove("recording");
    $("micStatus").textContent = "Processing…";
    const pending = typingRow();
    const t0 = Date.now();
    try {
      const wav = await toWav(new Blob(state.chunks, { type: rec.mimeType }));
      const form = new FormData();
      form.append("audio", wav, "question.wav");
      form.append("language", $("language").value);
      const data = await api("/voice", { method: "POST", form });
      pending.remove();
      userBubble("🎤 " + data.transcript);
      renderAnswer(data, (Date.now() - t0) / 1000);
      if (state.user) loadHistory();
    } catch (err) {
      pending.remove();
      botBubble(err.message);
    } finally {
      $("micStatus").textContent = "Tap the mic and speak";
    }
  };

  rec.start();
  micBtn.classList.add("recording");
  $("micStatus").textContent = "Listening… tap again to stop";
};

// ---------- Start ----------
async function init() {
  if (state.token) {
    try {
      state.user = await api("/auth/me");
      enterApp();
      return;
    } catch {
      state.token = null;
      localStorage.removeItem("ca_token");
    }
  }
  showAuth();
}
init();
