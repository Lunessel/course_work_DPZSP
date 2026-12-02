import { RequireRole } from "@/components/RequireRole";

export default function Layout({ children }: { children: React.ReactNode }) {
  return <RequireRole role="courier">{children}</RequireRole>;
}
