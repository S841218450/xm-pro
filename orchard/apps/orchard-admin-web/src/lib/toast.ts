type ToastApi = {
  success?: (content: string) => void;
  error?: (content: string) => void;
  warning?: (content: string) => void;
};

let toastApi: ToastApi | null = null;

export function setMessage(api: ToastApi): void {
  toastApi = api;
}

/** 非组件模块（request.ts 等）的轻提示桥：由 ArcoProvider 注入 message API。 */
export const toast = {
  success(content: string): void {
    toastApi?.success?.(content);
  },
  error(content: string): void {
    toastApi?.error?.(content);
  },
  warning(content: string): void {
    toastApi?.warning?.(content);
  },
};
