<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useRoute } from "vue-router";
import { Play, Pause, Headset, Bookmark, Star } from "lucide-vue-next";
import { api, type Row, status, kinds, time, coverFail } from "./api";
import { usePlayer } from "./player";
import { useChat } from "./chat";
const r = useRoute(),
  p = usePlayer(),
  chat = useChat(),
  d = ref<Row>(),
  a = ref<Row>({}),
  tracks = ref<Row[]>([]),
  comments = ref<Row[]>([]),
  tab = ref("章节列表"),
  msg = ref(""),
  page = ref(1);
const playerId = Number(r.params.trackId);
async function load() {
  try {
    const id = r.params.id || (await api(`tracks/${playerId}`)).album.albumId;
    const [detail, t, c] = await Promise.all([
      api(`albums/${id}`),
      api(`albums/${id}/tracks`, { pageSize: 50, pageNo: page.value }),
      api("comments", { targetType: "album", targetId: id }),
    ]);
    d.value = detail;
    a.value = detail.album;
    tracks.value = t.list;
    comments.value = c.list;
  } catch (e: any) {
    msg.value = e.message;
  }
}
async function shelf() {
  if (!d.value) return;
  const saved = d.value.userState.favorited;
  await api(
    saved ? `bookshelf/${a.value.albumId}` : "bookshelf",
    { albumId: a.value.albumId },
    saved ? "DELETE" : "POST",
  );
  d.value.userState.favorited = !saved;
}
function play(id: number) {
  if (p.current?.trackId === id) p.toggle();
  else p.play(id);
}
function report() {
  chat.send("播放异常，无法播放此章节，需要提交工单", {
    object_type: "album",
    album_id: a.value.albumId,
    track_id:
      p.current?.albumId === a.value.albumId
        ? p.current?.trackId
        : playerId || tracks.value[0]?.trackId,
    position_seconds:
      p.current?.albumId === a.value.albumId ? Math.floor(p.pos) : 0,
    intent_hint: "ticket_create",
  });
}
onMounted(load);
</script>
<template>
  <div v-if="!d" class="empty">{{ msg || "正在加载专辑…" }}</div>
  <template v-else>
    <section class="panel detail">
      <img :src="a.coverUrl || '/default.svg'" @error="coverFail" />
      <div>
        <small
          >{{ kinds[a.albumType] }} · {{ a.category.categoryName }} ·
          {{ status(d.priceRule?.priceType) }}
        </small>
        <h1>{{ a.albumTitle }}</h1>
        <p>
          {{ d.authors.map((s: Row) => s.authorName).join("、") }} 著　{{
            ({ radio: "配音", course: "讲师", podcast: "主持人" } as Row)[
              a.albumType
            ] || "主播"
          }}：{{
            d.narrators.map((s: Row) => s.narratorName).join("、") || "暂无"
          }}
        </p>
        <p>
          <em>★ {{ a.ratingScore }}</em
          >　{{ a.trackCount }} 集 · {{ time(a.totalDurationSeconds) }} ·
          {{ a.publishStatus === "completed" ? "已完结" : "连载中" }}　{{
            a.updatedAt?.slice(0, 10)
          }}
          更新
        </p>
        <p>{{ a.summary }}</p>
        <div class="actions">
          <button
            class="primary"
            :disabled="!tracks.length || p.busy"
            @click="
              play(playerId || d.userState.lastTrackId || tracks[0].trackId)
            "
          >
            <Play :size="16" fill="currentColor" />{{
              playerId
                ? "播放此章"
                : d.userState.lastTrackId
                  ? "继续收听"
                  : "立即收听"
            }}</button
          ><button class="secondary" @click="shelf">
            <Bookmark :size="17" />{{
              d.userState.favorited ? "移出书架" : "加入书架"
            }}</button
          ><button @click="chat.album(a)">
            <Headset :size="18" />咨询客服
          </button>
        </div>
      </div>
    </section>
    <div
      v-if="
        p.failure || (a.albumCode?.startsWith('YT_') && a.albumCode !== 'YT_01')
      "
      class="notice"
    >
      {{ p.failure || "本演示专辑仅展示内容信息，暂未提供音源。" }}
      <button @click="report">反馈播放问题</button>
    </div>
    <div class="tabs">
      <button
        v-for="t in ['章节列表', '用户评价']"
        :class="{ on: t === tab }"
        @click="tab = t"
      >
        {{ t }}</button><button @click="report">播放异常？</button>
    </div>
    <section class="panel list" v-if="tab === '章节列表'">
      <button
        v-for="t in tracks"
        class="row"
        :class="{ active: p.current?.trackId === t.trackId }"
        @click="play(t.trackId)"
      >
        <b class="num">{{ t.trackNo }}</b><strong>{{ t.trackTitle }}</strong
        ><small
          >{{
            t.lastPositionSeconds ? "上次 " + time(t.lastPositionSeconds) : ""
          }}　{{ time(t.durationSeconds) }}</small
        ><component
          :is="p.playing && p.current?.trackId === t.trackId ? Pause : Play"
          :size="18"
        />
      </button>
      <div class="tabs" v-if="a.trackCount > 50">
        <button
          :disabled="page === 1"
          @click="
            page--;
            load();
          "
        >
          上一页</button
        >{{ page
        }}<button
          :disabled="page * 50 >= a.trackCount"
          @click="
            page++;
            load();
          "
        >
          下一页
        </button>
      </div>
    </section>
    <section v-else class="panel list">
      <p v-for="c in comments">{{ c.user.nickname }}：{{ c.commentText }}</p>
      <div v-if="!comments.length" class="empty">暂无评价</div>
    </section></template
  >
</template>
