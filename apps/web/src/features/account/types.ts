export interface UserProfile {
  id: number;
  username: string;
  name: string;
  sex: number;
  phone: string;
  email: string;
  role: string;
  createTime: string;
}

export interface ActivityItem {
  id: number;
  time: string;
  type: "login" | "action";
  content: string;
  ip: string;
  result: "success" | "fail";
}
