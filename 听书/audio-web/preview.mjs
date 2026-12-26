import { chromium } from "@playwright/test";
const b = await chromium.launch({ channel: "chrome", headless: true });
const page = await b.newPage({ viewport: { width: 1440, height: 1000 } });
page.on("pageerror", (e) => console.log("pageerror", e.message));
page.on("response", (r) => {
  if (r.status() >= 400) console.log(r.url(), r.status());
});
page.setDefaultTimeout(20000);
try {
  await page.goto(process.env.WEB_URL || "http://127.0.0.1:5173/");
  await page.getByText("小满 · VIP 会员").click();
  await page.locator(".hero").waitFor();
  await page.waitForTimeout(500);
  await page.screenshot({ path: "../.cache/home.png" });
  await page.getByText("立即收听").click();
  await page.locator(".dock").waitFor();
  await page.waitForTimeout(1800);
  await page.getByLabel("暂停").click();
  await page.getByText("智能客服").click();
  await page.getByLabel("新建会话").click();
  await page.getByText("推荐几本高分悬疑小说").waitFor();
  await page.getByPlaceholder("请输入您的问题…").fill("我昨天听到哪里了？");
  await page.getByLabel("发送消息").click();
  await page
    .locator(".chat-card")
    .last()
    .filter({ hasText: "山谷来信" })
    .waitFor({ timeout: 45000 });
  await page.waitForTimeout(400);
  await page.screenshot({ path: "../.cache/chat.png" });
  await page.getByLabel("关闭客服").click();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: "../.cache/mobile.png" });
  console.log("passed");
} finally {
  await b.close();
}
