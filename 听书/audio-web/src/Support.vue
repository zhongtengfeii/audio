<script setup lang="ts">
import { ref, onMounted, watch, nextTick } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  AudioLines,
  Maximize2,
  X,
  Send,
  ReceiptText,
  BookOpen,
  Plus,
  ChevronRight,
  Copy,
} from "lucide-vue-next";
import { api, type Row, time, status, coverFail } from "./api";
import { useChat } from "./chat";
import { usePlayer } from "./player";
import { ElMessage } from "element-plus";
const props = defineProps<{ floating?: boolean }>(),
  chat = useChat(),
  p = usePlayer(),
  r = useRoute(),
  router = useRouter();
const debug = r.path === "/debug/chat",
  canDebug = localStorage.getItem("yt-debug") === "true";
const text = ref(""),
  scroll = ref<HTMLElement>(),
  picker = ref(""),
  items = ref<Row[]>([]),
  recent = ref<Row>(),
  order = ref<Row>();
async function choose(kind: string) {
  picker.value = picker.value === kind ? "" : kind;
  items.value = [];
  if (picker.value) items.value = (await api(kind, { pageSize: 50 })).list;
}
function pick(item: Row) {
  picker.value = "";
  if (item.orderNo)
    chat.send("", { object_type: "order", order_no: item.orderNo });
  else chat.send("", { object_type: "album", album_id: item.albumId });
}
function submit() {
  if (!text.value.trim() || chat.busy) return;
  chat.send(text.value.trim());
  text.value = "";
  picker.value = "";
}
function navigate(path: string) {
  chat.open = false;
  router.push(path);
}
function resume(d: Row) {
  p.play(d.trackId, d.positionSeconds);
  if (props.floating) chat.open = false;
}
async function copy(value: string) {
  await navigator.clipboard.writeText(value);
  ElMessage.success("编号已复制");
}
function confirm(c: Row) {
  chat.send("确认提交", {
    action: c.type === "refund_confirm" ? "confirm_refund" : "confirm_ticket",
    confirmation_id: c.data.confirmation_id,
  });
}
watch(
  () => [chat.messages.length, chat.typing, chat.busy, chat.cid],
  async () => {
    await nextTick();
    if (scroll.value) scroll.value.scrollTop = scroll.value.scrollHeight;
  },
  { flush: "post" },
);
onMounted(async () => {
  if (!props.floating) chat.open = false;
  if (!chat.busy) await chat.init();
  if (!props.floating && !debug) {
    recent.value = (await api("listening-progress", { pageSize: 1 })).list[0];
    order.value = (await api("orders", { pageSize: 1 })).list[0];
  }
});
</script>
<template>
  <section class="support" :class="{ floating, raised: p.current }">
    <aside v-if="!floating">
      <button class="secondary" :disabled="chat.busy" @click="chat.change()">
        <Plus :size="17" />新建会话</button
      ><small>历史会话</small
      ><button
        v-for="s in chat.sessions"
        :class="{ selected: s.id === chat.cid }"
        :disabled="chat.busy"
        @click="chat.change(s.id)"
      >
        {{ s.title }}
      </button>
    </aside>
    <div class="chatbox">
      <div class="chat-head">
        <i><AudioLines :size="20" /></i><strong>悦听智能客服</strong
        ><button
          v-if="floating"
          aria-label="新建会话"
          :disabled="chat.busy"
          @click="chat.change()"
        >
          <Plus :size="18" /></button
        ><button
          v-if="floating"
          aria-label="客服中心"
          @click="navigate('/customer-service')"
        >
          <Maximize2 :size="16" /></button
        ><button
          v-if="floating"
          aria-label="关闭客服"
          @click="chat.open = false"
        >
          <X :size="19" /></button
        ><select v-else v-model="chat.mode">
          <option value="sse">流式回复</option>
          <option value="sync">完整回复</option>
        </select>
      </div>
      <div ref="scroll" class="conversation" aria-live="polite">
        <div class="bubble">
          您好，我是悦听助手。想找本好书，还是需要查询订单、收听进度？
        </div>
        <div class="quick" v-if="!chat.messages.length">
          <button
            v-for="q in [
              '推荐几本高分悬疑小说',
              '昨天听到哪里了？',
              '查询订单',
              '会员权益',
              '申请退款',
              '提交工单',
            ]"
            @click="chat.send(q)"
          >
            {{ q }}
          </button>
        </div>
        <div
          v-for="m in chat.messages"
          :key="m.message_id"
          :class="{ mine: m.role === 'USER' }"
        >
          <div class="bubble">
            {{
              m.content.text ||
              m.content.order_no ||
              `书籍 #${m.content.album_id}`
            }}
          </div>
          <article class="chat-card" v-for="c in m.content.cards" :key="c.type">
            <template v-if="c.type === 'albums' || c.type === 'album'"
              ><div
                v-for="a in c.type === 'albums' ? c.data : [c.data]"
                class="mini"
              >
                <button @click="navigate(`/album/${a.albumId}`)">
                  <img :src="a.coverUrl" @error="coverFail" />{{
                    a.albumTitle
                  }}</button
                ><button v-if="c.type === 'albums'" @click="pick(a)">
                  选择
                </button>
              </div></template
            >
            <template v-else-if="c.type.endsWith('_confirm')"
              ><strong>{{
                c.type === "refund_confirm" ? "退款确认" : "工单确认"
              }}</strong>
              <p>{{ c.data.summary }}</p>
              <div
                class="actions"
                v-if="
                  chat.state.current_task?.confirmation_id ===
                  c.data.confirmation_id
                "
              >
                <button
                  class="primary"
                  :disabled="chat.busy"
                  @click="confirm(c)"
                >
                  确认提交</button
                ><button :disabled="chat.busy" @click="chat.send('修改')">
                  修改</button
                ><button :disabled="chat.busy" @click="chat.send('取消')">
                  取消
                </button>
              </div>
              <small v-else>此确认已结束或已挂起</small></template
            >
            <template v-else-if="c.type === 'playback'"
              ><strong
                >{{ c.data.albumTitle }} ·
                {{ time(c.data.positionSeconds) }}</strong
              ><button @click="resume(c.data)">
                继续收听 <ChevronRight :size="15" /></button
            ></template>
            <button
              v-else-if="c.type === 'membership'"
              @click="navigate('/membership')"
            >
              查看会员中心 <ChevronRight :size="15" />
            </button>
            <template v-else
              ><button
                @click="
                  copy(c.data.orderNo || c.data.ticketNo || c.data.refundNo)
                "
              >
                {{ c.data.orderNo || c.data.ticketNo || c.data.refundNo }}
                <Copy :size="14" />
              </button>
              <p>
                {{ c.data.firstItemName || c.data.ticketTitle || "" }}
                {{
                  status(
                    c.data.orderStatus ||
                      c.data.refundStatus ||
                      c.data.ticketStatus,
                  )
                }}
              </p>
              <div class="actions">
                <button
                  @click="
                    navigate(
                      c.type === 'order'
                        ? `/orders/${c.data.orderId}`
                        : c.type === 'ticket'
                          ? `/tickets/${c.data.ticketId}`
                          : '/refunds',
                    )
                  "
                >
                  查看详情</button
                ><button
                  v-if="
                    c.type === 'order' &&
                    c.data.orderStatus === 'paid' &&
                    !c.data.hasPendingRefund
                  "
                  @click="chat.order(c.data, true)"
                >
                  申请退款
                </button>
              </div></template
            >
          </article>
        </div>
        <div class="bubble" v-if="chat.busy || chat.state.busy">
          {{ chat.typing || "正在为您查询…" }}
        </div>
      </div>
      <div v-if="picker" class="picker">
        <button v-for="v in items" @click="pick(v)">
          {{ v.albumTitle || v.firstItemName }} <small>{{ v.orderNo }}</small>
        </button>
        <p v-if="!items.length">暂无可选内容</p>
      </div>
      <div class="composer">
        <div class="tools">
          <button @click="choose('orders')">
            <ReceiptText :size="16" />订单</button
          ><button @click="choose('albums')"><BookOpen :size="16" />书籍</button
          ><button v-if="chat.state.current_task" @click="chat.send('取消')">
            取消任务</button
          ><button
            v-if="chat.state.current_task?.step === 'refund_type'"
            :disabled="chat.busy"
            @click="chat.send('整单退款')"
          >
            整单退款
          </button>
        </div>
        <form @submit.prevent="submit">
          <input
            v-model="text"
            placeholder="请输入您的问题…"
            maxlength="2000"
            aria-label="客服消息"
          /><button
            class="circle"
            aria-label="发送消息"
            :disabled="chat.busy || !text.trim()"
          >
            <Send :size="17" />
          </button>
        </form>
      </div>
    </div>
    <aside v-if="!floating" class="context">
      <template v-if="debug"
        ><h3>会话状态与执行轨迹</h3>
        <pre>{{ JSON.stringify(chat.state, null, 2) }}</pre>
        <pre v-for="t in chat.traces">{{
          JSON.stringify(t, null, 2)
        }}</pre></template
      ><template v-else
        ><h3>我的服务</h3>
        <small>最近收听</small
        ><button v-if="recent" @click="resume(recent)">
          {{ recent.albumTitle }} · {{ recent.trackTitle }}</button
        ><small>最近订单</small
        ><button v-if="order" @click="chat.order(order)">
          {{ order.firstItemName }} · {{ status(order.orderStatus) }}</button
        ><small>常见问题</small
        ><button
          v-for="q in [
            '会员有哪些权益？',
            '如何退款？',
            '下载规则',
            '无法播放怎么办？',
          ]"
          @click="chat.send(q)"
        >
          {{ q }}</button
        ><RouterLink v-if="canDebug" to="/debug/chat"
          >开发调试</RouterLink
        ></template
      >
    </aside>
  </section>
</template>
