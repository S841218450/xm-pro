import type { ActivityItem, UserProfile } from "./types";

export const mockUser: UserProfile = {
  id: 1,
  username: "admin",
  name: "风间",
  sex: 1,
  phone: "13812341234",
  email: "me@example.com",
  role: "admin",
  createTime: "2026-09-01 10:24",
};

export const mockActivities: ActivityItem[] = [
  {
    id: 1,
    time: "2026-10-11 08:30",
    type: "login",
    content: "登录系统",
    ip: "192.168.1.10",
    result: "success",
  },
  {
    id: 2,
    time: "2026-10-10 21:12",
    type: "action",
    content: "修改了偏好设置",
    ip: "192.168.1.10",
    result: "success",
  },
  {
    id: 3,
    time: "2026-10-10 09:02",
    type: "login",
    content: "登录系统",
    ip: "10.0.0.8",
    result: "success",
  },
  {
    id: 4,
    time: "2026-10-09 18:40",
    type: "action",
    content: "手动触发比价抓取任务",
    ip: "192.168.1.10",
    result: "success",
  },
  {
    id: 5,
    time: "2026-10-08 23:05",
    type: "login",
    content: "登录系统",
    ip: "172.16.0.3",
    result: "fail",
  },
  {
    id: 6,
    time: "2026-10-08 09:15",
    type: "action",
    content: "更新了参数配置 price.crawl_interval",
    ip: "192.168.1.10",
    result: "success",
  },
];
