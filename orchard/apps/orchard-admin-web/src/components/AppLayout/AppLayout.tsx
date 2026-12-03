import { Bell, Bot, ChartLine, Database, LayoutDashboard, Leaf, LogOut, type LucideIcon, Newspaper, Search, Sprout, Tractor, TrendingDown, TrendingUp, UserRound, UsersRound, Workflow } from "lucide-react";
import { Outlet, useLocation, useNavigate } from "react-router";

import { useArcoFeedback } from "@/components/arco-feedback";
import { useMe } from "@/features/auth/hooks/useMe";
import { logout } from "@/features/auth/services";
import { clearSession, getCachedUser, hasPermission } from "@/lib/session";

import styles from "./AppLayout.module.scss";

interface NavLeaf {
  key: string;
  label: string;
  icon: LucideIcon;
  enabled: boolean;
}

interface NavGroup {
  /** 分组标题（工作台组无标题） */
  title?: string;
  /** 分组下菜单项 key 起始路由，用于展开态与激活态计算 */
  items: NavLeaf[];
}

/** 五大类菜单（docs/决策/2026-12-03-功能模块重构-五大类菜单.md）。未实现的页 enabled=false 占位。 */
const NAV_GROUPS: NavGroup[] = [
  {
    items: [{ key: "/", label: "工作台", icon: LayoutDashboard, enabled: true }],
  },
  {
    title: "① 生产经营",
    items: [
      { key: "/masterdata/farms", label: "果园管理", icon: Sprout, enabled: true },
      { key: "/masterdata/plots", label: "地块管理", icon: Database, enabled: true },
      { key: "/masterdata/varieties", label: "品种管理", icon: Leaf, enabled: true },
      { key: "/business/tasks", label: "农事排产", icon: Workflow, enabled: false },
      { key: "/business/harvests", label: "收获记录", icon: Tractor, enabled: false },
      { key: "/business/sales-ledger", label: "销售台账", icon: ChartLine, enabled: false },
    ],
  },
  {
    title: "② 市场洞察",
    items: [
      { key: "/insight/prices", label: "价格趋势", icon: TrendingUp, enabled: true },
      { key: "/insight/policy-news", label: "政策资讯", icon: Newspaper, enabled: false },
    ],
  },
  {
    title: "③ AI 助手",
    items: [{ key: "/assistant", label: "AI 助手", icon: Bot, enabled: true }],
  },
  {
    title: "④ 数据展示",
    items: [
      { key: "/dashboards/production", label: "生产看板", icon: LayoutDashboard, enabled: true },
      { key: "/dashboards/market", label: "行情看板", icon: TrendingDown, enabled: false },
      { key: "/dashboards/collect", label: "采集监控", icon: Database, enabled: false },
    ],
  },
  {
    title: "⑤ 系统管理",
    items: [
      { key: "/sysadmin/accounts", label: "账号与角色", icon: UsersRound, enabled: false },
      { key: "/sysadmin/ai-config", label: "系统参数", icon: Database, enabled: false },
    ],
  },
];

const ALL_NAV_KEYS = NAV_GROUPS.flatMap((g) => g.items.map((i) => i.key));

/** 面包屑文案：命中菜单项取「分组标题 + 页面名」。 */
function crumbOf(pathname: string): string {
  for (const g of NAV_GROUPS) {
    const hit = g.items.find((i) => i.key === pathname);
    if (hit) {
      return g.title ? `${g.title.replace(/^[①②③④⑤]\s*/, "")} / ${hit.label}` : hit.label;
    }
  }
  return "工作台";
}

/** 后台壳：深绿侧边栏（五大类分组）+ 顶栏（面包屑/搜索/通知）+ 内容区；登录态由 RequireAuth 保证。 */
export function AppLayout() {
  const navigate = useNavigate();
  const location = useLocation();
  const { message } = useArcoFeedback();
  const { data: me } = useMe();
  const user = me ?? getCachedUser();

  function handleMenuClick(key: string) {
    if (ALL_NAV_KEYS.includes(key) && key.startsWith("/")) {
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

  return (
    <div className={styles.layout}>
      <aside className={styles.sider}>
        <div className={styles.brand}>
          <div className={styles.brandLogo}>
            <Leaf size={17} color="#fff" />
          </div>
          <div>
            <div className={styles.brandName}>果园管理后台</div>
            <div className={styles.brandSub}>ORCHARD CONSOLE</div>
          </div>
        </div>
        <nav className={styles.nav}>
          {NAV_GROUPS.map((group) => (
            <div className={styles.navGroup} key={group.title ?? "__root"}>
              {group.title && (
                <div className={styles.navTitle}>
                  <i />
                  {group.title}
                </div>
              )}
              {group.items.map((item) => {
                const Icon = item.icon;
                const active =
                  item.key === "/" ? location.pathname === "/" : location.pathname.startsWith(item.key);
                return (
                  <div
                    key={item.key}
                    role="button"
                    tabIndex={0}
                    aria-disabled={!item.enabled}
                    className={[
                      styles.navItem,
                      active && !item.enabled === false && active ? styles.navItemActive : "",
                      !item.enabled ? styles.navItemDisabled : "",
                    ]
                      .filter(Boolean)
                      .join(" ")}
                    onClick={() => item.enabled && handleMenuClick(item.key)}
                    onKeyDown={(e) => {
                      if ((e.key === "Enter" || e.key === " ") && item.enabled) handleMenuClick(item.key);
                    }}
                  >
                    <Icon size={15} />
                    {item.label}
                  </div>
                );
              })}
            </div>
          ))}
        </nav>
        <div className={styles.siderFoot}>
          <div className={styles.avatar}>{(user?.name ?? "员").slice(0, 1)}</div>
          <div className={styles.who}>
            {user?.name ?? "员工"}
            <small>
              {user && hasPermission(user.permissions, "masterdata:write") ? "管理员 · 全部权限" : (user?.role_name ?? "员工")}
            </small>
          </div>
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
