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
  const [filter, setFilter] = useState<"all" | "open" | "closed">("all");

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

  const isClosed = (status: string) => status === "action_taken" || status === "dismissed";
  const visibleReports = reports.filter(report =>
    filter === "all" || (filter === "closed" ? isClosed(report.status) : !isClosed(report.status)),
  );

  function exportReports() {
    if (!reports.length) return;
    const columns = ["Date", "Motif", "Description", "Statut"];
    const rows = reports.map(report => [
      new Date(report.created_at).toLocaleString("fr-FR"),
      report.reason.replaceAll("_", " "),
      report.description,
      statusLabels[report.status] ?? report.status,
    ]);
    const csv = [columns, ...rows].map(row =>
      row.map(value => `"${String(value).replaceAll('"', '""')}"`).join(";"),
    ).join("\\r\\n");
    const url = URL.createObjectURL(new Blob(["\\uFEFF", csv], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "agora-mes-signalements.csv";
    link.click();
    URL.revokeObjectURL(url);
  }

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
          <div className="staff-card-actions">
            <button type="button" onClick={exportReports} disabled={!reports.length}>Exporter CSV</button>
            <button type="button" onClick={() => void load()} disabled={loading}>Actualiser</button>
          </div>
        </div>
        {error && <p className="form-error" role="alert">{error}</p>}
        {loading && <p>Chargement…</p>}
        {!loading && reports.length === 0 && <p>Tu n’as encore envoyé aucun signalement.</p>}
        {reports.length > 0 && <div className="moderation-filters" aria-label="Filtrer mes signalements">
          <button type="button" className={filter === "all" ? "active" : ""} onClick={() => setFilter("all")}>Tous ({reports.length})</button>
          <button type="button" className={filter === "open" ? "active" : ""} onClick={() => setFilter("open")}>En cours ({reports.filter(report => !isClosed(report.status)).length})</button>
          <button type="button" className={filter === "closed" ? "active" : ""} onClick={() => setFilter("closed")}>Terminés ({reports.filter(report => isClosed(report.status)).length})</button>
        </div>}
        {!loading && reports.length > 0 && visibleReports.length === 0 && <p>Aucun signalement dans cette catégorie.</p>}
        {visibleReports.map(report => (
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
