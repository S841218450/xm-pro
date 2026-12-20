import { useCallback, type UIEvent } from "react";

/**
 * 滚动边缘状态：绑定到滚动容器后，滚动时实时写入 data-scroll-top / data-scroll-bottom，
 * 配合 scss `scroll-edge-shadow` mixin 在顶/底显示边缘阴影。
 */
export function useScrollEdges<T extends HTMLElement = HTMLDivElement>() {
  const sync = useCallback((el: T | null) => {
    if (!el) return;
    el.dataset.scrollTop = el.scrollTop > 0 ? "true" : "false";
    el.dataset.scrollBottom =
      el.scrollTop + el.clientHeight < el.scrollHeight - 1 ? "true" : "false";
  }, []);

  const setRef = useCallback(
    (el: T | null) => {
      sync(el);
    },
    [sync],
  );

  const onScroll = useCallback(
    (event: UIEvent<T>) => {
      sync(event.currentTarget);
    },
    [sync],
  );

  return { setRef, onScroll };
}
