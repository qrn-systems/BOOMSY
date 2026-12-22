// Boomsy Clip : capte le son d'un onglet et l'envoie à l'app Boomsy (127.0.0.1), ou l'enregistre dans le format choisi.
import { fileName } from "./formats.js";

const PORTS = [8788, 8789, 8790, 8791];
const t = (k, sub) => chrome.i18n.getMessage(k, sub) || k;
const KEEP_KEY = "Alt+Shift+S";

// ------------------------------------------------------------------ réglages
async function settings() {
  const s = await chrome.storage.local.get({ token: null, port: null, seconds: 30, edit: true, autoRewind: true, format: "mp3" });
  return s;
}

// ------------------------------------------------------------------ Boomsy
async function post(port, path, { token, json, timeout = 1500 } = {}) {
  const ctl = new AbortController();
  const timer = timeout ? setTimeout(() => ctl.abort(), timeout) : null;
  try {
    const res = await fetch(`http://127.0.0.1:${port}${path}`, {
      method: "POST", signal: ctl.signal,
      headers: { "Content-Type": "application/json", ...(token ? { "X-Boomsy-Token": token } : {}) },
      body: JSON.stringify(json || {}),
    });
    const out = await res.json().catch(() => ({}));
    return { status: res.status, ...out };
  } finally {
    if (timer) clearTimeout(timer);
  }
}

/** Trouve Boomsy : { online, paired, port, version }. */
async function findBoomsy() {
  const s = await settings();
  const order = s.port ? [s.port, ...PORTS.filter((p) => p !== s.port)] : PORTS;
  for (const port of order) {
    try {
      const r = await post(port, "/status", { token: s.token, timeout: 800 });
      if (r.app === "Boomsy") {
        if (port !== s.port) await chrome.storage.local.set({ port });
        const theme = /^#[0-9a-f]{6}$/i.test(r.accent || "") && /^#[0-9a-f]{6}$/i.test(r.accent2 || "") ? { accent: r.accent, accent2: r.accent2 } : null;
        if (theme) await chrome.storage.local.set({ theme });
        return { online: true, paired: !!r.paired, port, version: r.version, folder: r.folder, theme };
      }
    } catch (e) { /* port suivant */ }
  }
  return { online: false, paired: false };
}

async function pair() {
  const app = await findBoomsy();
  if (!app.online) return { ok: false, error: "offline" };
  const browser = navigator.userAgentData?.brands?.map((b) => b.brand).find((b) => !/Not|Chromium/i.test(b)) || "Chrome";
  // pas de délai court : l'utilisateur doit cliquer sur « Autoriser » dans Boomsy
  const r = await post(app.port, "/pair", { json: { browser }, timeout: 180000 });
  if (r.ok && r.token) {
    await chrome.storage.local.set({ token: r.token, port: app.port });
    return { ok: true };
  }
  return { ok: false, error: r.error || "denied" };
}

// ------------------------------------------------------------------ document offscreen
async function ensureOffscreen() {
  const has = await chrome.offscreen.hasDocument?.();
  if (has) return;
  try {
    await chrome.offscreen.createDocument({
      url: "offscreen.html", reasons: ["USER_MEDIA"],
      justification: "Capture the audio of the tab chosen by the user to keep it as a sound.",
    });
  } catch (e) {
    if (!/single offscreen/i.test(String(e))) throw e;
  }
}

async function offscreen(type, extra = {}) {
  const has = await chrome.offscreen.hasDocument?.();
  if (!has && type !== "start") return { capturing: false };
  return chrome.runtime.sendMessage({ to: "offscreen", type, ...extra });
}

async function captureState() {
  return (await offscreen("state")) || { capturing: false };
}

async function setBadge(st) {
  st = st || await captureState();
  const text = !st.capturing ? "" : st.recording ? t("badgeRec") : t("badgeRew");
  await chrome.action.setBadgeText({ text });
  const { theme } = await chrome.storage.local.get("theme");
  await chrome.action.setBadgeBackgroundColor({ color: st.recording ? "#ff3b5c" : (theme && theme.accent) || "#a3d63a" });
}

/** Démarre la capture d'un onglet (doit suivre un clic ou un raccourci de l'utilisateur). */
async function startCapture(tab, record = false) {
  const streamId = await chrome.tabCapture.getMediaStreamId({ targetTabId: tab.id });
  await ensureOffscreen();
  let st = await offscreen("start", { streamId, tabId: tab.id, title: tab.title || "" });
  if (st && st.error) throw new Error(st.error);
  if (record) st = await offscreen("record", { on: true });
  await setBadge(st);
  return st;
}

async function stopCapture() {
  const st = await offscreen("stop");
  await chrome.offscreen.closeDocument?.().catch(() => {});
  await setBadge({ capturing: false });
  return st;
}

function notify(title, message) {
  chrome.notifications.create({ type: "basic", iconUrl: "icons/icon128.png", title, message, priority: 0 });
}

/** Garde le rewind (ou la prise en cours) et l'envoie à Boomsy, ou le télécharge dans le format choisi. */
async function keep({ seconds, fromRecord, download } = {}) {
  const s = await settings();
  const st = await captureState();
  if (!st.capturing) return { ok: false, error: "no-capture" };
  const app = await findBoomsy();
  const boomsy = app.online && app.paired ? { port: app.port, token: s.token } : null;
  const name = st.title;
  const r = await offscreen("take", { seconds: seconds || s.seconds, fromRecord: !!fromRecord, boomsy, name, edit: s.edit, download: !!download, format: s.format });
  if (!r.ok) {
    notify(t("errTitle"), r.error === "silence" ? t("errSilence") : t("errGeneric", [r.error || "?"]));
  } else if (r.sent) {
    notify(t("sentTitle"), t("sentBody", [name.slice(0, 60)]));
  } else if (r.url) {
    const file = fileName(name, r.format);
    try {
      await chrome.downloads.download({ url: r.url, filename: `Boomsy/${file}` });
    } catch (e) {                       // nom refusé par le navigateur : date et heure à la place
      await chrome.downloads.download({ url: r.url, filename: `Boomsy/${fileName("", r.format)}` });
    }
    const fallback = download && r.format !== s.format;
    notify(t("savedTitle"), fallback ? t("savedFallback", [s.format.toUpperCase()])
      : download ? t("savedAs", [file]) : app.online ? t("errUnpaired") : t("savedBody"));
    await setBadge();
    return { ...r, download: !!download, fallback, wanted: s.format, file };
  }
  await setBadge();
  return r;
}

async function addUrl(url, name) {
  if (!/^https?:/i.test(url || "")) {
    notify(t("errTitle"), t("errType"));
    return;
  }
  const s = await settings();
  const app = await findBoomsy();
  if (!app.online || !app.paired) {
    notify(t("errTitle"), app.online ? t("errUnpaired") : t("appOfflineHint"));
    return;
  }
  try {
    const r = await post(app.port, "/url", { token: s.token, json: { url, name, edit: s.edit }, timeout: 40000 });
    if (r.ok) notify(t("sentTitle"), t("sentBody", [name || url.split("/").pop().slice(0, 60)]));
    else notify(t("errTitle"), ["type", "decode", "url"].includes(r.error) ? t("errType") : t("errGeneric", [r.error || String(r.status)]));
  } catch (e) {
    notify(t("errTitle"), t("errGeneric", [String(e.message || e)]));
  }
}

// ------------------------------------------------------------------ événements
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({ id: "boomsy-add", title: t("ctxAdd"), contexts: ["audio", "video", "link"] });
});

chrome.contextMenus.onClicked.addListener((info, tab) => {
  if (info.menuItemId !== "boomsy-add") return;
  const url = info.srcUrl || info.linkUrl;
  const name = info.mediaType ? (tab && tab.title) : (info.selectionText || "");
  addUrl(url, name || "");
});

chrome.commands.onCommand.addListener(async (command, tab) => {
  try {
    tab = tab || (await chrome.tabs.query({ active: true, currentWindow: true }))[0];
    const st = await captureState();
    if (command === "keep-clip") {
      if (st.capturing) return void keep({ fromRecord: st.recording });
      await startCapture(tab);
      notify("Boomsy Clip", t("rewindStarted", [KEEP_KEY]));
    } else if (command === "toggle-record") {
      if (st.capturing && st.recording) return void keep({ fromRecord: true });
      if (st.capturing && st.tabId === tab.id) { await offscreen("record", { on: true }); return void setBadge(); }
      await startCapture(tab, true);
    }
  } catch (e) {
    notify(t("errTitle"), t("cantCapture"));
  }
});

chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  if (msg.to !== "bg") return false;
  (async () => {
    try {
      switch (msg.type) {
        case "status": {
          const [app, st, s] = await Promise.all([findBoomsy(), captureState(), settings()]);
          return reply({ app, capture: st, settings: s, keepKey: KEEP_KEY });
        }
        case "capture": return reply(await captureState());
        case "pair": return reply(await pair());
        case "start": return reply(await startCapture(msg.tab, !!msg.record));
        case "stop": return reply(await stopCapture());
        case "record": {
          const st = await offscreen("record", { on: !!msg.on });
          await setBadge(st);
          return reply(st);
        }
        case "keep": return reply(await keep(msg));
        case "set": await chrome.storage.local.set(msg.values); return reply({ ok: true });
        case "record-full": await keep({ fromRecord: true }); return reply({ ok: true });
        case "ended": await chrome.offscreen.closeDocument?.().catch(() => {}); await setBadge({ capturing: false }); return reply({ ok: true });
        default: return reply({ ok: false, error: "unknown" });
      }
    } catch (e) {
      reply({ ok: false, error: String(e && e.message || e) });
    }
  })();
  return true;
});
