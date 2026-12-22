// Fenêtre de l'extension : état de Boomsy, rewind de l'onglet, enregistrement.
const $ = (id) => document.getElementById(id);
const t = (k, sub) => chrome.i18n.getMessage(k, sub) || k;
const bg = (type, extra = {}) => chrome.runtime.sendMessage({ to: "bg", type, ...extra });

let tab = null;
let status = null;
let seconds = 30;
let busy = false;
let format = "mp3";
const APP_URL = "https://github.com/qrn-systems/Boomsy/releases/latest";
const LOCAL_FORMATS = ["mp3", "wav"];      // les autres sont convertis par l'app Boomsy

for (const el of document.querySelectorAll("[data-i18n]")) el.textContent = t(el.dataset.i18n);
for (const el of document.querySelectorAll("[data-i18n-title]")) el.title = t(el.dataset.i18nTitle);

const fmt = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const capturable = (u) => /^(https?|file):/i.test(u || "");

function show(id) {
  for (const s of ["idle", "rew", "rec", "other", "blocked"]) $(s).hidden = s !== id;
}

function say(text, kind = "") {
  const m = $("msg");
  m.textContent = text; m.className = `msg ${kind}`; m.hidden = !text;
}

// texte lisible sur la couleur du thème : foncé sur une couleur claire (vert Boomsy), blanc sinon (même règle que l'app)
function fgOn(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.36 ? "#0f1208" : "#ffffff";
}

// couleurs du thème choisi dans Boomsy (gardées pour quand l'app est fermée)
function applyTheme(theme) {
  if (!theme) return;
  document.documentElement.style.setProperty("--accent", theme.accent);
  document.documentElement.style.setProperty("--accent2", theme.accent2);
  document.documentElement.style.setProperty("--accent-fg", fgOn(theme.accent));
}
chrome.storage.local.get("theme").then((s) => applyTheme(s.theme));

function renderApp(app) {
  applyTheme(app.theme);
  const pill = $("app");
  pill.className = "pill " + (app.online && app.paired ? "on" : app.online ? "warn" : "");
  pill.querySelector("span").textContent = app.online ? (app.paired ? "Boomsy" + (app.version ? ` ${app.version}` : "") : t("appUnpaired").split(",")[0]) : t("appOffline");
  pill.title = app.online && app.paired ? t("appOnline") : "";
  const needPair = app.online && !app.paired;
  $("pairbox").hidden = !(needPair || !app.online);
  // jamais connectée à Boomsy : l'app n'est peut-être pas installée (impossible à distinguer d'une app fermée)
  const fresh = !app.online && !status.settings.token;
  $("pairtext").textContent = needPair ? t("appUnpaired") : fresh ? t("getAppHint") : t("appOfflineHint");
  $("getapp").hidden = !fresh;
  $("pair").hidden = !needPair;
}

function renderSeconds(buffered) {
  for (const b of $("secs").querySelectorAll("button")) {
    const s = +b.dataset.s;
    b.classList.toggle("on", s === seconds);
  }
  $("keeplbl").textContent = t("keepLast", [String(seconds)]);   // le temps déjà en mémoire est affiché au-dessus
  $("keeplbl2").textContent = t("keepLast", [String(seconds)]);
}

/** OGG, FLAC et M4A se choisissent seulement quand Boomsy est connecté. */
function renderFormats(app) {
  const ready = app.online && app.paired;
  for (const sel of document.querySelectorAll(".fmt")) {
    for (const o of sel.options) {
      const locked = !ready && !LOCAL_FORMATS.includes(o.value);
      o.disabled = locked;
      const text = o.value.toUpperCase() + (locked ? ` (${t("needsApp")})` : "");
      if (o.textContent !== text) o.textContent = text;       // ne pas redessiner une liste ouverte
    }
    const v = ready || LOCAL_FORMATS.includes(format) ? format : "mp3";
    if (sel.value !== v) sel.value = v;
  }
}

function render() {
  if (!status) return;
  renderFormats(status.app);
  const { app, capture: c } = status;
  renderApp(app);
  if (!busy) {
    if (c.capturing && c.tabId !== tab.id) {
      show("other"); $("othertitle").textContent = c.title || "?";
      $("switch").hidden = !capturable(tab.url);
    } else if (c.capturing && c.recording) {
      show("rec"); $("rectime").textContent = fmt(c.recorded); $("lvl2").style.width = `${Math.min(100, c.peak * 140)}%`;
    } else if (c.capturing) {
      show("rew"); $("mem").textContent = t("inMemory", [fmt(Math.min(c.buffered, 60))]);
      $("lvl").style.width = `${Math.min(100, c.peak * 140)}%`;
    } else if (!capturable(tab.url)) {
      show("blocked");
    } else {
      show("idle");
    }
  }
  renderSeconds(c.buffered);
}

async function refresh() {
  status = await bg("status");
  render();
}

async function act(fn) {
  if (busy) return;
  busy = true;
  for (const b of document.querySelectorAll("button")) b.disabled = true;
  try { await fn(); } catch (e) { say(t("errGeneric", [String(e.message || e)]), "err"); }
  busy = false;
  for (const b of document.querySelectorAll("button")) b.disabled = false;
  await refresh();
}

function afterKeep(r) {
  if (!r || !r.ok) say(r && r.error === "silence" ? t("errSilence") : t("errGeneric", [r && r.error || "?"]), "err");
  else if (r.sent) say(`✓ ${t("sentTitle")}`, "ok");
  else if (r.fallback) say(t("savedFallback", [r.wanted.toUpperCase()]), "ok");
  else say(r.download ? `✓ ${t("savedAs", [r.file])}` : t("savedBody"), "ok");
}

async function start(record) {
  const r = await bg("start", { tab: { id: tab.id, title: tab.title }, record });
  if (r && r.error) throw new Error(r.error);
}

$("rewind").onclick = () => act(() => start(false));
$("record").onclick = () => act(() => start(true));
$("switch").onclick = () => act(() => start(false));
$("recnow").onclick = () => act(() => bg("record", { on: true }));
$("cancel").onclick = () => act(() => bg("record", { on: false }));
$("stop").onclick = () => act(() => bg("stop"));
$("keep").onclick = () => act(async () => { say(t("sending")); afterKeep(await bg("keep", { seconds })); });
$("keepother").onclick = $("keep").onclick;
$("send").onclick = () => act(async () => { say(t("sending")); afterKeep(await bg("keep", { fromRecord: true })); });
async function download(extra) {
  say(t("converting"));
  // le format affiché : MP3 si celui gardé en mémoire demande Boomsy et qu'il est fermé
  const shown = document.querySelector(".fmt").value;
  if (shown !== format) await setFormat(shown);
  afterKeep(await bg("keep", { download: true, ...extra }));
}
async function setFormat(f) {
  format = f;
  await bg("set", { values: { format } });
  render();
}
$("dl").onclick = () => act(() => download({ seconds }));
$("dlrec").onclick = () => act(() => download({ fromRecord: true }));
for (const sel of document.querySelectorAll(".fmt")) {
  for (const o of sel.options) o.value = o.textContent;
  sel.onchange = () => setFormat(sel.value);
}
$("pair").onclick = () => act(async () => {
  say(t("connecting"));
  const r = await bg("pair");
  say(r.ok ? `✓ ${t("appOnline")}` : t("pairDenied"), r.ok ? "ok" : "err");
});
$("getapp").onclick = () => chrome.tabs.create({ url: APP_URL });
$("edit").onchange = (e) => bg("set", { values: { edit: e.target.checked } });
$("auto").onchange = (e) => bg("set", { values: { autoRewind: e.target.checked } });
for (const b of $("secs").querySelectorAll("button")) {
  b.onclick = () => { seconds = +b.dataset.s; bg("set", { values: { seconds } }); render(); };
}

(async () => {
  [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  $("tabtitle").textContent = capturable(tab.url) ? (tab.title || tab.url || "") : t("browserPage");
  $("favicon").src = tab.favIconUrl || "icons/icon16.png";
  $("favicon").onerror = () => { $("favicon").src = "icons/icon16.png"; };
  await refresh();
  seconds = status.settings.seconds || 30;
  format = status.settings.format || "mp3";
  $("edit").checked = status.settings.edit !== false;
  $("auto").checked = status.settings.autoRewind !== false;
  // ouvrir Boomsy Clip sur une vidéo lance le rewind tout de suite : « Garder » et « Enregistrer » sont là
  if (status.settings.autoRewind !== false && !status.capture.capturing && capturable(tab.url)) {
    await act(() => start(false));
  }
  $("keys").textContent = t("shortcuts", [status.keepKey.replace("Shift", "⇧")]);
  render();
  let n = 0;
  setInterval(async () => {
    if (busy) return;
    if (++n % 8 === 0) return refresh();            // Boomsy : toutes les ~3 s
    status.capture = await bg("capture"); render();  // niveau et temps : en continu
  }, 400);
})();
