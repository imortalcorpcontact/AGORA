import { useEffect, useState } from "react";

const API = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";
type PendingUser = { id: string; email: string; username: string; handle: string; account_type: string; created_at: string; email_verified: boolean };

export function VerificationQueue({ token }: { token: string }) {
  const [users, setUsers] = useState<PendingUser[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  async function load() {
    const response = await fetch(`${API}/api/v1/admin/users/pending`, { headers: { Authorization: `Bearer ${token}` } });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail ?? "Impossible de charger les comptes.");
    setUsers(data);
  }

  useEffect(() => {
    void load().catch((cause: unknown) => setError(cause instanceof Error ? cause.message : "Erreur."));
  }, [token]);

  async function decide(userId: string, status: "verified" | "rejected") {
    setBusy(userId);
    setError("");
    try {
      const response = await fetch(`${API}/api/v1/auth/verification/${userId}?status=${status}`, {
        method: "POST", headers: { Authorization: `Bearer ${token}` },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "Décision refusée.");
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
        <div><strong>{item.username} · @{item.handle}</strong><p>{item.email}</p><small>{item.email_verified ? "E-mail vérifié" : "E-mail non vérifié"} · {item.account_type === "teacher" ? "Professeur" : "Élève / étudiant"} · {new Date(item.created_at).toLocaleString("fr-FR")}</small></div>
        <div><button disabled={busy === item.id || !item.email_verified} onClick={() => void decide(item.id, "verified")}>Valider</button><button className="reject" disabled={busy === item.id} onClick={() => void decide(item.id, "rejected")}>Refuser</button></div>
      </article>)}
    </div>
  </section>;
}
