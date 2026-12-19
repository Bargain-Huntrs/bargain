import type { Msg } from "../shared/types";

function send<T = unknown>(msg: Msg): Promise<T> {
  return new Promise((resolve) => {
    chrome.runtime.sendMessage(msg, (resp) => resolve(resp as T));
  });
}

const stateEl = document.getElementById("state")!;
const actionsEl = document.getElementById("actions")!;

function btn(label: string, cls: string, fn: () => void): HTMLButtonElement {
  const b = document.createElement("button");
  b.className = `btn ${cls}`;
  b.textContent = label;
  b.addEventListener("click", fn);
  return b;
}

async function render() {
  const authResp = await send<{ ok: boolean; auth?: { authed: boolean; email?: string; tier?: string; pairing?: boolean } }>({ type: "get-auth" });
  const auth = authResp?.auth;
  stateEl.textContent = "";
  actionsEl.textContent = "";

  if (auth?.authed) {
    const wrap = document.createElement("div");
    const acct = document.createElement("span");
    acct.className = "acct";
    acct.textContent = auth.email || "connected";
    wrap.appendChild(acct);
    const tier = document.createElement("span");
    tier.className = "tier";
    tier.textContent = auth.tier || "free";
    wrap.appendChild(tier);
    stateEl.appendChild(wrap);

    const qResp = await send<{ ok: boolean; quota?: { used: number; limit: number; reset_at: string } }>({ type: "get-quota" });
    if (qResp?.quota) {
      const lbl = document.createElement("div");
      lbl.className = "quota-lbl";
      const l = document.createElement("span");
      l.textContent = "fresh comp lookups";
      const r = document.createElement("span");
      r.textContent = `${qResp.quota.used}/${qResp.quota.limit}`;
      lbl.appendChild(l);
      lbl.appendChild(r);
      stateEl.appendChild(lbl);
      const bar = document.createElement("div");
      bar.className = "bar";
      const fill = document.createElement("div");
      fill.className = "fill";
      fill.style.width = `${Math.min(100, (qResp.quota.used / Math.max(1, qResp.quota.limit)) * 100)}%`;
      bar.appendChild(fill);
      stateEl.appendChild(bar);
    }

    actionsEl.appendChild(btn("Open Hunter HQ", "ghost", () => {
      void chrome.tabs.create({ url: "https://bargainhuntrs.com/dashboard" });
    }));
    actionsEl.appendChild(btn("Disconnect", "ghost", async () => {
      await send({ type: "logout" });
      void render();
    }));
  } else if (auth?.pairing) {
    const s = document.createElement("span");
    s.className = "status-wait";
    s.textContent = "Waiting for sign-in on bargainhuntrs.com — finish connecting in the open tab.";
    stateEl.appendChild(s);
    actionsEl.appendChild(btn("Cancel connect", "ghost", async () => {
      await send({ type: "logout" });
      void render();
    }));
  } else {
    stateEl.textContent = "Connect your account to unlock sold-price comps, profit math, and flip scoring on retail product pages.";
    actionsEl.appendChild(btn("Connect account", "", async () => {
      const bytes = new Uint8Array(16);
      crypto.getRandomValues(bytes);
      const token = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
      await send({ type: "start-pairing", pairingToken: token, deviceLabel: "Browser extension" });
      void render();
    }));
  }
}

void render();
