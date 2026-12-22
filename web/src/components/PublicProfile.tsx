import { useEffect, useState } from "react";

const API = import.meta.env.VITE_API_URL ?? window.location.origin;
type PublicProfileData = {
  id:string; username:string; handle:string; account_type:string; bio:string; pronouns:string;
  avatar_url:string|null; banner_url:string|null; created_at:string|null; is_self:boolean;
  badges:{key:string;reason:string;awarded_at:string}[];
  stats:{messages:number;forum_topics:number;forum_replies:number;servers:number};
};
const BADGE_LABELS:Record<string,string> = {
  founder:"Fondateur", early_member:"Membre pionnier", helpful:"Entraide", contributor:"Contributeur",
  moderator:"Modération", verified:"Compte vérifié", event_host:"Organisateur",
};
export function PublicProfile({token,handle,onBack}:{token:string;handle:string;onBack:()=>void}) {
  const [profile,setProfile]=useState<PublicProfileData|null>(null);
  const [error,setError]=useState("");
  useEffect(()=>{
    let active=true;
    void fetch(`${API}/api/v1/profiles/${encodeURIComponent(handle)}/public`,{headers:{Authorization:`Bearer ${token}`}})
      .then(async response=>{const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data.detail??"Profil indisponible.");if(active)setProfile(data as PublicProfileData);})
      .catch(cause=>{if(active)setError(cause instanceof Error?cause.message:"Impossible de charger ce profil.");});
    return()=>{active=false;};
  },[handle,token]);
  if(error)return <main className="public-profile-page"><button className="page-back" onClick={onBack}>← Retour</button><section className="feature-panel"><h1>Profil indisponible</h1><p>{error}</p></section></main>;
  if(!profile)return <main className="public-profile-page"><button className="page-back" onClick={onBack}>← Retour</button><section className="feature-panel"><p>Chargement du profil…</p></section></main>;
  const accountLabel=profile.account_type==="teacher"?"Personnel éducatif":profile.account_type==="admin"?"Administration":"Élève";
  return <main className="public-profile-page">
    <button className="page-back" onClick={onBack}>← Retour à AGORA</button>
    <section className="public-profile-card">
      <div className="public-profile-banner">{profile.banner_url&&<img src={`${API}${profile.banner_url}`} alt="Bannière du profil"/>}</div>
      <div className="public-profile-identity">
        <div className="public-profile-avatar">{profile.avatar_url?<img src={`${API}${profile.avatar_url}`} alt=""/>:profile.username.slice(0,1).toUpperCase()}</div>
        <div className="public-profile-heading"><h1>{profile.username}</h1><p>@{profile.handle} · {accountLabel}</p>{profile.pronouns&&<small>{profile.pronouns}</small>}</div>
        {profile.is_self&&<span className="public-profile-self">Ton profil</span>}
      </div>
      {profile.bio&&<p className="public-profile-bio">{profile.bio}</p>}
      <div className="public-profile-stats">
        <div><strong>{profile.stats.messages}</strong><span>Messages</span></div>
        <div><strong>{profile.stats.forum_topics}</strong><span>Discussions</span></div>
        <div><strong>{profile.stats.forum_replies}</strong><span>Réponses</span></div>
        <div><strong>{profile.stats.servers}</strong><span>Serveurs</span></div>
      </div>
      <section className="public-profile-badges"><h2>Badges</h2>{profile.badges.length?<div className="public-profile-badge-list">{profile.badges.map((badge,index)=><article className="public-profile-badge" key={badge.key+index}><span>✦</span><div><strong>{BADGE_LABELS[badge.key]??badge.key.replaceAll("_"," ")}</strong>{badge.reason&&<small>{badge.reason}</small>}<small>Obtenu le {new Date(badge.awarded_at).toLocaleDateString("fr-FR")}</small></div></article>)}</div>:<p className="public-profile-empty">Aucun badge pour le moment.</p>}</section>
      {profile.created_at&&<p className="public-profile-joined">Membre depuis le {new Date(profile.created_at).toLocaleDateString("fr-FR",{month:"long",year:"numeric"})}</p>}
    </section>
  </main>;
}
