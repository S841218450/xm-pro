"use client";

import { Card, Space, Tag, Typography } from "antd";

import styles from "./home.module.scss";

const { Title, Paragraph } = Typography;

const stack = [
  "React 19",
  "Next.js",
  "TypeScript",
  "Ant Design",
  "SCSS Modules",
  "TanStack Query",
  "ECharts",
];

export default function Home() {
  return (
    <main className={styles.home}>
      <Card className={styles.home__card}>
        <Space direction="vertical" size="middle">
          <Title level={3} style={{ margin: 0 }}>
            xm-pro
          </Title>
          <Paragraph type="secondary" style={{ margin: 0 }}>
            个人自用工具平台 · 地基初始化完成
          </Paragraph>
          <div>
            {stack.map((item) => (
              <Tag key={item}>{item}</Tag>
            ))}
          </div>
          <Paragraph type="secondary" style={{ margin: 0 }}>
            待项目开发规范确定后，开始第一个工具（多平台比价）的实现。
          </Paragraph>
        </Space>
      </Card>
    </main>
  );
}
