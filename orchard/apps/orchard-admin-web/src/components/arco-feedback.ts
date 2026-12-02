import type { Message, Modal, Notification } from "@arco-design/web-react";
import { createContext, useContext } from "react";

/** 反馈 API 集合：message / notification / modal。 */
export type Feedback = {
  message: ReturnType<typeof Message.useMessage>[0];
  notification: ReturnType<typeof Notification.useNotification>[0];
  modal: ReturnType<typeof Modal.useModal>[0];
};

export const FeedbackContext = createContext<Feedback | null>(null);

/** 业务组件统一从这里取反馈 API，禁止直接调用 Arco 静态方法。 */
export function useArcoFeedback(): Feedback {
  const value = useContext(FeedbackContext);
  if (!value) {
    throw new Error("useArcoFeedback 必须在 <ArcoProvider> 内使用");
  }
  return value;
}
