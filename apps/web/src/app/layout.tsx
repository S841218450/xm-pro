import "./globals.scss";
import "./layout.scss";

import { AntdRegistry } from "@ant-design/nextjs-registry";
import { App as AntdApp, ConfigProvider } from "antd";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "xm-pro",
  description: "个人自用工具平台",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="zh-CN">
      <body>
        <AntdRegistry>
          <ConfigProvider
            theme={{
              token: {
                colorPrimary: "#1677ff",
                borderRadius: 6,
                borderRadiusLG: 12,
              },
            }}
          >
            <AntdApp className="layout-container">{children}</AntdApp>
          </ConfigProvider>
        </AntdRegistry>
      </body>
    </html>
  );
}
