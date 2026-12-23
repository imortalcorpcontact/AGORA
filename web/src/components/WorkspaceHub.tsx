import { useEffect, useState } from "react";
import "./WorkspaceHub.css";
const API = import.meta.env.VITE_API_URL ?? window.location.origin;
type Props = { token: string };
type Row = Record<string, unknown> & { id: string };

type QuizQuestion={question:string;options:string[]};
function QuizRunner({quizId,questions,token}:{quizId:string;questions:QuizQuestion[];token:string}){
 const [answers,setAnswers]=useState<Record<number,string>>({});
 const [result,setResult]=useState<{score:number;total:number;results:{correct:boolean;correct_answer:string}[]}|null>(null);
 const [error,setError]=useState("");
 async function submit(){
  if(questions.some((_,i)=>!answers[i])){setError("Réponds à toutes les questions.");return;}
  try{const r=await fetch(API+"/api/v1/workspace/quizzes/"+quizId+"/attempt",{method:"POST",headers:{Authorization:"Bearer "+token,"Content-Type":"application/json"},body:JSON.stringify({answers:questions.map((_,i)=>answers[i])})});const d=await r.json();if(!r.ok)throw new Error(d.detail??"Correction impossible.");setResult(d);setError("");}
  catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}
 }
 return <div className="quiz-runner">{questions.map((q,i)=><fieldset key={i}><legend>{i+1}. {q.question}</legend>{q.options.map(option=><label key={option}><input type="radio" name={quizId+"-"+i} checked={answers[i]===option} onChange={()=>setAnswers(v=>({...v,[i]:option}))}/>{option}</label>)}{result&&<small>{result.results[i].correct?"Bonne réponse":"Réponse attendue : "+result.results[i].correct_answer}</small>}</fieldset>)}{error&&<p className="workspace-error">{error}</p>}{result?<strong>Résultat : {result.score}/{result.total}</strong>:<button type="button" onClick={()=>void submit()}>Corriger le quiz</button>}</div>;
}

export function WorkspaceHub({ token }: Props) {
  const [tab,setTab]=useState("calendar");
  const [rows,setRows]=useState<Row[]>([]);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [busy,setBusy]=useState(false);
  const [lastUpdated,setLastUpdated]=useState<Date|null>(null);
  const [refreshing,setRefreshing]=useState(false);
  const [title,setTitle]=useState("");
  const [description,setDescription]=useState("");
  const [subject,setSubject]=useState("");
  const [grade,setGrade]=useState("3e");
  const [url,setUrl]=useState("");
  const [date,setDate]=useState("");
  const [time,setTime]=useState("08:00");
  const [endTime,setEndTime]=useState("09:00");
  const [room,setRoom]=useState("");
  const [weekday,setWeekday]=useState("0");
  const [location,setLocation]=useState("");
  const [capacity,setCapacity]=useState("30");
  const [classroomId,setClassroomId]=useState("");
  const [quizJson,setQuizJson]=useState('[{"question":"Quelle est la capitale de la France ?","options":["Paris","Lyon","Marseille"],"answer":"Paris"}]');
  const [pollOptionsText,setPollOptionsText]=useState("Oui\nNon");
  const [pollBusy,setPollBusy]=useState("");
  const [selectedTopicId,setSelectedTopicId]=useState("");
  const [forumReplies,setForumReplies]=useState<Row[]>([]);
  const [forumReplyText,setForumReplyText]=useState("");
  const [forumBusy,setForumBusy]=useState(false);
  const [forumCategory,setForumCategory]=useState("Général");
  const [forumTagsText,setForumTagsText]=useState("");
  const headers = { Authorization: "Bearer " + token, "Content-Type":"application/json" };

  useEffect(()=>{
    let active=true;
    fetch(API+"/api/v1/features/classes/me",{headers:{Authorization:"Bearer "+token}}).then(r=>r.ok?r.json():null).then(d=>{if(active&&d?.classroom?.id)setClassroomId(d.classroom.id);}).catch(()=>{});
    return()=>{active=false;};
  },[token]);

  async function load(next=tab,silent=false) {
    if(!silent)setError("");
    if(silent)setRefreshing(true);
    try {
      const paths:Record<string,string>={calendar:"calendar",timetable:"timetable",resources:"resources",quizzes:"quizzes",groups:"groups",events:"events",polls:"polls",tasks:"tasks",forum:"forum",badges:"badges/me"};
      const scoped=["calendar","resources","quizzes","polls","tasks","forum"].includes(next)&&classroomId?"?classroom_id="+classroomId:"";
      const response=await fetch(API + "/api/v1/workspace/" + paths[next]+scoped,{headers,cache:"no-store"});
      const data=await response.json();
      if(!response.ok) throw new Error(typeof data.detail==="string"?data.detail:"Chargement impossible.");
      setRows(Array.isArray(data)?data:[]);
      setLastUpdated(new Date());
    } catch(e) { if(!silent)setError(e instanceof Error?e.message:"Erreur réseau."); }
    finally { if(silent)setRefreshing(false); }
  }
  useEffect(()=>{void load();},[tab,token,classroomId]);
  useEffect(()=>{
    let timer:number|undefined;
    const refresh=()=>{if(document.visibilityState==="visible")void load(tab,true);};
    timer=window.setInterval(refresh,30000);
    document.addEventListener("visibilitychange",refresh);
    return()=>{if(timer!==undefined)window.clearInterval(timer);document.removeEventListener("visibilitychange",refresh);};
  },[tab,token,classroomId]);

  async function create(path:string,payload:unknown) {
    setBusy(true);setError("");setNotice("");
    try {
      const response=await fetch(API + "/api/v1/workspace/" + path,{method:"POST",headers,body:JSON.stringify(payload)});
      const data=await response.json();
      if(!response.ok) throw new Error(typeof data.detail==="string"?data.detail:"Enregistrement impossible.");
      setNotice("Enregistré !");
      setTitle("");setDescription("");setSubject("");setUrl("");setDate("");setLocation("");
      await load();
    } catch(e) { setError(e instanceof Error?e.message:"Erreur réseau."); }
    finally { setBusy(false); }
  }

  async function joinGroup(id:string){
    try{const r=await fetch(API+"/api/v1/workspace/groups/"+id+"/join",{method:"POST",headers});const d=await r.json();if(!r.ok)throw new Error(d.detail??"Impossible de rejoindre ce groupe.");setNotice("Tu as rejoint le groupe.");}
    catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}
  }
  async function rsvpEvent(id:string){
    try{const r=await fetch(API+"/api/v1/workspace/events/"+id+"/rsvp",{method:"POST",headers});const d=await r.json();if(!r.ok)throw new Error(d.detail??"Inscription impossible.");setNotice("Inscription confirmée à l'événement.");}
    catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}
  }
  async function votePoll(id:string,optionIndex:number){
    setPollBusy(id);setError("");
    try{const r=await fetch(API+"/api/v1/workspace/polls/"+id+"/vote",{method:"POST",headers,body:JSON.stringify({option_index:optionIndex})});const d=await r.json();if(!r.ok)throw new Error(d.detail??"Vote impossible.");setNotice("Ton vote a été enregistré.");await load("polls");}
    catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}
    finally{setPollBusy("");}
  }
  async function toggleTask(id:string,completed:boolean){
    setError("");
    try{const r=await fetch(API+"/api/v1/workspace/tasks/"+id+"/complete",{method:completed?"DELETE":"POST",headers});const d=await r.json();if(!r.ok)throw new Error(d.detail??"Mise à jour impossible.");setNotice(completed?"Tâche rouverte.":"Tâche terminée.");await load("tasks");}
    catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}
  }
  const tabs=[["calendar","Calendrier"],["timetable","Emploi du temps"],["resources","Bibliothèque"],["quizzes","Quiz"],["polls","Sondages"],["tasks","Tâches"],["forum","Forum"],["groups","Groupes de travail"],["events","Événements"],["badges","Badges"]];
  const [query,setQuery]=useState("");
  const visibleRows=rows.filter(row=>[row.title,row.name,row.subject,row.description,row.content,row.category,row.location,row.badge_key,...(Array.isArray(row.tags)?row.tags:[])].some(value=>String(value??"").toLocaleLowerCase("fr").includes(query.trim().toLocaleLowerCase("fr"))));
  return <section className="workspace-hub">
    <header className="workspace-head"><p className="eyebrow">ESPACE COMMUNAUTAIRE</p><h1>École & communauté</h1><p>Organise tes révisions, retrouve les ressources et participe à la vie du lycée.</p></header>
    <nav className="workspace-tabs" aria-label="Outils scolaires">{tabs.map(([key,label])=><button key={key} className={tab===key?"active":""} aria-current={tab===key?"page":undefined} onClick={()=>{setTab(key);setQuery("");}}>{label}</button>)}</nav>
    {error&&<p className="workspace-error" role="alert">{error}</p>}{notice&&<p className="workspace-notice">{notice}</p>}
    <div className="workspace-overview"><div><span>ESPACE DE TRAVAIL</span><strong>{rows.length}</strong><small>{rows.length===1?"élément disponible":"éléments disponibles"}</small></div><div><span>SECTION ACTIVE</span><strong>{tabs.find(([key])=>key===tab)?.[1]??"Espace"}</strong><small>{lastUpdated?`Actualisé à ${lastUpdated.toLocaleTimeString("fr-FR",{hour:"2-digit",minute:"2-digit"})}`:"Contenu de ton établissement"}</small></div><label className="workspace-search"><span>⌕</span><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Filtrer cette section…" aria-label="Filtrer les éléments"/></label><button className="workspace-refresh" type="button" onClick={()=>void load(tab,true)} disabled={refreshing}>{refreshing?"Actualisation…":"↻ Actualiser"}</button></div>\n    <div className="workspace-layout">
      <div className="workspace-list">
        {visibleRows.length===0?<div className="workspace-empty"><span className="workspace-empty-icon">⌕</span><strong>{query?"Aucun résultat":"Rien pour le moment"}</strong><p>{query?"Essaie un autre mot-clé.":"Les nouveaux éléments apparaîtront ici dès leur création."}</p></div>:visibleRows.map((row)=><article className="workspace-item" key={row.id}>
          <strong>{String(row.title??row.name??row.subject??row.badge_key??"Élément")}</strong>
          {tab==="forum"&&<div className="workspace-forum-meta"><span>{String(row.category??"Général")}</span><small>Par {String(row.author_name??"Membre")} · {Number(row.reply_count??0)} réponse(s)</small>{Array.isArray(row.tags)&&row.tags.map(tag=><em key={String(tag)}>#{String(tag)}</em>)}</div>}{typeof row.description === "string" && row.description &&<p>{String(row.description)}</p>}
          {tab==="forum"&&typeof row.content==="string"&&<p className="workspace-forum-content">{row.content}</p>}
          {tab==="forum"&&<><button type="button" className="forum-open-button" onClick={async()=>{if(selectedTopicId===row.id){setSelectedTopicId("");setForumReplies([]);return;}setSelectedTopicId(row.id);setForumReplies([]);try{const response=await fetch(API+"/api/v1/workspace/forum/"+row.id+"/replies",{headers});const data=await response.json();if(!response.ok)throw new Error(data.detail??"Chargement des réponses impossible.");setForumReplies(Array.isArray(data)?data:[]);}catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}}}>{selectedTopicId===row.id?"Fermer la discussion":"Lire la discussion"} ↗</button>{selectedTopicId===row.id&&<div className="workspace-forum-thread">{forumReplies.length===0?<p className="workspace-hint">Aucune réponse pour le moment. Sois le premier à répondre.</p>:forumReplies.map(reply=><div className="workspace-forum-reply" key={reply.id}><strong>{String(reply.author_name??"Membre")}</strong><p>{String(reply.content??"")}</p><small>{typeof reply.created_at==="string"?new Date(reply.created_at).toLocaleString("fr-FR"):""}</small></div>)}<form onSubmit={async event=>{event.preventDefault();if(!forumReplyText.trim())return;setForumBusy(true);setError("");try{const response=await fetch(API+"/api/v1/workspace/forum/"+row.id+"/replies",{method:"POST",headers,body:JSON.stringify({content:forumReplyText})});const data=await response.json();if(!response.ok)throw new Error(data.detail??"Réponse impossible.");setForumReplyText("");const refreshed=await fetch(API+"/api/v1/workspace/forum/"+row.id+"/replies",{headers});const replies=await refreshed.json();setForumReplies(Array.isArray(replies)?replies:[]);await load("forum");}catch(e){setError(e instanceof Error?e.message:"Erreur réseau.");}finally{setForumBusy(false);}}}><textarea value={forumReplyText} onChange={event=>setForumReplyText(event.target.value)} placeholder="Écris une réponse constructive…" maxLength={8000}/><button type="submit" disabled={forumBusy||forumReplyText.trim().length<2}>{forumBusy?"Envoi…":"Répondre"}</button></form></div>}</>}
          {typeof row.starts_at === "string" && row.starts_at &&<p>{new Date(String(row.starts_at)).toLocaleString("fr-FR")}</p>}
          {typeof row.due_at === "string" && row.due_at &&<p>Échéance : {new Date(String(row.due_at)).toLocaleString("fr-FR")}</p>}
          {tab==="polls"&&Array.isArray(row.options)&&<div className="workspace-poll"><small>{Number(row.total_votes??0)} vote(s) {row.closed?"· Sondage terminé":"· Choisis une réponse"}</small>{(row.options as string[]).map((option,index)=>{const counts=Array.isArray(row.counts)?row.counts as number[]:[];const count=Number(counts[index]??0);const total=Number(row.total_votes??0);return <button type="button" key={option} disabled={Boolean(row.closed)||pollBusy===row.id} className={row.my_vote===index?"selected":""} onClick={()=>void votePoll(row.id,index)}><span>{option}</span><b>{count}</b><i style={{width:(total?count/total*100:0)+"%"}}/></button>;})}</div>}
          {tab==="tasks"&&<div className="workspace-task-row"><button type="button" className={row.completed?"completed":""} onClick={()=>void toggleTask(row.id,Boolean(row.completed))}><span>{row.completed?"✓":"○"}</span>{row.completed?"Marquer comme à faire":"Marquer comme terminée"}</button><small>{Number(row.completion_count??0)} membre(s) ont terminé</small></div>}
          {typeof row.subject === "string" && row.subject &&<span>{String(row.subject)} {row.grade?"· "+String(row.grade):""}</span>}
          {typeof row.resource_url === "string" && row.resource_url &&<p><a href={String(row.resource_url)} target="_blank" rel="noreferrer">Ouvrir la ressource ↗</a></p>}
          {typeof row.location === "string" && row.location &&<p>{String(row.location)}</p>}
          {tab==="quizzes"&&Array.isArray(row.questions)&&<QuizRunner quizId={row.id} questions={row.questions as QuizQuestion[]} token={token}/>}
          {typeof row.badge_key === "string" && row.badge_key &&<span className="workspace-badge">✦ {String(row.badge_key)}</span>}
          {tab==="groups"&&<button type="button" onClick={()=>void joinGroup(row.id)}>Rejoindre le groupe</button>}
          {tab==="events"&&<button type="button" onClick={()=>void rsvpEvent(row.id)}>Participer</button>}
        </article>)}
      </div>
      <aside className="workspace-form">
        <h2>{tab==="calendar"?"Ajouter au calendrier":tab==="timetable"?"Ajouter un cours":tab==="resources"?"Partager une ressource":tab==="quizzes"?"Créer un quiz":tab==="groups"?"Créer un groupe":tab==="events"?"Créer un événement":tab==="polls"?"Créer un sondage":tab==="tasks"?"Ajouter une tâche":tab==="forum"?"Nouvelle discussion":"Mes badges"}</h2>
        {tab==="calendar"&&<>
          <label>Titre<input value={title} onChange={e=>setTitle(e.target.value)} placeholder="Contrôle de maths"/></label>
          <label>Description<textarea value={description} onChange={e=>setDescription(e.target.value)}/></label>
          <label>Date et heure<input type="datetime-local" value={date} onChange={e=>setDate(e.target.value)}/></label>
          <button disabled={busy||!title.trim()||!date} onClick={()=>void create("calendar",{title,description,starts_at:new Date(date).toISOString(),kind:"event",classroom_id:classroomId||null})}>Ajouter</button>
        </>}
        {tab==="timetable"&&<>
          <label>Matière<input value={subject} onChange={e=>setSubject(e.target.value)}/></label>
          <label>Jour<select value={weekday} onChange={e=>setWeekday(e.target.value)}>{["Lundi","Mardi","Mercredi","Jeudi","Vendredi","Samedi","Dimanche"].map((x,i)=><option value={i} key={x}>{x}</option>)}</select></label>
          <label>Début<input type="time" value={time} onChange={e=>setTime(e.target.value)}/></label>
          <label>Fin<input type="time" value={endTime} onChange={e=>setEndTime(e.target.value)}/></label>
          <label>Salle<input value={room} onChange={e=>setRoom(e.target.value)}/></label>
          <button disabled={busy||!subject.trim()} onClick={()=>void create("timetable",{weekday:Number(weekday),starts_at:time,ends_at:endTime,subject,room})}>Ajouter le cours</button>
        </>}
        {tab==="resources"&&<>
          <label>Titre<input value={title} onChange={e=>setTitle(e.target.value)}/></label>
          <label>Matière<input value={subject} onChange={e=>setSubject(e.target.value)}/></label>
          <label>Niveau<input value={grade} onChange={e=>setGrade(e.target.value)}/></label>
          <label>Description<textarea value={description} onChange={e=>setDescription(e.target.value)}/></label>
          <label>URL<input value={url} onChange={e=>setUrl(e.target.value)} placeholder="https://…"/></label>
          <button disabled={busy||!title.trim()||!subject.trim()||!url.startsWith("http")} onClick={()=>void create("resources",{title,subject,grade,description,resource_url:url,classroom_id:classroomId||null})}>Partager</button>
        </>}
        {tab==="quizzes"&&<>
          <label>Titre<input value={title} onChange={e=>setTitle(e.target.value)}/></label>
          <label>Matière<input value={subject} onChange={e=>setSubject(e.target.value)}/></label>
          <label>Questions au format JSON (chaque objet : question, options, answer)<textarea rows={7} value={quizJson} onChange={e=>setQuizJson(e.target.value)}/></label>
          <button disabled={busy||!title.trim()||!subject.trim()} onClick={()=>{try{const questions=JSON.parse(quizJson);if(!Array.isArray(questions))throw new Error("Le JSON doit être une liste.");void create("quizzes",{title,subject,questions,classroom_id:classroomId||null});}catch(e){setError(e instanceof Error?e.message:"JSON invalide.");}}}>Créer le quiz</button>
        </>}
        {tab==="groups"&&<>
          <label>Nom du groupe<input value={title} onChange={e=>setTitle(e.target.value)}/></label>
          <label>Matière<input value={subject} onChange={e=>setSubject(e.target.value)}/></label>
          <label>Description<textarea value={description} onChange={e=>setDescription(e.target.value)}/></label>
          <button disabled={busy||!title.trim()||!subject.trim()} onClick={()=>void create("groups",{name:title,subject,description,classroom_id:classroomId||null})}>Créer le groupe</button>
        </>}
        {tab==="events"&&<>
          <label>Nom<input value={title} onChange={e=>setTitle(e.target.value)}/></label>
          <label>Description<textarea value={description} onChange={e=>setDescription(e.target.value)}/></label>
          <label>Date et heure<input type="datetime-local" value={date} onChange={e=>setDate(e.target.value)}/></label>
          <label>Lieu<input value={location} onChange={e=>setLocation(e.target.value)}/></label>
          <label>Places<input type="number" min="1" value={capacity} onChange={e=>setCapacity(e.target.value)}/></label>
          <button disabled={busy||!title.trim()||!date} onClick={()=>void create("events",{title,description,starts_at:new Date(date).toISOString(),location,capacity:Number(capacity)||null})}>Créer l'événement</button>
        </>}
        {tab==="forum"&&<><label>Titre de la discussion<input value={title} onChange={e=>setTitle(e.target.value)} placeholder="Une question sur le chapitre…"/></label><label>Catégorie<select value={forumCategory} onChange={e=>setForumCategory(e.target.value)}>{["Général","Questions","Entraide","Révisions","Orientation","Projets"].map(value=><option key={value}>{value}</option>)}</select></label><label>Message<textarea rows={7} value={description} onChange={e=>setDescription(e.target.value)} placeholder="Présente ton sujet, ta question ou ton idée…"/></label><label>Tags (séparés par des virgules)<input value={forumTagsText} onChange={e=>setForumTagsText(e.target.value)} placeholder="maths, brevet, entraide"/></label><button disabled={busy||title.trim().length<4||description.trim().length<10} onClick={()=>void create("forum",{title,content:description,category:forumCategory,tags:forumTagsText.split(",").map(tag=>tag.trim()).filter(Boolean),classroom_id:classroomId||null})}>Publier la discussion</button></>}
        {tab==="polls"&&<>
          <label>Question<input value={title} onChange={e=>setTitle(e.target.value)} placeholder="Quelle date pour la prochaine révision ?"/></label>
          <label>Choix (un par ligne)<textarea rows={5} value={pollOptionsText} onChange={e=>setPollOptionsText(e.target.value)}/></label>
          <label>Fin du sondage (facultatif)<input type="datetime-local" value={date} onChange={e=>setDate(e.target.value)}/></label>
          <button disabled={busy||!title.trim()||pollOptionsText.split("\n").map(x=>x.trim()).filter(Boolean).length<2} onClick={()=>void create("polls",{title,options:pollOptionsText.split("\n").map(x=>x.trim()).filter(Boolean),ends_at:date?new Date(date).toISOString():null,classroom_id:classroomId||null})}>Publier le sondage</button>
        </>}
        {tab==="tasks"&&<>
          <label>Titre<input value={title} onChange={e=>setTitle(e.target.value)} placeholder="Réviser le chapitre 4"/></label>
          <label>Détails<textarea value={description} onChange={e=>setDescription(e.target.value)}/></label>
          <label>Échéance (facultative)<input type="datetime-local" value={date} onChange={e=>setDate(e.target.value)}/></label>
          <button disabled={busy||!title.trim()} onClick={()=>void create("tasks",{title,description,due_at:date?new Date(date).toISOString():null,classroom_id:classroomId||null})}>Créer la tâche</button>
        </>}
        {tab==="badges"&&<p className="workspace-hint">Les badges sont attribués par l'équipe AGORA pour valoriser l'entraide et les contributions positives.</p>}
      </aside>
    </div>
  </section>;
}
