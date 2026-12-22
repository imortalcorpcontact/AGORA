import { FormEvent, useState } from "react";

type Props = {
  messageId: string;
  token: string;
  onClose: () => void;
  onSubmitted: () => void;
};

const API = import.meta.env.VITE_API_URL ?? window.location.origin;

export function ReportMessageDialog({ messageId, token, onClose, onSubmitted }: Props) {
  const [reason, setReason] = useState("harassment");
  const [description, setDescription] = useState("");
  const [screenshot, setScreenshot] = useState<File | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    if (!screenshot) {
      setError("Ajoute une capture d'écran pour envoyer le signalement.");
      return;
    }
    if (screenshot.size > 5 * 1024 * 1024) {
      setError("La capture doit faire 5 Mo maximum.");
      return;
    }

    const body = new FormData();
    body.set("message_id", messageId);
    body.set("reason", reason);
    body.set("description", description);
    body.set("screenshot", screenshot);
    setBusy(true);
    try {
      const response = await fetch(`${API}/api/v1/reports`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body,
      });
      const responseText = await response.text();
      let result: { detail?: string; message?: string } = {};
      try { result = responseText ? JSON.parse(responseText) as { detail?: string; message?: string } : {}; }
      catch { result = {}; }
      if (!response.ok) throw new Error(result.detail ?? (responseText.startsWith("Internal Server Error")
        ? "Le serveur a rencontré une erreur pendant l’envoi. Réessaie dans un instant ; si le problème persiste, contacte l’assistance."
        : `Impossible d'envoyer le signalement (HTTP ${response.status}).`));
      onSubmitted();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Erreur réseau.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="dialog-backdrop" role="presentation">
      <section className="report-dialog" role="dialog" aria-modal="true" aria-labelledby="report-title">
        <button type="button" className="dialog-close" onClick={onClose} aria-label="Fermer">×</button>
        <p className="eyebrow">SÉCURITÉ DE LA COMMUNAUTÉ</p>
        <h2 id="report-title">Signaler ce message</h2>
        <p>Le signalement sera transmis à l'équipe de modération. Il ne déclenche pas automatiquement une sanction.</p>
        <form onSubmit={submit}>
          <label htmlFor="report-reason">Motif</label>
          <select id="report-reason" value={reason} onChange={(event) => setReason(event.target.value)}>
            <option value="harassment">Harcèlement</option>
            <option value="insults">Insultes</option>
            <option value="threat">Menace</option>
            <option value="inappropriate_content">Contenu inapproprié</option>
            <option value="spam">Spam</option>
            <option value="discrimination">Discrimination</option>
            <option value="other">Autre</option>
          </select>
          <label htmlFor="report-screenshot">Capture d'écran (obligatoire)</label>
          <input
            id="report-screenshot"
            type="file"
            accept="image/png,image/jpeg,image/webp"
            required
            onChange={(event) => setScreenshot(event.target.files?.[0] ?? null)}
          />
          <small>PNG, JPEG ou WebP · 5 Mo maximum. Masque les informations personnelles inutiles.</small>
          <label htmlFor="report-description">Précisions (facultatif)</label>
          <textarea
            id="report-description"
            value={description}
            maxLength={2000}
            rows={4}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="Explique brièvement ce qui pose problème…"
          />
          {error && <p className="form-error" role="alert">{error}</p>}
          <div className="dialog-actions">
            <button type="button" onClick={onClose} disabled={busy}>Annuler</button>
            <button type="submit" disabled={busy || !screenshot}>{busy ? "Envoi…" : "Envoyer le signalement"}</button>
          </div>
        </form>
      </section>
    </div>
  );
}
