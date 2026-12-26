import axios from "axios";
import { ElMessage } from "element-plus";
export type Row = Record<string, any>;
export const base = "/api/v1/";
export const token = () => localStorage.getItem("yt-token");
export function logout() {
  localStorage.removeItem("yt-token");
  localStorage.removeItem("yt-debug");
  location.assign("/login");
}
export function error(e: unknown) {
  ElMessage.error(e instanceof Error ? e.message : "服务暂时不可用");
}
export async function api(
  path: string,
  params: Row = {},
  method = "GET",
): Promise<any> {
  try {
    const res = await axios.request({
      method,
      url: base + path,
      headers: { Authorization: `Bearer ${token()}` },
      params: method === "GET" ? params : undefined,
      data: method === "GET" ? undefined : params,
      timeout: method === "GET" ? 20000 : 130000,
    });
    return res.data;
  } catch (e: any) {
    if (e.response?.status === 401) logout();
    const detail = e.response?.data?.detail;
    throw new Error(
      typeof detail === "string" ? detail : "暂时无法访问服务，请重试",
    );
  }
}
export const time = (v = 0) =>
  `${String(Math.floor(v / 60)).padStart(2, "0")}:${String(Math.floor(v % 60)).padStart(2, "0")}`;
export const number = (v: number) =>
  v >= 10000 ? (v / 10000).toFixed(1) + "万" : String(v || 0);
export const kinds: Row = {
  audiobook: "有声书",
  radio: "广播剧",
  course: "知识课程",
  podcast: "播客",
  program: "节目",
};
export const labels: Row = {
  created: "待支付",
  paid: "已支付",
  paying: "支付中",
  cancelled: "已取消",
  refunding: "退款中",
  refunded: "已退款",
  requested: "已申请",
  approved: "已通过",
  rejected: "未通过",
  success: "已成功",
  failed: "失败",
  submitted: "已提交",
  processing: "处理中",
  closed: "已关闭",
  resolved: "已解决",
  active: "生效中",
  expired: "已到期",
  inactive: "未开通",
  free: "免费",
  vip_free: "会员免费",
  album_paid: "整本付费",
  track_paid: "章节付费",
};
export const status = (s: string) => labels[s] || s;
export function day(offset: number) {
  return new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Shanghai" }).format(
    Date.now() - 86400000 * offset,
  );
}
export function coverFail(e: Event) {
  const img = e.target as HTMLImageElement;
  if (!img.src.endsWith("/default.svg")) img.src = "/default.svg";
}
