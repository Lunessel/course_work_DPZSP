export type Role = "client" | "manager" | "courier" | "admin";

export interface User {
  id: number;
  email: string;
  full_name: string;
  phone: string;
  role: Role;
}

export const HOME_BY_ROLE: Record<Role, string> = {
  client: "/",
  manager: "/manager",
  courier: "/courier",
  admin: "/admin",
};
