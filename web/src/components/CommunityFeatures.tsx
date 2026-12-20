import { FormEvent, useEffect, useRef, useState } from "react";

const API = import.meta.env.VITE_API_URL ?? window.location.origin;
async function downloadProtectedFile(token:string,url:string,filename:string) {
  const response=await fetch(`${API}${url}`,{headers:{Authorization:`Bearer ${token}`}});
  if(!response.ok) throw new Error("Téléchargement refusé.");
  const objectUrl=URL.createObjectURL(await response.blob());
  const anchor=document.createElement("a");anchor.href=objectUrl;anchor.download=filename;anchor.click();setTimeout(()=>URL.revokeObjectURL(objectUrl),1000);
}
async function api<T>(path: string, token: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API}/api/v1${path}`, {
    ...init,
    headers: { ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      Authorization: `Bearer ${token}`, ...init?.headers },
  });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(result.detail ?? "Une erreur est survenue.");
  return result as T;
}

type Person = { id: string; username: string; handle: string };
type ChatMessage = { id: string; sender_id: string; content: string; created_at: string; attachments?: {id:string;filename:string;url:string}[] };

type ChatAttachment = {id:string;filename:string;url:string};

function useAuthenticatedImage(path:string,token:string){
  const [source,setSource]=useState("");
  useEffect(()=>{
    let active=true;let objectUrl="";
    if(!path){setSource("");return;}
    void fetch(`${API}${path}`,{headers:{Authorization:`Bearer ${token}`},cache:"no-store"})
      .then(async response=>{
        if(!response.ok)throw new Error("Image inaccessible.");
        const blob=await response.blob();
        if(!blob.type.startsWith("image/"))throw new Error("Le fichier reçu n'est pas une image.");
        objectUrl=URL.createObjectURL(blob);
        if(active)setSource(objectUrl);else URL.revokeObjectURL(objectUrl);
      })
      .catch(()=>{if(active)setSource("");});
    return ()=>{active=false;if(objectUrl)URL.revokeObjectURL(objectUrl);};
  },[path,token]);
  return source;
}
export function ChatAttachmentView({token,attachment,onError}:{token:string;attachment:ChatAttachment;onError:(message:string)=>void}) {
  const [imageUrl,setImageUrl]=useState("");
  const isImage=/\.(png|jpe?g|gif|webp|avif|bmp)$/i.test(attachment.filename);
  useEffect(()=>{
    if(!isImage)return;
    let active=true;let objectUrl="";
    void fetch(`${API}${attachment.url}`,{headers:{Authorization:`Bearer ${token}`},cache:"no-store"})
      .then(async response=>{if(!response.ok)throw new Error("Image inaccessible.");const blob=await response.blob();if(!blob.type.startsWith("image/"))throw new Error("Le fichier reçu n'est pas une image.");objectUrl=URL.createObjectURL(blob);if(active)setImageUrl(objectUrl);else URL.revokeObjectURL(objectUrl);})
      .catch(cause=>{if(active)onError(cause instanceof Error?cause.message:"Image impossible à charger.");});
    return ()=>{active=false;if(objectUrl)URL.revokeObjectURL(objectUrl);};
  },[token,attachment.id,attachment.url,isImage]);
  if(isImage)return imageUrl?<a className="chat-image-link" href={imageUrl} target="_blank" rel="noreferrer"><img className="chat-image-attachment" src={imageUrl} alt={attachment.filename} loading="lazy"/></a>:<span className="chat-image-loading">Chargement de l’image…</span>;
  return <button className="attachment-link" onClick={()=>void downloadProtectedFile(token,attachment.url,attachment.filename).catch(cause=>onError(cause instanceof Error?cause.message:"Téléchargement impossible."))}>{attachment.filename}</button>;
}


export function ProfileFriends({ token, user, mode, onOpenConversation, onCloseConversation }: { token: string; user: Person; mode: "profile" | "friends" | "messages"; onOpenConversation?: (personId:string)=>void; onCloseConversation?: () => void }) {
  const [profile, setProfile] = useState({ username: user.username, bio: "", status: "online", theme: "system", pronouns: "" });
  const [avatarUrl,setAvatarUrl]=useState("");const [bannerUrl,setBannerUrl]=useState("");const [animatedAvatarUrl,setAnimatedAvatarUrl]=useState("");const [animatedBannerUrl,setAnimatedBannerUrl]=useState("");
  const animatedAvatarSrc=useAuthenticatedImage(animatedAvatarUrl,token);
  const animatedBannerSrc=useAuthenticatedImage(animatedBannerUrl,token);
  const [friends, setFriends] = useState<Person[]>([]);
  const [conversationIds, setConversationIds] = useState<string[]>([]);
  const [requests, setRequests] = useState<{ id: string; handle: string }[]>([]);
  const [handle, setHandle] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const routeParts = window.location.pathname.split("/").filter(Boolean);
  const routeConversation = routeParts.length === 2 && routeParts[0] === mode ? decodeURIComponent(routeParts[1]) : "";
  const [selected, setSelected] = useState(routeConversation);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [dmText, setDmText] = useState("");
  const [dmFile, setDmFile] = useState<File | null>(null);

  async function refreshFriends() {
    const [f, r] = await Promise.all([api<Person[]>("/friends", token), api<typeof requests>("/friends/requests", token)]);
    setFriends(f); setRequests(r);
    const conversations = await api<{id:string;other_user_id:string}[]>("/dm", token);
    setConversationIds(conversations.map(item => item.other_user_id));
  }
  useEffect(() => {
    void Promise.all([
      api<Record<string, string>>(`/profiles/${user.handle}`, token),
      refreshFriends(),
    ]).then(([p]) => { setProfile({ username: p.username ?? user.username, bio: p.bio ?? "", status: p.status ?? "online", theme: p.theme ?? "system", pronouns: p.pronouns ?? "" }); setAvatarUrl(p.avatar_url ?? ""); setBannerUrl(p.banner_url ?? ""); setAnimatedAvatarUrl(p.animated_avatar_url ?? ""); setAnimatedBannerUrl(p.animated_banner_url ?? ""); })
      .catch((cause: unknown) => setError(cause instanceof Error ? cause.message : "Chargement impossible."));
  }, [token, user.handle]);

  useEffect(() => {
    const syncConversationRoute = () => {
      const parts = window.location.pathname.split("/").filter(Boolean);
      setSelected(parts.length === 2 && parts[0] === mode && (mode === "friends" || mode === "messages") ? decodeURIComponent(parts[1]) : "");
    };
    window.addEventListener("popstate", syncConversationRoute);
    return () => window.removeEventListener("popstate", syncConversationRoute);
  }, [mode]);

  useEffect(() => {
    if (selected) void api<ChatMessage[]>(`/dm/${selected}/messages`, token).then(setMessages)
      .catch((cause: unknown) => setError(cause instanceof Error ? cause.message : "Messages indisponibles."));
  }, [selected, token]);

  async function uploadProfileAsset(kind:"avatar"|"banner", file:File) {
    const form=new FormData();form.append("file",file);
    try { const r=await api<{url:string}>(`/profiles/me/assets?kind=${kind}`,token,{method:"POST",body:form});if(kind==="avatar")setAvatarUrl(r.url);else setBannerUrl(r.url);setMessage(kind==="avatar"?"Photo de profil mise à jour.":"Bannière mise à jour."); }
    catch(cause){setError(cause instanceof Error?cause.message:"Image impossible à envoyer.");}
  }
  async function saveProfile(event: FormEvent) {
    event.preventDefault(); setError(""); setMessage("");
    try { await api("/profiles/me", token, { method: "PUT", body: JSON.stringify(profile) }); setMessage("Profil enregistré."); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Enregistrement impossible."); }
  }
  async function addFriend(event: FormEvent) {
    event.preventDefault(); setError(""); setMessage("");
    try { await api("/friends/requests", token, { method: "POST", body: JSON.stringify({ handle }) }); setHandle(""); setMessage("Demande envoyée."); await refreshFriends(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Demande impossible."); }
  }
  async function decide(id: string, decision: "accept" | "reject") {
    try { await api(`/friends/requests/${id}/${decision}`, token, { method: "POST" }); await refreshFriends(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Action impossible."); }
  }
  async function sendDm(event: FormEvent) {
    event.preventDefault(); if (!selected || (!dmText.trim() && !dmFile)) return;
    try {
      const sent = await api<{id:string}>(`/dm/${selected}/messages`, token, { method: "POST", body: JSON.stringify({ content: dmText || (dmFile ? "Pièce jointe" : "") }) });
      if(dmFile){const form=new FormData();form.append("file",dmFile);await api(`/files?direct_message_id=${sent.id}`,token,{method:"POST",body:form});}
      setDmText("");setDmFile(null);setMessages(await api(`/dm/${selected}/messages`, token));
    }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Envoi impossible."); }
  }

  if (selected && (mode === "friends" || mode === "messages")) {
    const conversationName = friends.find(friend => friend.id === selected)?.username ?? "ton ami";
    return <main className="dm-route-page">
      <header className="dm-route-header">
        <button className="page-back" type="button" onClick={() => {
          setSelected("");
          window.history.pushState({ agora: true }, "", mode === "messages" ? "/messages" : "/friends");
          onCloseConversation?.();
        }}>← Retour à {mode === "messages" ? "mes messages" : "mes amis"}</button>
        <div><p className="eyebrow">MESSAGERIE PRIVÉE</p><h1>{mode === "messages" ? conversationName : "Conversation privée"}</h1><span>@{friends.find(friend => friend.id === selected)?.handle ?? ""}</span></div>
      </header>
      {error && <p className="form-error" role="alert">{error}</p>}
      <section className="feature-panel dm-panel dm-full-page">
        <div className="dm-history">{messages.map(item => <article key={item.id} className={item.sender_id === user.id ? "mine" : ""}>
          <p>{item.content}</p>
          {item.attachments?.map(attachment => <ChatAttachmentView key={attachment.id} token={token} attachment={attachment} onError={setError}/>)}
          <small>{new Date(item.created_at).toLocaleString("fr-FR")}</small>
        </article>)}</div>
        <form className="inline-form" onSubmit={sendDm}>
          <input value={dmText} onChange={e => setDmText(e.target.value)} placeholder="Écrire un message privé…" maxLength={10000}/>
          <input type="file" onChange={e => setDmFile(e.target.files?.[0] ?? null)}/>
          <button type="submit">Envoyer</button>
        </form>
      </section>
    </main>;
  }

  return <section className="community-hub">
    <div className="intro"><p>{mode === "profile" ? "TON COMPTE" : mode === "messages" ? "MESSAGERIE PRIVÉE" : "TA COMMUNAUTÉ"}</p><h1>{mode === "profile" ? "Mon profil" : mode === "messages" ? "Messages" : "Mes amis"}</h1><label>{mode === "profile" ? "Personnalise ton identité et la présentation de ton profil." : mode === "messages" ? "Retrouve toutes tes conversations privées et contacte tes amis." : "Gère tes amitiés et tes demandes de contact."}</label></div>
    {error && <p className="form-error">{error}</p>}{message && <p className="success-note">{message}</p>}
    {mode === "profile" && <form className="feature-panel profile-editor" onSubmit={saveProfile}>
      <h2>Informations du profil</h2>
      {bannerUrl && <img className="profile-banner-preview" src={`${API}${bannerUrl}`} alt="Bannière du profil"/>}
      {avatarUrl && <img className="profile-avatar-preview" src={`${API}${avatarUrl}`} alt="Avatar du profil"/>}{animatedAvatarSrc && <img className="profile-avatar-preview" src={animatedAvatarSrc} alt="Avatar animé du profil"/>}{animatedBannerSrc && <img className="profile-banner-preview" src={animatedBannerSrc} alt="Bannière animée du profil"/>}
      <label>Nom affiché</label><input value={profile.username} onChange={e => setProfile({...profile, username:e.target.value})} minLength={2} maxLength={40} required/>
      <label>Photo de profil</label><input type="file" accept="image/png,image/jpeg,image/webp" onChange={e=>{const file=e.target.files?.[0];if(file)void uploadProfileAsset("avatar",file);}}/>
      <label>Bannière</label><input type="file" accept="image/png,image/jpeg,image/webp" onChange={e=>{const file=e.target.files?.[0];if(file)void uploadProfileAsset("banner",file);}}/>
      <label>À propos</label><textarea value={profile.bio} onChange={e => setProfile({...profile, bio:e.target.value})} maxLength={500}/>
      <label>Pronoms (facultatif)</label><input value={profile.pronouns} onChange={e => setProfile({...profile, pronouns:e.target.value})} maxLength={40}/>
      <label>Statut</label><select value={profile.status} onChange={e => setProfile({...profile,status:e.target.value})}><option value="online">En ligne</option><option value="away">Absent</option><option value="dnd">Ne pas déranger</option><option value="invisible">Invisible</option></select>
      <label>Thème du profil</label><select value={profile.theme} onChange={e => setProfile({...profile,theme:e.target.value})}><option value="system">Système</option><option value="dark">Sombre</option><option value="light">Clair</option></select>
      <button type="submit">Enregistrer le profil</button>
    </form>}
    {mode === "messages" && <div className="messages-page-grid">
      {!selected && <section className="feature-panel"><h2>Conversations</h2>
        {conversationIds.length === 0 && <p className="quiet">Aucune conversation pour le moment. Choisis un ami pour commencer à discuter.</p>}
        {friends.filter(friend=>conversationIds.includes(friend.id)).map(friend=><div className="friend-row" key={friend.id}><button className="friend-select" onClick={()=>{setSelected(friend.id);onOpenConversation?.(friend.id);}}><span>{friend.username} · @{friend.handle}</span><small>Ouvrir la conversation</small></button></div>)}
      </section>}
      {!selected && <section className="feature-panel"><h2>Mes amis · {friends.length}</h2>
        {friends.length===0 && <p className="quiet">Tu n'as pas encore d'amis. Tu pourras les retrouver ici après les avoir ajoutés.</p>}
        {friends.map(friend=><div className="friend-row" key={friend.id}><button className="friend-select" onClick={()=>{setSelected(friend.id);onOpenConversation?.(friend.id);}}><span>{friend.username} · @{friend.handle}</span><small>{conversationIds.includes(friend.id)?"Conversation existante":"Démarrer une conversation"}</small></button></div>)}
      </section>}
      {mode === "messages" && selected && <section className="feature-panel dm-panel messages-conversation dm-full-page"><button className="page-back" type="button" onClick={()=>{setSelected("");window.history.pushState({agora:true},"","/messages");}}>← Retour aux messages</button><h2>Conversation avec {friends.find(friend=>friend.id===selected)?.username ?? "ton ami"}</h2><div className="dm-history">{messages.map(item=><article key={item.id} className={item.sender_id===user.id?"mine":""}><p>{item.content}</p>{item.attachments?.map(attachment => <ChatAttachmentView key={attachment.id} token={token} attachment={attachment} onError={setError}/ >)}<small>{new Date(item.created_at).toLocaleString("fr-FR")}</small></article>)}</div><form className="inline-form" onSubmit={sendDm}><input value={dmText} onChange={e=>setDmText(e.target.value)} placeholder="Écrire un message privé…" maxLength={10000}/><input type="file" onChange={e=>setDmFile(e.target.files?.[0]??null)}/><button>Envoyer</button></form></section>}
    </div>}
    {mode === "friends" && <>
      {!selected && <section className="feature-panel"><h2>Mes amis · {friends.length}</h2>
        <form className="inline-form" onSubmit={addFriend}><input placeholder="Identifiant, ex. alex_42" value={handle} onChange={e=>setHandle(e.target.value)} required/><button>Ajouter</button></form>
        {requests.length > 0 && <><h3>Demandes reçues</h3>{requests.map(r=><article className="friend-row" key={r.id}><span>@{r.handle}</span><button onClick={()=>void decide(r.id,"accept")}>Accepter</button><button className="quiet" onClick={()=>void decide(r.id,"reject")}>Refuser</button></article>)}</>}
        {friends.length === 0 && requests.length === 0 && <p className="quiet">Tu n'as pas encore d'amis. Ajoute quelqu'un avec son identifiant AGORA.</p>}
        {friends.map(friend=><div className="friend-row" key={friend.id}><button className="friend-select" onClick={()=>{setSelected(friend.id);onOpenConversation?.(friend.id);}}><span>{friend.username} · @{friend.handle}</span><small>{"Ouvrir la conversation"}</small></button><button className="quiet" onClick={async()=>{try{await api(`/friends/${friend.id}/block`,token,{method:"POST"});await refreshFriends();setMessage("Utilisateur bloqué.");if(selected===friend.id)setSelected("");}catch(cause){setError(cause instanceof Error?cause.message:"Blocage impossible.");}}}>Bloquer</button></div>)}
      </section>}
      {mode === "friends" && selected && <section className="feature-panel dm-panel dm-full-page"><button className="page-back" type="button" onClick={()=>{setSelected("");window.history.pushState({agora:true},"","/friends");}}>← Retour aux amis</button><h2>Conversation privée</h2><div className="dm-history">{messages.map(item=><article key={item.id} className={item.sender_id===user.id?"mine":""}><p>{item.content}</p>{item.attachments?.map(attachment => <ChatAttachmentView key={attachment.id} token={token} attachment={attachment} onError={setError}/ >)}<small>{new Date(item.created_at).toLocaleString("fr-FR")}</small></article>)}</div><form className="inline-form" onSubmit={sendDm}><input value={dmText} onChange={e=>setDmText(e.target.value)} placeholder="Écrire un message privé…" maxLength={10000}/><input type="file" onChange={e=>setDmFile(e.target.files?.[0]??null)}/><button>Envoyer</button></form></section>}
    </>}
  </section>;
}

export function ServerFeatures({ token, serverId }: { token: string; serverId: string }) {
  const [invite, setInvite] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [rooms, setRooms] = useState<{id:string;name:string}[]>([]);
  const [members, setMembers] = useState<{id:string;username:string;handle:string;role:string;server_roles?:string[];can_manage_roles?:boolean}[]>([]);
  const [memberRoles, setMemberRoles] = useState<Record<string,string>>({});
  const [roomName, setRoomName] = useState("Salon vocal");
  const [permission, setPermission] = useState("send_messages");
  const [role, setRole] = useState("member");
  const [allowed, setAllowed] = useState(true);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  async function loadRooms() { try { setRooms(await api(`/servers/${serverId}/voice-rooms`, token)); } catch (cause) { setError(cause instanceof Error ? cause.message : "Salons vocaux indisponibles."); } }
  async function loadMembers() { try { setMembers(await api(`/servers/${serverId}/members`,token)); } catch { /* Membership list may be unavailable to a guest. */ } }
  async function saveMemberRole(id:string) { try { await api(`/servers/${serverId}/members/${id}/role?role=${memberRoles[id]??"member"}`,token,{method:"PUT"}); await loadMembers(); setNotice("Rôle du membre mis à jour."); } catch(cause) { setError(cause instanceof Error?cause.message:"Modification du rôle refusée."); } }
  useEffect(()=>{ void loadRooms(); void loadMembers(); },[serverId,token]);
  async function makeInvite() {
    try { const r=await api<{url:string}> (`/servers/${serverId}/invites`,token,{method:"POST",body:JSON.stringify({max_uses:20,expires_hours:168})}); setInvite(r.url); }
    catch(cause){setError(cause instanceof Error?cause.message:"Invitation impossible.");}
  }
  async function upload() {
    if(!file)return; const form=new FormData(); form.append("file",file);
    try { const r=await api<{filename:string}> (`/files?server_id=${serverId}`,token,{method:"POST",body:form}); setNotice(`Fichier envoyé : ${r.filename}`); setFile(null); }
    catch(cause){setError(cause instanceof Error?cause.message:"Envoi impossible.");}
  }
  async function savePermission() {
    try { await api(`/servers/${serverId}/permissions`,token,{method:"PUT",body:JSON.stringify({role,permission,allowed})}); setNotice("Permission enregistrée."); }
    catch(cause){setError(cause instanceof Error?cause.message:"Permission refusée.");}
  }
  async function createRoom(event:FormEvent){event.preventDefault();try{await api(`/servers/${serverId}/voice-rooms`,token,{method:"POST",body:JSON.stringify({name:roomName})});await loadRooms();}catch(cause){setError(cause instanceof Error?cause.message:"Création impossible.");}}
  return <section className="server-extra agora-server-settings">
    {error&&<p className="form-error" role="alert">{error}</p>}{notice&&<p className="success-note" role="status">{notice}</p>}
    <header className="server-settings-heading"><div><span>PARAMÈTRES DU SERVEUR</span><h2>Gestion de la communauté</h2><p>Configure les membres, les rôles, les accès et les salons.</p></div></header>
    <div className="server-quick-actions">
      <article className="server-management-card invite-management"><div className="server-card-icon">↗</div><div><h3>Invitations</h3><p>Fais venir de nouveaux membres dans ce serveur.</p></div><button type="button" onClick={()=>void makeInvite()}>Créer une invitation</button>{invite&&<a className="invite-url" href={invite}>{invite}</a>}</article>
      <article className="server-management-card file-management"><div className="server-card-icon">＋</div><div><h3>Fichiers du serveur</h3><p>Partage un document avec la communauté · 25 Mo maximum.</p></div><input type="file" onChange={e=>setFile(e.target.files?.[0]??null)}/><button type="button" disabled={!file} onClick={()=>void upload()}>Envoyer le fichier</button></article>
    </div>
    <div className="server-admin-layout">
      <article className="server-management-card server-members-card"><div className="server-card-heading"><div><span>COMMUNAUTÉ</span><h3>Membres et rôles</h3></div><b>{members.length}</b></div>
        <p className="server-card-description">Attribue un rôle à chaque membre selon ses responsabilités.</p>
        <div className="server-member-list">{members.map(m=><div className="server-member-row" key={m.id}><div className="server-member-avatar">{m.username.trim().slice(0,1).toUpperCase()}</div><div className="server-member-identity"><strong>{m.username}</strong><small>@{m.handle}</small></div><span className={`server-role-pill role-${m.role}`}>{m.role==="owner"?"Propriétaire":m.role==="admin"?"Administrateur":m.role==="moderator"?"Modérateur":m.role==="guest"?"Invité":"Membre"}{m.server_roles?.includes("Booster")?" · ✨":""}</span>{m.role!=="owner"&&m.can_manage_roles&&<div className="server-member-edit"><select aria-label={`Rôle de ${m.username}`} value={memberRoles[m.id]??m.role} onChange={e=>setMemberRoles(current=>({...current,[m.id]:e.target.value}))}><option value="member">Membre</option><option value="moderator">Modérateur</option><option value="guest">Invité</option><option value="admin">Admin serveur</option></select><button type="button" onClick={()=>void saveMemberRole(m.id)}>Appliquer</button></div>}</div>)}</div>
      </article>
      <article className="server-management-card server-permissions-card"><div className="server-card-heading"><div><span>ACCÈS ET SÉCURITÉ</span><h3>Permissions des rôles</h3></div><span className="server-card-icon">⚙</span></div>
        <p className="server-card-description">Choisis un rôle, puis règle précisément ce qu'il peut faire.</p>
        <label>Rôle concerné<select value={role} onChange={e=>setRole(e.target.value)}><option value="member">Membre</option><option value="moderator">Modérateur</option><option value="guest">Invité</option></select></label>
        <label>Permission<select value={permission} onChange={e=>setPermission(e.target.value)}>{[["view_channels","Voir les salons"],["read_messages","Lire les messages"],["send_messages","Envoyer des messages"],["upload_files","Joindre des fichiers"],["manage_messages","Gérer les messages"],["manage_channels","Gérer les salons"],["manage_roles","Gérer les rôles"],["invite_members","Créer des invitations"],["kick_members","Expulser des membres"],["join_voice","Rejoindre les salons vocaux"],["manage_voice","Gérer les salons vocaux"]].map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label>
        <label className="server-permission-toggle"><input type="checkbox" checked={allowed} onChange={e=>setAllowed(e.target.checked)}/><span><strong>{allowed?"Permission autorisée":"Permission refusée"}</strong><small>Appliquer cette règle à tous les membres de ce rôle.</small></span></label>
        <button className="server-primary-action" type="button" onClick={()=>void savePermission()}>Enregistrer les permissions</button>
      </article>
    </div>
    <article className="server-management-card server-voice-card"><div className="server-card-heading"><div><span>ORGANISATION</span><h3>Salons vocaux</h3></div></div><p className="server-card-description">Crée des espaces pour discuter à l'oral.</p><form className="server-create-room" onSubmit={createRoom}><span>◖</span><input aria-label="Nom du salon vocal" value={roomName} onChange={e=>setRoomName(e.target.value)} maxLength={80} placeholder="Ex. Discussion générale"/><button type="submit">＋ Créer un salon vocal</button></form><div className="voice-list">{rooms.map(r=><VoiceRoom key={r.id} token={token} room={r}/>)}</div></article>
  </section>;
}

function VoiceRoom({token,room}:{token:string;room:{id:string;name:string}}){
  const [connected,setConnected]=useState(false);const [error,setError]=useState("");
  const socket=useRef<WebSocket|null>(null);const local=useRef<MediaStream|null>(null);
  const peers=useRef<Map<string,RTCPeerConnection>>(new Map());
  const audioRefs=useRef<Map<string,HTMLAudioElement>>(new Map());
  async function connect(){
    try{
      const ticket=await api<{ticket:string}>("/realtime/ticket",token,{method:"POST"});
      const ice=await api<{ice_servers:RTCIceServer[]}>("/voice/ice-config",token);
      const stream=await navigator.mediaDevices.getUserMedia({audio:true,video:false});local.current=stream;
      const wsBase=API.replace(/^http/,"ws");
      const ws=new WebSocket(`${wsBase}/api/v1/realtime/voice/${room.id}?ticket=${encodeURIComponent(ticket.ticket)}`);
      socket.current=ws;
      const send=(data:unknown)=>{if(ws.readyState===WebSocket.OPEN)ws.send(JSON.stringify(data));};
      const peer=(id:string)=>{
        let pc=peers.current.get(id);if(pc)return pc;
        pc=new RTCPeerConnection({iceServers:ice.ice_servers});
        stream.getTracks().forEach(track=>pc!.addTrack(track,stream));
        pc.onicecandidate=e=>{if(e.candidate)send({type:"ice",data:{to:id,candidate:e.candidate}});};
        pc.ontrack=e=>{let audio=audioRefs.current.get(id);if(!audio){audio=new Audio();audio.autoplay=true;audioRefs.current.set(id,audio);}audio.srcObject=e.streams[0];};
        peers.current.set(id,pc);return pc;
      };
      ws.onmessage=async event=>{
        const msg=JSON.parse(event.data) as {type:string;peer_id?:string;data?:any};
        if(!msg.peer_id)return;
        if(msg.type==="offer"){const pc=peer(msg.peer_id);await pc.setRemoteDescription(msg.data);const answer=await pc.createAnswer();await pc.setLocalDescription(answer);send({type:"answer",data:{to:msg.peer_id,...answer}});}
        if(msg.type==="answer"){const pc=peers.current.get(msg.peer_id);if(pc)await pc.setRemoteDescription(msg.data);}
        if(msg.type==="ice"){const pc=peers.current.get(msg.peer_id);if(pc&&msg.data?.candidate)await pc.addIceCandidate(msg.data.candidate);}
        if(msg.type==="peer_joined"){const pc=peer(msg.peer_id!);const offer=await pc.createOffer();await pc.setLocalDescription(offer);send({type:"offer",data:{to:msg.peer_id,...offer}});}
        if(msg.type==="peer_left"){peers.current.get(msg.peer_id!)?.close();peers.current.delete(msg.peer_id!);const audio=audioRefs.current.get(msg.peer_id!);if(audio){audio.pause();audio.srcObject=null;audioRefs.current.delete(msg.peer_id!);}}
      };
      ws.onopen=()=>setConnected(true);
      ws.onerror=()=>setError("Connexion vocale impossible.");
      ws.onclose=()=>{if(socket.current===ws)cleanup(false);};
    }catch(cause){
      cleanup(false);
      setError(cause instanceof Error?cause.message:"Microphone indisponible.");
    }
  }
  function cleanup(closeSocket:boolean){
    const current=socket.current;
    socket.current=null;
    if(current&&closeSocket){
      if(current.readyState===WebSocket.OPEN)current.send(JSON.stringify({type:"leave"}));
      if(current.readyState<WebSocket.CLOSING)current.close();
    }
    local.current?.getTracks().forEach(track=>track.stop());
    local.current=null;
    peers.current.forEach(peer=>peer.close());
    peers.current.clear();
    audioRefs.current.forEach(audio=>{audio.pause();audio.srcObject=null;});
    audioRefs.current.clear();
    setConnected(false);
  }
  function disconnect(){cleanup(true);}
  useEffect(()=>()=>cleanup(true),[]);
  return <article className="voice-room"><div><strong>{room.name}</strong><small>Audio WebRTC pair-à-pair</small></div>{connected?<button onClick={disconnect}>Quitter</button>:<button onClick={()=>void connect()}>Rejoindre</button>}{error&&<small className="form-error">{error}</small>}</article>;
}

export function RealtimeNotifications({token}:{token:string}){
  const [items,setItems]=useState<{id:string;title:string;body:string;created_at:string}[]>([]);
  const [open,setOpen]=useState(false);
  const openRef=useRef(false);
  const [unread,setUnread]=useState(0);
  const [permission,setPermission]=useState<NotificationPermission>(()=>"Notification" in window?Notification.permission:"denied");
  useEffect(()=>{
    let socket:WebSocket|undefined;let active=true;
    async function start(){
      try{
        const response=await api<{ticket:string}>("/realtime/ticket",token,{method:"POST"});
        if(!active)return;
        const wsBase=API.replace(/^http/,"ws");
        socket=new WebSocket(`${wsBase}/api/v1/realtime/notifications?ticket=${encodeURIComponent(response.ticket)}`);
        socket.onmessage=event=>{
          try{
            const data=JSON.parse(event.data) as {items:{id:string;title:string;body:string;created_at:string}[]};
            if(!Array.isArray(data.items)||!data.items.length)return;
            setItems(old=>[...data.items,...old.filter(item=>!data.items.some(next=>next.id===item.id))].slice(0,20));
            setUnread(old=>openRef.current?old:Math.min(old+data.items.length,99));
            if("Notification" in window && Notification.permission==="granted")data.items.forEach(n=>new Notification(n.title,{body:n.body}));
          }catch{/* Ignore malformed realtime payloads. */}
        };
      }catch{/* Notifications remain available from the inbox endpoint. */}
    }
    void start();return()=>{active=false;socket?.close();};
  },[token]);
  async function enableNotifications(){
    if(!("Notification" in window))return;
    const result=await Notification.requestPermission();
    setPermission(result);
  }
  return <div className="realtime-notices" aria-live="polite">
    <button className={`notification-trigger${open?" is-open":""}`} type="button" aria-label={unread? `Notifications, ${unread} non lues`:"Notifications"} aria-expanded={open} onClick={()=>{const next=!openRef.current;openRef.current=next;setOpen(next);if(next)setUnread(0);}}>
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4"/></svg>
      <span>Notifications</span>{unread>0&&<b className="notification-count">{unread>9?"9+":unread}</b>}
    </button>
    {open&&<section className="notification-popover" aria-label="Centre de notifications">
      <header className="notification-popover-head"><div><strong>Notifications</strong><small>{items.length? "Les dernières nouvelles de ton espace":"Reste au courant de ton activité"}</small></div><button type="button" className="notification-close" aria-label="Fermer" onClick={()=>{openRef.current=false;setOpen(false);}}>×</button></header>
      <div className="notification-list">
        {items.length===0?<div className="notification-empty"><span className="notification-empty-icon">♧</span><strong>Tout est calme ici</strong><p>Les nouvelles notifications apparaîtront ici.</p></div>:items.map(n=><article className="notification-item" key={n.id}><span className="notification-dot"/><div><strong>{n.title}</strong><p>{n.body}</p><time>{Number.isNaN(Date.parse(n.created_at))?"À l’instant":new Date(n.created_at).toLocaleString("fr-FR",{dateStyle:"short",timeStyle:"short"})}</time></div></article>)}
      </div>
      <footer className="notification-popover-foot"><span>{permission==="granted"?"Alertes du navigateur activées":permission==="denied"?"Alertes du navigateur bloquées":"Ne rien manquer"}</span>{permission!=="granted"&&permission!=="denied"&&<button type="button" onClick={()=>void enableNotifications()}>Activer les alertes</button>}</footer>
    </section>}
  </div>;
}


export function AccountSecurity({token}:{token:string}){
  const [secret,setSecret]=useState("");const [code,setCode]=useState("");const [password,setPassword]=useState("");
  const [notice,setNotice]=useState("");const [error,setError]=useState("");const [enabled,setEnabled]=useState(false);const [disableCode,setDisableCode]=useState("");
  useEffect(()=>{void api<{enabled:boolean}>("/auth/2fa/status",token).then(r=>setEnabled(r.enabled)).catch(()=>undefined);},[token]);
  async function setup(){setError("");try{const result=await api<{secret:string;otpauth_uri:string}>("/auth/2fa/setup",token,{method:"POST"});setSecret(result.secret);setNotice("Scanne le QR code via l'URI ou saisis le secret dans ton application d'authentification.");}catch(cause){setError(cause instanceof Error?cause.message:"Configuration impossible.");}}
  async function enable(){setError("");try{await api("/auth/2fa/enable",token,{method:"POST",body:JSON.stringify({code})});setSecret("");setCode("");setEnabled(true);setNotice("Double authentification activée.");}catch(cause){setError(cause instanceof Error?cause.message:"Code invalide.");}}
  async function disable(){setError("");try{await api("/auth/2fa/disable",token,{method:"POST",body:JSON.stringify({password,code:disableCode})});setPassword("");setDisableCode("");setEnabled(false);setNotice("Double authentification désactivée.");}catch(cause){setError(cause instanceof Error?cause.message:"Désactivation impossible.");}}
  async function resend(){setError("");try{await api("/auth/resend-verification",token,{method:"POST"});setNotice("Si ton adresse n'est pas encore vérifiée, un e-mail a été envoyé.");}catch(cause){setError(cause instanceof Error?cause.message:"Envoi impossible.");}}
  return <section className="community-hub"><div className="intro"><p>COMPTE ET PROTECTION</p><h1>Sécurité</h1><label>Protège ton compte AGORA.</label></div>
    {error&&<p className="form-error">{error}</p>}{notice&&<p className="success-note">{notice}</p>}
    <article className="feature-panel"><h2>Double authentification</h2><p>Ajoute un code temporaire depuis une application compatible TOTP (Aegis, 2FAS, Google Authenticator…).</p>
      {!secret&&!enabled?<button onClick={()=>void setup()}>Configurer la double authentification</button>:<><p className="secret-value">Secret de configuration : <strong>{secret}</strong></p><label>Code à 6 chiffres</label><input value={code} onChange={e=>setCode(e.target.value)} inputMode="numeric" pattern="[0-9]{6}" maxLength={6}/><button onClick={()=>void enable()}>Activer</button></>}
      <hr/>
      <h3>{enabled?"Double authentification activée":"Désactiver la double authentification"}</h3>{enabled&&<><label>Mot de passe actuel</label><input type="password" value={password} onChange={e=>setPassword(e.target.value)}/><label>Code actuel de l’application</label><input inputMode="numeric" maxLength={6} value={disableCode} onChange={e=>setDisableCode(e.target.value)}/><button className="quiet" onClick={()=>void disable()}>Désactiver</button></>}
    </article>
    <article className="feature-panel"><h2>Adresse e-mail</h2><p>Tu peux demander un nouvel e-mail de vérification si nécessaire.</p><button onClick={()=>void resend()}>Renvoyer l'e-mail de vérification</button></article>
  </section>;
}
