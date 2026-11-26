import { getStore } from "@netlify/blobs";

const DEFAULT_STATE = {
  isGrand: false,
  isDrawing: false,
  isCompleted: false,
  currentPrizeNum: 100,
  prizeTitle: "Hadiah No. 100",
  prizeCategory: "Hadiah",
  lastWinner: null,
  totalWinners: 0,
  prizeSystemActive: true,
  lastVipPing: 0,
  updatedAt: 0,
};

function getRoomId(url) {
  const raw = url.searchParams.get("room") || "VIP2026";
  return raw.replace(/[^a-zA-Z0-9_-]/g, "").slice(0, 24) || "VIP2026";
}

function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store, no-cache, must-revalidate",
    },
  });
}

export default async (req) => {
  const url = new URL(req.url);
  const path = url.pathname;
  const room = getRoomId(url);
  const store = getStore("lucky-draw-vip");
  const stateKey = `state-${room}`;
  const triggerKey = `trigger-${room}`;
  const now = Date.now();

  if (req.method === "GET" && path === "/api/info") {
    const state = (await store.get(stateKey, { type: "json" })) || DEFAULT_STATE;
    const vipConnected = now - (state.lastVipPing || 0) < 8000;
    return jsonResponse({
      vipUrl: `${url.origin}/vip?room=${encodeURIComponent(room)}`,
      room,
      vipConnected,
    });
  }

  if (req.method === "GET" && path === "/api/state") {
    const state = (await store.get(stateKey, { type: "json" })) || { ...DEFAULT_STATE };
    const role = url.searchParams.get("role");

    if (role === "vip" && now - (state.lastVipPing || 0) > 3000) {
      state.lastVipPing = now;
      await store.setJSON(stateKey, state);
    }

    const vipConnected = now - (state.lastVipPing || 0) < 8000;
    return jsonResponse({ ...state, vipConnected, room });
  }

  if (req.method === "POST" && path === "/api/state") {
    let payload = {};
    try {
      payload = await req.json();
    } catch {
      payload = {};
    }

    const existing = (await store.get(stateKey, { type: "json" })) || { ...DEFAULT_STATE };
    const nextState = { ...existing };

    for (const key of [
      "isGrand",
      "isDrawing",
      "isCompleted",
      "currentPrizeNum",
      "prizeTitle",
      "prizeCategory",
      "lastWinner",
      "totalWinners",
      "prizeSystemActive",
    ]) {
      if (key in payload) {
        nextState[key] = payload[key];
      }
    }
    nextState.updatedAt = now;
    await store.setJSON(stateKey, nextState);
    return jsonResponse({ ok: true });
  }

  if (req.method === "GET" && path === "/api/poll-trigger") {
    const [triggerData, state] = await Promise.all([
      store.get(triggerKey, { type: "json" }),
      store.get(stateKey, { type: "json" }),
    ]);
    const triggerId = triggerData?.triggerId || 0;
    const vipConnected = now - (state?.lastVipPing || 0) < 8000;
    return jsonResponse({ triggerId, vipConnected });
  }

  if (req.method === "POST" && path === "/api/vip-draw") {
    let payload = {};
    try {
      payload = await req.json();
    } catch {
      payload = {};
    }
    const forceTest = Boolean(payload.forceTest);

    const state = (await store.get(stateKey, { type: "json" })) || { ...DEFAULT_STATE };
    if (state.isCompleted) {
      return jsonResponse({ ok: false, reason: "Cabutan telah selesai sepenuhnya." }, 409);
    }
    if (state.isDrawing) {
      return jsonResponse({ ok: false, reason: "Cabutan sedang berjalan." }, 409);
    }
    if (!state.isGrand && !forceTest) {
      return jsonResponse(
        { ok: false, reason: "Butang VIP hanya aktif untuk Top 10 (Hadiah Utama)." },
        403
      );
    }

    const prevTrigger = (await store.get(triggerKey, { type: "json" })) || { triggerId: 0 };
    const triggerId = (prevTrigger.triggerId || 0) + 1;

    state.lastVipPing = now;
    await Promise.all([
      store.setJSON(triggerKey, { triggerId, triggeredAt: now }),
      store.setJSON(stateKey, state),
    ]);

    return jsonResponse({ ok: true, triggerId });
  }

  return jsonResponse({ error: "Laluan API tidak sah" }, 404);
};

export const config = {
  path: ["/api/info", "/api/state", "/api/poll-trigger", "/api/vip-draw"],
};
