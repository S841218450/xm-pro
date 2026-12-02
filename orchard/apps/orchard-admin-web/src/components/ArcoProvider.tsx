import "@arco-design/web-react/dist/css/arco.css";
import "@arco-design/web-react/es/_util/react-19-adapter";

import { ConfigProvider, Message, Modal, Notification } from "@arco-design/web-react";
import zhCN from "@arco-design/web-react/es/locale/zh-CN";
import { Fragment, useEffect, type ReactNode } from "react";

import { setMessage } from "@/lib/toast";
import { arcoTheme } from "@/theme/arco-theme";

import { FeedbackContext } from "./arco-feedback";

/**
 * Arco 全局边界：
 * - 全量 CSS 与 react-19-adapter 只允许在这里引入一次；
 * - Message/Notification/Modal 的 holder 统一在这里渲染；
 * - 业务反馈一律走 useArcoFeedback()，禁止静态方法。
 * - holders 用带 key 的 Fragment 包裹：React Compiler 会把多个 children
 *   编译成数组，无 key 会触发 "unique key" 告警。
 */
export function ArcoProvider({ children }: { children: ReactNode }) {
  const [message, messageHolder] = Message.useMessage();
  const [notification, notificationHolder] = Notification.useNotification();
  const [modal, modalHolder] = Modal.useModal();

  useEffect(() => {
    // 非组件模块（request 层等）经 lib/toast 桥接 message
    setMessage(message);
  }, [message]);

  return (
    <ConfigProvider locale={zhCN} theme={arcoTheme}>
      <FeedbackContext.Provider value={{ message, notification, modal }}>
        <Fragment key="message-holder">{messageHolder}</Fragment>
        <Fragment key="notification-holder">{notificationHolder}</Fragment>
        <Fragment key="modal-holder">{modalHolder}</Fragment>
        <Fragment key="routes">{children}</Fragment>
      </FeedbackContext.Provider>
    </ConfigProvider>
  );
}
