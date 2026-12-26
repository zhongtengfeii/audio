import { defineStore } from "pinia";
import { ref, computed } from "vue";
import { api, error, type Row } from "./api";
const sound = new Audio();
export const usePlayer = defineStore("player", () => {
  const current = ref<Row>(),
    playing = ref(false),
    pos = ref(0),
    speed = ref(1),
    volume = ref(1),
    tracks = ref<Row[]>([]),
    busy = ref(false),
    failure = ref("");
  const index = computed(() =>
    tracks.value.findIndex((t) => t.trackId === current.value?.trackId),
  );
  let session = 0,
    elapsed = 0,
    last = 0,
    queue = Promise.resolve();
  function seek(v: number) {
    sound.currentTime = pos.value = v;
    last = v;
  }
  function configure() {
    sound.volume = volume.value;
    sound.playbackRate = speed.value;
  }
  function save(final = false) {
    const cur = current.value;
    if (!session || !cur || !elapsed) return queue;
    const position = Math.min(cur.durationSeconds, Math.floor(pos.value));
    const sid = session;
    const body = {
      endPositionSeconds: position,
      playedSeconds: Math.max(1, Math.floor(elapsed)),
      playStatus: final ? "completed" : "interrupted",
    };
    queue = queue
      .then(async () => {
        await api(`play-sessions/${sid}`, body, "PATCH");
        window.dispatchEvent(new Event("yt-progress"));
      })
      .catch(error);
    return queue;
  }
  async function play(id: number, position?: number) {
    if (busy.value) return;
    if (current.value?.trackId === id && sound.src) {
      if (position !== undefined) seek(position);
      await sound.play();
      return;
    }
    busy.value = true;
    failure.value = "";
    try {
      sound.pause();
      await queue;
      const [detail, source] = await Promise.all([
        api(`tracks/${id}`),
        api(`tracks/${id}/play-url`, {}, "POST"),
      ]);
      const url = source.audioFile?.fileUrl;
      if (!source.canPlayFull || !url || url.includes("example.com"))
        throw new Error("此章节暂没有可用的完整音源。请尝试《山谷来信》。");
      const start = Math.min(
        detail.track.durationSeconds,
        position ??
          (detail.userState.finishedFlag
            ? 0
            : detail.userState.lastPositionSeconds || 0),
      );
      const list = await api(`albums/${detail.album.albumId}/tracks`, {
        pageSize: 100,
      });
      const created = await api(
        "play-sessions",
        { trackId: id, startPositionSeconds: Math.floor(start) },
        "POST",
      );
      session = created.sessionId;
      elapsed = 0;
      current.value = { ...detail.album, ...detail.track };
      tracks.value = list.list;
      sound.src = url;
      configure();
      seek(start);
      await sound.play();
    } catch (e: any) {
      failure.value = e.message;
      error(e);
    } finally {
      busy.value = false;
    }
  }
  function toggle() {
    if (playing.value) sound.pause();
    else if (current.value) sound.play().catch(error);
  }
  function skip(n: number) {
    const t = tracks.value[index.value + n];
    if (t) play(t.trackId, 0);
  }
  sound.onplay = () => (playing.value = true);
  sound.onpause = () => {
    playing.value = false;
    if (!sound.ended) save();
  };
  sound.ontimeupdate = () => {
    const t = sound.currentTime;
    if (!sound.seeking && t > last && t - last < 3) elapsed += t - last;
    last = pos.value = t;
  };
  sound.onended = async () => {
    await save(true);
    skip(1);
  };
  sound.onerror = () => {
    failure.value = "音源暂时不可用，请选择其他章节或联系客服。";
    error(new Error(failure.value));
  };
  setInterval(() => {
    if (playing.value) save();
  }, 15000);
  window.addEventListener("pagehide", () => {
    if (current.value && playing.value)
      fetch("/api/v1/listening-progress", {
        method: "PUT",
        keepalive: true,
        headers: {
          Authorization: "Bearer " + localStorage.getItem("yt-token"),
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          trackId: current.value.trackId,
          positionSeconds: Math.floor(pos.value),
        }),
      }).catch(() => {});
  });
  return {
    current,
    playing,
    pos,
    speed,
    volume,
    tracks,
    busy,
    failure,
    play,
    seek,
    configure,
    toggle,
    skip,
    index,
    save,
  };
});
