import { useEffect, useState } from "react";

type Report = {
  id: string;
  message_id: string;
  reporter_user_id: string;
  reason: string;
  description: string;
  status: string;
  created_at: string;
};

type Props = { token: string };
const API = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

export function ModerationQueue({ token }: Props) {
  const [reports, setReports] = useState<Report[]>([]);
  const [selected, setSelected] = useState<Report | null>(null);
  const [evidenceUrl, setEvidenceUrl] = useState("");
  const [decision, setDecision] = useState("dismiss");
  const [reason, setReason] = useState("");
  const [duration, setDuration] = useState("24");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function load() {
    const response = await fetch(`${API}/api/v1/moderation/reports`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!response.ok) throw new Error("Accès à la modération refusé ou indisponible.");
    setReports(await response.json());
  }

  useEffect(() => {
    void load().catch((cause: unknown) =>
      setError(cause instanceof Error ? cause.message : "Erreur de chargement."),
    );
  }, [token]);

  useEffect(() => () => {
    if (evidenceUrl) URL.revokeObjectURL(evidenceUrl);
  }, [evidenceUrl]);

  async function openReport(report: Report) {
    setSelected(report);
    setError("");
    if (evidenceUrl) URL.revokeObjectURL(evidenceUrl);
    const metadataResponse = await fetch(
      `${API}/api/v1/moderation/reports/${report.id}/evidence`,
      { headers: { Authorization: `Bearer ${token}` } },
    );
    if (!metadataResponse.ok) throw new Error("Preuve inaccessible.");
    const metadata = await metadataResponse.json();
    const imageResponse = await fetch(`${API}${metadata.download_path}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!imageResponse.ok) throw new Error("Impossible de charger la capture.");
    setEvidenceUrl(URL.createObjectURL(await imageResponse.blob()));
  }

  async function submitDecision() {
    if (!selected || reason.trim().length < 5) {
      setError("Ajoute une justification d'au moins 5 caractères.");
      return;
    }
    setBusy(true);
    setError("");
    const body = new FormData();
    body.set("decision", decision);
    body.set("reason", reason);
    if (decision === "temporary_ban" || decision === "temporary_restriction") {
      body.set("duration_hours", duration);
    }
    try {
      const response = await fetch(
        `${API}/api/v1/moderation/reports/${selected.id}/decision`,
        { method: "POST", headers: { Authorization: `Bearer ${token}` }, body },
      );
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail ?? "Décision refusée.");
      setSelected(null);
      setEvidenceUrl("");
      setReason("");
      await load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Erreur réseau.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="moderation-queue">
      <header>
        <p className="eyebrow">ÉQUIPE AGORA</p>
        <h1>Signalements</h1>
        <p>Les dossiers sont confidentiels. Examine le contexte avant de prendre une décision.</p>
      </header>
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="moderation-layout">
        <div className="report-list">
          {reports.length === 0 && <p>Aucun signalement en attente.</p>}
          {reports.map((report) => (
            <button
              type="button"
              className={selected?.id === report.id ? "report-row selected" : "report-row"}
              key={report.id}
              onClick={() => void openReport(report).catch((cause: unknown) =>
                setError(cause instanceof Error ? cause.message : "Erreur de chargement."),
              )}
            >
              <strong>{report.reason}</strong>
              <small>{report.status} · {new Date(report.created_at).toLocaleString("fr-FR")}</small>
              <small>Message : {report.message_id}</small>
            </button>
          ))}
        </div>
        {selected && (
          <article className="report-detail">
            <h2>Dossier {selected.id.slice(0, 8)}</h2>
            <p><strong>Motif :</strong> {selected.reason}</p>
            <p><strong>Précisions :</strong> {selected.description || "Aucune"}</p>
            {evidenceUrl && <img className="report-evidence" src={evidenceUrl} alt="Capture jointe au signalement" />}
            <label htmlFor="moderation-decision">Décision</label>
            <select id="moderation-decision" value={decision} onChange={(event) => setDecision(event.target.value)}>
              <option value="dismiss">Classer sans suite</option>
              <option value="warning">Avertissement</option>
              <option value="remove_message">Retirer le message</option>
              <option value="temporary_restriction">Restriction temporaire</option>
              <option value="temporary_ban">Exclusion temporaire</option>
              <option value="permanent_ban">Bannissement définitif</option>
            </select>
            {(decision === "temporary_restriction" || decision === "temporary_ban") && (
              <>
                <label htmlFor="moderation-duration">Durée (heures)</label>
                <input id="moderation-duration" type="number" min="1" max="8760" value={duration} onChange={(event) => setDuration(event.target.value)} />
              </>
            )}
            <label htmlFor="moderation-reason">Justification obligatoire</label>
            <textarea id="moderation-reason" rows={4} value={reason} onChange={(event) => setReason(event.target.value)} />
            <button type="button" disabled={busy} onClick={() => void submitDecision()}>
              {busy ? "Enregistrement…" : "Enregistrer la décision"}
            </button>
          </article>
        )}
      </div>
    </section>
  );
}
