import { useCallback, useEffect, useState } from "react";
import {
  disconnectGoogleCalendar,
  fetchGoogleCalendarStatus,
  getGoogleConnectUrl,
} from "./api";
import styles from "./App.module.css";

type Props = {
  onStatusChange?: () => void;
};

export default function GoogleCalendarPanel({ onStatusChange }: Props) {
  const [configured, setConfigured] = useState(false);
  const [connected, setConnected] = useState(false);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const s = await fetchGoogleCalendarStatus();
      setConfigured(s.configured);
      setConnected(s.connected);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
    const params = new URLSearchParams(window.location.search);
    const cal = params.get("calendar");
    if (cal === "connected") {
      setMessage("Google Calendar conectado correctamente.");
      params.delete("calendar");
      window.history.replaceState({}, "", `${window.location.pathname}?${params}`);
      load();
      onStatusChange?.();
    }
    if (cal === "error") {
      setMessage(`Error al conectar: ${params.get("message") || "desconocido"}`);
      params.delete("calendar");
      params.delete("message");
      window.history.replaceState({}, "", window.location.pathname);
    }
  }, [load, onStatusChange]);

  const handleDisconnect = async () => {
    await disconnectGoogleCalendar();
    setConnected(false);
    setMessage("Calendar desconectado.");
    onStatusChange?.();
  };

  if (loading) {
    return (
      <section className={`${styles.card} ${styles.fullWidth}`}>
        <p className={styles.muted}>Cargando integración Calendar…</p>
      </section>
    );
  }

  return (
    <section className={`${styles.card} ${styles.fullWidth}`}>
      <h2>Google Calendar</h2>
      <p className={styles.cardDesc}>
        Al confirmar una visita por WhatsApp, se crea un evento automático en tu
        agenda.
      </p>

      {!configured ? (
        <p className={styles.muted}>
          Configurá <code>GOOGLE_CLIENT_ID</code> y{" "}
          <code>GOOGLE_CLIENT_SECRET</code> en el <code>.env</code> del backend y
          reiniciá uvicorn. Ver README.
        </p>
      ) : connected ? (
        <>
          <p className={styles.alertSuccess}>✓ Calendar conectado</p>
          <button type="button" className={styles.ghostBtn} onClick={handleDisconnect}>
            Desconectar
          </button>
        </>
      ) : (
        <a className={styles.fileLabel} href={getGoogleConnectUrl()}>
          Conectar Google Calendar
        </a>
      )}

      {message && <p className={styles.muted}>{message}</p>}
    </section>
  );
}
