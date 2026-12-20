/* # guard: allow-FE-004 已拆出 PageTabs/UserMenu/useLogout，剩余为布局组装与导航表，暂不再拆 */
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
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { useLocation, useNavigate, useOutlet } from "react-router";

import { ScrollShadow, useScrollEdges } from "@/components/ui";
import { useMe } from "@/features/auth/hooks/useMe";
import { storage } from "@/lib/storage";
import { getCachedUser } from "@/lib/session";

import { PageTabs, type PageTab } from "./PageTabs";
import { UserMenu } from "./UserMenu";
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
/** 标签与缓存页上限：含工作台在内最多 5 个，超出按访问顺序淘汰最旧的非激活页（工作台可被淘汰）。 */
const MAX_TABS = 5;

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
  const { data: me } = useMe();
  const user = me ?? getCachedUser();
  const pageScroll = useScrollEdges<HTMLDivElement>();

  const [collapsed, setCollapsed] = useState(
    () => storage.get<string>(SIDER_COLLAPSED_KEY) === "1",
  );
  const [openKeys, setOpenKeys] = useState<string[]>(() =>
    activeGroupKeys(location.pathname),
  );

  // 页面标签：初始含当前路由与工作台（均为普通标签，可关可淘汰）；全部关闭后回落工作台。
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

  if (location.pathname !== visitedPath) {
    setVisitedPath(location.pathname);
    const label = tabLabelOf(location.pathname);
    if (label && !tabs.some((t) => t.key === location.pathname)) {
      const next = [...tabs, { key: location.pathname, label }];
      const evicted =
        next.length > MAX_TABS
          ? next.find((t) => t.key !== location.pathname)
          : undefined;
      setTabs(evicted ? next.filter((t) => t !== evicted) : next);
      if (evicted) {
        // 淘汰标签的同时卸载其缓存页，缓存数始终 ≤ 标签数
        setCachedPages((prev) => {
          if (!prev.has(evicted.key)) return prev;
          const nextCache = new Map(prev);
          nextCache.delete(evicted.key);
          return nextCache;
        });
      }
    }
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

  return (
    <div className={styles.layout}>
      <aside
        className={`${styles.sider} ${collapsed ? styles.siderCollapsed : ""}`}
      >
        <button
          type="button"
          className={styles.brand}
          aria-label="回到工作台"
          onClick={() => navigate("/")}
        >
          <div className={styles.brandLogo}>
            <Leaf size={17} color="#fff" />
          </div>
          {!collapsed && (
            <div>
              <div className={styles.brandName}>果园管理后台</div>
              <div className={styles.brandSub}>ORCHARD CONSOLE</div>
            </div>
          )}
        </button>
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
          <ScrollShadow className={styles.menuHost}>
            <Menu
              theme="light"
              selectedKeys={[location.pathname]}
              defaultOpenKeys={[ROOT_KEY, ...activeGroupKeys(location.pathname)]}
              openKeys={openKeys}
              onClickMenuItem={handleMenuClick}
              onClickSubMenu={(_key, nextOpenKeys) => setOpenKeys(nextOpenKeys)}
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
          </ScrollShadow>
        )}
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
            {user && <UserMenu name={user.name} />}
          </div>
        </header>
        <PageTabs
          tabs={tabs}
          activeKey={location.pathname}
          onSelect={navigate}
          onClose={closeTab}
        />
        <main className={styles.content}>
          {[...cachedPages.entries()].map(([path, node]) => (
            <div
              key={path}
              ref={pageScroll.setRef}
              onScroll={pageScroll.onScroll}
              className={styles.pageCache}
              style={
                path === location.pathname ? undefined : { display: "none" }
              }
            >
              {node}
            </div>
          ))}
          {!cachedPages.has(location.pathname) && outlet && (
            <div
              ref={pageScroll.setRef}
              onScroll={pageScroll.onScroll}
              className={styles.pageCache}
            >
              {outlet}
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
