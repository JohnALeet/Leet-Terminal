// A real web page inside a Ghostty block, like Leet Terminal's web widget.
// Runs the installed Google Chrome without a window, over a private pipe, and
// draws its picture with the Kitty graphics protocol. Started by `leet web`.
import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const LINUX = process.platform === "linux", TMUX = !!process.env.TMUX;
// The browser chosen with `leet browser`.
let BROWSER = "Google Chrome";
try { BROWSER = /^browser (.+)$/m.exec(fs.readFileSync(path.join(os.homedir(), ".config/ghostty/leet-settings"), "utf8"))?.[1].trim() ?? BROWSER; } catch {}
const CHOSEN = !LINUX && BROWSER !== "Google Chrome";
const ON_LINUX = { "Google Chrome": ["google-chrome", "google-chrome-stable"], Chromium: ["chromium", "chromium-browser"], "Brave Browser": ["brave-browser"], "Microsoft Edge": ["microsoft-edge"] };
const linuxBrowser = () => [...(ON_LINUX[BROWSER] ?? []), ...Object.values(ON_LINUX).flat()].map((n) => "/usr/bin/" + n).find((p) => fs.existsSync(p)) ?? "";
const CHROME = LINUX ? linuxBrowser() : `/Applications/${BROWSER}.app/Contents/MacOS/${BROWSER}`;
const LOG = process.env.LEET_WEB_LOG;
const log = (...a) => LOG && fs.appendFileSync(LOG, a.join(" ") + "\n");
const out = (s, cb) => process.stdout.write(s, cb);
const clean = (s) => String(s).replace(/[\x00-\x1f\x7f-\x9f]/g, "");

// ------------------------------------------------------------------ Chrome
// Logins are kept in a profile of its own. Each open web block needs one.
function profile() {
  const base = path.join(os.homedir(), LINUX ? ".local/share/wave-web" : "Library/Application Support/wave-web", CHOSEN ? BROWSER : "");
  for (let n = 1; ; n++) {
    const dir = path.join(base, `profile-${n}`);
    fs.mkdirSync(dir, { recursive: true, mode: 0o700 });
    const lock = path.join(dir, "wave-lock"), mine = String(process.pid);
    for (let attempt = 0; attempt < 2; attempt++) {
      try { fs.symlinkSync(mine, lock); process.on("exit", () => { try { fs.unlinkSync(lock); } catch {} }); return dir; } catch {}
      let alive = false;
      try { process.kill(+fs.readlinkSync(lock), 0); alive = true; } catch {}
      if (alive) break;
      try { fs.unlinkSync(lock); } catch {}   // left over from a crash
    }
  }
}
if (!fs.existsSync(CHROME)) { console.error(LINUX ? "No browser found. Install Google Chrome or Chromium." : `${BROWSER} is not installed. Choose another with: leet browser`); process.exit(1); }
const version = LINUX ? /\d+/.exec(spawnSync(CHROME, ["--version"]).stdout.toString())[0] : spawnSync("/usr/bin/defaults", ["read", `/Applications/${BROWSER}.app/Contents/Info`, "CFBundleShortVersionString"]).stdout.toString().split(".")[0];
const chrome = spawn(CHROME, [
  "--headless=new", "--remote-debugging-pipe", `--user-data-dir=${profile()}`,
  "--no-first-run", "--no-default-browser-check", "--hide-scrollbars", "--force-device-scale-factor=2",
  `--user-agent=Mozilla/5.0 (${LINUX ? "X11; Linux x86_64" : "Macintosh; Intel Mac OS X 10_15_7"}) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/${version}.0.0.0 Safari/537.36`,
  "about:blank",
], { stdio: ["ignore", "ignore", "ignore", "pipe", "pipe"] });
let isReady; const ready = new Promise((ok) => { isReady = ok; });
let seq = 0, session, target, buf = [];
const waiting = new Map(), handlers = {};
chrome.stdio[3].on("error", () => {});
chrome.stdio[4].on("data", (d) => {
  let i;
  while ((i = d.indexOf(0)) >= 0) {
    buf.push(d.subarray(0, i)); d = d.subarray(i + 1);
    const m = JSON.parse(Buffer.concat(buf).toString()); buf = [];
    if (m.id) { const w = waiting.get(m.id); waiting.delete(m.id); m.error ? w?.[1](new Error(m.error.message)) : w?.[0](m.result); }
    else if (!m.sessionId || m.sessionId === session) handlers[m.method]?.(m.params);
  }
  if (d.length) buf.push(d);
});
const send = (method, params = {}, s = session) => new Promise((ok, no) => {
  const id = ++seq; waiting.set(id, [ok, no]);
  chrome.stdio[3].write(JSON.stringify({ id, method, params, ...(s ? { sessionId: s } : {}) }) + "\0");
});
const fire = (m, p) => send(m, p).catch((e) => log(m, e.message));

// ------------------------------------------------------------------ screen
let cellW = 0, cellH = 0, dpr = 2, url = "", note = "", loading = false;
let hot = -1, editing = null, fresh = false, ask = null, imageId = 1, pageCells = [0, 0];
const cols = () => process.stdout.columns || 80, rows = () => process.stdout.rows || 24;

function drawBar() {
  const w = cols();
  let text;
  if (ask) text = " " + clean(ask.message) + "  (y/n)";
  else if (editing !== null) text = " " + clean(editing);
  else text = " " + (note ? note + "  " : "") + (clean(url) || "Cmd L: address   Ctrl Q: close");
  const room = Math.max(4, w - 16);
  const cursor = editing !== null && !ask;
  text = [...text]; if (text.length > room) text = cursor ? text.slice(-room) : text.slice(0, room);
  const style = cursor ? (fresh ? "\x1b[48;2;58;74;56m" : "\x1b[48;2;50;50;50m") : "\x1b[48;2;34;34;34m";
  const b = (n, t) => (n === hot ? "\x1b[48;2;52;122;48;38;2;245;255;240;1m" : "\x1b[0;48;2;34;34;34;38;2;88;193;66m") + t + "\x1b[0;48;2;34;34;34m";
  out(`\x1b[?2026h\x1b[1;1H\x1b[0;48;2;34;34;34m ${b(0, " ← ")}${b(1, " → ")}${b(2, loading ? " × " : " ↻ ")} ${style}\x1b[38;2;240;240;240m` +
    text.join("") + " ".repeat(Math.max(0, room - text.length)) + `\x1b[0;48;2;34;34;34m ${b(3, " ↗ ")}  \x1b[0m` +
    (cursor ? `\x1b[1;${Math.min(w, 11 + text.length)}H\x1b[?25h` : "\x1b[?25l") + "\x1b[?2026l");
}
// tmux knows nothing of pictures. It passes one on to Ghostty, and holds special
// characters in its place, whose colour is the picture's number.
const MARKS = "0305 030D 030E 0310 0312 033D 033E 033F 0346 034A 034B 034C 0350 0351 0352 0357 035B 0363 0364 0365 0366 0367 0368 0369 036A 036B 036C 036D 036E 036F 0483 0484 0485 0486 0487 0592 0593 0594 0595 0597 0598 0599 059C 059D 059E 059F 05A0 05A1 05A8 05A9 05AB 05AC 05AF 05C4 0610 0611 0612 0613 0614 0615 0616 0617 0657 0658 0659 065A 065B 065D 065E 06D6 06D7 06D8 06D9 06DA 06DB 06DC 06DF 06E0 06E1 06E2 06E4 06E7 06E8 06EB 06EC 0730 0732 0733 0735 0736 073A 073D 073F 0740 0741 0743 0745 0747 0749 074A 07EB 07EC 07ED 07EE 07EF 07F0 07F1 07F3 0816 0817 0818 0819 081B 081C 081D 081E 081F 0820 0821 0822 0823 0825 0826 0827 0829 082A 082B 082C 082D 0951 0953 0954 0F82 0F83 0F86 0F87 135D 135E 135F 17DD 193A 1A17 1A75 1A76 1A77 1A78 1A79 1A7A 1A7B 1A7C 1B6B 1B6D 1B6E 1B6F 1B70 1B71 1B72 1B73 1CD0 1CD1 1CD2 1CDA 1CDB 1CE0 1DC0 1DC1 1DC3 1DC4 1DC5 1DC6 1DC7 1DC8 1DC9 1DCB 1DCC 1DD1 1DD2 1DD3 1DD4 1DD5 1DD6 1DD7 1DD8 1DD9 1DDA 1DDB 1DDC 1DDD 1DDE 1DDF 1DE0 1DE1 1DE2 1DE3 1DE4 1DE5 1DE6 1DFE 20D0 20D1 20D4 20D5 20D6 20D7 20DB 20DC 20E1 20E7 20E9 20F0 2CEF 2CF0 2CF1 2DE0 2DE1 2DE2 2DE3 2DE4 2DE5 2DE6 2DE7 2DE8 2DE9 2DEA 2DEB 2DEC 2DED 2DEE 2DEF 2DF0 2DF1 2DF2 2DF3 2DF4 2DF5 2DF6 2DF7 2DF8 2DF9 2DFA 2DFB 2DFC 2DFD 2DFE 2DFF A66F A67C A67D A6F0 A6F1 A8E0 A8E1 A8E2 A8E3 A8E4 A8E5 A8E6 A8E7 A8E8 A8E9 A8EA A8EB A8EC A8ED A8EE A8EF A8F0 A8F1 AAB0 AAB2 AAB3 AAB7 AAB8 AABE AABF AAC1 FE20 FE21 FE22 FE23 FE24 FE25 FE26 10A0F 10A38 1D185 1D186 1D187 1D188 1D189 1D1AA 1D1AB 1D1AC 1D1AD 1D242 1D243 1D244".split(" ").map((h) => String.fromCodePoint(parseInt(h, 16)));
const pass = (s) => "\x1bPtmux;" + s.replaceAll("\x1b", "\x1b\x1b") + "\x1b\\";
const base = (process.pid % 60000) * 4 + 256;
function drawFrameTmux(png, done) {
  const next = imageId === 1 ? 2 : 1, id = base + next, r = Math.min(pageCells[1], MARKS.length);
  let s = "";
  for (let i = 0; i < png.length; i += 4096) {
    const more = i + 4096 < png.length ? 1 : 0;
    s += pass((i ? `\x1b_Gm=${more},q=2;` : `\x1b_Ga=T,U=1,f=100,t=d,i=${id},q=2,c=${pageCells[0]},r=${r},m=${more};`) + png.slice(i, i + 4096) + "\x1b\\");
  }
  s += `\x1b[?2026h\x1b[38;2;${id >> 16 & 255};${id >> 8 & 255};${id & 255}m`;
  for (let y = 0; y < r; y++) s += `\x1b[${y + 2};1H\u{10EEEE}${MARKS[y]}${MARKS[0]}` + "\u{10EEEE}".repeat(pageCells[0] - 1);
  s += "\x1b[0m\x1b[?2026l" + pass(`\x1b_Ga=d,d=I,i=${base + imageId},q=2\x1b\\`);
  imageId = next;
  out(s, done);
}
function drawFrame(png, done) {
  if (TMUX) return drawFrameTmux(png, done);
  const next = imageId === 1 ? 2 : 1;
  let s = "\x1b[?2026h\x1b7\x1b[2;1H";
  for (let i = 0; i < png.length; i += 4096) {
    const more = i + 4096 < png.length ? 1 : 0;
    s += i ? `\x1b_Gm=${more};` : `\x1b_Ga=T,f=100,t=d,i=${next},p=1,q=1,C=1,c=${pageCells[0]},r=${pageCells[1]},m=${more};`;
    s += png.slice(i, i + 4096) + "\x1b\\";
  }
  s += `\x1b_Ga=d,d=I,i=${imageId},q=2\x1b\\\x1b8\x1b[?2026l`;
  imageId = next;
  out(s, done);
}
async function layout() {
  if (!cellW || !session) return;
  pageCells = [cols(), Math.max(1, rows() - 1)];
  dpr = cellH > 28 ? 2 : 1; // Retina screens report doubled pixels
  const w = Math.round(pageCells[0] * cellW / dpr), h = Math.round(pageCells[1] * cellH / dpr);
  log("layout", w, h, dpr);
  await send("Page.stopScreencast").catch(() => {});
  await send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: dpr === 2 ? 0 : 1, mobile: false });
  await send("Page.startScreencast", { format: "png", maxWidth: w * dpr, maxHeight: h * dpr });
  isReady();
  drawBar();
}
function askCell() {
  if (!TMUX) return out("\x1b[16t");
  const [w, h] = spawnSync("/usr/bin/tmux", ["display-message", "-p", "-t", process.env.TMUX_PANE, "#{client_cell_width} #{client_cell_height}"]).stdout.toString().split(" ").map(Number);
  cellW = w || 10; cellH = h || 21; layout().catch((e) => log(e));
}
let resizeTimer;
process.stdout.on("resize", () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(() => { lastFrame = ""; out("\x1b[2J"); askCell(); drawBar(); }, 120); });

// ------------------------------------------------------------------ actions
function toUrl(a) {
  a = a.trim();
  if (/^https?:\/\//i.test(a)) return a;
  if (/^(localhost|\d+(\.\d+){3})(:\d+)?(\/\S*)?$/i.test(a)) return "http://" + a;
  if (/^[\w-]+(\.[\w-]+)+(:\d+)?([/?#]\S*)?$/.test(a)) return "https://" + a;
  return "https://www.google.com/search?q=" + encodeURIComponent(a);
}
async function go(a) {
  note = ""; loading = true; url = toUrl(a); drawBar();
  try { await ready; const r = await send("Page.navigate", { url }); if (r.errorText) { note = "[" + r.errorText + "]"; loading = false; } }
  catch (e) { note = "[" + e.message + "]"; loading = false; }
  drawBar();
}
async function history(step) {
  const h = await send("Page.getNavigationHistory"), e = h.entries[h.currentIndex + step];
  if (e && e.url !== "about:blank") fire("Page.navigateToHistoryEntry", { entryId: e.id });
}
const reload = () => fire(loading ? "Page.stopLoading" : "Page.reload");
const edit = () => { editing = url; fresh = true; drawBar(); };
const EXPLORER = "/mnt/c/Windows/explorer.exe";           // Windows' own, from the Ubuntu inside it; it says 1 even when it worked
function external() {
  if (!/^https?:/.test(url)) return;
  const windows = LINUX && fs.existsSync(EXPLORER);
  const failed = () => { note = "[no browser opened: copy the address]"; drawBar(); };
  spawn(windows ? EXPLORER : LINUX ? "xdg-open" : "/usr/bin/open", CHOSEN ? ["-a", BROWSER, url] : [url], { stdio: "ignore" })
    .on("error", failed).on("exit", (code) => { if (code && !windows) failed(); });
}
let quitting = false;
function quit() {
  if (quitting) return; quitting = true;
  out((TMUX ? [1, 2].map((n) => pass(`\x1b_Ga=d,d=I,i=${base + n},q=2\x1b\\`)).join("") : "\x1b_Ga=d,d=A,q=2\x1b\\") + "\x1b[<u\x1b[?2004l\x1b[?1016l\x1b[?1006l\x1b[?1003l\x1b[?25h\x1b[?1049l");
  const end = () => { chrome.kill(); process.exit(0); };
  send("Browser.close", {}, null).catch(() => {}); chrome.once("exit", () => process.exit(0)); setTimeout(end, 1500);
}

// ------------------------------------------------------------------ input
const KEYS = { Enter: 13, Tab: 9, Backspace: 8, Escape: 27, ArrowLeft: 37, ArrowUp: 38, ArrowRight: 39, ArrowDown: 40, Home: 36, End: 35, PageUp: 33, PageDown: 34, Delete: 46 };
function press(key, mods = 0, extra = {}) {
  const char = key.length === 1 || [...key].length === 1;
  const text = key === "Enter" ? "\r" : char && !(mods & 6) ? key : undefined;
  const vk = KEYS[key] ?? (/^[a-z0-9 ]$/i.test(key) ? key.toUpperCase().charCodeAt(0) : 0);
  const code = KEYS[key] ? key : /^[a-z]$/i.test(key) ? "Key" + key.toUpperCase() : /^\d$/.test(key) ? "Digit" + key : key === " " ? "Space" : "";
  const p = { key, code, modifiers: mods, windowsVirtualKeyCode: vk };
  fire("Input.dispatchKeyEvent", { type: text ? "keyDown" : "rawKeyDown", ...p, ...(text ? { text } : {}), ...extra });
  fire("Input.dispatchKeyEvent", { type: "keyUp", ...p });
}
async function copy() {
  const r = await send("Runtime.evaluate", { expression: "String(getSelection())", returnByValue: true }).catch(() => null);
  if (r?.result?.value) { LINUX ? out(`\x1b]52;c;${Buffer.from(r.result.value).toString("base64")}\x07`) : spawnSync("/usr/bin/pbcopy", { input: r.result.value }); note = "[copied]"; drawBar(); setTimeout(() => { note = ""; drawBar(); }, 1200); }
}
function key(name, mods = 0) {           // mods: 1 alt, 2 ctrl, 4 cmd, 8 shift
  const cmd = mods & 4, ctrl = mods & 2;
  if (ctrl && name === "q") return quit();
  if (ask) {
    if (/^[yn]$/i.test(name) || name === "Enter" || name === "Escape") { fire("Page.handleJavaScriptDialog", { accept: /^y$/i.test(name) || name === "Enter" }); ask = null; drawBar(); }
    return;
  }
  if ((cmd || ctrl) && name === "l") return edit();
  if ((cmd || ctrl) && name === "r") return reload();
  if ((cmd || ctrl) && name === "o") return external();
  if (editing !== null) {
    if (name === "Enter") { const a = editing; editing = null; a.trim() ? go(a) : drawBar(); return; }
    if (name === "Escape" || (ctrl && name === "c")) editing = null;
    else if (name === "Backspace") editing = fresh || cmd ? "" : [...editing].slice(0, -1).join("");
    else if (ctrl && name === "u") editing = "";
    else if ([...name].length === 1 && !(mods & 7)) editing = (fresh ? "" : editing) + name;
    fresh = false; return drawBar();
  }
  if (cmd && name === "ArrowLeft") return history(-1);
  if (cmd && name === "ArrowRight") return history(1);
  if ((cmd || ctrl) && name === "c") return copy();
  if ((cmd || ctrl) && name === "a") return press("a", 4, { commands: ["selectAll"] });
  press(name, mods);
}
function paste(t) {
  if (editing !== null) { editing = (fresh ? "" : editing) + t.replace(/\s*\n\s*/g, " "); fresh = false; drawBar(); }
  else fire("Input.insertText", { text: t });
}
let down = 0, clicks = 0, lastDown = [0, 0, 0];
function mouse(b, px, py, up) {
  const mods = (b & 4 ? 8 : 0) | (b & 8 ? 1 : 0) | (b & 16 ? 2 : 0), motion = b & 32, wheel = b & 64, n = b & 3;
  const col = Math.floor(px / cellW), top = py < cellH, x = px / dpr, y = (py - cellH) / dpr;
  const over = !top ? -1 : col < 4 ? 0 : col < 7 ? 1 : col < 10 ? 2 : col >= cols() - 6 ? 3 : -1;
  if (over !== hot) { hot = over; drawBar(); }
  if (top && !down) {
    if (n === 0 && !motion && !wheel && !up) {
      if (col < 4) history(-1); else if (col < 7) history(1); else if (col < 10) reload();
      else if (col >= cols() - 6) external(); else edit();
    }
    return;
  }
  if (wheel) return fire("Input.dispatchMouseEvent", { type: "mouseWheel", x, y, modifiers: mods, deltaX: n === 2 ? -40 : n === 3 ? 40 : 0, deltaY: n === 0 ? -40 : n === 1 ? 40 : 0 });
  const button = ["left", "middle", "right", "none"][n];
  if (motion) return fire("Input.dispatchMouseEvent", { type: "mouseMoved", x, y, modifiers: mods, button: down ? "left" : "none", buttons: down });
  if (!up) {
    if (editing !== null) { editing = null; drawBar(); }
    const now = Date.now(); clicks = now - lastDown[0] < 400 && Math.hypot(x - lastDown[1], y - lastDown[2]) < 5 ? clicks + 1 : 1; lastDown = [now, x, y];
  }
  down = up ? 0 : [1, 4, 2][n];
  fire("Input.dispatchMouseEvent", { type: up ? "mouseReleased" : "mousePressed", x, y, modifiers: mods, button, buttons: down, clickCount: clicks });
}
const ARROWS = { A: "ArrowUp", B: "ArrowDown", C: "ArrowRight", D: "ArrowLeft", H: "Home", F: "End" };
const TILDE = { 1: "Home", 3: "Delete", 4: "End", 5: "PageUp", 6: "PageDown", 7: "Home", 8: "End" };
const mod = (m) => { m = (+m || 1) - 1; return (m & 1 ? 8 : 0) | (m & 2 ? 1 : 0) | (m & 4 ? 2 : 0) | (m & 8 ? 4 : 0); };
let pend = "", escTimer;
function parse() {
  let m, move = null;
  const flush = () => { if (move) { mouse(...move); move = null; } };
  while (pend) {
    if ((m = /^\x1b\[<(\d+);(-?\d+);(-?\d+)([Mm])/.exec(pend))) {
      const e = [+m[1], +m[2], +m[3], m[4] === "m"];
      if (TMUX) { e[1] = (e[1] - 0.5) * cellW; e[2] = (e[2] - 0.5) * cellH; }   // tmux reports cells, not pixels
      if ((e[0] & 96) === 32) move = e; else { flush(); mouse(...e); }   // keep only the last of a run of moves
    } else if ((m = /^\x1b\[200~([\s\S]*?)\x1b\[201~/.exec(pend))) paste(m[1]);
    else if (pend.startsWith("\x1b[200~")) break;                         // wait for the rest
    else if ((m = /^\x1b_G([^\x1b]*)\x1b\\/.exec(pend))) { log("graphics", m[1]); if (!/;OK/.test(m[1])) { note = "[" + clean(m[1]) + "]"; drawBar(); } }
    else if ((m = /^\x1b\[6;(\d+);(\d+)t/.exec(pend))) { cellH = +m[1]; cellW = +m[2]; log("cell", cellW, cellH); layout().catch((e) => log(e)); }
    else if ((m = /^\x1b\[(\d+)(?::\d*)*(?:;(\d+)[:\d]*)?(?:;[\d:]*)?u/.exec(pend))) {
      const c = +m[1], k = { 13: "Enter", 9: "Tab", 127: "Backspace", 27: "Escape" }[c];
      if (k || c < 57344) key(k ?? String.fromCodePoint(c), mod(m[2]));
    } else if ((m = /^\x1b(?:\[(?:1;(\d+)[:\d]*)?|O)([ABCDHF])/.exec(pend))) key(ARROWS[m[2]], mod(m[1]));
    else if ((m = /^\x1b\[(\d+)(?:;(\d+)[:\d]*)?~/.exec(pend))) { if (TILDE[m[1]]) key(TILDE[m[1]], mod(m[2])); }
    else if ((m = /^\x1b\[Z/.exec(pend))) key("Tab", 8);
    else if ((m = /^\x1b\[[\d;:<>?]*[ -/]*[@-~]/.exec(pend))) log("ignored", JSON.stringify(m[0]));
    else if (/^\x1b(\[[\d;:<>?]*|_[^\x1b]*\x1b?|O)?$/.test(pend)) {        // incomplete, or a lone Escape
      if (pend === "\x1b") escTimer = setTimeout(() => { if (pend === "\x1b") { pend = ""; key("Escape"); } }, 60);
      break;
    } else {
      const ch = String.fromCodePoint(pend.codePointAt(0)); m = [ch];
      if (ch === "\r" || ch === "\n") key("Enter"); else if (ch === "\t") key("Tab"); else if (ch === "\x7f" || ch === "\b") key("Backspace");
      else if (ch === "\x01") key("ArrowLeft", 4); else if (ch === "\x05") key("ArrowRight", 4);  // Ghostty's Cmd Left / Cmd Right
      else if (ch === "\x15") key("Backspace", 4);
      else if (ch < " ") { if (ch !== "\x1b") key(String.fromCharCode(ch.charCodeAt(0) + 96), 2); }
      else key(ch);
    }
    pend = pend.slice(m[0].length);
  }
  flush();
}
process.stdin.setEncoding("utf8");
process.stdin.on("data", (d) => { clearTimeout(escTimer); pend += d; parse(); });
process.stdin.on("end", quit);
for (const s of ["SIGHUP", "SIGTERM", "SIGINT"]) process.on(s, quit);
process.stdout.on("error", () => { chrome.kill(); process.exit(1); });
chrome.on("exit", () => { if (!quitting) { quit(); } });

// ------------------------------------------------------------------ start
let frames = 0;
let lastFrame = "";
handlers["Page.screencastFrame"] = (p) => {
  const ack = () => fire("Page.screencastFrameAck", { sessionId: p.sessionId });
  if (p.data === lastFrame) return ack();
  lastFrame = p.data; log("frame", ++frames, p.data.length);
  drawFrame(p.data, ack);   // the next frame waits until this one is written
};
// The block's name is the page's title. Chrome tells of the address first, and not always of the title after it.
async function named() {
  const r = await send("Runtime.evaluate", { expression: "document.title", returnByValue: true }).catch(() => null);
  const t = clean(r?.result?.value ?? "").trim() || url.replace(/^https?:\/\/|\/$/g, "");
  if (t) out(`\x1b]2;${t}\x07`);
}
const moved = (u) => { url = u === "about:blank" ? "" : u; if (editing === null) drawBar(); };
handlers["Page.frameNavigated"] = ({ frame }) => { if (!frame.parentId) { note = ""; moved(frame.unreachableUrl || frame.url); } };
handlers["Page.navigatedWithinDocument"] = (p) => { if (p.frameId === target) { moved(p.url); setTimeout(named, 500); } };
handlers["Page.frameStartedLoading"] = (p) => { if (p.frameId === target) { loading = true; drawBar(); } };
handlers["Page.frameStoppedLoading"] = (p) => { if (p.frameId === target) { loading = false; drawBar(); named(); } };
handlers["Page.javascriptDialogOpening"] = (p) => {
  if (p.type === "confirm") { ask = p; drawBar(); }
  else fire("Page.handleJavaScriptDialog", { accept: p.type !== "prompt" });
};
handlers["Target.targetInfoChanged"] = handlers["Target.targetCreated"] = ({ targetInfo: t }) => {   // links that open a new tab
  if (t.targetId === target) { out(`\x1b]2;${clean(t.title) || "web"}\x07`); return; }
  if (t.type === "page" && t.openerId === target && /^https?:/.test(t.url)) {
    send("Target.closeTarget", { targetId: t.targetId }, null).then(() => go(t.url)).catch(() => {});
  }
};
process.stdin.setRawMode?.(true);
out(`\x1b]2;web\x07\x1b[?1049h\x1b[2J\x1b[?1003h\x1b[?1006h${TMUX ? "" : "\x1b[?1016h"}\x1b[?2004h\x1b[>1u`);
if (!process.argv[2]) editing = "";
drawBar();
for (let i = 0; i < 30 && !target; i++) {                 // Brave opens its first page a little later
  if (i) await new Promise((ok) => setTimeout(ok, 100));
  target = (await send("Target.getTargets", {}, null)).targetInfos.find((t) => t.type === "page")?.targetId;
}
target ??= (await send("Target.createTarget", { url: "about:blank" }, null)).targetId;
session = (await send("Target.attachToTarget", { targetId: target, flatten: true }, null)).sessionId;
await send("Target.setDiscoverTargets", { discover: true }, null);
await send("Page.enable");
askCell();
if (process.argv[2]) go(process.argv[2]);
