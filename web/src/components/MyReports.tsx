import { useEffect, useState } from "react";

const API = import.meta.env.VITE_API_URL ?? window.location.origin;

type Report = {
  id: string;
  message_id: string;
  reason: string;
  description: string;
  status: string;
  created_at: string;
};

const statusLabels: Record<string, string> = {
  received: "Reçu",
  reviewing: "En cours d’examen",
  action_taken: "Action effectuée",
  dismissed: "Classé sans suite",
};

export function MyReports({ token }: { token: string }) {
  const [reports, setReports] = useState<Report[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function load() {
    setLoading(true);
    setError("");
    try {
      const response = await fetch(`${API}/api/v1/reports/mine`, {
        headers: { Authorization: `Bearer ${token}` },
        cache: "no-store",
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "Impossible de charger tes signalements.");
      setReports(Array.isArray(data) ? data : []);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Erreur réseau.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void load(); }, [token]);

  return (
    <section className="staff-page">
      <header className="staff-hero">
        <div>
          <p className="eyebrow">ESPACE PERSONNEL</p>
          <h1>Mes signalements</h1>
          <p>Consulte l’avancement des signalements que tu as envoyés à l’équipe AGORA.</p>
        </div>
      </header>
      <div className="staff-card">
        <div className="staff-card-head">
          <div><h2>Historique</h2><p>Seuls tes propres signalements sont visibles ici.</p></div>
          <button type="button" onClick={() => void load()} disabled={loading}>Actualiser</button>
        </div>
        {error && <p className="form-error" role="alert">{error}</p>}
        {loading && <p>Chargement…</p>}
        {!loading && reports.length === 0 && <p>Tu n’as encore envoyé aucun signalement.</p>}
        {reports.map(report => (
          <article className="staff-user" key={report.id}>
            <div>
              <strong>{report.reason.replaceAll("_", " ")}</strong>
              <p>{report.description || "Aucune précision ajoutée."}</p>
              <span>Envoyé le {new Date(report.created_at).toLocaleString("fr-FR")}</span>
            </div>
            <span className={`staff-role report-status report-status-${report.status}`}>
              {statusLabels[report.status] ?? "Statut actualisé"}
            </span>
          </article>
        ))}
      </div>
    </section>
  );
}
