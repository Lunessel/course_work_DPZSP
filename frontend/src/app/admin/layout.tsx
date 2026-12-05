import { RequireRole } from "@/components/RequireRole";
import { SectionTabs } from "@/components/SectionTabs";

const TABS = [
  { href: "/admin", label: "Огляд" },
  { href: "/admin/orders", label: "Замовлення" },
  { href: "/admin/restaurants", label: "Заклади" },
  { href: "/admin/cuisines", label: "Кухні" },
  { href: "/admin/users", label: "Користувачі" },
  { href: "/admin/settings", label: "Налаштування" },
];

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return (
    <RequireRole role="admin">
      <SectionTabs tabs={TABS} />
      {children}
    </RequireRole>
  );
}
