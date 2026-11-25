"use client";

import { Button, Card, Space, Tag, Typography } from "antd";

const { Title, Paragraph } = Typography;

export default function WorkbenchPage() {
  return (
    <div>
      <Title level={4} style={{ marginTop: 0, marginBottom: 4 }}>
        工作台
      </Title>
      <Paragraph type="secondary" style={{ marginBottom: 24 }}>
        个人自用工具平台 —— 后续在这里聚合各工具的概览信息。
      </Paragraph>
      <Title level={5} style={{ marginTop: 0, marginBottom: 8 }}>
        我的工具
      </Title>
      <Card size="small" title="多平台比价" extra={<Tag>建设中</Tag>} style={{ marginBottom: 24 }}>
        商品价格监控与历史趋势（页面与接口规划中）。
      </Card>
      <Title level={5} style={{ marginTop: 0, marginBottom: 8 }}>
        快捷入口
      </Title>
      <Space>
        <Button href="/account">个人中心</Button>
        <Button href="/settings">系统设置</Button>
      </Space>
    </div>
  );
}
