import { useEffect, useState } from "react";

const API = import.meta.env.VITE_API_URL ?? window.location.origin;
type PendingUser = { id: string; email: string; username: string; handle: string; account_type: string; requested_role?: string | null; created_at: string; email_verified: boolean; school_card_uploaded: boolean; selected_establishment?: string; verification_status?: string };

export function VerificationQueue({ token }: { token: string }) {
  const [users, setUsers] = useState<PendingUser[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [preview, setPreview] = useState<{userId:string;url:string;name:string}|null>(null);
  const [previewBusy, setPreviewBusy] = useState("");

  async function load() {
    const response = await fetch(`${API}/api/v1/admin/users/pending`, { headers: { Authorization: `Bearer ${token}` } });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail ?? "Impossible de charger les comptes.");
    setUsers(Array.isArray(data) ? data.filter((item: PendingUser) => !item.verification_status || item.verification_status === "pending") : []);
  }

  useEffect(() => {
    void load().catch((cause: unknown) => setError(cause instanceof Error ? cause.message : "Erreur."));
  }, [token]);

  useEffect(() => () => {
    if (preview) URL.revokeObjectURL(preview.url);
  }, [preview?.url]);

  async function previewSchoolCard(user: PendingUser) {
    setPreviewBusy(user.id);
    setError("");
    if (preview) URL.revokeObjectURL(preview.url);
    setPreview(null);
    try {
      const response = await fetch(`${API}/api/v1/admin/users/${user.id}/school-card`, {
        headers: { Authorization: `Bearer ${token}` },
        cache: "no-store",
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail ?? "Impossible d'afficher la carte scolaire.");
      }
      const blob = await response.blob();
      if (!blob.type.startsWith("image/")) throw new Error("Le fichier reçu n'est pas une image.");
      setPreview({ userId: user.id, url: URL.createObjectURL(blob), name: `Carte scolaire de ${user.username}` });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Erreur réseau.");
    } finally {
      setPreviewBusy("");
    }
  }

  async function decide(userId: string, status: "verified" | "rejected") {
    setBusy(userId);
    setError("");
    try {
      const response = await fetch(`${API}/api/v1/auth/verification/${userId}?status=${status}`, {
        method: "POST", headers: { Authorization: `Bearer ${token}` },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "Décision refusée.");
      setUsers(current => current.filter(item => item.id !== userId));
      await load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Erreur réseau.");
    } finally {
      setBusy("");
    }
  }

  return <section className="moderation-queue">
    <header><p className="eyebrow">ADMINISTRATION AGORA</p><h1>Vérification des comptes</h1><p>Vérifie les informations selon la procédure AGORA avant d'autoriser l'accès à la communauté.</p></header>
    {error && <p className="form-error" role="alert">{error}</p>}
    <div className="verification-list">
      {users.length === 0 && <p>Aucun compte en attente.</p>}
      {users.map((item) => <article key={item.id}>
        <div>
          <strong>{item.username} · @{item.handle}</strong>
          <p>{item.email}</p>
          <small>{item.email_verified ? "E-mail vérifié" : "E-mail non vérifié"} · {item.account_type === "teacher" ? "Personnel scolaire / parent" : "Élève / étudiant"} · {new Date(item.created_at).toLocaleString("fr-FR")}</small>
          {item.account_type === "teacher" ? <p><small>Fonction demandée : {item.requested_role === "teacher" ? "Professeur" : item.requested_role === "cpe" ? "CPE" : item.requested_role === "school_admin" ? "Direction" : item.requested_role === "school_staff" ? "Personnel scolaire" : item.requested_role === "parent" ? "Parent" : "Non précisée"}</small></p> : <p><small>{item.school_card_uploaded ? "Carte scolaire reçue" : "Carte scolaire manquante"}{item.selected_establishment ? ` · Établissement déclaré : ${item.selected_establishment}` : " · Aucun établissement sélectionné"}</small></p>}
        </div>
        <div>
          <button type="button" disabled={item.account_type !== "student" || !item.school_card_uploaded || previewBusy === item.id} onClick={() => void previewSchoolCard(item)}>{previewBusy === item.id ? "Chargement…" : "Voir la carte"}</button>
          <button disabled={busy === item.id || !item.email_verified || (item.account_type === "student" && !item.school_card_uploaded)} onClick={() => void decide(item.id, "verified")}>Valider</button>
          <button className="reject" disabled={busy === item.id} onClick={() => void decide(item.id, "rejected")}>Refuser</button>
        </div>
      </article>)}
    </div>
    {preview && <div className="verification-image-overlay" role="dialog" aria-modal="true" aria-label={preview.name}>
      <div className="verification-image-dialog"><header><strong>{preview.name}</strong><button type="button" onClick={() => { URL.revokeObjectURL(preview.url); setPreview(null); }}>Fermer</button></header>
        <img src={preview.url} alt={preview.name} />
      </div>
    </div>}
  </section>;
}
