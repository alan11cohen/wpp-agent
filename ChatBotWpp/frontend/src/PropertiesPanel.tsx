import { useCallback, useEffect, useState } from "react";
import { fetchProperties, type PropertySummary } from "./api";
import styles from "./App.module.css";

type Props = {
  apiKey: string | null;
  totalAvailable?: number;
};

export default function PropertiesPanel({ apiKey, totalAvailable }: Props) {
  const [list, setList] = useState<PropertySummary[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [offset, setOffset] = useState(0);
  const [total, setTotal] = useState(totalAvailable ?? 0);
  const limit = 15;

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchProperties(apiKey, offset, limit);
      setList(data.properties);
      setTotal(data.total_available);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Error");
    } finally {
      setLoading(false);
    }
  }, [apiKey, offset]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <section className={`${styles.card} ${styles.fullWidth}`}>
      <h2>Catálogo ({total} propiedades)</h2>
      <p className={styles.cardDesc}>
        Los clientes preguntan por WhatsApp y el bot recomienda desde este catálogo.
        Ej: &quot;Busco 2 dorm en Pocitos hasta 180000&quot; · &quot;info PROP-042&quot; ·
        &quot;visitar PROP-042&quot;
      </p>

      {error && <p className={styles.error}>{error}</p>}

      {list.length === 0 && !loading ? (
        <p className={styles.muted}>
          No hay propiedades. Ejecutá:{" "}
          <code>python scripts/seed_properties.py</code>
        </p>
      ) : (
        <ul className={styles.propertyList}>
          {list.map((p) => (
            <li key={p.id}>
              <strong>{p.code}</strong> — {p.title}
              <br />
              <span className={styles.muted}>
                {p.operation} · {p.neighborhood} · {p.currency} {p.price.toLocaleString()} ·{" "}
                {p.bedrooms === 0 ? "mono" : `${p.bedrooms} dorm`} · {p.area_m2} m²
              </span>
              <br />
              <span className={styles.visitHint}>
                WhatsApp: <strong>visitar {p.code}</strong>
              </span>
            </li>
          ))}
        </ul>
      )}

      <div className={styles.reservationToolbar}>
        <button
          type="button"
          className={styles.ghostBtn}
          disabled={offset === 0 || loading}
          onClick={() => setOffset(Math.max(0, offset - limit))}
        >
          Anterior
        </button>
        <span className={styles.muted}>
          {offset + 1}–{Math.min(offset + limit, total)} de {total}
        </span>
        <button
          type="button"
          className={styles.ghostBtn}
          disabled={offset + limit >= total || loading}
          onClick={() => setOffset(offset + limit)}
        >
          Siguiente
        </button>
        <button type="button" className={styles.ghostBtn} onClick={load} disabled={loading}>
          Actualizar
        </button>
      </div>
    </section>
  );
}
