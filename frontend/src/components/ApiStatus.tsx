"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

const LABELS = {
  loading: "Перевіряємо з'єднання…",
  ok: "Сервер працює",
  error: "Сервер недоступний",
};

export function ApiStatus() {
  const [state, setState] = useState<keyof typeof LABELS>("loading");

  useEffect(() => {
    api("/health")
      .then(() => setState("ok"))
      .catch(() => setState("error"));
  }, []);

  return <p role="status">{LABELS[state]}</p>;
}
