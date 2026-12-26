import "element-plus/es/components/message/style/css";
import { createApp } from "vue";
import { createPinia } from "pinia";
import { createRouter, createWebHistory } from "vue-router";
import { token, error } from "./api";
import App from "./App.vue";
import Login from "./Login.vue";
import Discover from "./Discover.vue";
import Album from "./Album.vue";
import Library from "./Library.vue";
import Support from "./Support.vue";
import "./style.scss";
const routes = [
  { path: "/login", component: Login },
  ...["/", "/search", "/categories", "/rankings"].map((path) => ({
    path,
    component: Discover,
  })),
  ...["/album/:id", "/player/:trackId"].map((path) => ({
    path,
    component: Album,
  })),
  ...[
    "/profile",
    "/membership",
    "/bookshelf",
    "/history",
    "/orders",
    "/orders/:id",
    "/refunds",
    "/tickets",
    "/tickets/:id",
  ].map((path) => ({ path, component: Library })),
  { path: "/customer-service", component: Support },
  { path: "/debug/chat", component: Support },
  { path: "/:pathMatch(.*)*", redirect: "/" },
];
const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
});
router.beforeEach((to) => {
  if (!token() && to.path != "/login") return "/login";
  if (to.path == "/login" && token()) return "/";
  if (to.path == "/debug/chat" && localStorage.getItem("yt-debug") !== "true")
    return "/customer-service";
});
const app = createApp(App);
app.config.errorHandler = error;
app.use(createPinia()).use(router);
router.isReady().then(() => app.mount("#app"));
