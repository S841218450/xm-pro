import { LayoutDashboard, type LucideIcon, Settings, Tag, User } from "lucide-react";

export type MenuRole = "admin";

export interface MenuNode {
  key: string;
  label: string;
  icon?: LucideIcon;
  role?: MenuRole;
  disabled?: boolean;
  children?: MenuNode[];
}

export const menuConfig: MenuNode[] = [
  { key: "/", label: "工作台", icon: LayoutDashboard },
  {
    key: "/price",
    label: "比价工具",
    icon: Tag,
    children: [
      { key: "/price/monitor", label: "商品监控", disabled: true },
      { key: "/price/history", label: "价格历史", disabled: true },
    ],
  },
  { key: "/account", label: "个人中心", icon: User },
  { key: "/settings", label: "系统设置", icon: Settings, role: "admin" },
];

export function filterMenuByRole(nodes: MenuNode[], role: string): MenuNode[] {
  return nodes
    .filter((node) => !node.role || node.role === role)
    .map((node) => ({
      ...node,
      children: node.children?.filter((child) => !child.role || child.role === role),
    }))
    .filter((node) => !node.children || node.children.length > 0);
}

export function getMenuPath(pathname: string): string[] {
  for (const node of menuConfig) {
    if (node.key === pathname) return [node.label];
    const child = node.children?.find((item) => item.key === pathname);
    if (child) return [node.label, child.label];
  }
  return ["工作台"];
}
