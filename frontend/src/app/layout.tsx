import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Доставка їжі",
  description: "Замовлення та доставка їжі з ресторанів і кафе",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="uk">
      <body className="antialiased">{children}</body>
    </html>
  );
}
