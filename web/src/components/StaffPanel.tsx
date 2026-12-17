import { useEffect, useState } from "react";
import { ModerationQueue } from "./ModerationQueue";
import { VerificationQueue } from "./VerificationQueue";
import { SupportInbox } from "./SupportInbox";

const API = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";
type StaffUser = { id:string; email:string; username:string; handle:string; verification_status:string; created_at:string; roles:string[] };
type Props = { token:string; roles:string[]; username:string };

export function StaffPanel({token,roles,username}:Props) {
  const founder=roles.includes("founder"), admin=roles.includes("admin"), moderator=roles.includes("moderator");
  const [tab,setTab]=useState(founder?"overview":admin?"verification":"reports");
  const [users,setUsers]=useState<StaffUser[]>([]);
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState("");
  const [busy,setBusy]=useState("");
  const [query,setQuery]=useState("");
  const [selectedRole,setSelectedRole]=useState("moderator");
  async function loadUsers(){
    setLoading(true);setError("");
    try { const r=await fetch(`${API}/api/v1/admin/users`,{headers:{Authorization:`Bearer ${token}`}});
      const data=await r.json();if(!r.ok)throw new Error(data.detail??"Chargement des comptes impossible.");setUsers(data);
    } catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");} finally{setLoading(false);}
  }
  useEffect(()=>{if(founder)void loadUsers();},[token,founder]);
  async function changeRole(userId:string,role:string,grant:boolean){
    setBusy(userId+role);setError("");
    try {const r=await fetch(grant?`${API}/api/v1/admin/roles`:`${API}/api/v1/admin/roles/${userId}/${role}`,{
      method:grant?"POST":"DELETE",headers:{Authorization:`Bearer ${token}`,"Content-Type":"application/json"},
      ...(grant?{body:JSON.stringify({user_id:userId,role})}:{})
    });const data=await r.json().catch(()=>({}));if(!r.ok)throw new Error(data.detail??"Action refusée.");await loadUsers();
    }catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy("");}
  }
  const filtered=users.filter(u=>[u.username,u.handle,u.email].some(v=>v.toLowerCase().includes(query.toLowerCase())));
  const stats={total:users.length,pending:users.filter(u=>u.verification_status==="pending").length,staff:users.filter(u=>u.roles.length>0).length};
  return <section className="staff-page">
    <div className="staff-hero"><div><p className="eyebrow">CENTRE DE CONTRÔLE · AGORA</p><h1>{founder?"Espace fondateur":admin?"Administration":"Modération"}</h1><p>Bonjour {username}, voici les outils de ton équipe.</p></div><span className="staff-role">{founder?"FONDATEUR":admin?"ADMINISTRATEUR":"MODÉRATEUR"}</span></div>
    <nav className="staff-tabs">
      {founder&&<button className={tab==="overview"?"active":""} onClick={()=>setTab("overview")}>Vue générale</button>}
      {founder&&<button className={tab==="staff"?"active":""} onClick={()=>setTab("staff")}>Équipe & rôles</button>}
      {(admin||founder)&&<button className={tab==="verification"?"active":""} onClick={()=>setTab("verification")}>Comptes</button>}
      <button className={tab==="reports"?"active":""} onClick={()=>setTab("reports")}>Signalements</button>
      <button className={tab==="support"?"active":""} onClick={()=>setTab("support")}>Assistance</button>
    </nav>
    {error&&<p className="form-error">{error}</p>}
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
    {tab==="verification"&&(admin||founder)&&<VerificationQueue token={token}/>}
    {tab==="reports"&&(moderator||admin||founder)&&<ModerationQueue token={token}/>}
    {tab==="support"&&(moderator||admin||founder)&&<SupportInbox token={token}/>}
  </section>;
}
