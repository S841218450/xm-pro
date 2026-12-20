import { X } from "lucide-react";

import styles from "./AppLayout.module.scss";

/** 页面标签：访问过的路由（顶栏下方胶囊条，可关闭/跳转）。 */
export interface PageTab {
  key: string;
  label: string;
}

interface PageTabsProps {
  tabs: PageTab[];
  activeKey: string;
  onSelect: (key: string) => void;
  onClose: (key: string) => void;
}

/** 标签条纯展示：增删与缓存淘汰状态由 AppLayout 维护，这里只渲染与转发交互。 */
export function PageTabs({ tabs, activeKey, onSelect, onClose }: PageTabsProps) {
  return (
    <nav className={styles.pageTabs} aria-label="已打开页面">
      {tabs.map((tab) => (
        <div
          key={tab.key}
          className={`${styles.pageTab} ${tab.key === activeKey ? styles.pageTabActive : ""}`}
        >
          <button
            type="button"
            className={styles.pageTabLabel}
            onClick={() => tab.key !== activeKey && onSelect(tab.key)}
          >
            {tab.label}
          </button>
          <button
            type="button"
            className={styles.pageTabClose}
            aria-label={`关闭 ${tab.label} 标签`}
            onClick={() => onClose(tab.key)}
          >
            <X size={12} />
          </button>
        </div>
      ))}
    </nav>
  );
}
