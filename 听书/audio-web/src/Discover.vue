<script setup lang="ts">
import { computed, ref, onMounted } from "vue";
import { useRoute } from "vue-router";
import {
  ChevronRight,
  RotateCw,
  Play,
  Headphones,
  BookOpen,
  Mic2,
  GraduationCap,
  Radio,
  AudioLines,
  Compass,
  History,
} from "lucide-vue-next";
import { api, kinds, type Row, time, coverFail } from "./api";
import { usePlayer } from "./player";
import { useChat } from "./chat";
import Books from "./Books.vue";
const r = useRoute(),
  p = usePlayer(),
  chat = useChat(),
  data = ref<Row>({}),
  loading = ref(true),
  msg = ref(""),
  sort = ref("rating"),
  offset = ref(0),
  idx = ref(0),
  page = ref(1),
  categories = ref<Row[]>([]);
const home = r.path === "/",
  rank = r.path === "/rankings",
  kind = String(r.query.albumType || ""),
  keyword = String(r.query.keyword || "");
const picks = computed(() => {
  const books = data.value.albums || [];
  return books.slice(offset.value, offset.value + 6);
});
const hero = computed(
  () =>
    data.value.albums?.find((x: Row) => x.albumCode === "YT_01") ||
    data.value.latest?.[0],
);
const recent = computed(() => data.value.recent?.[0]);
const ranking = computed(() => data.value.rankings?.[idx.value]?.items || []);
async function load() {
  msg.value = "";
  loading.value = true;
  try {
    if (home) data.value = await api("home");
    else if (rank) data.value = await api("rankings");
    else {
      if (!keyword)
        categories.value = (
          await api("categories", { categoryType: kind || undefined })
        ).categories;
      data.value = await api(keyword ? "search" : "albums", {
        keyword: keyword || undefined,
        albumType: kind || undefined,
        categoryId: r.query.categoryId,
        sortBy: sort.value,
        pageNo: page.value,
        pageSize: 18,
      });
    }
  } catch (e: any) {
    msg.value = e.message;
  } finally {
    loading.value = false;
  }
}
async function start() {
  if (!hero.value) return;
  const t = (await api(`albums/${hero.value.albumId}/tracks`, { pageSize: 1 }))
    .list[0];
  if (t) await p.play(t.trackId);
}
onMounted(load);
</script>
<template>
  <div v-if="msg" class="empty">
    {{ msg }} <button @click="load">重新加载</button>
  </div>
  <div v-else-if="loading" class="loading">正在打开书屋…</div>
  <template v-else-if="home">
    <section class="hero" v-if="hero">
      <div class="hero-copy">
        <span class="eyebrow"
          ><AudioLines :size="17" />编辑精选 <i></i>
          {{ kinds[hero.albumType] }}</span
        >
        <h1>{{ hero.albumTitle }}</h1>
        <p>
          {{
            hero.albumCode === "YT_01"
              ? "一封神秘来信，一场寻访山顶老邮局的奇遇。"
              : hero.categoryName
          }}
        </p>
        <div class="actions">
          <button class="primary" @click="start">
            <Play :size="16" fill="currentColor" />立即收听</button
          ><RouterLink :to="`/album/${hero.albumId}`"
            >查看详情 <ChevronRight :size="15"
          /></RouterLink>
        </div>
      </div>
    </section>
    <div class="shortcut">
      <RouterLink
        v-for="(type, i) in ['audiobook', 'radio', 'course', 'podcast', '']"
        :to="type ? `/categories?albumType=${type}` : '/categories'"
        ><i
          ><component
            :is="[BookOpen, Mic2, GraduationCap, Radio, Compass][i]"
            :size="21" /></i
        >{{ kinds[type] || "全部分类" }}</RouterLink
      >
    </div>
    <div class="section-title">
      <h2>为你推荐</h2>
      <button
        v-if="data.albums?.length > 6"
        @click="offset = offset + 6 >= data.albums.length ? 0 : offset + 6"
      >
        <RotateCw :size="15" />换一批
      </button>
    </div>
    <Books :books="picks" />
    <div class="columns">
      <div>
        <div class="section-title">
          <h2>人气榜单</h2>
          <RouterLink to="/rankings"
            >查看榜单 <ChevronRight :size="16"
          /></RouterLink>
        </div>
        <div class="panel list">
          <RouterLink
            class="row"
            v-for="a in ranking.slice(0, 5)"
            :to="`/album/${a.targetId}`"
            ><b class="num">{{ a.rankNo }}</b
            ><img :src="a.coverUrl" @error="coverFail" /><strong>{{
              a.targetName
            }}</strong
            ><ChevronRight :size="16"
          /></RouterLink>
          <p v-if="!ranking.length">暂无榜单</p>
        </div>
      </div>
      <div>
        <div class="section-title">
          <h2>继续收听</h2>
          <RouterLink to="/history"><History :size="16" />收听记录</RouterLink>
        </div>
        <div class="panel resume" v-if="recent">
          <small>上次听到</small>
          <h2>{{ recent.albumTitle }}</h2>
          <p>
            {{ recent.trackTitle }} · {{ time(recent.positionSeconds) }} /
            {{ time(recent.durationSeconds) }}
          </p>
          <progress
            :value="recent.positionSeconds"
            :max="recent.durationSeconds"
          /><button class="primary" @click="p.play(recent.trackId)">
            <Play :size="15" fill="currentColor" />继续收听
          </button>
        </div>
        <div v-else class="panel empty">开始收听后，进度会保存在这里。</div>
      </div>
    </div>
    <div class="section-title"><h2>最新更新</h2></div>
    <Books :books="data.latest || []" />
  </template>
  <template v-else-if="rank"
    ><div class="section-title"><h2>人气榜单</h2></div>
    <div class="tabs">
      <button
        v-for="(item, i) in data.rankings"
        :class="{ on: idx === Number(i) }"
        @click="idx = Number(i)"
      >
        {{ item.rankingName }}
      </button>
    </div>
    <section class="panel list">
      <RouterLink v-for="a in ranking" :to="`/album/${a.targetId}`" class="row"
        ><b class="num">{{ a.rankNo }}</b
        ><img :src="a.coverUrl" @error="coverFail" /><strong>{{
          a.targetName
        }}</strong
        ><ChevronRight
      /></RouterLink>
      <div v-if="!ranking.length" class="empty">暂无榜单</div>
    </section></template
  >
  <template v-else
    ><div class="section-title">
      <h2>{{ keyword ? `“${keyword}” 的搜索结果` : "探索分类" }}</h2>
      <select
        v-model="sort"
        @change="
          page = 1;
          load();
        "
      >
        <option value="popular">最热</option>
        <option value="rating">高评分</option>
        <option value="newest">最新</option>
      </select>
    </div>
    <div v-if="!keyword" class="tabs">
      <RouterLink
        v-for="value in [
          '',
          'audiobook',
          'radio',
          'course',
          'podcast',
          'program',
        ]"
        :class="{ on: kind === value && !r.query.categoryId }"
        :to="{ path: '/categories', query: { albumType: value } }"
        >{{ kinds[value] || "全部" }}</RouterLink
      >
    </div>
    <div class="tabs sub" v-if="categories.length">
      <RouterLink
        v-for="v in categories"
        :class="{ on: String(v.categoryId) === r.query.categoryId }"
        :to="{
          path: '/categories',
          query: { albumType: kind, categoryId: v.categoryId },
        }"
        >{{ v.categoryName }}</RouterLink
      >
    </div>
    <Books :books="data.list || []" />
    <div v-if="!data.list?.length" class="empty">
      没有找到相关内容
      <button @click="chat.send('帮我推荐几本书')">问问客服</button>
    </div>
    <div class="tabs" v-if="data.total > 18">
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
        :disabled="page * 18 >= data.total"
        @click="
          page++;
          load();
        "
      >
        下一页
      </button>
    </div>
    <button
      v-if="keyword"
      class="secondary"
      @click="chat.send('搜索' + keyword)"
    >
      向客服咨询「{{ keyword }}」
    </button></template
  >
</template>
