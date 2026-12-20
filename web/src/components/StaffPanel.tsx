import { useEffect, useState } from "react";
import { ModerationQueue } from "./ModerationQueue";
import { VerificationQueue } from "./VerificationQueue";
import { SupportInbox } from "./SupportInbox";

const API = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";
type StaffUser = { id:string; email:string; username:string; handle:string; verification_status:string; created_at:string; roles:string[] };
type EntitlementUser = {id:string;username:string;handle:string;email:string;premium:boolean};
type ManagedAccount = {id:string;username:string;handle:string;email:string;verification_status:string;roles:string[];suspended:boolean};
type ManagedServer = {id:string;name:string;description:string;visibility:string;category:string;owner:string;owner_handle:string};
type ManagedSuggestion = {id:string;title:string;category:string;description:string;status:string;staff_response:string;votes:number};
type AuditEvent = {id:string;actor_user_id:string;target_user_id:string|null;target_message_id:string|null;event_type:string;reason:string;details:string;created_at:string};
type Props = { token:string; roles:string[]; username:string };

function readableApiError(detail: unknown, fallback: string): string {
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail)) {
    const messages = detail.map((item) => {
      if (typeof item === "string") return item;
      if (item && typeof item === "object") {
        const entry = item as { msg?: unknown; loc?: unknown };
        const location = Array.isArray(entry.loc) ? entry.loc.filter((part) => typeof part === "string" || typeof part === "number").join(" → ") : "";
        const message = typeof entry.msg === "string" ? entry.msg : "Donnée invalide";
        return location ? `${location} : ${message}` : message;
      }
      return String(item);
    }).filter(Boolean);
    return messages.join(" ; ") || fallback;
  }
  if (detail && typeof detail === "object") {
    const value = detail as { message?: unknown; msg?: unknown; detail?: unknown };
    for (const candidate of [value.message, value.msg, value.detail]) {
      if (typeof candidate === "string" && candidate.trim()) return candidate;
    }
  }
  return fallback;
}

export function StaffPanel({token,roles,username}:Props) {
  const founder=roles.includes("founder"), admin=roles.includes("admin"), moderator=roles.includes("moderator");
  const [tab,setTab]=useState(founder?"overview":admin?"verification":"reports");
  const [users,setUsers]=useState<StaffUser[]>([]);
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [busy,setBusy]=useState("");
  const [query,setQuery]=useState("");
  const [selectedRole,setSelectedRole]=useState("moderator");
  const [entitlementUsers,setEntitlementUsers]=useState<EntitlementUser[]>([]);
  const [entitlementQuery,setEntitlementQuery]=useState("");
  const [serverId,setServerId]=useState("");
  const [boostQuantity,setBoostQuantity]=useState("1");
  const [managedAccounts,setManagedAccounts]=useState<ManagedAccount[]>([]);
  const [managedServers,setManagedServers]=useState<ManagedServer[]>([]);
  const [managedSuggestions,setManagedSuggestions]=useState<ManagedSuggestion[]>([]);
  const [managementQuery,setManagementQuery]=useState("");
  const [auditEvents,setAuditEvents]=useState<AuditEvent[]>([]);
  const [messageIdToDelete,setMessageIdToDelete]=useState("");
  const [messageDeleteReason,setMessageDeleteReason]=useState("");
  async function loadUsers(){
    setLoading(true);setError("");
    try { const r=await fetch(`${API}/api/v1/admin/users`,{headers:{Authorization:`Bearer ${token}`}});
      const data=await r.json();if(!r.ok)throw new Error(readableApiError(data.detail,"Chargement des comptes impossible."));setUsers(data);
    } catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");} finally{setLoading(false);}
  }
  useEffect(()=>{if(founder)void loadUsers();},[token,founder]);
  async function loadEntitlementUsers(){
    setLoading(true);setError("");
    try{const params=new URLSearchParams();if(entitlementQuery.trim())params.set("q",entitlementQuery.trim());
      const r=await fetch(`${API}/api/v1/admin/entitlements/users?${params}`,{headers:{Authorization:`Bearer ${token}`}});
      const data=await r.json();if(!r.ok)throw new Error(readableApiError(data.detail,"Chargement des membres impossible."));setEntitlementUsers(data);
    }catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setLoading(false);}
  }
  async function setPremium(member:EntitlementUser,active:boolean){
    setBusy(member.id+"premium");setError("");
    try{const r=await fetch(`${API}/api/v1/admin/entitlements/premium`,{method:"PUT",headers:{Authorization:`Bearer ${token}`,"Content-Type":"application/json"},body:JSON.stringify({user_id:member.id,active})});
      const data=await r.json().catch(()=>({}));if(!r.ok)throw new Error(readableApiError(data.detail,"Action refusée."));await loadEntitlementUsers();
    }catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy("");}
  }
  async function setBoost(member:EntitlementUser){
    setBusy(member.id+"boost");setError("");
    try{const r=await fetch(`${API}/api/v1/admin/entitlements/boost`,{method:"PUT",headers:{Authorization:`Bearer ${token}`,"Content-Type":"application/json"},body:JSON.stringify({user_id:member.id,server_id:serverId,quantity:Number(boostQuantity)})});
      const data=await r.json().catch(()=>({}));if(!r.ok)throw new Error(readableApiError(data.detail,"Attribution des boosts refusée."));setNotice("Boosts attribués à @"+member.handle+".");
    }catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy("");}
  }
  async function changeRole(userId:string,role:string,grant:boolean){
    setBusy(userId+role);setError("");
    try {const r=await fetch(grant?`${API}/api/v1/admin/roles`:`${API}/api/v1/admin/roles/${userId}/${role}`,{
      method:grant?"POST":"DELETE",headers:{Authorization:`Bearer ${token}`,"Content-Type":"application/json"},
      ...(grant?{body:JSON.stringify({user_id:userId,role})}:{})
    });const data=await r.json().catch(()=>({}));if(!r.ok)throw new Error(readableApiError(data.detail,"Modification du rôle refusée."));await loadUsers();
    }catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy("");}
  }

  async function loadAudit(){
    setLoading(true);setError("");
    try{const r=await fetch(`${API}/api/v1/admin/audit?limit=100`,{headers:{Authorization:`Bearer ${token}`}});
      const data=await r.json();if(!r.ok)throw new Error(readableApiError(data.detail,"Chargement du journal impossible."));setAuditEvents(data);
    }catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setLoading(false);}
  }
  async function founderDeleteMessage(){
    const id=messageIdToDelete.trim(),reason=messageDeleteReason.trim();
    if(!/^[0-9a-f-]{36}$/i.test(id)||reason.length<8){setError("Saisis un identifiant de message valide et un motif d'au moins 8 caractères.");return;}
    if(!window.confirm("Supprimer ce message de façon globale ?"))return;
    setBusy("global-message");setError("");
    try{const r=await fetch(`${API}/api/v1/admin/messages/${id}`,{method:"DELETE",headers:{Authorization:`Bearer ${token}`,"Content-Type":"application/json"},body:JSON.stringify({reason})});
      const data=await r.json().catch(()=>({}));if(!r.ok)throw new Error(readableApiError(data.detail,"Suppression refusée."));
      setNotice("Message supprimé et action inscrite au journal.");setMessageIdToDelete("");setMessageDeleteReason("");await loadAudit();
    }catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy("");}
  }

  async function loadManagement(kind:"accounts"|"servers"|"suggestions"){
    setLoading(true);setError("");
    try{
      const path=kind==="suggestions"?"/api/v1/suggestions":`/api/v1/admin/${kind}?${new URLSearchParams({q:managementQuery.trim()})}`;
      const r=await fetch(`${API}${path}`,{headers:{Authorization:`Bearer ${token}`}});
      const data=await r.json();if(!r.ok)throw new Error(readableApiError(data.detail,"Chargement impossible."));
      if(kind==="accounts")setManagedAccounts(data);else if(kind==="servers")setManagedServers(data);else setManagedSuggestions(data);
    }catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setLoading(false);}
  }
  async function accountAction(member:ManagedAccount,action:"suspend"|"restore"){
    if(action==="suspend"&&!window.confirm(`Suspendre définitivement @${member.handle} ?`))return;
    setBusy(member.id);setError("");
    try{const r=await fetch(`${API}/api/v1/admin/accounts/${member.id}/${action}`,{method:"POST",headers:{Authorization:`Bearer ${token}`}});
      const data=await r.json().catch(()=>({}));if(!r.ok)throw new Error(readableApiError(data.detail,"Action refusée."));
      await loadManagement("accounts");setNotice(action==="suspend"?"Compte suspendu.":"Compte réactivé.");
    }catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy("");}
  }

  async function deleteAccount(member:ManagedAccount){
    if(!window.confirm(`Supprimer les données d’identification de @${member.handle} ? Cette action est irréversible.`))return;
    setBusy(member.id);setError("");
    try{const r=await fetch(`${API}/api/v1/admin/accounts/${member.id}`,{method:"DELETE",headers:{Authorization:`Bearer ${token}`}});
      const data=await r.json().catch(()=>({}));if(!r.ok)throw new Error(readableApiError(data.detail,"Suppression refusée."));
      await loadManagement("accounts");setNotice("Compte anonymisé et accès révoqué.");
    }catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy("");}
  }
  async function removeServer(server:ManagedServer){
    if(!window.confirm(`Supprimer définitivement le serveur « ${server.name} » et son contenu ?`))return;
    setBusy(server.id);setError("");
    try{const r=await fetch(`${API}/api/v1/admin/servers/${server.id}`,{method:"DELETE",headers:{Authorization:`Bearer ${token}`}});
      const data=await r.json().catch(()=>({}));if(!r.ok)throw new Error(readableApiError(data.detail,"Suppression refusée."));
      await loadManagement("servers");setNotice("Serveur supprimé.");
    }catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy("");}
  }
  async function removeSuggestion(item:ManagedSuggestion){
    if(!window.confirm(`Supprimer la suggestion « ${item.title} » ?`))return;
    setBusy(item.id);setError("");
    try{const r=await fetch(`${API}/api/v1/admin/suggestions/${item.id}`,{method:"DELETE",headers:{Authorization:`Bearer ${token}`}});
      const data=await r.json().catch(()=>({}));if(!r.ok)throw new Error(readableApiError(data.detail,"Suppression refusée."));
      await loadManagement("suggestions");setNotice("Suggestion supprimée.");
    }catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy("");}
  }

  const filtered=users.filter(u=>[u.username,u.handle,u.email].some(v=>v.toLowerCase().includes(query.toLowerCase())));
  const stats={total:users.length,pending:users.filter(u=>u.verification_status==="pending").length,staff:users.filter(u=>u.roles.length>0).length};
  return <section className="staff-page">
    <div className="staff-hero"><div><p className="eyebrow">CENTRE DE CONTRÔLE · AGORA</p><h1>{founder?"Espace fondateur":admin?"Administration":"Modération"}</h1><p>Bonjour {username}, voici les outils de ton équipe.</p></div><span className="staff-role">{founder?"FONDATEUR":admin?"ADMINISTRATEUR":"MODÉRATEUR"}</span></div>
    <nav className="staff-tabs">
      {founder&&<button className={tab==="overview"?"active":""} onClick={()=>setTab("overview")}>Vue générale</button>}
      {founder&&<button className={tab==="staff"?"active":""} onClick={()=>setTab("staff")}>Équipe & rôles</button>}\n      {founder&&<button className={tab==="audit"?"active":""} onClick={()=>{setTab("audit");void loadAudit();}}>Journal & suppressions</button>}
      {(admin||founder)&&<button className={tab==="verification"?"active":""} onClick={()=>setTab("verification")}>Comptes</button>}
      {(admin||founder)&&<button className={tab==="entitlements"?"active":""} onClick={()=>{setTab("entitlements");void loadEntitlementUsers();}}>Premium & boosts</button>}
      {(admin||founder)&&<button className={tab==="accounts"?"active":""} onClick={()=>{setTab("accounts");void loadManagement("accounts");}}>Gestion des comptes</button>}
      {(admin||founder)&&<button className={tab==="servers"?"active":""} onClick={()=>{setTab("servers");void loadManagement("servers");}}>Serveurs</button>}
      {(admin||founder)&&<button className={tab==="suggestions"?"active":""} onClick={()=>{setTab("suggestions");void loadManagement("suggestions");}}>Suggestions</button>}
      <button className={tab==="reports"?"active":""} onClick={()=>setTab("reports")}>Signalements</button>
      <button className={tab==="support"?"active":""} onClick={()=>setTab("support")}>Assistance</button>
    </nav>
    {error&&<p className="form-error">{error}</p>}
    {notice&&<p className="success-note">{notice}</p>}
    {tab==="audit"&&founder&&<div className="staff-card">
      <div className="staff-card-head"><div><h2>Journal d’audit fondateur</h2><p>Les suppressions globales de messages sont tracées avec leur auteur et leur motif.</p></div><button onClick={()=>void loadAudit()}>Actualiser</button></div>
      <div className="staff-note"><strong>Suppression globale d’un message</strong><p>Cette action est réservée aux fondateurs. Elle masque le message sur tous les serveurs et conserve une trace d’audit.</p>
        <label>Identifiant UUID du message</label><input className="staff-search" value={messageIdToDelete} onChange={e=>setMessageIdToDelete(e.target.value)} placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"/>
        <label>Motif obligatoire</label><textarea className="staff-search" value={messageDeleteReason} onChange={e=>setMessageDeleteReason(e.target.value)} rows={3} placeholder="Explique pourquoi ce message doit être supprimé…"/>
        <button className="danger-button" disabled={!!busy||!messageIdToDelete.trim()||messageDeleteReason.trim().length<8} onClick={()=>void founderDeleteMessage()}>{busy==="global-message"?"Suppression…":"Supprimer le message"}</button>
      </div>
      {loading?<p>Chargement…</p>:auditEvents.map(event=><article className="staff-user" key={event.id}><div><strong>{event.event_type}</strong><p>{new Date(event.created_at).toLocaleString("fr-FR")} · acteur {event.actor_user_id}</p><span>Message : {event.target_message_id??"—"} · membre : {event.target_user_id??"—"}</span><p>{event.reason}</p></div></article>)}
      {!loading&&auditEvents.length===0&&<p>Aucune action enregistrée.</p>}
    </div>}
    {tab==="overview"&&founder&&<><div className="staff-stats">
      <article><small>MEMBRES</small><strong>{stats.total}</strong><span>Comptes enregistrés</span></article>
      <article><small>EN ATTENTE</small><strong>{stats.pending}</strong><span>À examiner</span></article>
      <article><small>ÉQUIPE</small><strong>{stats.staff}</strong><span>Comptes avec rôle staff</span></article>
    </div><div className="staff-note"><strong>Contrôle fondateur</strong><p>Les rôles sensibles sont attribués ici. Les modérateurs ne peuvent ni gérer les comptes du personnel ni modifier les rôles.</p><button onClick={()=>setTab("staff")}>Gérer l'équipe →</button></div></>}
    {tab==="staff"&&founder&&<div className="staff-card"><div className="staff-card-head"><div><h2>Gestion du personnel</h2><p>Seuls les fondateurs peuvent attribuer ou retirer les rôles administrateur et modérateur.</p></div><button onClick={()=>void loadUsers()}>Actualiser</button></div>
      <input className="staff-search" value={query} onChange={e=>setQuery(e.target.value)} placeholder="Rechercher un membre, identifiant ou e-mail…"/>
      {loading?<p>Chargement…</p>:filtered.map(u=><article className="staff-user" key={u.id}><div><strong>{u.username} <small>@{u.handle}</small></strong><p>{u.email}</p><span>{u.verification_status==="verified"?"Compte vérifié":u.verification_status==="pending"?"En attente":"Refusé"}</span></div><div className="staff-user-actions">{u.roles.filter(r=>r!=="founder").map(r=><button key={r} disabled={!!busy} onClick={()=>void changeRole(u.id,r,false)}>Retirer {r==="admin"?"admin":"modo"}</button>)}<select value={selectedRole} onChange={e=>setSelectedRole(e.target.value)}><option value="moderator">Modérateur</option><option value="admin">Administrateur</option></select><button disabled={!!busy||u.roles.includes(selectedRole)||u.roles.includes("founder")} onClick={()=>void changeRole(u.id,selectedRole,true)}>{busy===u.id+selectedRole?"…":"Attribuer"}</button></div></article>)}
      {!loading&&filtered.length===0&&<p>Aucun compte correspondant.</p>}
    </div>}
    {tab==="entitlements"&&(admin||founder)&&<div className="staff-card entitlement-admin">
      <div className="staff-card-head"><div><h2>Avantages des membres</h2><p>Attribue AGORA Plus sans paiement ou définis le nombre de boosts d'un membre sur un serveur. Ces actions sont réservées aux administrateurs et fondateurs.</p></div><button onClick={()=>void loadEntitlementUsers()}>Actualiser</button></div>
      <input className="staff-search" value={entitlementQuery} onChange={e=>setEntitlementQuery(e.target.value)} onKeyDown={e=>{if(e.key==="Enter")void loadEntitlementUsers();}} placeholder="Rechercher par nom, @identifiant ou e-mail…"/>
      <div className="entitlement-boost-config"><label>Identifiant du serveur pour les boosts</label><input value={serverId} onChange={e=>setServerId(e.target.value)} placeholder="UUID du serveur"/><label>Nombre de boosts à attribuer</label><input type="number" min="1" max="1000000" value={boostQuantity} onChange={e=>setBoostQuantity(e.target.value)}/></div>
      {loading?<p>Chargement…</p>:entitlementUsers.map(member=><article className="staff-user" key={member.id}>
        <div><strong>{member.username} <small>@{member.handle}</small></strong><p>{member.email}</p><span>{member.premium?"AGORA Plus actif":"Sans AGORA Plus"}</span></div>
        <div className="staff-user-actions"><button disabled={!!busy} onClick={()=>void setPremium(member,!member.premium)}>{busy===member.id+"premium"?"…":member.premium?"Retirer Plus":"Offrir Plus"}</button><button disabled={!!busy||!serverId.trim()||!/^\d+$/.test(boostQuantity)||Number(boostQuantity)<1||Number(boostQuantity)>1000000} onClick={()=>void setBoost(member)}>{busy===member.id+"boost"?"…":"Attribuer les boosts"}</button></div>
      </article>)}
      {!loading&&entitlementUsers.length===0&&<p>Aucun membre trouvé.</p>}
    </div>}

    {tab==="accounts"&&(admin||founder)&&<div className="staff-card"><div className="staff-card-head"><div><h2>Gestion des comptes</h2><p>Recherche, consultation et suspension des comptes. Les fondateurs sont protégés.</p></div><button onClick={()=>void loadManagement("accounts")}>Actualiser</button></div><input className="staff-search" value={managementQuery} onChange={e=>setManagementQuery(e.target.value)} onKeyDown={e=>{if(e.key==="Enter")void loadManagement("accounts");}} placeholder="Nom, identifiant ou e-mail…"/>{loading?<p>Chargement…</p>:managedAccounts.map(member=><article className="staff-user" key={member.id}><div><strong>{member.username} <small>@{member.handle}</small></strong><p>{member.email}</p><span>{member.roles.join(", ")||"Membre"} · {member.verification_status} · {member.suspended?"Suspendu":"Actif"}</span></div><div className="staff-user-actions"><button disabled={!!busy||member.roles.includes("founder")} onClick={()=>void accountAction(member,member.suspended?"restore":"suspend")}>{busy===member.id?"…":member.suspended?"Réactiver":"Suspendre"}</button><button className="danger-button" disabled={!!busy||member.roles.includes("founder")} onClick={()=>void deleteAccount(member)}>{busy===member.id?"…":"Supprimer"}</button></div></article>)}</div>}
    {tab==="servers"&&(admin||founder)&&<div className="staff-card"><div className="staff-card-head"><div><h2>Gestion des serveurs</h2><p>Consulte les communautés et supprime celles qui enfreignent les règles.</p></div><button onClick={()=>void loadManagement("servers")}>Actualiser</button></div><input className="staff-search" value={managementQuery} onChange={e=>setManagementQuery(e.target.value)} onKeyDown={e=>{if(e.key==="Enter")void loadManagement("servers");}} placeholder="Nom du serveur ou propriétaire…"/>{loading?<p>Chargement…</p>:managedServers.map(server=><article className="staff-user" key={server.id}><div><strong>{server.name}</strong><p>{server.category||"Sans catégorie"} · {server.visibility} · créé par @{server.owner_handle}</p><span>{server.description||"Aucune description"}</span></div><div className="staff-user-actions"><button className="danger-button" disabled={!!busy} onClick={()=>void removeServer(server)}>{busy===server.id?"Suppression…":"Supprimer"}</button></div></article>)}</div>}
    {tab==="suggestions"&&(admin||founder)&&<div className="staff-card"><div className="staff-card-head"><div><h2>Gestion des suggestions</h2><p>Consulte les idées proposées et supprime les doublons ou contenus inappropriés.</p></div><button onClick={()=>void loadManagement("suggestions")}>Actualiser</button></div>{loading?<p>Chargement…</p>:managedSuggestions.map(item=><article className="staff-user" key={item.id}><div><strong>{item.title}</strong><p>{item.category} · {item.status} · {item.votes} vote(s)</p><span>{item.description}</span></div><div className="staff-user-actions"><button className="danger-button" disabled={!!busy} onClick={()=>void removeSuggestion(item)}>{busy===item.id?"Suppression…":"Supprimer"}</button></div></article>)}{!loading&&managedSuggestions.length===0&&<p>Aucune suggestion.</p>}</div>}
    {tab==="verification"&&(admin||founder)&&<VerificationQueue token={token}/>} 
    {tab==="reports"&&(moderator||admin||founder)&&<ModerationQueue token={token}/>}
    {tab==="support"&&(moderator||admin||founder)&&<SupportInbox token={token}/>}
  </section>;
}
