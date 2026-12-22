import { FormEvent, useEffect, useState } from "react";

const API = import.meta.env.VITE_API_URL ?? window.location.origin;
async function api<T>(path:string, token:string, init?:RequestInit):Promise<T>{
  const response=await fetch(`${API}/api/v1/features${path}`,{...init,headers:{...(init?.body instanceof FormData?{}:{"Content-Type":"application/json"}),Authorization:`Bearer ${token}`,...init?.headers}});
  const raw=await response.text();
  let body:any={};
  try{body=raw?JSON.parse(raw):{};}catch{body={raw};}
  if(!response.ok){
    const detail=typeof body.detail==="string"?body.detail:typeof body.message==="string"?body.message:typeof body.raw==="string"&&body.raw?body.raw.slice(0,500):"Aucun détail fourni par le serveur.";
    throw new Error(`Erreur API ${response.status} sur ${path} : ${detail}`);
  }
  return body as T;
}
type Classroom={id:string;name:string;grade:string;section:number;school_year:string;establishment:string;server_id?:string|null};
type Resource={id:string;title:string;subject:string;grade:string;description:string;url:string};
export function FeatureCenter({token,roles}:{token:string;roles:string[]}){
  const admin=roles.some(r=>r==="admin"||r==="founder");
  const [classes,setClasses]=useState<Classroom[]>([]);const [mine,setMine]=useState<{classroom:Classroom|null;is_delegate:boolean;server_id?:string|null}>({classroom:null,is_delegate:false,server_id:null});
  const [selected,setSelected]=useState("");const [members,setMembers]=useState<{id:string;username:string;handle:string;delegate:boolean}[]>([]);
  const [resources,setResources]=useState<Resource[]>([]);
  const [grade,setGrade]=useState("3e");const [section,setSection]=useState("1");const [year,setYear]=useState("2026-2027");
  const [preferredAt,setPreferredAt]=useState("");const [title,setTitle]=useState("");const [subject,setSubject]=useState("Mathématiques");const [resourceGrade,setResourceGrade]=useState("3e");const [description,setDescription]=useState("");const [url,setUrl]=useState("");
  const [colors,setColors]=useState({accent_color:"#8275d8",background_color:"#17171c",text_color:"#ececf0"});
  const [notice,setNotice]=useState("");const [error,setError]=useState("");
  async function load(){
    setError("");
    // Les classes sont chargées indépendamment des ressources et de l’apparence.
    try{
      const [c,m]=await Promise.all([
        api<Classroom[]>("/classes",token),
        api<typeof mine>("/classes/me",token)
      ]);
      setClasses(c);
      setMine(m);
      if(m.classroom)setSelected(m.classroom.id);
    }catch(e){
      setError(e instanceof Error?e.message:"Chargement des classes impossible.");
    }
    const optional=await Promise.allSettled([
      api<Resource[]>("/resources",token),
      api<typeof colors>("/profile/appearance",token)
    ]);
    if(optional[0].status==="fulfilled")setResources(optional[0].value);
    if(optional[1].status==="fulfilled")setColors(optional[1].value);
  }
  useEffect(()=>{void load();},[token]);
  async function enroll(){setError("");try{await api("/classes/me",token,{method:"POST",body:JSON.stringify({classroom_id:selected})});setNotice("Tu as rejoint ta classe.");await load();}catch(e){setError(e instanceof Error?e.message:"Inscription impossible.");}}
  async function createClass(e:FormEvent){
    e.preventDefault();setError("");setNotice("");
    try{
      await api("/admin/classes",token,{method:"POST",body:JSON.stringify({school_year:year,grade,section:Number(section),establishment:"Établissement AGORA"})});
      setNotice("Classe créée.");await load();
    }catch(e){
      const message=e instanceof Error?e.message:"Création impossible.";
      if(message.toLowerCase().includes("existe déjà")){
        await load();
        setNotice("Cette classe existe déjà : la liste a été actualisée. Sélectionne-la dans la liste ci-dessous.");
        setSelected("");
      }else setError(message);
    }
  }
  async function loadMembers(id:string){setSelected(id);try{setMembers(await api(`/admin/classes/${id}/members`,token));}catch(e){setError(e instanceof Error?e.message:"Membres indisponibles.");}}
  async function appoint(id:string){if(!selected)return;try{await api(`/admin/classes/${selected}/delegates`,token,{method:"POST",body:JSON.stringify({user_id:id})});setNotice("Délégué nommé par l'administration.");await loadMembers(selected);}catch(e){setError(e instanceof Error?e.message:"Nomination impossible.");}}
  async function removeDelegate(id:string){if(!selected)return;try{await api(`/admin/classes/${selected}/delegates/${id}`,token,{method:"DELETE"});await loadMembers(selected);}catch(e){setError(e instanceof Error?e.message:"Retrait impossible.");}}
  async function saveColors(e:FormEvent){e.preventDefault();try{await api("/profile/appearance",token,{method:"PUT",body:JSON.stringify(colors)});setNotice("Personnalisation enregistrée.");}catch(e){setError(e instanceof Error?e.message:"Personnalisation impossible.");}}
  async function uploadAnimated(kind:"avatar"|"banner",file:File){try{const form=new FormData();form.append("file",file);await api("/profile/animated-assets/"+kind,token,{method:"POST",body:form});setNotice(kind==="avatar"?"Avatar animé envoyé.":"Bannière animée envoyée.");}catch(e){setError(e instanceof Error?e.message:"Envoi impossible.");}}
  async function addResource(e:FormEvent){e.preventDefault();try{await api("/resources",token,{method:"POST",body:JSON.stringify({title,subject,grade:resourceGrade,description,resource_url:url})});setTitle("");setDescription("");setUrl("");setNotice("Fiche ajoutée à la bibliothèque.");await load();}catch(e){setError(e instanceof Error?e.message:"Ajout impossible.");}}
  return <section className="feature-center">
    <div className="intro"><p>ESPACE ÉLÈVES</p><h1>Classes & outils</h1><label>Groupes de classe, personnalisation et ressources de révision. Toutes les fonctionnalités sont gratuites.</label></div>
    {error&&<p className="form-error" role="alert">{error}</p>}{notice&&<p className="success-note" role="status">{notice}</p>}
    <section className="feature-panel class-server-panel"><h2>Mon serveur de classe</h2>{mine.classroom?<><p>Tu es membre du serveur privé <strong>{mine.classroom.name}</strong> · {mine.classroom.school_year}{mine.is_delegate?" · Délégué de classe":""}.</p><p>Retrouve les salons, les discussions, les fichiers et les espaces vocaux de ta classe au même endroit que tes autres serveurs AGORA.</p><button disabled={!mine.server_id&&!mine.classroom.server_id} onClick={()=>{const id=mine.server_id??mine.classroom?.server_id;if(id)window.location.assign(`/servers/${id}`);}}>Ouvrir le serveur de ma classe ↗</button></>:<><p>Choisis ta classe pour rejoindre automatiquement son serveur privé. Seuls les élèves inscrits dans cette classe pourront y accéder.</p><select value={selected} onChange={e=>setSelected(e.target.value)}><option value="">Choisir une classe</option>{classes.map(c=><option key={c.id} value={c.id}>{c.name} · {c.school_year}</option>)}</select><button disabled={!selected} onClick={()=>void enroll()}>Rejoindre le serveur de ma classe</button></>}</section>
    {admin&&<section className="feature-panel"><h2>Administration des classes</h2><form className="inline-form" onSubmit={createClass}><input value={year} onChange={e=>setYear(e.target.value)} aria-label="Année scolaire" pattern="20[0-9]{2}-20[0-9]{2}" required/><select value={grade} onChange={e=>setGrade(e.target.value)}>{["6e","5e","4e","3e","2nde","1re","Terminale"].map(g=><option key={g}>{g}</option>)}</select><input type="number" min="1" max="20" value={section} onChange={e=>setSection(e.target.value)} aria-label="Numéro de classe"/><button>Créer la classe</button></form><label>Gérer les délégués</label><select value={selected} onChange={e=>void loadMembers(e.target.value)}><option value="">Choisir une classe</option>{classes.map(c=><option key={c.id} value={c.id}>{c.name} · {c.school_year}</option>)}</select>{members.map(m=><div className="friend-row" key={m.id}><span>{m.username} · @{m.handle}{m.delegate?" · Délégué":""}</span>{m.delegate?<button onClick={()=>void removeDelegate(m.id)}>Retirer</button>:<button onClick={()=>void appoint(m.id)}>Nommer délégué</button>}</div>)}</section>}
    <section className="feature-panel"><h2>Couleurs de profil</h2><form className="inline-form" onSubmit={saveColors}>{(["accent_color","background_color","text_color"] as const).map(key=><label key={key}>{key==="accent_color"?"Couleur principale":key==="background_color"?"Fond":"Texte"}<input type="color" value={colors[key]} onChange={e=>setColors(old=>({...old,[key]:e.target.value}))}/></label>)}<button>Enregistrer</button></form><div className="inline-form"><label>Avatar animé (GIF · 8 Mo max)<input type="file" accept="image/gif" onChange={e=>{const f=e.target.files?.[0];if(f)void uploadAnimated("avatar",f);}}/></label><label>Bannière animée (GIF · 8 Mo max)<input type="file" accept="image/gif" onChange={e=>{const f=e.target.files?.[0];if(f)void uploadAnimated("banner",f);}}/></label></div></section>
    <section className="feature-panel"><h2>Fiches de révision</h2><form className="suggestion-form" onSubmit={addResource}><input value={title} onChange={e=>setTitle(e.target.value)} placeholder="Titre de la fiche" minLength={4} maxLength={140} required/><input value={subject} onChange={e=>setSubject(e.target.value)} placeholder="Matière" required/><select value={resourceGrade} onChange={e=>setResourceGrade(e.target.value)}>{["6e","5e","4e","3e","2nde","1re","Terminale"].map(g=><option key={g}>{g}</option>)}</select><textarea value={description} onChange={e=>setDescription(e.target.value)} placeholder="Description" maxLength={1200}/><input type="url" value={url} onChange={e=>setUrl(e.target.value)} placeholder="Lien HTTPS vers la fiche" required/><button>Partager une fiche</button></form><div className="suggestion-list">{resources.map(r=><article key={r.id}><small>{r.subject} · {r.grade}</small><h3>{r.title}</h3><p>{r.description}</p><a href={r.url} target="_blank" rel="noreferrer">Ouvrir la ressource ↗</a></article>)}</div></section>
  </section>;
}

export function ServerBoostControls({token,serverId}:{token:string;serverId:string}){
  const [boosted,setBoosted]=useState(false);const [count,setCount]=useState(0);const [words,setWords]=useState<{id:string;word:string}[]>([]);
  const [word,setWord]=useState("");const [error,setError]=useState("");const [notice,setNotice]=useState("");
  async function load(){try{const [b,w]=await Promise.all([api<{count:number;boosters:{is_me:boolean}[]}>("/servers/"+serverId+"/boosts",token),api<typeof words>("/servers/"+serverId+"/word-filters",token)]);setCount(b.count);setBoosted(b.boosters.some(x=>x.is_me));setWords(w);}catch(e){setError(e instanceof Error?e.message:"Chargement impossible.");}}
  useEffect(()=>{void load();},[serverId,token]);
  async function toggle(){try{await api("/servers/"+serverId+"/boost",token,{method:boosted?"DELETE":"POST"});setNotice(boosted?"Boost retiré.":"Serveur boosté : badge et rôle Booster attribués.");await load();}catch(e){setError(e instanceof Error?e.message:"Action impossible.");}}
  async function add(e:FormEvent){e.preventDefault();try{await api("/servers/"+serverId+"/word-filters",token,{method:"POST",body:JSON.stringify({word})});setWord("");await load();}catch(e){setError(e instanceof Error?e.message:"Ajout impossible.");}}
  async function remove(id:string){try{await api("/servers/"+serverId+"/word-filters/"+id,token,{method:"DELETE"});await load();}catch(e){setError(e instanceof Error?e.message:"Suppression impossible.");}}
  return <section className="server-extra-grid"><article className="feature-panel"><h3>Boost du serveur</h3><p>{count} boost(s) actif(s). Les boosters obtiennent un badge et le rôle Booster sur ce serveur.</p><button onClick={()=>void toggle()}>{boosted?"Retirer mon boost":"Booster ce serveur"}</button></article><article className="feature-panel"><h3>Filtre de mots</h3><p>Le filtre bloque les messages contenant les termes définis par les responsables du serveur.</p><form className="inline-form" onSubmit={add}><input value={word} onChange={e=>setWord(e.target.value)} placeholder="Mot ou expression" minLength={2} maxLength={80} required/><button>Ajouter</button></form>{words.map(w=><div className="friend-row" key={w.id}><span>{w.word}</span><button onClick={()=>void remove(w.id)}>Retirer</button></div>)}</article>{error&&<p className="form-error">{error}</p>}{notice&&<p className="success-note">{notice}</p>}</section>;
}
