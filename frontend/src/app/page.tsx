import { ApiStatus } from "@/components/ApiStatus";

export default function Home() {
  return (
    <main className="mx-auto max-w-5xl space-y-2 p-6">
      <h1 className="text-3xl font-bold">Доставка їжі</h1>
      <ApiStatus />
    </main>
  );
}
