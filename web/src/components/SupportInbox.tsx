import { useEffect, useState, FormEvent } from "react";

const API = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";
type Conversation = { user_id: string; last_message_at: string; message_count: number };
type SupportMessage = { id: string; sender_user_id: string; body: string; created_at: string };

export function SupportInbox({ token }: { token: string }) {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [selected, setSelected] = useState("");
  const [messages, setMessages] = useState<SupportMessage[]>([]);
  const [reply, setReply] = useState("");
  const [error, setError] = useState("");

  async function loadConversations() {
    const response = await fetch(`${API}/api/v1/support/conversations`, { headers: { Authorization: `Bearer ${token}` } });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail ?? "Impossible de charger les conversations.");
    setConversations(data);
  }

  async function loadMessages(userId: string) {
    const response = await fetch(`${API}/api/v1/support/messages?conversation_user_id=${encodeURIComponent(userId)}`, { headers: { Authorization: `Bearer ${token}` } });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail ?? "Conversation inaccessible.");
    setMessages(data);
  }

  useEffect(() => {
    void loadConversations().catch((cause: unknown) => setError(cause instanceof Error ? cause.message : "Erreur."));
  }, [token]);

  useEffect(() => {
    if (selected) void loadMessages(selected).catch((cause: unknown) => setError(cause instanceof Error ? cause.message : "Erreur."));
  }, [selected, token]);

  async function sendReply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || !reply.trim()) return;
    try {
      const response = await fetch(`${API}/api/v1/support/messages`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
        body: JSON.stringify({ conversation_user_id: selected, body: reply }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "Réponse non envoyée.");
      setReply("");
      await loadMessages(selected);
      await loadConversations();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Erreur réseau.");
    }
  }

  return <section className="moderation-queue">
    <header><p className="eyebrow">ÉQUIPE AGORA</p><h1>Assistance</h1><p>Réponds aux comptes en attente de vérification ou aux demandes d'aide.</p></header>
    {error && <p className="form-error" role="alert">{error}</p>}
    <div className="support-inbox">
      <aside className="support-conversations">{conversations.map((conversation) =>
        <button type="button" className={selected === conversation.user_id ? "selected" : ""} key={conversation.user_id} onClick={() => setSelected(conversation.user_id)}>
          <strong>{conversation.user_id.slice(0, 8)}</strong><small>{conversation.message_count} message(s)</small>
        </button>
      )}</aside>
      <section className="support-thread">
        {selected ? <>
          <div className="support-thread-messages">{messages.map((message) => <article key={message.id}>
            <small>{message.sender_user_id === selected ? "Membre" : "Équipe AGORA"} · {new Date(message.created_at).toLocaleString("fr-FR")}</small>
            <p>{message.body}</p>
          </article>)}</div>
          <form onSubmit={sendReply}><textarea value={reply} onChange={(event) => setReply(event.target.value)} placeholder="Répondre…" required maxLength={4000}/><button type="submit">Envoyer</button></form>
        </> : <p>Sélectionne une conversation.</p>}
      </section>
    </div>
  </section>;
}
