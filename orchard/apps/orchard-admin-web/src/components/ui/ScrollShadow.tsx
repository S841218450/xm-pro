import { useEffect, useRef, type ReactNode } from "react";

import styles from "./ui.module.scss";

interface ScrollShadowProps {
  children: ReactNode;
  /** 作用于滚动容器本体：需由调用方提供 flex/overflow 等布局样式 */
  className?: string;
}

/**
 * 滚动边缘阴影容器：外层只负责定位与阴影浮层（不滚动），
 * 内层 viewport 是真正的滚动容器（布局由 className 提供给外层）。
 * 阴影必须挂在外层——滚动容器内的 absolute 元素会随内容滚动，锚不住可视区边缘。
 */
export function ScrollShadow({ children, className }: ScrollShadowProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const viewportRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const viewport = viewportRef.current;
    const host = hostRef.current;
    if (!viewport || !host) return;
    // data 属性写在 host 上（CSS 选择器匹配外层），尺寸读取自滚动层 viewport
    const sync = () => {
      host.dataset.shadowTop = viewport.scrollTop > 0 ? "true" : "false";
      host.dataset.shadowBottom =
        viewport.scrollTop + viewport.clientHeight < viewport.scrollHeight - 1
          ? "true"
          : "false";
    };
    sync();
    viewport.addEventListener("scroll", sync, { passive: true });
    const observer = new ResizeObserver(sync);
    observer.observe(viewport);
    return () => {
      viewport.removeEventListener("scroll", sync);
      observer.disconnect();
    };
  }, []);

  return (
    <div ref={hostRef} className={`${styles.scrollShadow} ${className ?? ""}`}>
      <div ref={viewportRef} className={styles.scrollViewport}>
        {children}
      </div>
      <span className={styles.scrollShadowTop} aria-hidden />
      <span className={styles.scrollShadowBottom} aria-hidden />
    </div>
  );
}
