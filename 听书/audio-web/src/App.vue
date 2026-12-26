<script setup lang="ts">
import { ref, watch, computed } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  AudioLines,
  Search,
  Library,
  Headset,
  Play,
  Pause,
  SkipBack,
  SkipForward,
  Volume2,
  ListMusic,
  History,
  ChevronDown,
  X,
  Headphones,
  LogOut,
} from "lucide-vue-next";
import { api, time, logout, type Row, coverFail } from "./api";
import { useChat } from "./chat";
import { usePlayer } from "./player";
import Support from "./Support.vue";
const r = useRoute(),
  router = useRouter(),
  chat = useChat(),
  p = usePlayer(),
  me = ref<Row>({}),
  q = ref(""),
  playlist = ref(false),
  menu = ref(false);
const support = computed(() =>
  ["/customer-service", "/debug/chat"].includes(r.path),
);
watch(
  () => r.fullPath,
  async () => {
    menu.value = false;
    playlist.value = false;
    q.value = String(r.query.keyword || "");
    if (r.path != "/login" && !me.value.user) me.value = await api("me");
  },
  { immediate: true },
);
function search() {
  if (q.value.trim())
    router.push({ path: "/search", query: { keyword: q.value.trim() } });
}
function leave() {
  p.save().finally(logout);
}
</script>
<template>
  <RouterView v-if="r.path === '/login'" />
  <template v-else>
    <header>
      <div class="wrap top">
        <RouterLink class="brand" to="/"
          ><i><AudioLines /></i>悦听书屋</RouterLink
        >
        <nav>
          <RouterLink to="/">首页</RouterLink
          ><RouterLink to="/categories">分类</RouterLink
          ><RouterLink to="/rankings">榜单</RouterLink
          ><RouterLink to="/bookshelf">我的书架</RouterLink>
        </nav>
        <form @submit.prevent="search">
          <Search :size="18" /><input
            v-model="q"
            placeholder="搜索书名、分类"
            aria-label="搜索书籍"
            maxlength="100"
          />
        </form>
        <RouterLink class="recent" to="/history" title="收听记录"
          ><History :size="21"
        /></RouterLink>
        <button class="avatar" @click="menu = !menu">
          <span>{{ me.user?.nickname?.[0] }}</span><b>{{ me.user?.nickname }}</b
          ><ChevronDown :size="14" />
        </button>
        <div class="popover" v-if="menu">
          <RouterLink
            v-for="(name, path) in {
              '/profile': '个人中心',
              '/membership': '会员中心',
              '/history': '收听记录',
              '/orders': '我的订单',
              '/refunds': '我的退款',
              '/tickets': '我的工单',
              '/customer-service': '智能客服',
            }"
            :to="String(path)"
            >{{ name }}</RouterLink><button @click="leave">
            <LogOut :size="15" />退出登录
          </button>
        </div>
      </div>
    </header>
    <main class="wrap main" :class="{ hasPlayer: p.current }">
      <RouterView :key="r.fullPath" />
    </main>
    <template v-if="!support"
      ><button
        v-if="!chat.open"
        class="support-button"
        :class="{ raised: p.current }"
        @click="chat.open = true"
      >
        <Headset :size="22" /> 智能客服</button
      ><Support v-else floating
    /></template>
    <div class="dock" v-if="p.current">
      <div class="wrap dock-in">
        <RouterLink class="now" :to="`/player/${p.current.trackId}`"
          ><img :src="p.current.coverUrl" @error="coverFail" />
          <div>
            <strong>{{ p.current.albumTitle }}</strong><small>{{
              p.current.trackTitle
            }}</small>
          </div></RouterLink
        >
        <div class="controls">
          <button
            @click="p.skip(-1)"
            :disabled="p.index <= 0"
            aria-label="上一章"
          >
            <SkipBack :size="18" fill="currentColor" /></button
          ><button
            class="circle"
            @click="p.toggle"
            :aria-label="p.playing ? '暂停' : '播放'"
          >
            <component
              :is="p.playing ? Pause : Play"
              :size="19"
              fill="currentColor"
            /></button
          ><button
            @click="p.skip(1)"
            :disabled="p.index >= p.tracks.length - 1"
            aria-label="下一章"
          >
            <SkipForward :size="18" fill="currentColor" />
          </button>
        </div>
        <div class="progress">
          {{ time(p.pos)
          }}<input
            aria-label="播放进度"
            type="range"
            min="0"
            :max="p.current.durationSeconds"
            :value="p.pos"
            @input="p.seek(Number(($event.target as HTMLInputElement).value))"
          />{{ time(p.current.durationSeconds) }}
        </div>
        <select
          v-model.number="p.speed"
          @change="p.configure"
          aria-label="倍速"
        >
          <option v-for="n in [0.75, 1, 1.25, 1.5, 2]" :value="n">
            {{ n }}×
          </option>
        </select>
        <div class="volume">
          <Volume2 :size="18" /><input
            type="range"
            min="0"
            max="1"
            step="0.01"
            v-model.number="p.volume"
            @input="p.configure"
            aria-label="音量"
          />
        </div>
        <button @click="playlist = !playlist" aria-label="播放列表">
          <ListMusic />
        </button>
        <div v-if="playlist" class="popover">
          <button
            v-for="t in p.tracks"
            @click="
              p.play(t.trackId);
              playlist = false;
            "
          >
            {{ t.trackNo }} · {{ t.trackTitle }}
          </button>
        </div>
      </div>
    </div>
  </template>
</template>
