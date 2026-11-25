"use client";

import { useLocalStorageState } from "ahooks";
import {
  App as AntdApp,
  Avatar,
  Badge,
  Breadcrumb,
  Button,
  Dropdown,
  Layout,
  Menu,
  type MenuProps,
} from "antd";
import { Bell, LogOut, PanelLeft, User } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { type ReactNode, useMemo } from "react";

import { filterMenuByRole, getMenuPath, menuConfig, type MenuNode } from "@/config/menu";

import styles from "./AppShell.module.scss";

const MOCK_ROLE = "admin";

interface AppShellProps {
  children: ReactNode;
}

function toMenuItems(nodes: MenuNode[]): MenuProps["items"] {
  return nodes.map((node) => ({
    key: node.key,
    label: node.label,
    disabled: node.disabled,
    icon: node.icon ? <node.icon size={16} /> : undefined,
    children: node.children ? toMenuItems(node.children) : undefined,
  }));
}

export function AppShell({ children }: AppShellProps) {
  const router = useRouter();
  const pathname = usePathname() ?? "/";
  const { message } = AntdApp.useApp();
  const [collapsed, setCollapsed] = useLocalStorageState<boolean>("xm.sider-collapsed", {
    defaultValue: false,
  });

  const menuItems = useMemo(() => toMenuItems(filterMenuByRole(menuConfig, MOCK_ROLE)), []);
  const breadcrumb = getMenuPath(pathname);
  const selectedKey =
    menuConfig.find((node) => node.key !== "/" && pathname.startsWith(node.key))?.key ?? "/";

  const userMenu: MenuProps = {
    items: [
      { key: "account", icon: <User size={14} />, label: "个人中心" },
      { type: "divider" },
      { key: "logout", icon: <LogOut size={14} />, label: "退出登录" },
    ],
    onClick: ({ key }) => {
      if (key === "account") router.push("/account");
      if (key === "logout") message.info("mock 阶段：退出登录待接入");
    },
  };

  return (
    <Layout className={styles.shell}>
      <Layout.Sider
        className={styles.shell__sider}
        theme="light"
        width={208}
        collapsedWidth={64}
        collapsed={!!collapsed}
        trigger={null}
      >
        <div className={styles.shell__logo}>{collapsed ? "XM" : "xm-pro"}</div>
        <Menu
          mode="inline"
          items={menuItems}
          selectedKeys={[selectedKey]}
          onClick={({ key }) => router.push(key)}
        />
      </Layout.Sider>
      <Layout>
        <Layout.Header className={styles.shell__header}>
          <Button
            type="text"
            icon={<PanelLeft size={16} />}
            onClick={() => setCollapsed(!collapsed)}
          />
          <Breadcrumb items={breadcrumb.map((label) => ({ title: label }))} />
          <div className={styles.shell__spacer} />
          <Badge dot>
            <Bell size={16} className={styles.shell__bell} />
          </Badge>
          <Dropdown menu={userMenu} placement="bottomRight">
            <Avatar style={{ backgroundColor: "#1677ff", cursor: "pointer" }}>A</Avatar>
          </Dropdown>
        </Layout.Header>
        <Layout.Content className={styles.shell__content}>
          <div className={styles.shell__page}>{children}</div>
        </Layout.Content>
      </Layout>
    </Layout>
  );
}
