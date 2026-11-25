"use client";

import { Avatar, Space, Tabs, Tag, Typography } from "antd";

import { ActivityList } from "@/features/account/components/ActivityList";
import { PreferenceForm } from "@/features/account/components/PreferenceForm";
import { ProfileForm } from "@/features/account/components/ProfileForm";
import { SecurityForm } from "@/features/account/components/SecurityForm";
import { mockUser } from "@/features/account/mock";

const { Title, Text } = Typography;

export default function AccountPage() {
  return (
    <div>
      <Space size="middle" align="center" style={{ marginBottom: 8 }}>
        <Avatar size={56} style={{ backgroundColor: "#1677ff" }}>
          风
        </Avatar>
        <Space orientation="vertical" size={0}>
          <Space size={8} align="center">
            <Title level={4} style={{ margin: 0 }}>
              {mockUser.name}
            </Title>
            <Tag color="gold">管理员</Tag>
          </Space>
          <Text type="secondary">
            {mockUser.username} · 注册于 {mockUser.createTime} · 当前为 mock 数据
          </Text>
        </Space>
      </Space>
      <Tabs
        defaultActiveKey="profile"
        items={[
          { key: "profile", label: "基本资料", children: <ProfileForm /> },
          { key: "security", label: "安全设置", children: <SecurityForm /> },
          { key: "preference", label: "偏好设置", children: <PreferenceForm /> },
          { key: "activity", label: "我的动态", children: <ActivityList /> },
        ]}
      />
    </div>
  );
}
