<script setup lang="ts">
import { Headphones, Star } from "lucide-vue-next";
import { type Row, number, coverFail } from "./api";
defineProps<{ books: Row[] }>();
</script>
<template>
  <div class="grid">
    <RouterLink
      v-for="b in books"
      :key="b.albumId"
      :to="`/album/${b.albumId}`"
      class="book"
      ><div class="art">
        <img
          :src="b.coverUrl || '/default.svg'"
          @error="coverFail"
          :alt="b.albumTitle"
          loading="lazy"
        /><span><Headphones :size="13" />{{ number(b.playCount) }}</span>
      </div>
      <strong>{{ b.albumTitle }}</strong>
      <div>
        <small>{{
          b.primaryNarrator?.narratorName || b.categoryName
        }}</small><em
          ><Star fill="currentColor" :size="13" />{{ b.ratingScore }}</em
        >
      </div></RouterLink
    >
  </div>
</template>
