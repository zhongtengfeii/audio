import { test, expect } from "@playwright/test";
test.use({
  baseURL: process.env.WEB_URL || "http://127.0.0.1:5173",
  launchOptions: { channel: "chrome" },
});
test.setTimeout(120000);
test("从首页播放音频、查询进度并验证移动布局", async ({ page }) => {
  await page.goto("/");
  await page.getByText("小满 · VIP 会员").click();
  await expect(page.locator(".hero")).toBeVisible();
  await page.getByText("立即收听").click();
  await expect(page.locator(".dock")).toBeVisible();
  await page.waitForTimeout(1700);
  const saved = page.waitForResponse(
    (r) =>
      r.url().includes("/play-sessions/") && r.request().method() === "PATCH",
  );
  await page.getByLabel("暂停").click();
  expect((await saved).ok()).toBe(true);
  await page.getByText("智能客服").click();
  await page.getByLabel("新建会话").click();
  await expect(page.getByText("推荐几本高分悬疑小说")).toBeVisible();
  await page.getByLabel("客服消息").fill("刚才听到哪里了？");
  await page.getByLabel("发送消息").click();
  await expect(page.locator(".chat-card").last()).toContainText("山谷来信", {
    timeout: 35000,
  });
  await page.getByLabel("关闭客服").click();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
});
test("订单携带上下文、切换任务、恢复与取消", async ({ page }) => {
  await page.goto("/");
  await page.getByText("听友阿青 · 普通用户").click();
  await page.locator(".hero").waitFor();
  await page.goto("/customer-service");
  const created = page.waitForResponse(
    (r) =>
      r.url().endsWith("/api/v1/sessions") && r.request().method() === "POST",
  );
  await page
    .locator(".support aside")
    .first()
    .getByText("新建会话", { exact: true })
    .click();
  expect((await created).ok()).toBe(true);
  await expect(page.getByText("推荐几本高分悬疑小说")).toBeVisible();
  await expect(
    page
      .locator(".support aside")
      .first()
      .getByText("新建会话", { exact: true }),
  ).toBeEnabled();
  await page.goto("/orders");
  await page.getByText("申请退款", { exact: true }).first().click();
  const last = page.locator(".bubble").last();
  await expect(last).toContainText("退款的原因", { timeout: 35000 });
  async function say(text: string) {
    await page.getByLabel("客服消息").fill(text);
    await page.getByLabel("发送消息").click();
  }
  await say("我昨天听到哪里了");
  await expect(last).toContainText("继续刚才", { timeout: 30000 });
  await say("买错了");
  await expect(last).toContainText("退款类型", { timeout: 30000 });
  await page.reload();
  await page.getByText("智能客服").click();
  await page.getByText("整单退款", { exact: true }).last().click();
  await expect(page.locator(".chat-card").last()).toContainText("退款确认", {
    timeout: 30000,
  });
  await page.getByText("取消", { exact: true }).last().click();
  await expect(last).toContainText("已取消", { timeout: 30000 });
});
test("导航及个人中心使用实际业务接口", async ({ page }) => {
  const failures: string[] = [];
  page.on("response", (x) => {
    if (x.status() >= 400 && x.url().includes("/api/")) failures.push(x.url());
  });
  page.on("pageerror", (e) => failures.push(e.message));
  await page.goto("/login");
  await page.getByText("小满 · VIP 会员").click();
  await page.locator(".hero").waitFor();
  for (const url of [
    "/categories",
    "/search?keyword=山谷",
    "/rankings",
    "/album/1",
    "/bookshelf",
    "/history",
    "/profile",
    "/membership",
    "/orders",
    "/orders/1",
    "/refunds",
    "/tickets",
    "/customer-service",
    "/debug/chat",
  ]) {
    await page.goto(url);
    await page.waitForLoadState("networkidle");
    await expect(page.locator("main")).not.toBeEmpty();
  }
  expect(failures).toEqual([]);
});
