import { useCallback, useEffect, useState } from "react";
import {
  clearStoredApiKey,
  fetchKnowledge,
  fetchRestaurantInfo,
  getStoredApiKey,
  setStoredApiKey,
  uploadDocument,
  type RestaurantInfo,
  type UploadResult,
} from "./api";
import ReservationsPanel from "./ReservationsPanel";
import PropertiesPanel from "./PropertiesPanel";
import GoogleCalendarPanel from "./GoogleCalendarPanel";
import styles from "./App.module.css";

export default function App() {
  const [apiKey, setApiKey] = useState<string | null>(() => getStoredApiKey());
  const [info, setInfo] = useState<RestaurantInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [loginKey, setLoginKey] = useState("");
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadSuccess, setUploadSuccess] = useState<UploadResult | null>(null);
  const [dragOver, setDragOver] = useState(false);

  const loadData = useCallback(async (key: string | null) => {
    setError(null);
    try {
      const publicInfo = await fetchRestaurantInfo();
      if (publicInfo.auth_required && key) {
        const full = await fetchKnowledge(key);
        setInfo({
          ...publicInfo,
          chunks: full.chunks,
          documents: full.documents,
        });
      } else if (!publicInfo.auth_required) {
        const full = await fetchKnowledge(null);
        setInfo({
          ...publicInfo,
          chunks: full.chunks,
          documents: full.documents,
        });
      } else {
        setInfo(publicInfo);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Error desconocido");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData(apiKey);
  }, [apiKey, loadData]);

  const handleLogin = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = loginKey.trim();
    if (!trimmed) return;
    setStoredApiKey(trimmed);
    setApiKey(trimmed);
    setLoading(true);
  };

  const handleLogout = () => {
    clearStoredApiKey();
    setApiKey(null);
    setLoginKey("");
    setLoading(true);
    loadData(null);
  };

  const handleFile = async (file: File) => {
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setError("Solo se aceptan archivos PDF");
      return;
    }
    setUploading(true);
    setUploadProgress(0);
    setUploadSuccess(null);
    setError(null);
    try {
      const result = await uploadDocument(file, apiKey, setUploadProgress);
      setUploadSuccess(result);
      await loadData(apiKey);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Error al subir");
    } finally {
      setUploading(false);
      setUploadProgress(0);
    }
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  };

  const needsLogin = info?.auth_required && !apiKey;

  if (loading && !info && !error) {
    return (
      <div className={styles.page}>
        <p className={styles.muted}>Cargando panel…</p>
      </div>
    );
  }

  if (!loading && !info && error) {
    return (
      <div className={styles.page}>
        <div className={styles.loginCard}>
          <h1>No se pudo conectar</h1>
          <p className={styles.error}>{error}</p>
          <p className={styles.muted}>
            En otra terminal ejecutá:
            <br />
            <code>uvicorn app.main:app --reload --port 8000</code>
          </p>
          <button
            type="button"
            className={styles.primaryBtn}
            onClick={() => {
              setLoading(true);
              setError(null);
              loadData(apiKey);
            }}
          >
            Reintentar
          </button>
        </div>
      </div>
    );
  }

  if (needsLogin) {
    return (
      <div className={styles.page}>
        <div className={styles.loginCard}>
          <span className={styles.badge}>Panel del dueño</span>
          <h1>{info?.restaurant_name ?? "Tu restaurante"}</h1>
          <p className={styles.muted}>
            Ingresá la clave de administración para subir el menú y gestionar
            el asistente de WhatsApp.
          </p>
          <form onSubmit={handleLogin} className={styles.loginForm}>
            <label htmlFor="api-key">Clave de acceso</label>
            <input
              id="api-key"
              type="password"
              value={loginKey}
              onChange={(e) => setLoginKey(e.target.value)}
              placeholder="La misma que ADMIN_API_KEY en el servidor"
              autoComplete="current-password"
            />
            {error && <p className={styles.error}>{error}</p>}
            <button type="submit" className={styles.primaryBtn}>
              Entrar al panel
            </button>
          </form>
        </div>
      </div>
    );
  }

  const isRealEstate = info?.business_vertical === "real_estate";
  const displayName = info?.business_name ?? info?.restaurant_name ?? "Negocio";

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <div>
          <span className={styles.badge}>
            {isRealEstate ? "WhatsApp + inmobiliaria" : "WhatsApp + menú IA"}
          </span>
          <h1>{displayName}</h1>
          <p className={styles.muted}>
            {isRealEstate
              ? `${info?.properties_available ?? 0} propiedades en catálogo. Recomendaciones y visitas por WhatsApp.`
              : "Subí la carta en PDF. Los clientes preguntan por WhatsApp y el bot responde con esa información."}
          </p>
        </div>
        {info?.auth_required && (
          <button type="button" className={styles.ghostBtn} onClick={handleLogout}>
            Cerrar sesión
          </button>
        )}
      </header>

      {error && (
        <div className={styles.alertError} role="alert">
          {error}
          <button type="button" onClick={() => setError(null)} aria-label="Cerrar">
            ×
          </button>
        </div>
      )}

      {isRealEstate ? (
        <>
          <GoogleCalendarPanel onStatusChange={() => loadData(apiKey)} />
          <PropertiesPanel
            apiKey={apiKey}
            totalAvailable={info?.properties_available}
          />
        </>
      ) : (
        <div className={styles.grid}>
          <section className={styles.card}>
            <h2>Subir menú (PDF)</h2>
            <p className={styles.cardDesc}>
              Carta, promos, horarios o políticas. El archivo se indexa para las
              respuestas automáticas.
            </p>

            <div
              className={`${styles.dropzone} ${dragOver ? styles.dropzoneActive : ""} ${uploading ? styles.dropzoneBusy : ""}`}
              onDragOver={(e) => {
                e.preventDefault();
                setDragOver(true);
              }}
              onDragLeave={() => setDragOver(false)}
              onDrop={onDrop}
            >
              {uploading ? (
                <>
                  <p>Indexando menú…</p>
                  <div className={styles.progressBar}>
                    <div
                      className={styles.progressFill}
                      style={{ width: `${uploadProgress}%` }}
                    />
                  </div>
                  <span className={styles.muted}>{uploadProgress}%</span>
                </>
              ) : (
                <>
                  <p>Arrastrá un PDF acá o elegí un archivo</p>
                  <label className={styles.fileLabel}>
                    Seleccionar PDF
                    <input
                      type="file"
                      accept=".pdf,application/pdf"
                      hidden
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        if (f) handleFile(f);
                        e.target.value = "";
                      }}
                    />
                  </label>
                </>
              )}
            </div>

            {uploadSuccess && (
              <div className={styles.alertSuccess}>
                <strong>{uploadSuccess.filename}</strong> indexado —{" "}
                {uploadSuccess.chunks} fragmentos, {uploadSuccess.characters}{" "}
                caracteres.
              </div>
            )}
          </section>

          <section className={styles.card}>
            <h2>Base de conocimiento</h2>
            <div className={styles.stats}>
              <div className={styles.stat}>
                <span className={styles.statValue}>{info?.chunks ?? 0}</span>
                <span className={styles.statLabel}>fragmentos indexados</span>
              </div>
              <div className={styles.stat}>
                <span className={styles.statValue}>
                  {info?.documents?.length ?? 0}
                </span>
                <span className={styles.statLabel}>documentos PDF</span>
              </div>
            </div>

            {info?.documents && info.documents.length > 0 ? (
              <ul className={styles.docList}>
                {info.documents.map((doc) => (
                  <li key={doc.document_id}>
                    <span className={styles.docIcon}>PDF</span>
                    {doc.filename}
                  </li>
                ))}
              </ul>
            ) : (
              <p className={styles.muted}>
                Todavía no hay menú cargado. Subí un PDF para activar respuestas
                con contexto.
              </p>
            )}

            <button
              type="button"
              className={styles.ghostBtn}
              onClick={() => {
                setLoading(true);
                loadData(apiKey).finally(() => setLoading(false));
              }}
            >
              Actualizar estado
            </button>
          </section>
        </div>
      )}

      <ReservationsPanel apiKey={apiKey} title={isRealEstate ? "Visitas agendadas" : "Reservas del día"} />

      <section className={styles.tips}>
        <h3>Probar por WhatsApp</h3>
        <ul>
          {isRealEstate ? (
            <>
              <li>Búsqueda: &quot;Busco 2 dorm en Pocitos hasta 180000 USD&quot;</li>
              <li>Detalle: &quot;info PROP-042&quot;</li>
              <li>Visita: &quot;visitar PROP-042&quot; → fecha → hora → sí</li>
            </>
          ) : (
            <>
              <li>Menú: &quot;¿Cuánto sale la milanesa?&quot;</li>
              <li>Reserva: escribí <strong>reservar</strong> y seguí los pasos.</li>
            </>
          )}
        </ul>
      </section>
    </div>
  );
}
