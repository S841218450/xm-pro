import { Button, Card, Form, Input } from "@arco-design/web-react";
import { Leaf, Lock, UserRound } from "lucide-react";
import { useState } from "react";
import { Navigate, useNavigate } from "react-router";

import { useArcoFeedback } from "@/components/arco-feedback";
import { getToken, setSession } from "@/lib/session";

import { login } from "../services";
import type { LoginPayload } from "../types";
import styles from "./LoginPage.module.scss";

/** 员工登录：账号密码换 JWT，成功后跳工作台。 */
export function LoginPage() {
  const navigate = useNavigate();
  const { message } = useArcoFeedback();
  const [form] = Form.useForm<LoginPayload>();
  const [submitting, setSubmitting] = useState(false);

  if (getToken()) {
    return <Navigate to="/" replace />;
  }

  async function handleSubmit(values: LoginPayload) {
    setSubmitting(true);
    try {
      const data = await login(values);
      setSession(data.access_token, data.user);
      message.success?.(`欢迎回来，${data.user.name}`);
      navigate("/", { replace: true });
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "登录失败，请稍后重试");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className={styles.page}>
      <Card className={styles.card}>
        <div className={styles.brand}>
          <Leaf className={styles.brandIcon} size={24} />
          <div>
            <h1 className={styles.title}>果园管理后台</h1>
            <p className={styles.subtitle}>生产 · 采收 · 库存 · 销售 · 溯源</p>
          </div>
        </div>

        <Form<LoginPayload> form={form} layout="vertical" onSubmit={handleSubmit}>
          <Form.Item
            field="username"
            label="账号"
            rules={[{ required: true, message: "请输入账号" }]}
          >
            <Input prefix={<UserRound size={16} />} placeholder="员工登录名" autoComplete="username" />
          </Form.Item>
          <Form.Item
            field="password"
            label="密码"
            rules={[{ required: true, message: "请输入密码" }]}
          >
            <Input.Password
              prefix={<Lock size={16} />}
              placeholder="登录密码"
              autoComplete="current-password"
            />
          </Form.Item>
          <Button type="primary" long htmlType="submit" loading={submitting}>
            登录
          </Button>
        </Form>

        <p className={styles.tip}>首次部署请先执行 seed 创建内置角色与超管账号。</p>
      </Card>
    </div>
  );
}