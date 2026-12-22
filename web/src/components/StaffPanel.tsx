import { useEffect, useState } from "react";
import { ModerationQueue } from "./ModerationQueue";
import { VerificationQueue } from "./VerificationQueue";
import { SupportInbox } from "./SupportInbox";

const API = import.meta.env.VITE_API_URL ?? window.location.origin;
type StaffUser = { id:string; email:string; username:string; handle:string; verification_status:string; created_at:string; roles:string[] };
type EntitlementUser = {id:string;username:string;handle:string;email:string;premium:boolean};
type ManagedAccount = {id:string;username:string;handle:string;email:string;verification_status:string;roles:string[];suspended:boolean};
type ManagedServer = {id:string;name:string;description:string;visibility:string;category:string;owner:string;owner_handle:string};
type ManagedSuggestion = {id:string;title:string;category:string;description:string;status:string;staff_response:string;votes:number};
type AuditEvent = {id:string;actor_user_id:string;target_user_id:string|null;target_message_id:string|null;event_type:string;reason:string;details:string;created_at:string};
type SafetySanction = {id:string;target_user_id:string;type:string;reason:string;expires_at:string|null;revoked:boolean;created_at:string};
type DeletedAccount = {id:string;username:string;handle:string;email:string;reason:string;deleted_at:string};
type TrashItem = {id:string;message_id:string;content:string;reason:string;purge_at:string};
type Appeal = {id:string;user_id:string;message:string;status:string;created_at:string};
type SpamItem = {id:string;user_id:string;event_type:string;details:string;created_at:string};
type IPBanItem = {id:string;reason:string;expires_at:string|null;revoked:boolean;created_at:string};
type SessionItem = {id:string;created_at:string;expires_at:string;revoked:boolean};
type SafetyStats = {users:number;servers:number;messages:number;direct_messages:number;reports_open:number;active_sanctions:number};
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
  const [safetySanctions,setSafetySanctions]=useState<SafetySanction[]>([]);
  const [deletedAccounts,setDeletedAccounts]=useState<DeletedAccount[]>([]);
  const [trashItems,setTrashItems]=useState<TrashItem[]>([]);
  const [appeals,setAppeals]=useState<Appeal[]>([]);
  const [spamItems,setSpamItems]=useState<SpamItem[]>([]);
  const [ipBans,setIpBans]=useState<IPBanItem[]>([]);
  const [safetyStats,setSafetyStats]=useState<SafetyStats|null>(null);
  const [maintenance,setMaintenance]=useState(false);
  const [sessionUserId,setSessionUserId]=useState("");
  const [sessionRows,setSessionRows]=useState<SessionItem[]>([]);
  const [badgeTarget,setBadgeTarget]=useState("");
  const [badgeKey,setBadgeKey]=useState("entraide");
  const [badgeReason,setBadgeReason]=useState("");
  const [sanctionTarget,setSanctionTarget]=useState("");
  const [sanctionType,setSanctionType]=useState("temporary_ban");
  const [sanctionReason,setSanctionReason]=useState("");
  const [sanctionDuration,setSanctionDuration]=useState("24");
  const [ipAddress,setIpAddress]=useState("");
  const [ipBanReason,setIpBanReason]=useState("");
  const [ipBanDuration,setIpBanDuration]=useState("");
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
    try{const r=await fetch(`${API}/api/v1/admin/staff-audit`,{headers:{Authorization:`Bearer ${token}`}});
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

  async function loadSafety(){
    setLoading(true);setError("");
    try{
      const paths=["sanctions","deleted-accounts","message-trash","appeals","statistics","spam-events","ip-bans"];
      const values=await Promise.all(paths.map(async path=>{const r=await fetch(`${API}/api/v1/admin/${path}`,{headers:{Authorization:`Bearer ${token}`}});const d=await r.json();if(!r.ok)throw new Error(readableApiError(d.detail,"Chargement du centre de sécurité impossible."));return d;}));
      setSafetySanctions(values[0]);setDeletedAccounts(values[1]);setTrashItems(values[2]);setAppeals(values[3]);setSafetyStats(values[4]);setSpamItems(values[5]);setIpBans(values[6]);
      const maintenanceResponse=await fetch(`${API}/api/v1/admin/maintenance`,{headers:{Authorization:`Bearer ${token}`}});const maintenanceData=await maintenanceResponse.json();if(maintenanceResponse.ok)setMaintenance(!!maintenanceData.maintenance);
    }catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setLoading(false);}
  }
  async function createSanction(){
    if(!sanctionTarget.trim()||sanctionReason.trim().length<8){setError("Identifiant du membre et motif obligatoire.");return;}
    setBusy("sanction");setError("");
    try{const r=await fetch(`${API}/api/v1/admin/users/${sanctionTarget}/sanctions`,{method:"POST",headers:{Authorization:`Bearer ${token}`,"Content-Type":"application/json"},body:JSON.stringify({sanction_type:sanctionType,reason:sanctionReason,duration_hours:["temporary_ban","temporary_restriction"].includes(sanctionType)?Number(sanctionDuration):null})});const d=await r.json();if(!r.ok)throw new Error(readableApiError(d.detail,"Sanction refusée."));setNotice("Sanction appliquée. Adhésions expulsées : "+(d.expelled_memberships??0));setSanctionReason("");await loadSafety();}catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy("");}
  }
  async function createIPBan(){
    if(!sanctionTarget.trim()||!ipAddress.trim()||ipBanReason.trim().length<8){setError("Identifiant, adresse IP et motif obligatoires.");return;}
    setBusy("ipban");setError("");
    try{const r=await fetch(`${API}/api/v1/admin/users/${sanctionTarget}/ip-ban`,{method:"POST",headers:{Authorization:`Bearer ${token}`,"Content-Type":"application/json"},body:JSON.stringify({address:ipAddress,reason:ipBanReason,duration_hours:ipBanDuration?Number(ipBanDuration):null})});const d=await r.json();if(!r.ok)throw new Error(readableApiError(d.detail,"Blocage IP refusé."));setNotice("Blocage IP enregistré sous forme d'empreinte chiffrée.");setIpAddress("");setIpBanReason("");setIpBanDuration("");await loadSafety();}catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy("");}
  }
  async function revokeSanction(id:string){
    if(!window.confirm("Lever cette sanction et restaurer les anciennes adhésions si possible ?"))return;
    setBusy(id);setError("");
    try{const r=await fetch(`${API}/api/v1/admin/sanctions/${id}/revoke`,{method:"POST",headers:{Authorization:`Bearer ${token}`}});const d=await r.json();if(!r.ok)throw new Error(readableApiError(d.detail,"Action refusée."));setNotice("Sanction levée. Adhésions restaurées : "+(d.restored_memberships??0));await loadSafety();}catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy("");}
  }
  async function restoreTrash(id:string){
    setBusy(id);setError("");
    try{const r=await fetch(`${API}/api/v1/admin/message-trash/${id}/restore`,{method:"POST",headers:{Authorization:`Bearer ${token}`}});const d=await r.json();if(!r.ok)throw new Error(readableApiError(d.detail,"Restauration refusée."));await loadSafety();}catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy("");}
  }
  async function decideAppeal(id:string,status:"accepted"|"rejected"){
    const response=window.prompt("Réponse destinée au membre (5 caractères minimum) :");
    if(!response||response.trim().length<5)return;
    setBusy(id);setError("");
    try{const r=await fetch(`${API}/api/v1/admin/appeals/${id}/decision`,{method:"POST",headers:{Authorization:`Bearer ${token}`,"Content-Type":"application/json"},body:JSON.stringify({status,staff_response:response})});const d=await r.json();if(!r.ok)throw new Error(readableApiError(d.detail,"Décision refusée."));await loadSafety();}catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy("");}
  }
  async function revokeIPBan(id:string){
    setBusy(id);setError("");
    try{const r=await fetch(`${API}/api/v1/admin/ip-bans/${id}/revoke`,{method:"POST",headers:{Authorization:`Bearer ${token}`}});const d=await r.json();if(!r.ok)throw new Error(readableApiError(d.detail,"Levée refusée."));await loadSafety();}catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy("");}
  }
  async function loadSessions(){
    if(!/^[0-9a-f-]{36}$/i.test(sessionUserId)){setError("Saisis un UUID de compte valide.");return;}
    setLoading(true);setError("");
    try{const r=await fetch(`${API}/api/v1/admin/sessions/${sessionUserId}`,{headers:{Authorization:`Bearer ${token}`}});const d=await r.json();if(!r.ok)throw new Error(readableApiError(d.detail,"Chargement des sessions refusé."));setSessionRows(d);}catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setLoading(false);}
  }
  async function revokeSession(id:string){
    setBusy(id);setError("");
    try{const r=await fetch(`${API}/api/v1/admin/sessions/${id}`,{method:"DELETE",headers:{Authorization:`Bearer ${token}`}});const d=await r.json();if(!r.ok)throw new Error(readableApiError(d.detail,"Déconnexion refusée."));await loadSessions();}catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy("");}
  }

  async function awardBadge(){
    if(!badgeTarget.trim()||!badgeReason.trim()){setError("Compte et motif du badge obligatoires.");return;}
    setBusy("badge");setError("");
    try{const r=await fetch(`${API}/api/v1/workspace/badges/${badgeTarget}/${encodeURIComponent(badgeKey)}?reason=${encodeURIComponent(badgeReason)}`,{method:"POST",headers:{Authorization:`Bearer ${token}`}});const d=await r.json();if(!r.ok)throw new Error(readableApiError(d.detail,"Attribution refusée."));setNotice("Badge attribué.");setBadgeReason("");}catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy("");}
  }
  async function setMaintenanceMode(enabled:boolean){
    setBusy("maintenance");setError("");
    try{const r=await fetch(`${API}/api/v1/admin/maintenance?enabled=${enabled}`,{method:"POST",headers:{Authorization:`Bearer ${token}`}});const d=await r.json();if(!r.ok)throw new Error(readableApiError(d.detail,"Modification refusée."));setMaintenance(enabled);setNotice(enabled?"Mode maintenance activé.":"Mode maintenance désactivé.");}catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy("");}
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
    const reason=window.prompt("Motif de suppression du compte (8 caractères minimum) :");
    if(!reason||reason.trim().length<8)return;
    if(!window.confirm(`Archiver et anonymiser @${member.handle} ? Cette action est irréversible.`))return;
    setBusy(member.id);setError("");
    try{const r=await fetch(`${API}/api/v1/admin/users/${member.id}/delete-account`,{method:"POST",headers:{Authorization:`Bearer ${token}`,"Content-Type":"application/json"},body:JSON.stringify({reason})});
      const data=await r.json().catch(()=>({}));if(!r.ok)throw new Error(readableApiError(data.detail,"Suppression refusée."));
      await loadManagement("accounts");setNotice("Compte anonymisé et ajouté à la catégorie des comptes supprimés.");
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
      {founder&&<button className={tab==="staff"?"active":""} onClick={()=>setTab("staff")}>Équipe & rôles</button>}
      {founder&&<button className={tab==="audit"?"active":""} onClick={()=>{setTab("audit");void loadAudit();}}>Journal & suppressions</button>}
      {founder&&<button className={tab==="safety"?"active":""} onClick={()=>{setTab("safety");void loadSafety();}}>Sécurité & sanctions</button>}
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
    {tab==="safety"&&founder&&<div className="staff-card">
      <div className="staff-card-head"><div><h2>Sécurité et administration</h2><p>Sanctions, comptes supprimés, recours, anti-spam, sessions et maintenance.</p></div><button onClick={()=>void loadSafety()}>Actualiser</button></div>
      {safetyStats&&<div className="staff-stats"><article><small>COMPTES</small><strong>{safetyStats.users}</strong></article><article><small>SERVEURS</small><strong>{safetyStats.servers}</strong></article><article><small>MESSAGES</small><strong>{safetyStats.messages}</strong></article><article><small>SIGNAL. OUVERTS</small><strong>{safetyStats.reports_open}</strong></article></div>}
      <div className="staff-note"><strong>Mode maintenance</strong><p>Bloque l'accès des membres à l'application, tout en laissant l'équipe accéder aux outils de gestion.</p><button disabled={!!busy} onClick={()=>void setMaintenanceMode(!maintenance)}>{maintenance?"Désactiver la maintenance":"Activer la maintenance"}</button></div>
      <div className="staff-note"><strong>Sanctionner un compte</strong>
        <label>UUID du membre</label><input className="staff-search" value={sanctionTarget} onChange={e=>setSanctionTarget(e.target.value)} placeholder="UUID du compte"/>
        <label>Type de sanction</label><select value={sanctionType} onChange={e=>setSanctionType(e.target.value)}><option value="temporary_ban">Bannissement temporaire</option><option value="permanent_ban">Bannissement définitif</option><option value="warning">Avertissement</option><option value="temporary_restriction">Restriction temporaire</option></select>
        {["temporary_ban","temporary_restriction"].includes(sanctionType)&&<label>Durée en heures<input type="number" min="1" max="8760" value={sanctionDuration} onChange={e=>setSanctionDuration(e.target.value)}/></label>}
        <label>Motif</label><textarea className="staff-search" value={sanctionReason} onChange={e=>setSanctionReason(e.target.value)} rows={2}/>
        <button className="danger-button" disabled={!!busy||!sanctionTarget.trim()||sanctionReason.trim().length<8} onClick={()=>void createSanction()}>Appliquer la sanction et expulser</button>
      </div>
      <div className="staff-note"><strong>Bannissement IP (fondateur)</strong><p>L'adresse est transformée en empreinte HMAC et n'est pas réaffichée. Nécessite AGORA_IP_BAN_SECRET et la configuration du proxy de confiance.</p>
        <label>Adresse IP</label><input className="staff-search" value={ipAddress} onChange={e=>setIpAddress(e.target.value)} placeholder="Adresse IP à bloquer"/>
        <label>Durée en heures (laisser vide pour définitif)</label><input className="staff-search" type="number" min="1" max="8760" value={ipBanDuration} onChange={e=>setIpBanDuration(e.target.value)}/><label>Motif</label><textarea className="staff-search" value={ipBanReason} onChange={e=>setIpBanReason(e.target.value)} rows={2}/>
        <button className="danger-button" disabled={!!busy||!sanctionTarget.trim()||!ipAddress.trim()||ipBanReason.trim().length<8} onClick={()=>void createIPBan()}>Bloquer cette IP</button>
      </div>
      <div className="staff-note"><strong>Attribuer un badge communautaire</strong><label>UUID du membre</label><input className="staff-search" value={badgeTarget} onChange={e=>setBadgeTarget(e.target.value)} placeholder="UUID du compte"/><label>Badge</label><select value={badgeKey} onChange={e=>setBadgeKey(e.target.value)}><option value="entraide">Entraide</option><option value="contribution">Contribution</option><option value="revision">Révisions</option><option value="bienveillance">Bienveillance</option><option value="evenement">Événement</option></select><label>Motif</label><input className="staff-search" value={badgeReason} onChange={e=>setBadgeReason(e.target.value)} placeholder="Pourquoi ce badge ?"/><button disabled={!!busy||!badgeTarget.trim()||!badgeReason.trim()} onClick={()=>void awardBadge()}>Attribuer le badge</button></div>
      <h3>Sanctions actives et historiques</h3>{safetySanctions.map(x=><article className="staff-user" key={x.id}><div><strong>{x.type} · @{x.target_user_id.slice(0,8)}</strong><p>{x.reason}</p><span>{x.revoked?"Levée":x.expires_at?"Expire le "+new Date(x.expires_at).toLocaleString("fr-FR"):"Sans expiration"}</span></div>{!x.revoked&&<button disabled={!!busy} onClick={()=>void revokeSanction(x.id)}>Lever</button>}</article>)}
      <h3>Comptes supprimés</h3>{deletedAccounts.map(x=><article className="staff-user" key={x.id}><div><strong>{x.username} · @{x.handle}</strong><p>Empreinte e-mail : {x.email.slice(0,24)}…</p><span>{x.reason} · {new Date(x.deleted_at).toLocaleString("fr-FR")}</span></div></article>)}
      <h3>Corbeille de modération (rétention 30 jours)</h3>{trashItems.map(x=><article className="staff-user" key={x.id}><div><strong>{x.content.slice(0,100)}</strong><p>{x.reason}</p><span>Expire le {new Date(x.purge_at).toLocaleString("fr-FR")}</span></div><button disabled={!!busy} onClick={()=>void restoreTrash(x.id)}>Restaurer</button></article>)}
      <h3>Recours de sanctions</h3>{appeals.map(x=><article className="staff-user" key={x.id}><div><strong>Compte {x.user_id.slice(0,8)} · {x.status}</strong><p>{x.message}</p></div>{x.status==="pending"&&<div className="staff-user-actions"><button disabled={!!busy} onClick={()=>void decideAppeal(x.id,"accepted")}>Accepter</button><button className="danger-button" disabled={!!busy} onClick={()=>void decideAppeal(x.id,"rejected")}>Refuser</button></div>}</article>)}
      <h3>Alertes anti-spam</h3>{spamItems.map(x=><article className="staff-user" key={x.id}><div><strong>{x.event_type} · {x.user_id.slice(0,8)}</strong><p>{x.details}</p><span>{new Date(x.created_at).toLocaleString("fr-FR")}</span></div></article>)}
      <h3>Bannissements IP</h3>{ipBans.map(x=><article className="staff-user" key={x.id}><div><strong>{x.revoked?"Levée":"Actif"}</strong><p>{x.reason}</p><span>{x.expires_at?new Date(x.expires_at).toLocaleString("fr-FR"):"Sans expiration"}</span></div>{!x.revoked&&<button disabled={!!busy} onClick={()=>void revokeIPBan(x.id)}>Lever</button>}</article>)}
      <h3>Sessions des membres</h3><div className="staff-note"><label>UUID du compte</label><input className="staff-search" value={sessionUserId} onChange={e=>setSessionUserId(e.target.value)} placeholder="UUID du compte à contrôler"/><button onClick={()=>void loadSessions()}>Afficher les sessions</button></div>
      {sessionRows.map(x=><article className="staff-user" key={x.id}><div><strong>{x.revoked?"Révoquée":"Active"}</strong><p>Créée le {new Date(x.created_at).toLocaleString("fr-FR")}</p><span>Expire le {new Date(x.expires_at).toLocaleString("fr-FR")}</span></div>{!x.revoked&&<button className="danger-button" disabled={!!busy} onClick={()=>void revokeSession(x.id)}>Déconnecter</button>}</article>)}
    </div>}
    {tab==="overview"&&founder&&<><div className="staff-stats">
      <article><small>MEMBRES</small><strong>{stats.total}</strong><span>Comptes enregistrés</span></article>
      <article><small>EN ATTENTE</small><strong>{stats.pending}</strong><span>À examiner</span></article>
      <article><small>ÉQUIPE</small><strong>{stats.staff}</strong><span>Comptes avec rôle staff</span></article>
      {safetyStats&&<><article><small>SIGNAL. OUVERTS</small><strong>{safetyStats.reports_open}</strong><span>Dossiers à examiner</span></article><article><small>SANCTIONS ACTIVES</small><strong>{safetyStats.active_sanctions}</strong><span>Mesures en cours</span></article></>}
    </div><div className="staff-note"><strong>Contrôle fondateur</strong><p>Les rôles sensibles sont attribués ici. Les modérateurs ne peuvent ni gérer les comptes du personnel ni modifier les rôles.</p><button onClick={()=>setTab("staff")}>Gérer l'équipe →</button> <button onClick={()=>{setTab("safety");void loadSafety();}}>Ouvrir le centre de sécurité →</button></div></>}
    {tab==="staff"&&founder&&<div className="staff-card"><div className="staff-card-head"><div><h2>Gestion du personnel</h2><p>Les fondateurs attribuent les rôles AGORA et les rôles officiels de la communauté scolaire.</p></div><button onClick={()=>void loadUsers()}>Actualiser</button></div>
      <input className="staff-search" value={query} onChange={e=>setQuery(e.target.value)} placeholder="Rechercher un membre, identifiant ou e-mail…"/>
      {loading?<p>Chargement…</p>:filtered.map(u=><article className="staff-user" key={u.id}><div><strong>{u.username} <small>@{u.handle}</small></strong><p>{u.email}</p><span>{u.verification_status==="verified"?"Compte vérifié":u.verification_status==="pending"?"En attente":"Refusé"}</span></div><div className="staff-user-actions">{u.roles.filter(r=>r!=="founder").map(r=><button key={r} disabled={!!busy} onClick={()=>void changeRole(u.id,r,false)}>Retirer {({admin:"admin",moderator:"modo",teacher:"professeur",cpe:"CPE",school_admin:"direction",school_staff:"personnel",parent:"parent"} as Record<string,string>)[r]??r}</button>)}<select value={selectedRole} onChange={e=>setSelectedRole(e.target.value)}><option value="moderator">Modérateur AGORA</option><option value="admin">Administrateur AGORA</option><option value="teacher">Professeur</option><option value="cpe">CPE</option><option value="school_admin">Direction</option><option value="school_staff">Personnel scolaire</option><option value="parent">Parent</option></select><button disabled={!!busy||u.roles.includes(selectedRole)||u.roles.includes("founder")} onClick={()=>void changeRole(u.id,selectedRole,true)}>{busy===u.id+selectedRole?"…":"Attribuer"}</button></div></article>)}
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
