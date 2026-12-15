import { Menu, Tooltip } from "@arco-design/web-react";
import {
  Bell,
  Bot,
  ChartLine,
  Database,
  FileText,
  Filter,
  LayoutDashboard,
  Leaf,
  ListChecks,
  LogOut,
  PanelLeft,
  Radar,
  Search,
  Send,
  Server,
  SlidersHorizontal,
  Sprout,
  Tractor,
  TrendingDown,
  TrendingUp,
  UserRound,
  UsersRound,
  Workflow,
  X,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { useLocation, useNavigate, useOutlet } from "react-router";

import { useArcoFeedback } from "@/components/arco-feedback";
import { useMe } from "@/features/auth/hooks/useMe";
import { logout } from "@/features/auth/services";
import { storage } from "@/lib/storage";
import { clearSession, getCachedUser, hasPermission } from "@/lib/session";

import styles from "./AppLayout.module.scss";

interface NavLeaf {
  key: string;
  label: string;
  icon: React.ComponentType<{ size?: number | string }>;
}

/** 页面标签：访问过的路由（面包屑下方，可关闭/跳转）。 */
interface PageTab {
  key: string;
  label: string;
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
    title: "生产经营",
    icon: Sprout,
    items: [
      { key: "/masterdata/farms", label: "果园管理", icon: Sprout },
      { key: "/masterdata/plots", label: "地块管理", icon: Database },
      { key: "/masterdata/varieties", label: "品种管理", icon: Leaf },
      { key: "/masterdata/employees", label: "员工管理", icon: UserRound },
      { key: "/masterdata/customers", label: "客户管理", icon: UsersRound },
      { key: "/business/tasks", label: "农事排产", icon: Workflow },
      { key: "/business/harvests", label: "收获记录", icon: Tractor },
      { key: "/business/sales-ledger", label: "销售台账", icon: ChartLine },
    ],
  },
  {
    key: "insight",
    title: "市场洞察",
    icon: ChartLine,
    items: [
      { key: "/insight/prices", label: "价格趋势", icon: TrendingUp },
      { key: "/insight/policy-news", label: "政策资讯", icon: FileText },
      { key: "/insight/collect-plans", label: "采集计划", icon: Radar },
    ],
  },
  {
    key: "collect",
    title: "采集管理",
    icon: Radar,
    items: [
      { key: "/collect", label: "采集工作台", icon: Radar },
      { key: "/collect/sources", label: "采集器管理", icon: Server },
      { key: "/collect/rules", label: "过滤规则", icon: Filter },
      { key: "/collect/tasks", label: "任务与记录", icon: ListChecks },
      { key: "/collect/config-center", label: "配置中心", icon: SlidersHorizontal },
    ],
  },
  {
    key: "assistant",
    title: "AI 助手",
    icon: Bot,
    items: [{ key: "/assistant", label: "AI 助手", icon: Bot }],
  },
  {
    key: "dashboards",
    title: "数据展示",
    icon: LayoutDashboard,
    items: [
      {
        key: "/dashboards/production",
        label: "生产看板",
        icon: LayoutDashboard,
      },
      { key: "/dashboards/market", label: "行情看板", icon: TrendingDown },
    ],
  },
  {
    key: "sysadmin",
    title: "系统管理",
    icon: Database,
    items: [
      { key: "/sysadmin/accounts", label: "账号与角色", icon: UsersRound },
      { key: "/sysadmin/params", label: "系统参数", icon: Database },
      { key: "/sysadmin/ai-config", label: "AI 配置", icon: Bot },
      { key: "/sysadmin/push", label: "推送中心", icon: Send },
    ],
  },
];

const ROOT_KEY = "__root";
const SIDER_COLLAPSED_KEY = "orchard.ui.layout.siderCollapsed";

/** 不缓存的页面：ECharts 图表页隐藏容器会让图表 resize 失效，且本就应每次重新请求。 */
const NO_CACHE_PATHS = ["/dashboards/market", "/insight/prices", "/collect"];

function isCacheable(pathname: string): boolean {
  return !NO_CACHE_PATHS.includes(pathname);
}

/** 当前路由所属的大类 SubMenu key（用于默认展开）。 */
function activeGroupKeys(pathname: string): string[] {
  return NAV_GROUPS.filter((g) =>
    g.items.some((i) => pathname.startsWith(i.key)),
  ).map((g) => g.key);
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

/** 标签文案：工作台 / 菜单命中项；未命中返回 null（不进标签栏）。 */
function tabLabelOf(pathname: string): string | null {
  if (pathname === "/") return "工作台";
  for (const g of NAV_GROUPS) {
    const hit = g.items.find((i) => i.key === pathname);
    if (hit) return hit.label;
  }
  return null;
}

/** 后台壳：Arco 折叠菜单（大类 SubMenu / 子项展开 / 整体可收缩）+ 顶栏 + 内容区。 */
export function AppLayout() {
  const navigate = useNavigate();
  const location = useLocation();
  const { message } = useArcoFeedback();
  const { data: me } = useMe();
  const user = me ?? getCachedUser();

  const [collapsed, setCollapsed] = useState(
    () => storage.get<string>(SIDER_COLLAPSED_KEY) === "1",
  );
  const [openKeys, setOpenKeys] = useState<string[]>(() =>
    activeGroupKeys(location.pathname),
  );

  // 页面标签：初始含当前路由；工作台常驻不可关，其余访问过即记录。
  // 渲染期守卫式同步（React 官方模式）：覆盖菜单点击 / 标签跳转 / 浏览器前进后退所有入口
  const [tabs, setTabs] = useState<PageTab[]>(() => {
    const initial: PageTab[] = [{ key: "/", label: "工作台" }];
    const label = tabLabelOf(location.pathname);
    if (label && location.pathname !== "/") {
      initial.push({ key: location.pathname, label });
    }
    return initial;
  });
  const [visitedPath, setVisitedPath] = useState(location.pathname);

  if (location.pathname !== visitedPath) {
    setVisitedPath(location.pathname);
    const label = tabLabelOf(location.pathname);
    if (label) {
      setTabs((prev) =>
        prev.some((t) => t.key === location.pathname)
          ? prev
          : [...prev, { key: location.pathname, label }],
      );
    }
  }

  // 页面缓存：可缓存页面首访时快照 Outlet 元素常驻挂载（隐藏容器保活），关闭标签即卸载
  const outlet = useOutlet();
  const [cachedPages, setCachedPages] = useState<Map<string, ReactNode>>(
    new Map(),
  );
  if (
    outlet &&
    isCacheable(location.pathname) &&
    tabLabelOf(location.pathname) &&
    !cachedPages.has(location.pathname)
  ) {
    setCachedPages((prev) => new Map(prev).set(location.pathname, outlet));
  }

  /** 关闭标签：关闭当前页时跳到相邻标签，否则留在原页；同时卸载对应缓存页面。 */
  function closeTab(key: string) {
    const idx = tabs.findIndex((t) => t.key === key);
    if (idx < 0) return;
    const next = tabs.filter((t) => t.key !== key);
    setTabs(next);
    setCachedPages((prev) => {
      if (!prev.has(key)) return prev;
      const nextCache = new Map(prev);
      nextCache.delete(key);
      return nextCache;
    });
    if (key === location.pathname) {
      navigate(next[Math.min(idx, next.length - 1)]?.key ?? "/", {
        replace: true,
      });
    }
  }

  function handleMenuClick(
    _key: string,
    _openKeys: string[],
    keyPath: string[],
  ) {
    const path = keyPath[0];
    if (path?.startsWith("/")) {
      navigate(path);
    }
  }

  function toggleCollapse() {
    setCollapsed((prev) => {
      storage.set(SIDER_COLLAPSED_KEY, prev ? "0" : "1");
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
      <aside
        className={`${styles.sider} ${collapsed ? styles.siderCollapsed : ""}`}
      >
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
                className={styles.ghostBtn}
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
                <Tooltip
                  position="right"
                  key={group.key}
                  content={
                    <span style={{ whiteSpace: "pre-line" }}>{tip}</span>
                  }
                >
                  <button
                    type="button"
                    className={styles.ghostBtn}
                    aria-label={group.title}
                    onClick={() => {
                      setCollapsed(false);
                      storage.set(SIDER_COLLAPSED_KEY, "0");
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
            theme="light"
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
          <div className={styles.avatar}>
            {(user?.name ?? "员").slice(0, 1)}
          </div>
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
          <div className={styles.topbarRow}>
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
          </div>
          <nav className={styles.pageTabs} aria-label="已打开页面">
            {tabs.map((tab) => (
              <div
                key={tab.key}
                className={`${styles.pageTab} ${tab.key === location.pathname ? styles.pageTabActive : ""}`}
              >
                <button
                  type="button"
                  className={styles.pageTabLabel}
                  onClick={() =>
                    tab.key !== location.pathname && navigate(tab.key)
                  }
                >
                  {tab.label}
                </button>
                {tab.key !== "/" && (
                  <button
                    type="button"
                    className={styles.pageTabClose}
                    aria-label={`关闭 ${tab.label} 标签`}
                    onClick={() => closeTab(tab.key)}
                  >
                    <X size={12} />
                  </button>
                )}
              </div>
            ))}
          </nav>
        </header>
        <main className={styles.content}>
          {[...cachedPages.entries()].map(([path, node]) => (
            <div
              key={path}
              className={styles.pageCache}
              style={
                path === location.pathname ? undefined : { display: "none" }
              }
            >
              {node}
            </div>
          ))}
          {!cachedPages.has(location.pathname) && outlet && (
            <div className={styles.pageCache}>{outlet}</div>
          )}
        </main>
      </div>
    </div>
  );
}
