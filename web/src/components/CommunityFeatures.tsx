import { FormEvent, useEffect, useRef, useState } from "react";
import { ServerSettingsDiscord } from "./ServerSettingsDiscord";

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
  const [appearance,setAppearance]=useState({accent_color:"#8275d8",background_color:"#17171c",text_color:"#ececf0"});
  const [appearancePremium,setAppearancePremium]=useState(false);
  const [appearanceSaving,setAppearanceSaving]=useState(false);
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
  const [dmSearch,setDmSearch]=useState("");
  const visibleDmMessages=messages.filter(item=>!dmSearch.trim()||[item.content,...(item.attachments??[]).map(file=>file.filename)].some(value=>value.toLocaleLowerCase("fr").includes(dmSearch.trim().toLocaleLowerCase("fr"))));
  const [friendQuery,setFriendQuery]=useState("");
  const visibleFriends=friends.filter(friend=>`${friend.username} ${friend.handle}`.toLocaleLowerCase("fr").includes(friendQuery.trim().toLocaleLowerCase("fr")));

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
      api<{premium:boolean;accent_color:string;background_color:string;text_color:string}>("/features/profile/appearance",token),
    ]).then(([p,,appearanceResult]) => { setProfile({ username: p.username ?? user.username, bio: p.bio ?? "", status: p.status ?? "online", theme: p.theme ?? "system", pronouns: p.pronouns ?? "" }); setAvatarUrl(p.avatar_url ?? ""); setBannerUrl(p.banner_url ?? ""); setAnimatedAvatarUrl(p.animated_avatar_url ?? ""); setAnimatedBannerUrl(p.animated_banner_url ?? ""); setAppearance({accent_color:appearanceResult.accent_color ?? p.accent_color ?? "#8275d8",background_color:appearanceResult.background_color ?? p.background_color ?? "#17171c",text_color:appearanceResult.text_color ?? p.text_color ?? "#ececf0"});setAppearancePremium(appearanceResult.premium); })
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
    if (!selected || (mode !== "friends" && mode !== "messages")) return;
    let active = true;
    let timer: number | undefined;
    let loading = false;
    let hasLoaded = false;
    const refresh = async () => {
      if (!active || document.visibilityState === "hidden" || loading) return;
      loading = true;
      try {
        const latest = await api<ChatMessage[]>(`/dm/${selected}/messages`, token);
        hasLoaded = true;
        if (active) setMessages(current => {
          // Keep the existing array when nothing changed to avoid needless re-renders.
          if (current.length === latest.length && current.every((item, index) =>
            item.id === latest[index]?.id &&
            item.content === latest[index]?.content &&
            item.attachments?.length === latest[index]?.attachments?.length
          )) return current;
          return latest;
        });
      } catch (cause) {
        if (active && !hasLoaded) {
          setError(cause instanceof Error ? cause.message : "Messages indisponibles.");
        }
      } finally {
        loading = false;
        if (active) timer = window.setTimeout(() => void refresh(), 4000);
      }
    };
    const onVisibilityChange = () => {
      if (document.visibilityState === "visible") {
        if (timer !== undefined) window.clearTimeout(timer);
        void refresh();
      }
    };
    void refresh();
    document.addEventListener("visibilitychange", onVisibilityChange);
    return () => {
      active = false;
      if (timer !== undefined) window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisibilityChange);
    };
  }, [selected, token, mode]);

  async function uploadProfileAsset(kind:"avatar"|"banner", file:File) {
    const form=new FormData();form.append("file",file);
    try { const r=await api<{url:string}>(`/profiles/me/assets?kind=${kind}`,token,{method:"POST",body:form});if(kind==="avatar")setAvatarUrl(r.url);else setBannerUrl(r.url);setMessage(kind==="avatar"?"Photo de profil mise à jour.":"Bannière mise à jour."); }
    catch(cause){setError(cause instanceof Error?cause.message:"Image impossible à envoyer.");}
  }
  async function uploadAnimatedAsset(kind:"avatar"|"banner",file:File) {
    setError("");setMessage("");
    if(file.type!=="image/gif"){setError("Choisis un fichier GIF animé.");return;}
    if(file.size>8*1024*1024){setError("Le GIF doit peser au maximum 8 Mo.");return;}
    const form=new FormData();form.append("file",file);
    try{const result=await api<{url:string}>(`/features/profile/animated-assets/${kind}`,token,{method:"POST",body:form});const refreshed=`${result.url}?v=${Date.now()}`;if(kind==="avatar")setAnimatedAvatarUrl(refreshed);else setAnimatedBannerUrl(refreshed);setMessage(kind==="avatar"?"Avatar animé mis à jour.":"Bannière animée mise à jour.");}
    catch(cause){setError(cause instanceof Error?cause.message:"Envoi du GIF impossible.");}
  }
  async function saveAppearance(event:FormEvent){
    event.preventDefault();setError("");setMessage("");setAppearanceSaving(true);
    try{const result=await api<{accent_color:string;background_color:string;text_color:string}>("/features/profile/appearance",token,{method:"PUT",body:JSON.stringify(appearance)});setAppearance(result);document.documentElement.style.setProperty("--agora-profile-accent",result.accent_color);document.documentElement.style.setProperty("--agora-profile-background",result.background_color);document.documentElement.style.setProperty("--agora-profile-text",result.text_color);setMessage("Couleurs du profil enregistrées.");}
    catch(cause){setError(cause instanceof Error?cause.message:"Enregistrement des couleurs impossible.");}
    finally{setAppearanceSaving(false);}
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
        <label className="community-filter dm-search"><span>⌕</span><input type="search" value={dmSearch} onChange={event=>setDmSearch(event.target.value)} placeholder="Rechercher dans cette conversation…" aria-label="Rechercher dans cette conversation"/>{dmSearch&&<button type="button" onClick={()=>setDmSearch("")}>Effacer</button>}</label>
        <div className="dm-history" aria-live="polite">{visibleDmMessages.length===0?<p className="quiet">{dmSearch?"Aucun message ne correspond à cette recherche.":"Aucun message pour le moment. Lance la conversation !"}</p>:visibleDmMessages.map(item => <article key={item.id} className={item.sender_id === user.id ? "mine" : ""}>
          <p>{item.content}</p>
          {item.attachments?.map(attachment => <ChatAttachmentView key={attachment.id} token={token} attachment={attachment} onError={setError}/>)}
          <small>{new Date(item.created_at).toLocaleString("fr-FR")}</small>
        </article>)}</div>
        <form className="inline-form" onSubmit={sendDm}>
          <input value={dmText} onChange={e => setDmText(e.target.value)} placeholder="Écrire un message privé…" maxLength={10000}/>
          <label className="dm-file-picker"><input type="file" onChange={e => setDmFile(e.target.files?.[0] ?? null)}/>{dmFile?`📎 ${dmFile.name}`:"Joindre un fichier"}</label>
          {dmFile&&<button type="button" onClick={()=>setDmFile(null)} aria-label="Retirer la pièce jointe">×</button>}
          <button type="submit" disabled={!dmText.trim()&&!dmFile}>Envoyer</button>
        </form>
      </section>>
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
      <label>Avatar animé (GIF · 8 Mo max · AGORA Plus)</label><input type="file" accept="image/gif,.gif" onChange={e=>{const file=e.target.files?.[0];if(file)void uploadAnimatedAsset("avatar",file);}}/>
      <label>Bannière</label><input type="file" accept="image/png,image/jpeg,image/webp" onChange={e=>{const file=e.target.files?.[0];if(file)void uploadProfileAsset("banner",file);}}/>
      <label>Bannière animée (GIF · 8 Mo max · AGORA Plus)</label><input type="file" accept="image/gif,.gif" onChange={e=>{const file=e.target.files?.[0];if(file)void uploadAnimatedAsset("banner",file);}}/>
      <label>À propos</label><textarea value={profile.bio} onChange={e => setProfile({...profile, bio:e.target.value})} maxLength={500}/>
      <label>Pronoms (facultatif)</label><input value={profile.pronouns} onChange={e => setProfile({...profile, pronouns:e.target.value})} maxLength={40}/>
      <label>Statut</label><select value={profile.status} onChange={e => setProfile({...profile,status:e.target.value})}><option value="online">En ligne</option><option value="away">Absent</option><option value="dnd">Ne pas déranger</option><option value="invisible">Invisible</option></select>
      <label>Thème du profil</label><select value={profile.theme} onChange={e => setProfile({...profile,theme:e.target.value})}><option value="system">Système</option><option value="dark">Sombre</option><option value="light">Clair</option></select>
      <button type="submit">Enregistrer le profil</button>
    </form>}
    {mode==="profile"&&<form className="feature-panel profile-appearance-editor" onSubmit={saveAppearance}>
      <h2>Couleurs de profil</h2><p>{appearancePremium?"Personnalise les couleurs de ton profil.":"La personnalisation des couleurs est réservée à AGORA Plus."}</p>
      <div className="profile-color-fields">
        <label>Couleur principale<input type="color" value={appearance.accent_color} onChange={e=>setAppearance({...appearance,accent_color:e.target.value})}/></label>
        <label>Fond<input type="color" value={appearance.background_color} onChange={e=>setAppearance({...appearance,background_color:e.target.value})}/></label>
        <label>Texte<input type="color" value={appearance.text_color} onChange={e=>setAppearance({...appearance,text_color:e.target.value})}/></label>
      </div>
      <div className="profile-color-preview" style={{background:appearance.background_color,color:appearance.text_color,borderColor:appearance.accent_color}}><strong>Aperçu de ton profil</strong><span>Un lycée. Une communauté.</span><button type="button" style={{background:appearance.accent_color,color:appearance.text_color}}>Bouton exemple</button></div>
      <button type="submit" disabled={!appearancePremium||appearanceSaving}>{appearanceSaving?"Enregistrement…":"Enregistrer les couleurs"}</button>
    </form>}
    {mode === "messages" && <div className="messages-page-grid">
      {!selected && <section className="feature-panel"><div className="community-panel-heading"><div><h2>Conversations</h2><p>Retrouve rapidement tes échanges privés.</p></div><span className="community-count">{conversationIds.length}</span></div><label className="community-filter"><span>⌕</span><input value={friendQuery} onChange={e=>setFriendQuery(e.target.value)} placeholder="Rechercher une conversation…" aria-label="Rechercher une conversation"/></label>
        {conversationIds.length === 0 && <p className="quiet">Aucune conversation pour le moment. Choisis un ami pour commencer à discuter.</p>}
        {visibleFriends.filter(friend=>conversationIds.includes(friend.id)).map(friend=><div className="friend-row" key={friend.id}><button className="friend-select" onClick={()=>{setSelected(friend.id);onOpenConversation?.(friend.id);}}><span>{friend.username} · @{friend.handle}</span><small>Ouvrir la conversation</small></button><button type="button" className="friend-profile-link" onClick={()=>window.location.assign(`/u/${encodeURIComponent(friend.handle)}`)}>Profil</button></div>)}
      </section>}
      {!selected && <section className="feature-panel"><div className="community-panel-heading"><div><h2>Mes amis</h2><p>Accède à leur profil ou démarre une discussion.</p></div><span className="community-count">{friends.length}</span></div><label className="community-filter"><span>⌕</span><input value={friendQuery} onChange={e=>setFriendQuery(e.target.value)} placeholder="Rechercher un ami…" aria-label="Rechercher un ami"/></label>
        {friends.length===0 && <p className="quiet">Tu n'as pas encore d'amis. Tu pourras les retrouver ici après les avoir ajoutés.</p>}
        {visibleFriends.map(friend=><div className="friend-row" key={friend.id}><button className="friend-select" onClick={()=>{setSelected(friend.id);onOpenConversation?.(friend.id);}}><span>{friend.username} · @{friend.handle}</span><small>{conversationIds.includes(friend.id)?"Conversation existante":"Démarrer une conversation"}</small></button><button type="button" className="friend-profile-link" onClick={()=>window.location.assign(`/u/${encodeURIComponent(friend.handle)}`)}>Profil</button></div>)}
      </section>}
      {mode === "messages" && selected && <section className="feature-panel dm-panel messages-conversation dm-full-page"><button className="page-back" type="button" onClick={()=>{setSelected("");window.history.pushState({agora:true},"","/messages");}}>← Retour aux messages</button><h2>Conversation avec {friends.find(friend=>friend.id===selected)?.username ?? "ton ami"}</h2><div className="dm-history">{messages.map(item=><article key={item.id} className={item.sender_id===user.id?"mine":""}><p>{item.content}</p>{item.attachments?.map(attachment => <ChatAttachmentView key={attachment.id} token={token} attachment={attachment} onError={setError}/ >)}<small>{new Date(item.created_at).toLocaleString("fr-FR")}</small></article>)}</div><form className="inline-form" onSubmit={sendDm}><input value={dmText} onChange={e=>setDmText(e.target.value)} placeholder="Écrire un message privé…" maxLength={10000}/><input type="file" onChange={e=>setDmFile(e.target.files?.[0]??null)}/><button>Envoyer</button></form></section>}
    </div>}
    {mode === "friends" && <>
      {!selected && <section className="feature-panel"><div className="community-panel-heading"><div><h2>Mes amis</h2><p>Gère tes contacts et tes demandes.</p></div><span className="community-count">{friends.length}</span></div>
        <label className="community-filter"><span>⌕</span><input value={friendQuery} onChange={e=>setFriendQuery(e.target.value)} placeholder="Rechercher un ami…" aria-label="Rechercher un ami"/></label>
        <form className="inline-form" onSubmit={addFriend}><input placeholder="Identifiant, ex. alex_42" value={handle} onChange={e=>setHandle(e.target.value)} required/><button>Ajouter</button></form>
        {requests.length > 0 && <><h3>Demandes reçues</h3>{requests.map(r=><article className="friend-row" key={r.id}><span>@{r.handle}</span><button onClick={()=>void decide(r.id,"accept")}>Accepter</button><button className="quiet" onClick={()=>void decide(r.id,"reject")}>Refuser</button></article>)}</>}
        {friends.length === 0 && requests.length === 0 && <p className="quiet">Tu n'as pas encore d'amis. Ajoute quelqu'un avec son identifiant AGORA.</p>}
        {visibleFriends.map(friend=><div className="friend-row" key={friend.id}><button className="friend-select" onClick={()=>{setSelected(friend.id);onOpenConversation?.(friend.id);}}><span>{friend.username} · @{friend.handle}</span><small>{"Ouvrir la conversation"}</small></button><button className="quiet" onClick={async()=>{try{await api(`/friends/${friend.id}/block`,token,{method:"POST"});await refreshFriends();setMessage("Utilisateur bloqué.");if(selected===friend.id)setSelected("");}catch(cause){setError(cause instanceof Error?cause.message:"Blocage impossible.");}}}>Bloquer</button></div>)}
      </section>}
      {mode === "friends" && selected && <section className="feature-panel dm-panel dm-full-page"><button className="page-back" type="button" onClick={()=>{setSelected("");window.history.pushState({agora:true},"","/friends");}}>← Retour aux amis</button><h2>Conversation privée</h2><div className="dm-history">{messages.map(item=><article key={item.id} className={item.sender_id===user.id?"mine":""}><p>{item.content}</p>{item.attachments?.map(attachment => <ChatAttachmentView key={attachment.id} token={token} attachment={attachment} onError={setError}/ >)}<small>{new Date(item.created_at).toLocaleString("fr-FR")}</small></article>)}</div><form className="inline-form" onSubmit={sendDm}><input value={dmText} onChange={e=>setDmText(e.target.value)} placeholder="Écrire un message privé…" maxLength={10000}/><input type="file" onChange={e=>setDmFile(e.target.files?.[0]??null)}/><button>Envoyer</button></form></section>}
    </>}
  </section>;
}

export function ServerFeatures({ token, serverId }: { token: string; serverId: string }) {
  return <ServerSettingsDiscord token={token} serverId={serverId} />;
}

export function RealtimeNotifications({token,onNavigate}:{token:string;onNavigate?:(page:"messages"|"friends")=>void}){
  const [items,setItems]=useState<{id:string;kind:string;title:string;body:string;created_at:string}[]>([]);
  const [open,setOpen]=useState(false);
  const openRef=useRef(false);
  const seenNotificationIds=useRef(new Set<string>());
  const initialNotificationBatchSeen=useRef(false);
  const [unread,setUnread]=useState(0);
  const [permission,setPermission]=useState<NotificationPermission>(()=>"Notification" in window?Notification.permission:"denied");
  const [quietMode,setQuietMode]=useState(()=>localStorage.getItem("agora-notifications-quiet")==="true");
  useEffect(()=>{
    let socket:WebSocket|undefined;let active=true;let retryTimer:number|undefined;let attempts=0;
    const connect=async()=>{
      try{
        const response=await api<{ticket:string}>("/realtime/ticket",token,{method:"POST"});
        if(!active)return;
        const wsBase=API.replace(/^http/,"ws");
        const current=new WebSocket(`${wsBase}/api/v1/realtime/notifications?ticket=${encodeURIComponent(response.ticket)}`);
        socket=current;
        current.onopen=()=>{attempts=0;};
        current.onmessage=event=>{
          try{
            const data=JSON.parse(event.data) as {items:{id:string;kind:string;title:string;body:string;created_at:string}[]};
            if(!Array.isArray(data.items)||!data.items.length)return;
            const freshItems=data.items.filter(item=>!seenNotificationIds.current.has(item.id));
            if(!freshItems.length)return;
            freshItems.forEach(item=>seenNotificationIds.current.add(item.id));
            setItems(old=>[...freshItems,...old.filter(item=>!freshItems.some(next=>next.id===item.id))].slice(0,20));
            const isInitialBatch=!initialNotificationBatchSeen.current;
            initialNotificationBatchSeen.current=true;
            if(!isInitialBatch){
              setUnread(old=>openRef.current?old:Math.min(old+freshItems.length,99));
              if(!quietMode && "Notification" in window && Notification.permission==="granted")freshItems.forEach(n=>new Notification(n.title,{body:n.body}));
            }
          }catch{/* Ignore malformed realtime payloads. */}
        };
        current.onclose=()=>{
          if(!active)return;
          attempts=Math.min(attempts+1,6);
          const delay=Math.min(30000,1000*2**attempts);
          retryTimer=window.setTimeout(()=>void connect(),delay);
        };
        current.onerror=()=>current.close();
      }catch{
        if(!active)return;
        attempts=Math.min(attempts+1,6);
        retryTimer=window.setTimeout(()=>void connect(),Math.min(30000,1000*2**attempts));
      }
    };
    void connect();
    return()=>{active=false;if(retryTimer!==undefined)window.clearTimeout(retryTimer);socket?.close();};
  },[token,quietMode]);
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
        {items.length===0?<div className="notification-empty"><span className="notification-empty-icon">♧</span><strong>Tout est calme ici</strong><p>Les nouvelles notifications apparaîtront ici.</p></div>:items.map(n=><article className="notification-item" key={n.id}><span className="notification-dot"/><div><strong>{n.title}</strong><p>{n.body}</p><time>{Number.isNaN(Date.parse(n.created_at))?"À l’instant":new Date(n.created_at).toLocaleString("fr-FR",{dateStyle:"short",timeStyle:"short"})}</time>{(n.kind==="direct_message"||n.kind==="friend_request"||n.kind==="friend_accepted")&&<button type="button" className="notification-open-link" onClick={()=>{openRef.current=false;setOpen(false);onNavigate?.(n.kind==="direct_message"?"messages":"friends");}}>{n.kind==="direct_message"?"Ouvrir les messages":"Ouvrir mes amis"} ↗</button>}</div></article>)}
      </div>
      <footer className="notification-popover-foot"><span>{permission==="granted"?"Alertes du navigateur activées":permission==="denied"?"Alertes du navigateur bloquées":"Ne rien manquer"}</span>{permission!=="granted"&&permission!=="denied"&&<button type="button" onClick={()=>void enableNotifications()}>Activer les alertes</button>}<label className="notification-quiet-toggle"><input type="checkbox" checked={quietMode} onChange={event=>{const next=event.target.checked;setQuietMode(next);localStorage.setItem("agora-notifications-quiet",String(next));}}/>Mode silencieux</label></footer>
    </section>}
  </div>;
}


export function AccountSecurity({ token }: { token: string }) {
  const [secret, setSecret] = useState("");
  const [otpauthUri, setOtpauthUri] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [disableCode, setDisableCode] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [enabled, setEnabled] = useState(false);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let active = true;
    void api<{ enabled: boolean }>("/auth/2fa/status", token)
      .then(result => { if (active) setEnabled(result.enabled); })
      .catch(cause => {
        if (active) setError(cause instanceof Error ? cause.message : "État de la double authentification indisponible.");
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [token]);

  async function setup() {
    setError("");
    setNotice("");
    setSubmitting(true);
    try {
      const result = await api<{ secret: string; otpauth_uri: string }>("/auth/2fa/setup", token, { method: "POST" });
      setSecret(result.secret);
      setOtpauthUri(result.otpauth_uri);
      setNotice("Ajoute manuellement ce compte dans ton application TOTP, puis confirme le code à 6 chiffres.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Configuration impossible.");
    } finally {
      setSubmitting(false);
    }
  }

  async function enable() {
    setError("");
    setNotice("");
    setSubmitting(true);
    try {
      await api("/auth/2fa/enable", token, { method: "POST", body: JSON.stringify({ code }) });
      setSecret("");
      setOtpauthUri("");
      setCode("");
      setEnabled(true);
      setNotice("Double authentification activée.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Code invalide.");
    } finally {
      setSubmitting(false);
    }
  }

  async function disable() {
    setError("");
    setNotice("");
    setSubmitting(true);
    try {
      await api("/auth/2fa/disable", token, {
        method: "POST",
        body: JSON.stringify({ password, code: disableCode }),
      });
      setPassword("");
      setDisableCode("");
      setEnabled(false);
      setNotice("Double authentification désactivée.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Désactivation impossible.");
    } finally {
      setSubmitting(false);
    }
  }

  async function copySetup() {
    try {
      await navigator.clipboard.writeText(otpauthUri);
      setNotice("Lien de configuration copié. Garde-le privé.");
    } catch {
      setError("Copie impossible sur ce navigateur. Tu peux saisir le secret manuellement.");
    }
  }

  async function resend() {
    setError("");
    setNotice("");
    try {
      await api("/auth/resend-verification", token, { method: "POST" });
      setNotice("Si ton adresse n'est pas encore vérifiée, un e-mail a été envoyé.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Envoi impossible.");
    }
  }

  return (
    <section className="community-hub">
      <div className="intro">
        <p>COMPTE ET PROTECTION</p>
        <h1>Sécurité</h1>
        <label>Protège ton compte AGORA.</label>
      </div>

      {error && <p className="form-error" role="alert">{error}</p>}
      {notice && <p className="success-note" role="status">{notice}</p>}

      <article className="feature-panel security-card">
        <div className="security-card-heading">
          <div>
            <span className="eyebrow">AUTHENTIFICATION</span>
            <h2>Double authentification</h2>
            <p>Utilise une application compatible TOTP comme Aegis, 2FAS ou Google Authenticator.</p>
          </div>
          <span className={enabled ? "security-state is-enabled" : "security-state"}>
            {loading ? "Vérification…" : enabled ? "Activée" : "Désactivée"}
          </span>
        </div>

        {loading ? (
          <p className="quiet">Vérification de la configuration…</p>
        ) : enabled ? (
          <div className="security-disable-form">
            <p>Ton compte demande maintenant un code temporaire à chaque nouvelle connexion.</p>
            <label htmlFor="two-factor-disable-password">Mot de passe actuel</label>
            <input id="two-factor-disable-password" type="password" autoComplete="current-password" value={password} onChange={event => setPassword(event.target.value)} />
            <label htmlFor="two-factor-disable-code">Code actuel de l’application</label>
            <input id="two-factor-disable-code" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} value={disableCode} onChange={event => setDisableCode(event.target.value.replace(/\D/g, "").slice(0, 6))} />
            <button type="button" className="quiet" disabled={submitting || password.length === 0 || disableCode.length !== 6} onClick={() => void disable()}>
              {submitting ? "Traitement…" : "Désactiver la double authentification"}
            </button>
          </div>
        ) : secret ? (
          <div className="security-setup-form">
            <p>Dans ton application, ajoute un compte AGORA avec ce secret. Ne le partage avec personne.</p>
            <label htmlFor="two-factor-secret">Secret de configuration</label>
            <input id="two-factor-secret" readOnly value={secret} onFocus={event => event.currentTarget.select()} />
            <button type="button" className="quiet" onClick={() => void copySetup()}>Copier le lien de configuration</button>
            <label htmlFor="two-factor-code">Code temporaire à 6 chiffres</label>
            <input id="two-factor-code" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} value={code} onChange={event => setCode(event.target.value.replace(/\D/g, "").slice(0, 6))} />
            <button type="button" disabled={submitting || code.length !== 6} onClick={() => void enable()}>
              {submitting ? "Vérification…" : "Confirmer et activer"}
            </button>
            <button type="button" className="quiet" disabled={submitting} onClick={() => { setSecret(""); setOtpauthUri(""); setCode(""); }}>
              Annuler la configuration
            </button>
          </div>
        ) : (
          <button type="button" disabled={submitting} onClick={() => void setup()}>
            {submitting ? "Préparation…" : "Configurer la double authentification"}
          </button>
        )}
      </article>

      <article className="feature-panel">
        <h2>Adresse e-mail</h2>
        <p>Tu peux demander un nouvel e-mail de vérification si nécessaire.</p>
        <button type="button" onClick={() => void resend()}>Renvoyer l’e-mail de vérification</button>
      </article>
    </section>
  );
}
