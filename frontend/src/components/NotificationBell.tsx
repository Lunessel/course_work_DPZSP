"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { formatTime } from "@/lib/format";
import { useOrderUpdates } from "@/lib/realtime";
import type { Notification, Role } from "@/lib/types";

const ORDER_LINK: Partial<Record<Role, (id: number) => string>> = {
  client: (id) => `/orders/${id}`,
  manager: () => "/manager",
  courier: () => "/courier",
};

export function NotificationBell({ role }: { role: Role }) {
  const [items, setItems] = useState<Notification[]>([]);
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const unread = items.filter((n) => !n.is_read).length;

  const load = useCallback(() => {
    api<Notification[]>("/me/notifications")
      .then(setItems)
      .catch(() => {});
  }, []);

  useEffect(load, [load]);
  useOrderUpdates((message) => {
    if (message === null || message.notification) load();
  });

  useEffect(() => {
    if (!open) return;
    const close = (event: MouseEvent) => {
      if (!box.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  async function toggle() {
    const opening = !open;
    setOpen(opening);
    if (opening && unread > 0) {
      await api("/me/notifications/read", { method: "POST" }).catch(() => {});
      // Keep the highlight while the list is open; it clears on the next load.
      setTimeout(load, 3000);
    }
  }

  const link = ORDER_LINK[role];
  return (
    <div ref={box} className="relative">
      <button
        onClick={() => void toggle()}
        aria-label={unread > 0 ? `Сповіщення: ${unread} нових` : "Сповіщення"}
        className="relative rounded-md p-1 hover:bg-neutral-100"
      >
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth={1.8}>
          <path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9" strokeLinejoin="round" />
          <path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" strokeLinecap="round" />
        </svg>
        {unread > 0 && (
          <span className="absolute -top-1 -right-1 min-w-4 rounded-full bg-orange-600 px-1 text-center text-[10px] leading-4 text-white">
            {unread > 9 ? "9+" : unread}
          </span>
        )}
      </button>
      {open && (
        <div className="absolute right-0 z-[1000] mt-2 w-80 overflow-hidden rounded-lg border border-neutral-200 bg-white shadow-lg">
          <p className="border-b border-neutral-100 px-4 py-2 text-sm font-semibold">Сповіщення</p>
          {items.length === 0 ? (
            <p className="px-4 py-6 text-center text-sm text-neutral-500">Поки що нічого</p>
          ) : (
            <ul className="max-h-96 overflow-y-auto">
              {items.map((n) => {
                const content = (
                  <>
                    <span>{n.text}</span>
                    <span className="shrink-0 text-xs text-neutral-500">{formatTime(n.created_at)}</span>
                  </>
                );
                const className = `flex justify-between gap-3 px-4 py-2 text-sm ${n.is_read ? "" : "bg-orange-50"}`;
                return (
                  <li key={n.id} className="border-b border-neutral-100 last:border-0">
                    {link && n.order_id ? (
                      <Link href={link(n.order_id)} onClick={() => setOpen(false)} className={`${className} hover:bg-neutral-50`}>
                        {content}
                      </Link>
                    ) : (
                      <div className={className}>{content}</div>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
