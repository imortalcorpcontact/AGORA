import { useEffect, useState } from "react";

type Wallpaper = { mode:"solid"|"gradient"|"image"; color:string; second:string; image:string; opacity:number; blur:number };
const KEY="agora-wallpaper-v1";
const defaults:Wallpaper={mode:"gradient",color:"#29263f",second:"#17171c",image:"",opacity:72,blur:0};
function load():Wallpaper{try{const raw=localStorage.getItem(KEY);return raw?{...defaults,...JSON.parse(raw)}:defaults;}catch{return defaults;}}
function applyWallpaper(v:Wallpaper){
  const root=document.documentElement;
  root.style.setProperty("--agora-wallpaper-overlay",String(v.opacity/100));
  root.style.setProperty("--agora-wallpaper-blur",v.blur+"px");
  if(v.mode==="image"&&v.image) root.style.setProperty("--agora-wallpaper",`url("${v.image}")`);
  else if(v.mode==="solid") root.style.setProperty("--agora-wallpaper",v.color);
  else root.style.setProperty("--agora-wallpaper",`linear-gradient(135deg,${v.color},${v.second})`);
}
export function applySavedBackground(){applyWallpaper(load());}

export function BackgroundStudio(){
  const [value,setValue]=useState<Wallpaper>(load);
  const [message,setMessage]=useState("");
  useEffect(()=>{applyWallpaper(value);},[value]);
  function update(patch:Partial<Wallpaper>){setValue(v=>({...v,...patch}));setMessage("Modifications non enregistrées");}
  function save(){try{localStorage.setItem(KEY,JSON.stringify(value));setMessage("Fond enregistré sur cet appareil.");}catch{setMessage("Stockage insuffisant : choisis une image plus légère.");}}
  function reset(){localStorage.removeItem(KEY);setValue(defaults);setMessage("Fond AGORA réinitialisé.");}
  async function pick(file?:File){
    if(!file)return;
    if(!file.type.startsWith("image/")){setMessage("Choisis un fichier image.");return;}
    if(file.size>2*1024*1024){setMessage("Image trop volumineuse (2 Mo maximum).");return;}
    const reader=new FileReader();
    reader.onload=()=>{update({mode:"image",image:String(reader.result)});};
    reader.onerror=()=>setMessage("Impossible de lire cette image.");
    reader.readAsDataURL(file);
  }
  return <section className="wallpaper-studio feature-panel">
    <div className="wallpaper-studio-heading"><div><span className="wallpaper-eyebrow">PERSONNALISATION</span><h2>Mon fond AGORA</h2><p>Crée une ambiance à ton goût. Ce réglage reste privé et est enregistré sur cet appareil.</p></div><span className="wallpaper-heading-mark">✦</span></div>
    <div className="wallpaper-preview" style={{background:value.mode==="image"&&value.image?`linear-gradient(#11182755,#11182755),url("${value.image}") center/cover`:value.mode==="solid"?value.color:`linear-gradient(135deg,${value.color},${value.second})`}}>
      <div className="wallpaper-preview-card"><span>AGORA</span><strong>Un lycée. Une communauté.</strong><small>Aperçu de ton espace</small></div>
    </div>
    <div className="wallpaper-controls">
      <label className="wallpaper-control-label">Style du fond</label>
      <div className="wallpaper-mode-row">
        <button type="button" className={value.mode==="solid"?"selected":""} onClick={()=>update({mode:"solid"})}>Couleur</button>
        <button type="button" className={value.mode==="gradient"?"selected":""} onClick={()=>update({mode:"gradient"})}>Dégradé</button>
        <button type="button" className={value.mode==="image"?"selected":""} onClick={()=>update({mode:"image"})}>Image</button>
      </div>
      <div className="wallpaper-color-row"><label>Couleur principale <input aria-label="Couleur principale" type="color" value={value.color} onChange={e=>update({color:e.target.value})}/></label>{value.mode==="gradient"&&<label>Deuxième couleur <input aria-label="Deuxième couleur" type="color" value={value.second} onChange={e=>update({second:e.target.value})}/></label>}</div>
      {value.mode==="image"&&<label className="wallpaper-upload"> <span>＋</span><strong>Importer une image</strong><small>PNG, JPG, WEBP · 2 Mo maximum</small><input type="file" accept="image/png,image/jpeg,image/webp,image/gif" onChange={e=>void pick(e.target.files?.[0])}/></label>}
      <label className="wallpaper-range">Intensité de l’assombrissement <strong>{value.opacity}%</strong><input type="range" min="0" max="90" value={value.opacity} onChange={e=>update({opacity:Number(e.target.value)})}/></label>
      <label className="wallpaper-range">Flou décoratif <strong>{value.blur}px</strong><input type="range" min="0" max="18" value={value.blur} onChange={e=>update({blur:Number(e.target.value)})}/></label>
      <div className="wallpaper-actions"><button type="button" onClick={save}>Enregistrer mon fond</button><button type="button" className="wallpaper-reset" onClick={reset}>Réinitialiser</button></div>
      <p className="wallpaper-feedback" role="status">{message}</p>
    </div>
  </section>;
}
