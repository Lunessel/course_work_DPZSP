"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { NotificationBell } from "@/components/NotificationBell";
import { useAuth } from "@/lib/auth";
import { useCart } from "@/lib/cart";
import type { Role } from "@/lib/types";

const ROLE_LINKS: Record<Role, { href: string; label: string }[]> = {
  client: [
    { href: "/", label: "Заклади" },
    { href: "/account/loyalty", label: "Бонуси й преміум" },
  ],
  manager: [
    { href: "/manager", label: "Замовлення" },
    { href: "/manager/menu", label: "Меню" },
  ],
  courier: [{ href: "/courier", label: "Кабінет кур'єра" }],
  admin: [{ href: "/admin", label: "Адмін-панель" }],
};

export function Header() {
  const { user, loading, logout } = useAuth();
  const { count } = useCart();
  const showCart = !loading && (!user || user.role === "client");
  const router = useRouter();

  async function handleLogout() {
    await logout();
    router.push("/login");
  }

  return (
    <header className="border-b border-neutral-200 bg-white">
      <div className="mx-auto flex max-w-5xl items-center gap-6 px-6 py-3">
        <Link href="/" className="text-lg font-bold text-orange-600">
          Доставка їжі
        </Link>
        <nav className="flex flex-1 gap-4 text-sm">
          {user &&
            ROLE_LINKS[user.role].map((link) => (
              <Link key={link.href} href={link.href} className="hover:text-orange-600">
                {link.label}
              </Link>
            ))}
        </nav>
        {!loading && (
          <div className="flex items-center gap-4 text-sm">
            {showCart && (
              <Link href="/cart" className="hover:text-orange-600">
                Кошик{count > 0 && <span className="ml-1 rounded-full bg-orange-600 px-2 text-xs text-white">{count}</span>}
              </Link>
            )}
            {user ? (
              <>
                <NotificationBell role={user.role} />
                <span className="text-neutral-600">{user.full_name}</span>
                <button onClick={handleLogout} className="hover:text-orange-600">
                  Вийти
                </button>
              </>
            ) : (
              <>
                <Link href="/login" className="hover:text-orange-600">
                  Увійти
                </Link>
                <Link
                  href="/register"
                  className="rounded-md bg-orange-600 px-3 py-1.5 text-white hover:bg-orange-700"
                >
                  Реєстрація
                </Link>
              </>
            )}
          </div>
        )}
      </div>
    </header>
  );
}
