const API_BASE = import.meta.env.VITE_API_URL ?? "";
const API_KEY_STORAGE = "restaurant_admin_api_key";
const FETCH_TIMEOUT_MS = 12_000;

export function getStoredApiKey(): string | null {
  return sessionStorage.getItem(API_KEY_STORAGE);
}

export function setStoredApiKey(key: string): void {
  sessionStorage.setItem(API_KEY_STORAGE, key);
}

export function clearStoredApiKey(): void {
  sessionStorage.removeItem(API_KEY_STORAGE);
}

function headers(apiKey?: string | null): HeadersInit {
  const h: HeadersInit = {};
  if (apiKey) {
    h["X-API-Key"] = apiKey;
  }
  return h;
}

async function fetchWithTimeout(
  url: string,
  init?: RequestInit,
): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), FETCH_TIMEOUT_MS);
  try {
    return await fetch(url, { ...init, signal: controller.signal });
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      throw new Error(
        "El servidor no respondió a tiempo. ¿Está corriendo uvicorn en el puerto 8000?",
      );
    }
    throw new Error(
      "No se pudo conectar con la API. Verificá que el backend esté activo (uvicorn app.main:app --port 8000).",
    );
  } finally {
    clearTimeout(timer);
  }
}

export type RestaurantInfo = {
  business_vertical?: string;
  business_name?: string;
  restaurant_name: string;
  tenant_id: string;
  auth_required: boolean;
  chunks: number;
  documents: { document_id: string; filename: string }[];
  properties_available?: number;
  google_calendar_configured?: boolean;
  google_calendar_connected?: boolean;
};

export type GoogleCalendarStatus = {
  configured: boolean;
  connected: boolean;
  redirect_uri?: string;
};

export function getGoogleConnectUrl(): string {
  const base = import.meta.env.VITE_API_URL ?? "";
  return `${base}/api/oauth/google/start`;
}

export async function fetchGoogleCalendarStatus(): Promise<GoogleCalendarStatus> {
  const res = await fetchWithTimeout(`${API_BASE}/api/oauth/google/status`);
  if (!res.ok) throw new Error("Error al consultar Google Calendar");
  return res.json();
}

export async function disconnectGoogleCalendar(): Promise<void> {
  const res = await fetchWithTimeout(`${API_BASE}/api/oauth/google/disconnect`, {
    method: "POST",
  });
  if (!res.ok) throw new Error("No se pudo desconectar");
}

export type PropertySummary = {
  id: number;
  code: string;
  title: string;
  operation: string;
  neighborhood: string;
  city: string;
  price: number;
  currency: string;
  bedrooms: number;
  area_m2: number;
  summary: string;
};

export type Reservation = {
  id: number;
  customer_name: string;
  party_size: number;
  starts_at: string;
  status: string;
  wa_id: string;
  notes: string | null;
  created_at: string;
  property_id?: number | null;
  property_code?: string | null;
  property_title?: string | null;
};

export type UploadResult = {
  status: string;
  tenant_id: string;
  document_id: string;
  filename: string;
  chunks: number;
  characters: number;
};

export async function fetchRestaurantInfo(): Promise<RestaurantInfo> {
  const res = await fetchWithTimeout(`${API_BASE}/api/restaurant/info`);
  if (!res.ok) {
    throw new Error(`Error del servidor (${res.status})`);
  }
  return res.json();
}

export async function fetchKnowledge(apiKey: string | null): Promise<RestaurantInfo> {
  const res = await fetchWithTimeout(`${API_BASE}/api/restaurant/knowledge`, {
    headers: headers(apiKey),
  });
  if (res.status === 401) {
    throw new Error("Clave de acceso incorrecta");
  }
  if (!res.ok) {
    throw new Error("Error al cargar el conocimiento");
  }
  const data = await res.json();
  return {
    restaurant_name: "",
    tenant_id: data.tenant_id,
    auth_required: true,
    chunks: data.chunks,
    documents: data.documents,
  };
}

export async function fetchProperties(
  apiKey: string | null,
  offset = 0,
  limit = 15,
): Promise<{ total_available: number; properties: PropertySummary[] }> {
  const res = await fetchWithTimeout(
    `${API_BASE}/api/realestate/properties?limit=${limit}&offset=${offset}`,
    { headers: headers(apiKey) },
  );
  if (res.status === 401) throw new Error("Clave de acceso incorrecta");
  if (!res.ok) throw new Error("Error al cargar propiedades");
  return res.json();
}

export async function fetchReservations(
  apiKey: string | null,
  options: { day?: string; upcomingDays?: number } = {},
): Promise<{ date: string; mode?: string; reservations: Reservation[] }> {
  const params = new URLSearchParams();
  if (options.day) {
    params.set("day", options.day);
  } else {
    params.set("upcoming_days", String(options.upcomingDays ?? 30));
  }
  const res = await fetchWithTimeout(
    `${API_BASE}/api/restaurant/reservations?${params}`,
    { headers: headers(apiKey) },
  );
  if (res.status === 401) throw new Error("Clave de acceso incorrecta");
  if (!res.ok) throw new Error("Error al cargar reservas");
  return res.json();
}

export async function cancelReservation(
  apiKey: string | null,
  id: number,
): Promise<void> {
  const res = await fetchWithTimeout(
    `${API_BASE}/api/restaurant/reservations/${id}`,
    { method: "DELETE", headers: headers(apiKey) },
  );
  if (res.status === 401) throw new Error("Clave de acceso incorrecta");
  if (!res.ok) throw new Error("No se pudo cancelar");
}

export async function uploadDocument(
  file: File,
  apiKey: string | null,
  onProgress?: (pct: number) => void,
): Promise<UploadResult> {
  const form = new FormData();
  form.append("file", file);

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE}/api/restaurant/documents`);
    xhr.timeout = 120_000;

    if (apiKey) {
      xhr.setRequestHeader("X-API-Key", apiKey);
    }

    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable && onProgress) {
        onProgress(Math.round((e.loaded / e.total) * 100));
      }
    };

    xhr.onload = () => {
      let data: unknown;
      try {
        data = JSON.parse(xhr.responseText);
      } catch {
        reject(new Error("Respuesta inválida del servidor"));
        return;
      }
      if (xhr.status === 401) {
        reject(new Error("Clave de acceso incorrecta"));
        return;
      }
      if (xhr.status >= 400) {
        const detail =
          typeof data === "object" && data && "detail" in data
            ? String((data as { detail: unknown }).detail)
            : "Error al subir el archivo";
        reject(new Error(detail));
        return;
      }
      resolve(data as UploadResult);
    };

    xhr.onerror = () =>
      reject(
        new Error(
          "No se pudo subir el archivo. ¿El backend está corriendo en el puerto 8000?",
        ),
      );
    xhr.ontimeout = () => reject(new Error("La subida tardó demasiado (timeout)"));
    xhr.send(form);
  });
}
