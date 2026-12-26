<script setup lang="ts">
import { onMounted, onUnmounted, ref } from "vue";
import { useRoute } from "vue-router";
import { Headphones, ChevronRight, Play, Copy } from "lucide-vue-next";
import { ElMessage } from "element-plus";
import { api, type Row, status, day, time } from "./api";
import { usePlayer } from "./player";
import { useChat } from "./chat";
import Books from "./Books.vue";
const r = useRoute(),
  chat = useChat(),
  p = usePlayer(),
  section = r.path.split("/")[1],
  id = r.params.id;
const nav: Row = {
  profile: "个人中心",
  membership: "会员中心",
  bookshelf: "我的书架",
  history: "收听记录",
  orders: "我的订单",
  refunds: "我的退款",
  tickets: "我的工单",
  "customer-service": "帮助与客服",
};
const d = ref<Row>({}),
  loading = ref(true),
  msg = ref(""),
  filter = ref(""),
  page = ref(1);
const filters: Row = {
  orders: {
    "": "全部订单",
    created: "待支付",
    paid: "已支付",
    refunding: "退款中",
    refunded: "已退款",
  },
  history: { "": "全部", yesterday: "昨天", week: "最近七天" },
  bookshelf: {
    "": "全部",
    favorited: "收藏",
    subscribed: "订阅",
    finished: "已听完",
  },
};
async function load() {
  msg.value = "";
  try {
    const path =
      (
        {
          profile: "me",
          membership: "vip-plans",
          history: "playback-history",
          tickets: "support-tickets",
        } as Row
      )[section] || section;
    const params: Row = { pageNo: page.value };
    if (filter.value) {
      if (section === "history")
        Object.assign(
          params,
          filter.value === "week"
            ? { start: day(6), end: day(0) }
            : { start: day(1), end: day(1) },
        );
      else
        params[section === "orders" ? "orderStatus" : "shelfStatus"] =
          filter.value;
    }
    d.value = await api(path + (id ? `/${id}` : ""), params);
    if (section === "membership")
      d.value.rights = (await api("entitlements")).entitlements;
  } catch (e: any) {
    msg.value = e.message;
  } finally {
    loading.value = false;
  }
}
async function copy(v: string) {
  await navigator.clipboard.writeText(v);
  ElMessage.success("已复制编号");
}
function refresh() {
  if (["orders", "tickets", "refunds"].includes(section)) load();
}
function progress() {
  if (["history", "bookshelf"].includes(section)) load();
}
onMounted(() => {
  load();
  window.addEventListener("yt-trade", refresh);
  window.addEventListener("yt-progress", progress);
});
onUnmounted(() => {
  window.removeEventListener("yt-trade", refresh);
  window.removeEventListener("yt-progress", progress);
});
</script>
<template>
  <div class="account">
    <aside class="panel">
      <RouterLink
        v-for="(name, key) in nav"
        :class="{ selected: section === key }"
        :to="`/${key}`"
        >{{ name }}</RouterLink
      >
    </aside>
    <div class="account-body">
      <div class="section-title">
        <h2>{{ nav[section] }}{{ id ? " · 详情" : "" }}</h2>
        <RouterLink v-if="id" :to="`/${section}`">返回列表</RouterLink>
      </div>
      <div class="tabs" v-if="filters[section] && !id">
        <button
          v-for="(name, key) in filters[section]"
          :class="{ on: filter === key }"
          @click="
            filter = String(key);
            page = 1;
            load();
          "
        >
          {{ name }}
        </button>
      </div>
      <div v-if="msg" class="empty">
        {{ msg }} <button @click="load">重新加载</button>
      </div>
      <div v-else-if="loading" class="loading">加载中…</div>
      <template v-else>
        <div v-if="section === 'profile'" class="panel profile">
          <Headphones :size="36" />
          <h2>{{ d.user.nickname }}</h2>
          <p>
            听友号 {{ d.user.userNo }} ·
            {{ d.member?.memberLevel?.toUpperCase() || "普通用户" }}
          </p>
          <RouterLink class="primary" to="/membership">查看会员权益</RouterLink>
        </div>
        <template v-if="section === 'membership'"
          ><div class="panel profile">
            <small>悦听会员</small>
            <h2>
              {{ d.currentMember?.memberLevel?.toUpperCase() || "普通用户" }}
            </h2>
            <p>
              {{
                d.currentMember?.validTo
                  ? `有效期至 ${d.currentMember.validTo} · 剩余 ${Math.max(0, Math.ceil((Date.parse(d.currentMember.validTo.replace(" ", "T") + "+08:00") - Date.now()) / 86400000))} 天`
                  : "尚未开通会员"
              }}
            </p>
            <button class="primary" @click="chat.send('会员有哪些权益？')">
              咨询会员权益
            </button>
          </div>
          <h3>会员套餐</h3>
          <section class="panel list">
            <div class="row" v-for="plan in d.plans">
              <strong>{{ plan.planName }}</strong><span
                >{{ plan.durationDays }} 天</span
              >¥{{ plan.salePriceAmount }}
            </div>
          </section>
          <h3>已购权益</h3>
          <p v-if="!d.rights?.length">暂无单独购买的权益</p>
          <p v-for="v in d.rights">
            {{ v.targetName }} · {{ status(v.entitlementStatus) }}
          </p></template
        >
        <Books
          v-if="section === 'bookshelf'"
          :books="d.list.map((x: Row) => x.album)"
        />
        <template v-if="section === 'history'"
          ><div v-for="row in d.list" class="panel record">
            <div>
              <RouterLink :to="`/album/${row.albumId}`"
                ><strong>{{ row.albumTitle }}</strong></RouterLink
              >
              <p>
                {{ row.trackTitle }} · {{ time(row.positionSeconds) }} /
                {{ time(row.durationSeconds) }}
              </p>
              <small>{{ row.lastPlayedAt }}</small>
            </div>
            <div class="actions">
              <button
                class="primary"
                @click="p.play(row.trackId, row.positionSeconds)"
              >
                <Play :size="15" />继续收听</button
              ><button
                @click="
                  chat.send(`《${row.albumTitle}》听到哪里了？`, {
                    object_type: 'album',
                    album_id: row.albumId,
                    intent_hint: 'playback_query',
                  })
                "
              >
                咨询进度
              </button>
            </div>
          </div></template
        >
        <template v-if="section === 'orders'"
          ><section v-for="o in id ? [d.order] : d.list" class="panel record">
            <div>
              <button @click="copy(o.orderNo)">
                <small>订单号 {{ o.orderNo }}</small
                ><Copy :size="13" />
              </button>
              <h3>
                {{
                  o.firstItemName ||
                  d.items?.map((i: Row) => i.itemName).join("、")
                }}
              </h3>
              <p>
                ¥{{ o.payableAmount }}　<em>{{ status(o.orderStatus) }}</em>
                <RouterLink v-if="o.hasPendingRefund" to="/refunds">
                  · 退款申请处理中</RouterLink
                >
              </p>
              <small>{{
                o.paidAt ? "支付时间 " + o.paidAt : "下单时间 " + o.createdAt
              }}</small><template v-if="id"
                ><p v-for="py in d.payments">
                  支付流水 {{ py.paymentNo }} · {{ status(py.paymentStatus) }}
                </p>
                <p v-for="rr in d.refunds">
                  退款 {{ rr.refundNo }} · {{ status(rr.refundStatus) }}
                </p></template
              >
            </div>
            <div class="actions">
              <RouterLink v-if="!id" :to="`/orders/${o.orderId}`"
                >订单详情</RouterLink
              ><button
                class="secondary"
                v-if="o.orderStatus === 'paid' && !o.hasPendingRefund"
                @click="chat.order(o, true)"
              >
                申请退款</button
              ><button @click="chat.order(o)">咨询客服</button>
            </div>
          </section></template
        >
        <template v-if="section === 'refunds'"
          ><section v-for="f in d.list" class="panel record">
            <div>
              <button @click="copy(f.refundNo)">
                <small>{{ f.refundNo }}</small><Copy :size="13" />
              </button>
              <h3>¥{{ f.refundAmount }} · {{ status(f.refundStatus) }}</h3>
              <p>{{ f.refundReason }} · {{ f.requestedAt }}</p>
            </div>
            <button
              class="secondary"
              @click="
                chat.send('查询退款进度', {
                  object_type: 'refund',
                  refund_id: f.refundId,
                  intent_hint: 'refund_query',
                })
              "
            >
              查询进度
            </button>
          </section></template
        >
        <template v-if="section === 'tickets'"
          ><button class="primary" @click="chat.send('提交工单')">
            提交工单
          </button>
          <section v-for="t in id ? [d.ticket] : d.list" class="panel record">
            <div>
              <button @click="copy(t.ticketNo)">
                <small>{{ t.ticketNo }}</small><Copy :size="13" />
              </button>
              <h3>{{ t.ticketTitle }} · {{ status(t.ticketStatus) }}</h3>
              <p>{{ t.ticketContent }}</p>
              <small>{{ t.submittedAt }}</small>
              <p v-if="t.handleResult">处理结果：{{ t.handleResult }}</p>
            </div>
            <RouterLink v-if="!id" :to="`/tickets/${t.ticketId}`"
              >工单详情 <ChevronRight :size="15" /></RouterLink
            ><button
              v-else
              @click="
                chat.send('查询工单进度', {
                  object_type: 'ticket',
                  ticket_id: t.ticketId,
                  intent_hint: 'ticket_query',
                })
              "
            >
              咨询进度
            </button>
          </section></template
        >
        <div v-if="d.list && !d.list.length" class="empty">这里还没有记录</div>
        <div v-if="d.total > 20" class="tabs">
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
            :disabled="page * 20 >= d.total"
            @click="
              page++;
              load();
            "
          >
            下一页
          </button>
        </div>
      </template>
    </div>
  </div>
</template>
