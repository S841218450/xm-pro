// 抽取函数统一出口。
//
// 约定：每个抽取器是一个无依赖的纯函数，形如
//   extractXxxDetail(document) -> { title, price, coupons, ... } | null
//
// 消费方：
// - 浏览器插件 content script（import 后在页面上下文调用）
// - browser-worker（Python Playwright 读入源码后 page.evaluate 执行）
//
// 纪律：页面解析逻辑只写在这一份，禁止在 Python 侧重写。

export function placeholder() {
  return { extractor: "xm-pro/extractor", ready: false };
}
