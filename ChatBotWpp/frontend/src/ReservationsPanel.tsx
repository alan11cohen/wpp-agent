import { useCallback, useEffect, useState } from "react";
import {
  cancelReservation,
  fetchReservations,
  type Reservation,
} from "./api";
import styles from "./App.module.css";

function localToday(): string {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

type Props = {
  apiKey: string | null;
  title?: string;
};

export default function ReservationsPanel({ apiKey, title = "Reservas" }: Props) {
  const [filterDay, setFilterDay] = useState("");
  const [list, setList] = useState<Reservation[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [modeLabel, setModeLabel] = useState("Próximos 30 días");

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchReservations(
        apiKey,
        filterDay ? { day: filterDay } : { upcomingDays: 30 },
      );
      setList(data.reservations);
      setModeLabel(
        filterDay
          ? `Turnos del ${filterDay}`
          : "Próximos 30 días (desde hoy)",
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Error");
      setList([]);
    } finally {
      setLoading(false);
    }
  }, [apiKey, filterDay]);

  useEffect(() => {
    load();
  }, [load]);

  const handleCancel = async (id: number) => {
    if (!confirm(`¿Cancelar reserva #${id}?`)) return;
    try {
      await cancelReservation(apiKey, id);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Error al cancelar");
    }
  };

  const formatTime = (iso: string) => {
    try {
      const d = new Date(iso);
      return d.toLocaleString("es-AR", {
        weekday: "short",
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return iso;
    }
  };

  return (
    <section className={`${styles.card} ${styles.fullWidth}`}>
      <h2>{title}</h2>
      <p className={styles.cardDesc}>
        Se listan por <strong>fecha del turno</strong> (no por cuándo escribieron por
        WhatsApp). Por defecto ves las próximas; podés filtrar un día.
      </p>

      <div className={styles.reservationToolbar}>
        <label>
          Filtrar día del turno{" "}
          <input
            type="date"
            value={filterDay}
            onChange={(e) => setFilterDay(e.target.value)}
          />
        </label>
        <button
          type="button"
          className={styles.ghostBtn}
          onClick={() => setFilterDay("")}
          disabled={!filterDay}
        >
          Ver próximas
        </button>
        <button
          type="button"
          className={styles.ghostBtn}
          onClick={load}
          disabled={loading}
        >
          {loading ? "Cargando…" : "Actualizar"}
        </button>
      </div>

      <p className={styles.muted}>
        <small>{modeLabel}</small>
      </p>

      {error && <p className={styles.error}>{error}</p>}

      {list.length === 0 && !loading ? (
        <p className={styles.muted}>
          No hay reservas en este rango. Si confirmaste por WhatsApp para otro día,
          usá &quot;Ver próximas&quot; o elegí esa fecha (hoy en tu PC: {localToday()}
          ).
        </p>
      ) : (
        <ul className={styles.reservationList}>
          {list.map((r) => (
            <li key={r.id}>
              <div>
                <strong>#{r.id}</strong> — {r.customer_name} ({r.party_size} pers.)
                {r.property_code && (
                  <>
                    <br />
                    <span className={styles.muted}>
                      {r.property_code} — {r.property_title}
                    </span>
                  </>
                )}
                <br />
                <span className={styles.muted}>{formatTime(r.starts_at)}</span>
              </div>
              <button
                type="button"
                className={styles.cancelBtn}
                onClick={() => handleCancel(r.id)}
              >
                Cancelar
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
