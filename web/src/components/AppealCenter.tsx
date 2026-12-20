import { useEffect, useState } from "react";
const API=import.meta.env.VITE_API_URL??window.location.origin;
type Sanction={id:string;type:string;reason:string;expires_at:string|null;created_at:string};
export function AppealCenter({token}:{token:string}){
 const [rows,setRows]=useState<Sanction[]>([]),[message,setMessage]=useState(""),[error,setError]=useState(""),[notice,setNotice]=useState(""),[busy,setBusy]=useState(false);
 async function load(){try{const r=await fetch(API+"/api/v1/workspace/my-sanctions",{headers:{Authorization:"Bearer "+token}});const d=await r.json();if(!r.ok)throw new Error(d.detail??"Chargement impossible.");setRows(d);}catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}}
 useEffect(()=>{void load();},[token]);
 async function submit(){if(message.trim().length<20){setError("Explique ta demande en au moins 20 caractères.");return;}setBusy(true);setError("");setNotice("");
  try{const r=await fetch(API+"/api/v1/workspace/appeals",{method:"POST",headers:{Authorization:"Bearer "+token,"Content-Type":"application/json"},body:JSON.stringify({message})});const d=await r.json();if(!r.ok)throw new Error(d.detail??"Envoi impossible.");setNotice("Ton recours a été transmis à l'équipe AGORA.");setMessage("");}
  catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setBusy(false);}
 }
 return <section className="appeal-center"><p className="eyebrow">ASSISTANCE ET ÉQUITÉ</p><h1>Mes sanctions et recours</h1><p>Consulte les sanctions actives et explique à l'équipe pourquoi tu souhaites qu'une décision soit réexaminée.</p>
 {error&&<p className="form-error">{error}</p>}{notice&&<p className="success-note">{notice}</p>}
 {rows.length===0?<article className="feature-panel"><strong>Aucune sanction active</strong><p>Ton compte ne présente aucune sanction en cours.</p></article>:rows.map(x=><article className="feature-panel" key={x.id}><strong>{x.type==="temporary_ban"?"Bannissement temporaire":x.type==="permanent_ban"?"Bannissement définitif":x.type}</strong><p>{x.reason}</p><small>{x.expires_at?"Expiration : "+new Date(x.expires_at).toLocaleString("fr-FR"):"Sans date d'expiration"}</small></article>)}
 {rows.length>0&&<article className="feature-panel"><h2>Contester une sanction</h2><textarea value={message} onChange={e=>setMessage(e.target.value)} maxLength={2000} rows={5} placeholder="Explique calmement la situation et ajoute les éléments utiles…"/><button disabled={busy||message.trim().length<20} onClick={()=>void submit()}>{busy?"Envoi…":"Envoyer mon recours"}</button></article>}
 </section>;
}
