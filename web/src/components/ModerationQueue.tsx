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

type ModerationNotification = { id: string; report_id: string; read: boolean; created_at: string };
type Props = { token: string };
const API = import.meta.env.VITE_API_URL ?? window.location.origin;

export function ModerationQueue({ token }: Props) {
  const [reports, setReports] = useState<Report[]>([]);
  const [notifications, setNotifications] = useState<ModerationNotification[]>([]);
  const [selected, setSelected] = useState<Report | null>(null);
  const [evidenceUrl, setEvidenceUrl] = useState("");
  const [decision, setDecision] = useState("dismiss");
  const [reason, setReason] = useState("");
  const [duration, setDuration] = useState("24");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading,setLoading]=useState(true);
  const [query,setQuery]=useState("");
  const [filter,setFilter]=useState<"all"|"open"|"closed">("open");

  async function load(silent=false) {
    if(!silent)setLoading(true);
    try {
      const [response, notificationResponse] = await Promise.all([
        fetch(`${API}/api/v1/moderation/reports`, { headers: { Authorization: `Bearer ${token}` }, cache:"no-store" }),
        fetch(`${API}/api/v1/moderation/notifications`, { headers: { Authorization: `Bearer ${token}` }, cache:"no-store" }),
      ]);
      if (!response.ok) throw new Error("Accès à la modération refusé ou indisponible.");
      if (!notificationResponse.ok) throw new Error("Impossible de charger les alertes de modération.");
      setReports(await response.json());
      setNotifications(await notificationResponse.json());
    } finally { if(!silent)setLoading(false); }
  }

  useEffect(() => {
    void load().catch((cause: unknown) => {
      setError(cause instanceof Error ? cause.message : "Erreur de chargement.");
      setLoading(false);
    });
  }, [token]);

  useEffect(()=>{
    const refresh=()=>{if(document.visibilityState==="visible")void load(true).catch(()=>{});};
    const timer=window.setInterval(refresh,20000);
    document.addEventListener("visibilitychange",refresh);
    return()=>{window.clearInterval(timer);document.removeEventListener("visibilitychange",refresh);};
  },[token]);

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

  async function markAllNotificationsRead() {
    const unread = notifications.filter(item => !item.read).length;
    if (!unread) return;
    setBusy(true);
    setError("");
    try {
      const response = await fetch(`${API}/api/v1/moderation/notifications/read-all`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result.detail ?? "Impossible de marquer les alertes comme lues.");
      setNotifications(current => current.map(item => ({ ...item, read: true })));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Erreur réseau.");
    } finally {
      setBusy(false);
    }
  }

  async function markNotificationRead(notification: ModerationNotification) {
    if (!notification.read) {
      const response = await fetch(
        `${API}/api/v1/moderation/notifications/${notification.id}/read`,
        { method: "POST", headers: { Authorization: `Bearer ${token}` } },
      );
      if (!response.ok) throw new Error("Impossible de marquer cette alerte comme lue.");
      setNotifications(current => current.map(item =>
        item.id === notification.id ? { ...item, read: true } : item,
      ));
    }
    const report = reports.find(item => item.id === notification.report_id);
    if (report) await openReport(report);
    else setError("Le signalement lié à cette alerte n’est plus disponible.");
  }

  async function takeForReview(report: Report) {
    setBusy(true);
    setError("");
    try {
      const response = await fetch(`${API}/api/v1/moderation/reports/${report.id}/review`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result.detail ?? "Impossible de prendre ce dossier en charge.");
      await load();
      setSelected(current => current?.id === report.id ? { ...current, status: "reviewing" } : current);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Erreur réseau.");
    } finally {
      setBusy(false);
    }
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

  const isClosed=(status:string)=>["resolved","closed","dismissed","processed"].includes(status.toLowerCase());
  const openCount=reports.filter(report=>!isClosed(report.status)).length;
  const closedCount=reports.length-openCount;
  const visibleReports=reports.filter(report=>{
    const matchesStatus=filter==="all"||(filter==="open"?!isClosed(report.status):isClosed(report.status));
    const needle=query.trim().toLocaleLowerCase("fr");
    const matchesQuery=!needle||[report.reason,report.description,report.message_id,report.status].some(value=>value.toLocaleLowerCase("fr").includes(needle));
    return matchesStatus&&matchesQuery;
  });

  return (
    <section className="moderation-queue">
      <header>
        <div className="moderation-header-actions"><button type="button" onClick={()=>void load(true).catch(cause=>setError(cause instanceof Error?cause.message:"Actualisation impossible."))} disabled={loading}>↻ Actualiser</button></div>
        <p className="eyebrow">ÉQUIPE AGORA</p>
        <h1>Signalements</h1>
        <p>Les dossiers sont confidentiels. Examine le contexte avant de prendre une décision.</p>
      </header>
      {error && <p className="form-error" role="alert">{error}</p>}
      <section className="staff-card moderation-alerts" aria-label="Alertes récentes">
        <div className="staff-card-head"><div><h2>Alertes de l’équipe</h2><p>Les nouveaux signalements qui te sont attribués apparaissent ici.</p></div><div><span>{notifications.filter(item => !item.read).length} non lue(s)</span><button type="button" disabled={busy || notifications.every(item => item.read)} onClick={() => void markAllNotificationsRead()}>Tout marquer comme lu</button></div></div>
        {notifications.length === 0 && <p>Aucune alerte pour le moment.</p>}
        {notifications.slice(0, 8).map(notification => (
          <button type="button" className="report-row" key={notification.id} onClick={() => void markNotificationRead(notification).catch(cause => setError(cause instanceof Error ? cause.message : "Erreur réseau."))}>
            <strong>{notification.read ? "Signalement consulté" : "Nouveau signalement"}</strong>
            <small>{new Date(notification.created_at).toLocaleString("fr-FR")}</small>
            <small>Dossier : {notification.report_id.slice(0, 8)}</small>
          </button>
        ))}
      </section>
      <section className="moderation-overview" aria-label="Résumé des signalements">
        <article><span>À TRAITER</span><strong>{openCount}</strong><small>Dossiers en attente</small></article>
        <article><span>TRAITÉS</span><strong>{closedCount}</strong><small>Dossiers clôturés</small></article>
        <article><span>TOTAL</span><strong>{reports.length}</strong><small>Signalements reçus</small></article>
      </section>
      <div className="moderation-controls">
        <label className="moderation-search"><span>⌕</span><input value={query} onChange={event=>setQuery(event.target.value)} placeholder="Rechercher un signalement…" aria-label="Rechercher un signalement"/></label>
        <div className="moderation-filters" aria-label="Filtrer les signalements">
          <button type="button" className={filter==="open"?"active":""} onClick={()=>setFilter("open")}>À traiter <b>{openCount}</b></button>
          <button type="button" className={filter==="closed"?"active":""} onClick={()=>setFilter("closed")}>Traités <b>{closedCount}</b></button>
          <button type="button" className={filter==="all"?"active":""} onClick={()=>setFilter("all")}>Tous <b>{reports.length}</b></button>
        </div>
      </div>
      <div className="moderation-layout">
        <div className="report-list">
          {loading&&<p className="moderation-empty">Chargement des dossiers…</p>}
          {!loading&&visibleReports.length===0&&<div className="moderation-empty"><span>⌕</span><strong>{query?"Aucun résultat":"Aucun dossier dans cette vue"}</strong><p>{query?"Essaie un autre terme de recherche.":"Les nouveaux signalements apparaîtront ici."}</p></div>}
          {visibleReports.map((report) => (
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
            <p><strong>État :</strong> {selected.status === "received" ? "À traiter" : selected.status === "reviewing" ? "En cours d’examen" : selected.status}</p>
            {selected.status === "received" && <button type="button" disabled={busy} onClick={() => void takeForReview(selected)}>{busy ? "Prise en charge…" : "Prendre en charge"}</button>}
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
