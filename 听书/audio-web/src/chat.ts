import { defineStore } from "pinia";
import { ref } from "vue";
import { api, base, token, error, logout, type Row } from "./api";
export const useChat = defineStore("chat", () => {
  const open = ref(false),
    busy = ref(false),
    sessions = ref<Row[]>([]),
    messages = ref<Row[]>([]),
    cid = ref(""),
    state = ref<Row>({}),
    traces = ref<Row[]>([]),
    typing = ref(""),
    mode = ref("sse");
  let socket: WebSocket | undefined;
  function subscribe() {
    if (socket && socket.readyState < 2) return;
    socket = new WebSocket(
      `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/v1/realtime`,
    );
    socket.onopen = () => socket?.send(JSON.stringify({ token: token() }));
    socket.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.conversation_id === cid.value && !busy.value)
        refresh().catch(error);
    };
  }
  let pending: Promise<void> | undefined;
  async function refresh() {
    const id = cid.value;
    if (!id) return;
    const [history, s, all] = await Promise.all([
      api(`sessions/${id}/messages`),
      api(`sessions/${id}/state`),
      api("sessions"),
    ]);
    if (cid.value !== id) return;
    messages.value = history;
    state.value = s;
    sessions.value = all;
    if (localStorage.getItem("yt-debug") === "true")
      traces.value = await api(`sessions/${id}/traces`);
    if (s.busy && !busy.value)
      setTimeout(() => {
        if (cid.value === id && !busy.value) refresh().catch(error);
      }, 1000);
  }
  async function change(id?: string) {
    if (busy.value) return;
    busy.value = true;
    try {
      if (pending) await pending;
      await activate(id);
    } finally {
      busy.value = false;
    }
  }
  async function activate(id?: string) {
    cid.value = (
      await api(id ? `sessions/${id}/restore` : "sessions", {}, "POST")
    ).id;
    await refresh();
  }
  async function init() {
    subscribe();
    if (!pending)
      pending = (async () => {
        const rows = await api("sessions");
        cid.value = rows.find((s: Row) => s.active)?.id || "";
        if (!cid.value) await activate();
        else await refresh();
      })().finally(() => (pending = undefined));
    await pending;
  }
  async function stream(payload: Row) {
    const r = await fetch(base + "chat/stream", {
      method: "POST",
      headers: {
        Authorization: "Bearer " + token(),
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    });
    if (r.status === 401) logout();
    if (!r.ok || !r.body)
      throw new Error((await r.json()).detail || "连接失败");
    const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
    let buf = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += value;
      const parts = buf.split("\n\n");
      buf = parts.pop() || "";
      for (const chunk of parts) {
        const [line, data] = chunk.split("\n");
        if (!data) continue;
        const item = JSON.parse(data.slice(6));
        switch (line.slice(7)) {
          case "delta":
            typing.value += item;
            break;
          case "reset":
            typing.value = "";
            break;
          case "done":
            return item;
          case "error":
            throw new Error(item);
        }
      }
    }
    throw new Error("连接中断，正在重新加载会话");
  }
  async function send(text: string, extra: Row = {}) {
    if (busy.value) return;
    open.value = true;
    if (!cid.value || pending) await init();
    if (busy.value) return;
    busy.value = true;
    typing.value = "";
    const payload = {
      message_id: crypto.randomUUID(),
      conversation_id: cid.value,
      type: extra.action ? "action" : extra.object_type ? "object" : "text",
      content: { text, ...extra },
    };
    messages.value.push({ ...payload, role: "USER" });
    try {
      const result =
        mode.value === "sse"
          ? await stream(payload)
          : await api("chat/completions", payload, "POST");
      if (result.cards?.some((c: Row) => ["ticket", "refund"].includes(c.type)))
        window.dispatchEvent(new Event("yt-trade"));
    } catch (e) {
      error(e);
    } finally {
      typing.value = "";
      busy.value = false;
      await refresh();
    }
  }
  function order(o: Row, refund = false) {
    return send(refund ? "申请退款" : `查询订单 ${o.orderNo}`, {
      object_type: "order",
      order_no: o.orderNo,
      intent_hint: refund ? "refund_apply" : "order_query",
    });
  }
  function album(a: Row) {
    return send(`咨询《${a.albumTitle}》`, {
      object_type: "album",
      album_id: a.albumId,
      intent_hint: "content_detail",
    });
  }
  return {
    open,
    busy,
    sessions,
    cid,
    messages,
    state,
    typing,
    traces,
    mode,
    init,
    change,
    send,
    order,
    album,
    refresh,
  };
});
