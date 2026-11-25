"use client";

import { App as AntdApp, Button, Form, Radio, Select, Switch } from "antd";

interface PreferenceValues {
  theme: "light" | "dark" | "system";
  pageSize: number;
  siderCollapsed: boolean;
  homePath: string;
}

export function PreferenceForm() {
  const { message } = AntdApp.useApp();
  const [form] = Form.useForm<PreferenceValues>();

  const onFinish = () => {
    message.success("偏好已保存（mock，暂只记录表单值）");
  };

  return (
    <Form
      form={form}
      layout="vertical"
      style={{ maxWidth: 480 }}
      initialValues={{ theme: "system", pageSize: 20, siderCollapsed: false, homePath: "/" }}
      onFinish={onFinish}
    >
      <Form.Item name="theme" label="主题模式">
        <Radio.Group
          options={[
            { label: "亮色", value: "light" },
            { label: "暗色", value: "dark" },
            { label: "跟随系统", value: "system" },
          ]}
        />
      </Form.Item>
      <Form.Item name="pageSize" label="默认每页条数">
        <Select
          style={{ width: 160 }}
          options={[
            { value: 10, label: "10 条 / 页" },
            { value: 20, label: "20 条 / 页" },
            { value: 50, label: "50 条 / 页" },
            { value: 100, label: "100 条 / 页" },
          ]}
        />
      </Form.Item>
      <Form.Item name="siderCollapsed" label="侧边栏默认收缩" valuePropName="checked">
        <Switch />
      </Form.Item>
      <Form.Item name="homePath" label="默认首页">
        <Select
          style={{ width: 160 }}
          options={[
            { value: "/", label: "工作台" },
            { value: "/account", label: "个人中心" },
          ]}
        />
      </Form.Item>
      <Form.Item>
        <Button type="primary" htmlType="submit">
          保存
        </Button>
      </Form.Item>
    </Form>
  );
}
