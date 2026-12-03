import type { Metadata } from "next";
import { Header } from "@/components/Header";
import { AuthProvider } from "@/lib/auth";
import { CartProvider } from "@/lib/cart";
import { RealtimeProvider } from "@/lib/realtime";
import "./globals.css";

export const metadata: Metadata = {
  title: "Доставка їжі",
  description: "Замовлення та доставка їжі з ресторанів і кафе",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="uk">
      <body className="min-h-screen bg-neutral-50 antialiased">
        <AuthProvider>
          <RealtimeProvider>
            <CartProvider>
              <Header />
              {children}
            </CartProvider>
          </RealtimeProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
