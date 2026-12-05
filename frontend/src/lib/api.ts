export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details: Record<string, unknown> = {},
  ) {
    super(message);
  }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    ...init,
    credentials: "same-origin",
    headers: {
      ...(init.body ? { "Content-Type": "application/json" } : {}),
      ...init.headers,
    },
  });
  if (response.status === 204) return undefined as T;

  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(
      response.status,
      body?.code ?? "unknown",
      body?.message ?? "Сталася помилка. Спробуйте ще раз.",
      body?.details,
    );
  }
  return body as T;
}

/** A message for the user from any error a request may throw. */
export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return error.status === 422 ? "Перевірте поля форми: деякі значення некоректні." : error.message;
  }
  return "Немає зв'язку з сервером.";
}
