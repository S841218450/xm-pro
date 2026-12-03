import { MessageCircleQuestion } from "lucide-react";

import styles from "./AssistantDock.module.scss";

/** 全局悬浮「知识问答」入口（docs/决策/2026-12-03-功能模块重构-五大类菜单.md ②市场洞察）。 */
export function AssistantDock() {
  return (
    <button type="button" className={styles.fab} aria-label="知识问答">
      <MessageCircleQuestion size={20} />
    </button>
  );
}
