import { useState } from "react";

export interface Auth {
  token: string;
  user: User;
}

export const useAuth = () => {
  const [auth, setAuth] = useState<Auth>({
    token: "",
    user: {
      id: 0,
      avatar: "",
      sex: 0,
      phone: "",
      name: "",
      email: "",
      role: "",
      createTime: "",
    },
  });

  return { auth, setAuth };
};
