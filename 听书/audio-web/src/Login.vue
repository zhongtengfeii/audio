<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { AudioLines, ArrowRight, Headphones } from "lucide-vue-next";
import { api } from "./api";
const router = useRouter(),
  users = ref<string[]>([]),
  busy = ref(false),
  msg = ref("正在连接书屋…");
async function load() {
  try {
    users.value = await api("auth/demo-users");
    msg.value = users.value.length ? "" : "请联系管理员配置登录方式。";
  } catch (e: any) {
    msg.value = e.message;
  }
}
async function login(user_id: string) {
  busy.value = true;
  try {
    const data = await api("auth/demo-login", { user_id }, "POST");
    localStorage.setItem("yt-token", data.token);
    localStorage.setItem("yt-debug", String(data.debug));
    router.replace("/");
  } catch (e: any) {
    msg.value = e.message;
  } finally {
    busy.value = false;
  }
}
onMounted(load);
</script>
<template>
  <main class="login">
    <div class="login-panel">
      <div class="brand">
        <i><AudioLines /></i>悦听书屋
      </div>
      <h1>把故事，听进生活。</h1>
      <p>从一本好书开始，享受一段属于自己的时间。</p>
      <div class="login-list">
        <small>选择演示账号进入书屋</small
        ><button
          v-for="(u, i) in users"
          :key="u"
          :disabled="busy"
          @click="login(u)"
        >
          <Headphones :size="19" />{{
            i === 0 ? "小满 · VIP 会员" : i === 1 ? "听友阿青 · 普通用户" : u
          }}
          <ArrowRight :size="18" />
        </button>
        <p v-if="msg">{{ msg }} <button @click="load">重新连接</button></p>
      </div>
    </div>
  </main>
</template>
