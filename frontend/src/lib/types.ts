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

export interface Cuisine {
  slug: string;
  name: string;
}

export interface Restaurant {
  id: number;
  name: string;
  description: string;
  image_url: string | null;
  cuisine: Cuisine;
  address: string;
  lat: number;
  lng: number;
  prep_minutes: number;
  rating: number | null;
  reviews_count: number;
  avg_price: string | null;
  delivery_minutes: number;
  is_favorite: boolean;
}

export interface Dish {
  id: number;
  name: string;
  description: string;
  price: string;
  category: string;
  image_url: string | null;
  is_available: boolean;
}

export interface Review {
  rating: number;
  text: string;
  author: string;
  created_at: string;
}
