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

export type DeliveryType = "standard" | "express" | "pickup";
export type PaymentMethod = "online" | "cash";
export type OrderStatus =
  | "awaiting_payment"
  | "new"
  | "accepted"
  | "preparing"
  | "ready"
  | "delivering"
  | "completed"
  | "cancelled";
export type PaymentStatus = "pending" | "paid" | "failed" | "refunded" | "cancelled";

export interface PriceLine {
  kind: "items" | "discount" | "bonus" | "delivery" | "premium";
  label: string;
  amount: string;
}

export interface QuotedItem {
  dish_id: number;
  name: string;
  unit_price: string;
  quantity: number;
  line_total: string;
}

export interface Quote {
  items: QuotedItem[];
  lines: PriceLine[];
  food_total: string;
  bonus_spent: number;
  total: string;
  eta_minutes: number;
}

export interface Address {
  id: number;
  label: string;
  text: string;
  lat: number;
  lng: number;
}

export interface Order {
  id: number;
  status: OrderStatus;
  restaurant: { id: number; name: string };
  items: { dish_id: number; name: string; unit_price: string; quantity: number }[];
  lines: PriceLine[];
  food_total: string;
  bonus_spent: number;
  total: string;
  delivery_type: DeliveryType;
  address_text: string | null;
  eta_minutes: number;
  payment: { method: PaymentMethod; status: PaymentStatus };
  history: { status: OrderStatus; created_at: string }[];
  review: { rating: number; text: string } | null;
  created_at: string;
}

export interface Notification {
  id: number;
  order_id: number | null;
  text: string;
  is_read: boolean;
  created_at: string;
}

export interface ManagerOrder extends Order {
  client_name: string;
  client_phone: string;
}

export interface ManagedRestaurant {
  id: number;
  name: string;
  address: string;
  prep_minutes: number;
}

/** Statuses in which the client may still cancel: the kitchen has not started yet. */
export const CANCELLABLE: OrderStatus[] = ["awaiting_payment", "new", "accepted"];

export interface Place {
  name: string;
  address: string;
  lat: number;
  lng: number;
}

export interface CourierOrder {
  id: number;
  status: OrderStatus;
  delivery_type: DeliveryType;
  restaurant: Place;
  client: Place;
  client_phone: string;
  items: { dish_id: number; name: string; unit_price: string; quantity: number }[];
  total: string;
  payment: { method: PaymentMethod; status: PaymentStatus };
}

export interface CourierState {
  on_shift: boolean;
  lat: number | null;
  lng: number | null;
  deliveries_in_shift: number;
  order: CourierOrder | null;
}

export interface Tracking {
  status: OrderStatus;
  restaurant: { lat: number; lng: number };
  destination: { lat: number; lng: number } | null;
  route: { lat: number; lng: number }[] | null;
  approximate: boolean;
  position: { lat: number; lng: number } | null;
  progress: number | null;
  eta_seconds: number | null;
}

export interface Premium {
  enabled: boolean;
  active: boolean;
  expires_at: string | null;
  price: string;
  days: number;
}

export interface Loyalty {
  balance: number;
  completed_orders: number;
  discount_percent: string;
  next_tier: { orders: number; percent: string } | null;
  tiers: { orders: number; percent: string }[];
  bonus_percent: string;
  bonus_max_share: string;
  transactions: { order_id: number | null; amount: number; kind: "earn" | "spend" | "refund"; created_at: string }[];
  premium: Premium;
}

export const ORDER_STATUS_LABELS: Record<OrderStatus, string> = {
  awaiting_payment: "Очікує оплати",
  new: "Нове",
  accepted: "Прийняте",
  preparing: "Готується",
  ready: "Готове",
  delivering: "Доставляється",
  completed: "Завершене",
  cancelled: "Скасоване",
};

export const DELIVERY_LABELS: Record<DeliveryType, string> = {
  standard: "Стандартна доставка",
  express: "Експрес-доставка",
  pickup: "Самовивіз",
};

export const PAYMENT_LABELS: Record<PaymentMethod, string> = {
  online: "Онлайн карткою",
  cash: "Готівкою при отриманні",
};

export const ROLE_LABELS: Record<Role, string> = {
  client: "Клієнт",
  manager: "Менеджер закладу",
  courier: "Кур'єр",
  admin: "Адміністратор",
};

export interface Person {
  id: number;
  full_name: string;
  email: string;
}

export interface AdminCuisine {
  id: number;
  name: string;
  slug: string;
}

export interface AdminRestaurant {
  id: number;
  name: string;
  description: string;
  image_url: string | null;
  cuisine: AdminCuisine;
  manager: Person | null;
  address: string;
  lat: number;
  lng: number;
  prep_minutes: number;
  is_active: boolean;
}

export interface AdminUser {
  id: number;
  email: string;
  full_name: string;
  phone: string;
  role: Role;
  is_active: boolean;
  created_at: string;
  restaurant: { id: number; name: string } | null;
  courier: { on_shift: boolean; active_order_id: number | null } | null;
}

export interface AdminOrder extends Order {
  client: Person;
  courier: Person | null;
}

export type AssignmentAlgorithm = "nearest" | "least_loaded";

export interface AdminSettings {
  base_fee: string;
  per_km: string;
  express_factor: string;
  default_distance_km: number;
  minutes_per_km: number;
  express_time_factor: number;
  bonus_percent: string;
  bonus_max_share: string;
  discount_tiers: [number, string][];
  premium_price: string;
  premium_days: number;
  premium_enabled: boolean;
  assignment_algorithm: AssignmentAlgorithm;
  tracking_speed: number;
}
