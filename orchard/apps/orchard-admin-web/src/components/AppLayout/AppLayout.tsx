import { Button, Dropdown, Layout, Menu, Space, Tag } from "@arco-design/web-react";
import type { MenuProps } from "@arco-design/web-react";
import {
  Database,
  LayoutDashboard,
  LogOut,
  ShoppingCart,
  Sprout,
  UserRound,
} from "lucide-react";
import { Outlet, useLocation, useNavigate } from "react-router";

import { useArcoFeedback } from "@/components/arco-feedback";
import { useMe } from "@/features/auth/hooks/useMe";
import { logout } from "@/features/auth/services";
import { clearSession, getCachedUser, hasPermission } from "@/lib/session";

import styles from "./AppLayout.module.scss";

const { Header, Sider, Content } = Layout;

const NAV_ITEMS: { key: string; label: string; icon: typeof LayoutDashboard; enabled: boolean }[] =
  [
    { key: "/", label: "工作台", icon: LayoutDashboard, enabled: true },
    { key: "/masterdata/farms", label: "果园管理", icon: Database, enabled: true },
    { key: "/masterdata/plots", label: "地块管理", icon: Database, enabled: true },
    { key: "/masterdata/varieties", label: "品种管理", icon: Database, enabled: true },
    { key: "production", label: "生产管理", icon: Sprout, enabled: false },
    { key: "sales", label: "销售订单", icon: ShoppingCart, enabled: false },
  ];

const MENU_KEYS = NAV_ITEMS.map((item) => item.key);

/** 后台壳：顶栏 + 侧边菜单 + 内容区；登录态由 RequireAuth 保证。 */
export function AppLayout() {
  const navigate = useNavigate();
  const location = useLocation();
  const { message } = useArcoFeedback();
  const { data: me } = useMe();
  const user = me ?? getCachedUser();

  function handleMenuClick(key: string) {
    if (MENU_KEYS.includes(key) && key.startsWith("/")) {
      navigate(key);
    }
  }

  async function handleLogout() {
    try {
      await logout();
    } catch {
      // 登出失败不阻塞本地清理（JWT 无状态）
    } finally {
      clearSession();
      message.success?.("已登出");
      navigate("/login", { replace: true });
    }
  }

  const userMenu: MenuProps["onClickMenuItem"] = (key) => {
    if (key === "logout") {
      void handleLogout();
    }
  };

  return (
    <Layout className={styles.layout}>
      <Header className={styles.header}>
        <div className={styles.brand}>
          <Sprout className={styles.brandIcon} size={20} />
          果园管理后台
        </div>
        <Space size="medium">
          {user && (
            <Tag size="small" color={hasPermission(user.permissions, "masterdata:write") ? "green" : "gray"}>
              {user.role_name}
            </Tag>
          )}
          <Dropdown
            trigger="hover"
            droplist={
              <Menu onClickMenuItem={userMenu}>
                <Menu.Item key="logout">
                  <LogOut size={14} /> 退出登录
                </Menu.Item>
              </Menu>
            }
          >
            <Button type="text" icon={<UserRound size={16} />}>
              {user?.name ?? "员工"}
            </Button>
          </Dropdown>
        </Space>
      </Header>
      <Layout>
        <Sider className={styles.sider} width={200}>
          <Menu
            selectedKeys={[location.pathname]}
            onClickMenuItem={handleMenuClick}
          >
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <Menu.Item key={item.key} disabled={!item.enabled}>
                  <Icon size={16} />
                  {item.label}
                </Menu.Item>
              );
            })}
          </Menu>
        </Sider>
        <Content className={styles.content}>
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  );
}