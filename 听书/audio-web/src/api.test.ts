import { test, expect } from "vitest";
import { time, status, number } from "./api";
test("收听时长和人数", () => {
  expect(time(75)).toBe("01:15");
  expect(number(15487)).toBe("1.5万");
});
test("退款申请不等同于退款成功", () => {
  expect(status("requested")).toBe("已申请");
  expect(status("refunded")).toBe("已退款");
});
