import { RequireRole } from "@/components/RequireRole";
import { SectionTabs } from "@/components/SectionTabs";

const TABS = [
  { href: "/account/orders", label: "Замовлення" },
  { href: "/account/favorites", label: "Улюблені" },
  { href: "/account/addresses", label: "Адреси" },
  { href: "/account/loyalty", label: "Бонуси й преміум" },
];

export default function AccountLayout({ children }: { children: React.ReactNode }) {
  return (
    <RequireRole role="client">
      <SectionTabs tabs={TABS} />
      {children}
    </RequireRole>
  );
}
