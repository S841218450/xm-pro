"use client";

import { Alert, App as AntdApp, Button, Form, Input } from "antd";

interface PasswordValues {
  oldPassword: string;
  newPassword: string;
  confirm: string;
}

export function SecurityForm() {
  const { message } = AntdApp.useApp();
  const [form] = Form.useForm<PasswordValues>();

  const onFinish = () => {
    message.success("密码已修改（mock）");
    form.resetFields();
  };

  return (
    <div style={{ maxWidth: 480 }}>
      <Form form={form} layout="vertical" onFinish={onFinish}>
        <Form.Item name="oldPassword" label="当前密码" rules={[{ required: true }]}>
          <Input.Password />
        </Form.Item>
        <Form.Item
          name="newPassword"
          label="新密码"
          rules={[{ required: true }, { min: 8, message: "至少 8 位" }]}
        >
          <Input.Password />
        </Form.Item>
        <Form.Item
          name="confirm"
          label="确认新密码"
          dependencies={["newPassword"]}
          rules={[
            { required: true },
            ({ getFieldValue }) => ({
              validator(_, value) {
                return !value || value === getFieldValue("newPassword")
                  ? Promise.resolve()
                  : Promise.reject(new Error("两次输入的密码不一致"));
              },
            }),
          ]}
        >
          <Input.Password />
        </Form.Item>
        <Form.Item>
          <Button type="primary" htmlType="submit">
            修改密码
          </Button>
        </Form.Item>
      </Form>
      <Alert
        type="info"
        showIcon
        message="登录设备与会话管理规划中"
        description="后续在 JWT 体系上增加会话表，支持查看 / 踢出在线设备。"
      />
    </div>
  );
}
