"use client";

import { App as AntdApp, Avatar, Button, Form, Input, Radio, Space } from "antd";

import { mockUser } from "../mock";

interface ProfileValues {
  name: string;
  sex: number;
  phone: string;
  email: string;
}

export function ProfileForm() {
  const { message } = AntdApp.useApp();
  const [form] = Form.useForm<ProfileValues>();

  const onFinish = () => {
    message.success("已保存（mock）");
  };

  return (
    <Form
      form={form}
      layout="vertical"
      style={{ maxWidth: 480 }}
      initialValues={{
        name: mockUser.name,
        sex: mockUser.sex,
        phone: mockUser.phone,
        email: mockUser.email,
      }}
      onFinish={onFinish}
    >
      <Form.Item label="头像">
        <Space align="center">
          <Avatar size={48} style={{ backgroundColor: "#1677ff" }}>
            风
          </Avatar>
          <Button size="small">上传头像（mock）</Button>
        </Space>
      </Form.Item>
      <Form.Item label="用户名">
        <Input value={mockUser.username} disabled />
      </Form.Item>
      <Form.Item label="角色 / 注册时间">
        <Input value={`${mockUser.role} · ${mockUser.createTime}`} disabled />
      </Form.Item>
      <Form.Item name="name" label="昵称" rules={[{ required: true, message: "请输入昵称" }]}>
        <Input placeholder="昵称" />
      </Form.Item>
      <Form.Item name="sex" label="性别">
        <Radio.Group
          options={[
            { label: "男", value: 1 },
            { label: "女", value: 2 },
            { label: "未知", value: 0 },
          ]}
        />
      </Form.Item>
      <Form.Item
        name="phone"
        label="手机号"
        rules={[{ pattern: /^1\d{10}$/, message: "手机号格式不正确" }]}
      >
        <Input placeholder="手机号" />
      </Form.Item>
      <Form.Item name="email" label="邮箱" rules={[{ type: "email", message: "邮箱格式不正确" }]}>
        <Input placeholder="邮箱" />
      </Form.Item>
      <Form.Item>
        <Button type="primary" htmlType="submit">
          保存
        </Button>
      </Form.Item>
    </Form>
  );
}
