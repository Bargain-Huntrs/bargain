import type { Msg } from "../shared/types";

const statusEl = document.getElementById("status")!;
const connectBtn = document.getElementById("connect") as HTMLButtonElement;
const tryBtn = document.getElementById("try") as HTMLButtonElement;

function send<T = unknown>(msg: Msg): Promise<T> {
  return new Promise((resolve) => chrome.runtime.sendMessage(msg, (resp) => resolve(resp as T)));
}

async function refreshState(): Promise<boolean> {
  const resp = await send<{ ok: boolean; auth?: { authed: boolean; email?: string } }>({ type: "get-auth" });
  if (resp?.auth?.authed) {
    statusEl.innerHTML = "";
    const span = document.createElement("span");
    span.className = "connected";
    span.textContent = `Connected${resp.auth.email ? ` as ${resp.auth.email}` : ""} — open a product page and Lens will do the rest.`;
    statusEl.appendChild(span);
    connectBtn.textContent = "Connected";
    connectBtn.disabled = true;
    return true;
  }
  return false;
}

connectBtn.addEventListener("click", async () => {
  connectBtn.disabled = true;
  statusEl.textContent = "Opening secure connect on bargainhuntrs.com…";
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  const token = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
  await send({ type: "start-pairing", pairingToken: token, deviceLabel: "Browser extension onboarding" });
  statusEl.textContent = "Finish signing in in the newly opened tab — this page will update automatically.";
  const timer = setInterval(async () => {
    if (await refreshState()) clearInterval(timer);
  }, 2200);
  setTimeout(() => clearInterval(timer), 6 * 60 * 1000);
});

tryBtn.addEventListener("click", () => {
  window.open("https://www.walmart.com/ip/LEGO-Star-Wars-Luke-Skywalker-s-X-Wing-Fighter-75301-Building-Toy-Set-474-Pieces/55024294", "_blank", "noopener");
});

void (async () => {
  if (!(await refreshState())) statusEl.textContent = "Not connected yet — connect once, then browse retail normally.";
})();
