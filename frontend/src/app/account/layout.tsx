"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { RequireRole } from "@/components/RequireRole";

const TABS = [
  { href: "/account/orders", label: "Замовлення" },
  { href: "/account/favorites", label: "Улюблені" },
  { href: "/account/addresses", label: "Адреси" },
  { href: "/account/loyalty", label: "Бонуси й преміум" },
];

export default function AccountLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  return (
    <RequireRole role="client">
      <div className="mx-auto max-w-5xl px-6 pt-6">
        <nav className="flex gap-1 overflow-x-auto overflow-y-hidden border-b border-neutral-200 text-sm">
          {TABS.map((tab) => {
            const active = pathname === tab.href;
            return (
              <Link
                key={tab.href}
                href={tab.href}
                aria-current={active ? "page" : undefined}
                className={`-mb-px border-b-2 px-3 py-2 whitespace-nowrap ${
                  active ? "border-orange-600 font-medium text-orange-700" : "border-transparent text-neutral-600 hover:text-neutral-900"
                }`}
              >
                {tab.label}
              </Link>
            );
          })}
        </nav>
      </div>
      {children}
    </RequireRole>
  );
}
