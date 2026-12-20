import { Popover } from "@arco-design/web-react";
import { Bot, LogOut, Send, UserRound } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";

import { useArcoFeedback } from "@/components/arco-feedback";
import { useLogout } from "@/features/auth/hooks/useLogout";

import styles from "./AppLayout.module.scss";

interface UserMenuProps {
  name: string;
}

/** 顶栏用户入口：头像 + 用户名，点击展开 popover（用户信息与快捷操作）。 */
export function UserMenu({ name }: UserMenuProps) {
  const navigate = useNavigate();
  const { message } = useArcoFeedback();
  const doLogout = useLogout();
  const [visible, setVisible] = useState(false);

  function handleItem(key: string) {
    setVisible(false);
    if (key === "profile") {
      message.info?.("个人中心开发中");
      return;
    }
    if (key === "logout") {
      void doLogout();
      return;
    }
    navigate(key);
  }

  const panel = (
    <div className={styles.userPanel}>
      <div className={styles.userPanelHead}>
        <span className={styles.avatar}>{name.slice(0, 1)}</span>
        <span className={styles.userPanelName}>{name}</span>
      </div>
      <div className={styles.userPanelList}>
        <button
          type="button"
          className={styles.userPanelItem}
          onClick={() => handleItem("profile")}
        >
          <UserRound size={14} />
          个人中心
        </button>
        <button
          type="button"
          className={styles.userPanelItem}
          onClick={() => handleItem("/assistant")}
        >
          <Bot size={14} />
          AI 助手
        </button>
        <button
          type="button"
          className={styles.userPanelItem}
          onClick={() => handleItem("/sysadmin/push")}
        >
          <Send size={14} />
          推送中心
        </button>
        <button
          type="button"
          className={`${styles.userPanelItem} ${styles.userPanelItemDanger}`}
          onClick={() => handleItem("logout")}
        >
          <LogOut size={14} />
          退出登录
        </button>
      </div>
    </div>
  );

  return (
    <Popover
      trigger="click"
      position="br"
      popupVisible={visible}
      onVisibleChange={setVisible}
      content={panel}
    >
      <button type="button" className={styles.userTag} aria-label="用户菜单">
        <span className={styles.avatar}>{name.slice(0, 1)}</span>
        <span>{name}</span>
      </button>
    </Popover>
  );
}
