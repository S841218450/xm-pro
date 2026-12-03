import { Menu, Tooltip } from "@arco-design/web-react";
import {
  Bell,
  Bot,
  ChartLine,
  Coins,
  Database,
  FileText,
  LayoutDashboard,
  Leaf,
  LogOut,
  PanelLeft,
  Search,
  Send,
  Sprout,
  Tractor,
  TrendingDown,
  TrendingUp,
  UserRound,
  UsersRound,
  Workflow,
} from "lucide-react";
import { useState } from "react";
import { Outlet, useLocation, useNavigate } from "react-router";

import { useArcoFeedback } from "@/components/arco-feedback";
import { useMe } from "@/features/auth/hooks/useMe";
import { logout } from "@/features/auth/services";
import { clearSession, getCachedUser, hasPermission } from "@/lib/session";

import styles from "./AppLayout.module.scss";

interface NavLeaf {
  key: string;
  label: string;
  icon: React.ComponentType<{ size?: number | string }>;
}

interface NavGroup {
  /** SubMenu key（=大类标识，同时用于展开态控制） */
  key: string;
  /** 分组标题（含序号装饰） */
  title: string;
  icon: React.ComponentType<{ size?: number | string }>;
  items: NavLeaf[];
}

/** 五大类菜单（docs/决策/2026-12-03-功能模块重构-五大类菜单.md），全部页面已挂路由。 */
const NAV_GROUPS: NavGroup[] = [
  {
    key: "business",
    title: "① 生产经营",
    icon: Sprout,
    items: [
      { key: "/masterdata/farms", label: "果园管理", icon: Sprout },
      { key: "/masterdata/plots", label: "地块管理", icon: Database },
      { key: "/masterdata/varieties", label: "品种管理", icon: Leaf },
      { key: "/business/tasks", label: "农事排产", icon: Workflow },
      { key: "/business/harvests", label: "收获记录", icon: Tractor },
      { key: "/business/sales-ledger", label: "销售台账", icon: ChartLine },
    ],
  },
  {
    key: "insight",
    title: "② 市场洞察",
    icon: ChartLine,
    items: [
      { key: "/insight/prices", label: "价格趋势", icon: TrendingUp },
      { key: "/insight/policy-news", label: "政策资讯", icon: FileText },
    ],
  },
  {
    key: "assistant",
    title: "③ AI 助手",
    icon: Bot,
    items: [{ key: "/assistant", label: "AI 助手", icon: Bot }],
  },
  {
    key: "dashboards",
    title: "④ 数据展示",
    icon: LayoutDashboard,
    items: [
      { key: "/dashboards/production", label: "生产看板", icon: LayoutDashboard },
      { key: "/dashboards/market", label: "行情看板", icon: TrendingDown },
      { key: "/dashboards/collect", label: "采集监控", icon: Coins },
    ],
  },
  {
    key: "sysadmin",
    title: "⑤ 系统管理",
    icon: Database,
    items: [
      { key: "/sysadmin/accounts", label: "账号与角色", icon: UsersRound },
      { key: "/sysadmin/params", label: "系统参数", icon: Database },
      { key: "/sysadmin/ai-config", label: "AI 配置", icon: Bot },
      { key: "/sysadmin/push-records", label: "推送记录", icon: Send },
    ],
  },
];

const ROOT_KEY = "__root";
const SIDER_COLLAPSED_KEY = "orchard.ui.layout.siderCollapsed";

/** 当前路由所属的大类 SubMenu key（用于默认展开）。 */
function activeGroupKeys(pathname: string): string[] {
  return NAV_GROUPS.filter((g) => g.items.some((i) => pathname.startsWith(i.key)))
    .map((g) => g.key);
}

/** 面包屑文案：命中菜单项取「大类名 + 页面名」。 */
function crumbOf(pathname: string): string {
  for (const g of NAV_GROUPS) {
    const hit = g.items.find((i) => i.key === pathname);
    if (hit) {
      return `${g.title} / ${hit.label}`;
    }
  }
  return "工作台";
}

/** 后台壳：Arco 折叠菜单（大类 SubMenu / 子项展开 / 整体可收缩）+ 顶栏 + 内容区。 */
export function AppLayout() {
  const navigate = useNavigate();
  const location = useLocation();
  const { message } = useArcoFeedback();
  const { data: me } = useMe();
  const user = me ?? getCachedUser();

  const [collapsed, setCollapsed] = useState(
    () => localStorage.getItem(SIDER_COLLAPSED_KEY) === "1",
  );
  const [openKeys, setOpenKeys] = useState<string[]>(() => activeGroupKeys(location.pathname));

  function handleMenuClick(_key: string, _openKeys: string[], keyPath: string[]) {
    const path = keyPath[0];
    if (path?.startsWith("/")) {
      navigate(path);
    }
  }

  function toggleCollapse() {
    setCollapsed((prev) => {
      localStorage.setItem(SIDER_COLLAPSED_KEY, prev ? "0" : "1");
      return !prev;
    });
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

  return (
    <div className={styles.layout}>
      <aside className={`${styles.sider} ${collapsed ? styles.siderCollapsed : ""}`}>
        <div className={styles.brand}>
          <div className={styles.brandLogo}>
            <Leaf size={17} color="#fff" />
          </div>
          {!collapsed && (
            <div>
              <div className={styles.brandName}>果园管理后台</div>
              <div className={styles.brandSub}>ORCHARD CONSOLE</div>
            </div>
          )}
        </div>
        {collapsed && (
          <div className={styles.collapsedNav}>
            <Tooltip content="工作台">
              <button
                type="button"
                className={styles.iconBtnDark}
                aria-label="工作台"
                onClick={() => navigate("/")}
              >
                <LayoutDashboard size={16} />
              </button>
            </Tooltip>
            {NAV_GROUPS.map((group) => {
              const GroupIcon = group.icon;
              // 悬停提示列出全部子页；点击展开侧栏并进入首个子页
              const tip = `${group.title.replace(/^[①②③④⑤]\s*/, "")}\n${group.items
                .map((i) => `· ${i.label}`)
                .join("\n")}`;
              return (
                <Tooltip position="right" key={group.key} content={<span style={{ whiteSpace: "pre-line" }}>{tip}</span>}>
                  <button
                    type="button"
                    className={styles.iconBtnDark}
                    aria-label={group.title}
                    onClick={() => {
                      setCollapsed(false);
                      localStorage.setItem(SIDER_COLLAPSED_KEY, "0");
                      const first = group.items[0];
                      if (first) navigate(first.key);
                    }}
                  >
                    <GroupIcon size={16} />
                  </button>
                </Tooltip>
              );
            })}
          </div>
        )}
        {!collapsed && (
          <Menu
            theme="dark"
            selectedKeys={[location.pathname]}
            defaultOpenKeys={[ROOT_KEY, ...activeGroupKeys(location.pathname)]}
            openKeys={openKeys}
            onClickMenuItem={handleMenuClick}
            onClickSubMenu={(_key, nextOpenKeys) => setOpenKeys(nextOpenKeys)}
            className={styles.menu}
          >
            <Menu.Item key="/">
              <LayoutDashboard size={15} />
              工作台
            </Menu.Item>
            {NAV_GROUPS.map((group) => {
              const GroupIcon = group.icon;
              return (
                <Menu.SubMenu
                  key={group.key}
                  title={
                    <span>
                      <GroupIcon size={15} />
                      {group.title}
                    </span>
                  }
                >
                  {group.items.map((item) => {
                    const Icon = item.icon;
                    return (
                      <Menu.Item key={item.key}>
                        <Icon size={14} />
                        {item.label}
                      </Menu.Item>
                    );
                  })}
                </Menu.SubMenu>
              );
            })}
          </Menu>
        )}
        <div className={styles.siderFoot}>
          <div className={styles.avatar}>{(user?.name ?? "员").slice(0, 1)}</div>
          {!collapsed && (
            <div className={styles.who}>
              {user?.name ?? "员工"}
              <small>
                {user && hasPermission(user.permissions, "masterdata:write")
                  ? "管理员 · 全部权限"
                  : (user?.role_name ?? "员工")}
              </small>
            </div>
          )}
          <button
            type="button"
            className={styles.logoutBtn}
            aria-label="退出登录"
            onClick={() => void handleLogout()}
          >
            <LogOut size={14} />
          </button>
        </div>
      </aside>
      <div className={styles.main}>
        <header className={styles.topbar}>
          <button
            type="button"
            className={styles.collapseBtn}
            aria-label={collapsed ? "展开菜单" : "收缩菜单"}
            onClick={toggleCollapse}
          >
            <PanelLeft size={15} />
          </button>
          <div className={styles.crumb}>{crumbOf(location.pathname)}</div>
          <div className={styles.search}>
            <Search size={13} />
            搜索地块 / 品种 / 任务…
            <kbd>⌘K</kbd>
          </div>
          <button type="button" className={styles.iconBtn} aria-label="通知">
            <Bell size={15} />
          </button>
          {user && (
            <span className={styles.userTag}>
              <UserRound size={14} />
              {user.name}
            </span>
          )}
        </header>
        <main className={styles.content}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
