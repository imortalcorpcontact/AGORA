import { useEffect, useState } from "react";

const API = import.meta.env.VITE_API_URL ?? window.location.origin;
async function request<T>(path:string,token:string,init?:RequestInit):Promise<T>{
  const response=await fetch(`${API}/api/v1${path}`,{...init,headers:{...(init?.body?{"Content-Type":"application/json"}:{}),Authorization:`Bearer ${token}`,...init?.headers}});
  const body=await response.json().catch(()=>({}));
  if(!response.ok)throw new Error(body.detail??"Une erreur est survenue.");
  return body as T;
}
type Role={id:string;name:string;color:string;position:number;permissions:string[];mentionable:boolean;hoist:boolean};
type Member={id:string;username:string;handle:string;role:string;role_ids?:string[]};
type Channel={id:string;name:string;type:"text"|"voice"};
type Category={id:string;name:string;position:number};
type ChannelMeta={id:string;type:"text"|"voice";category_id:string|null;position:number;topic:string};
type Overwrite={id?:string;target_type:"role"|"member";target_id:string;allow_permissions:string[];deny_permissions:string[]};
const permissionGroups=[
 {title:"Général du serveur",items:[["administrator","Administrateur"],["manage_server","Gérer le serveur"],["manage_roles","Gérer les rôles"],["manage_channels","Gérer les salons"],["create_invite","Créer des invitations"],["kick_members","Expulser des membres"],["ban_members","Bannir des membres"],["view_audit_log","Voir le journal d'audit"]]},
 {title:"Salons textuels",items:[["view_channels","Voir les salons"],["send_messages","Envoyer des messages"],["read_history","Lire l'historique"],["manage_messages","Gérer les messages"],["embed_links","Intégrer des liens"],["attach_files","Joindre des fichiers"],["add_reactions","Ajouter des réactions"],["mention_everyone","Mentionner @everyone"],["use_external_emoji","Utiliser des émojis externes"]]},
 {title:"Salons vocaux",items:[["connect","Se connecter"],["speak","Parler"],["video","Vidéo"],["mute_members","Rendre muet"],["deafen_members","Mettre en sourdine"],["move_members","Déplacer des membres"],["manage_voice","Gérer les salons vocaux"]]}
] as const;

export function ServerSettingsDiscord({token,serverId}:{token:string;serverId:string}){
 const [tab,setTab]=useState<"overview"|"roles"|"members"|"channels">("roles");
 const [roles,setRoles]=useState<Role[]>([]);const [members,setMembers]=useState<Member[]>([]);
 const [channels,setChannels]=useState<Channel[]>([]);const [categories,setCategories]=useState<Category[]>([]);const [meta,setMeta]=useState<ChannelMeta[]>([]);
 const [selectedRole,setSelectedRole]=useState("");const [selectedMember,setSelectedMember]=useState("");
 const [selectedChannel,setSelectedChannel]=useState("");const [overwrite,setOverwrite]=useState<Overwrite|null>(null);const [assignmentIds,setAssignmentIds]=useState<string[]>([]);
 const [name,setName]=useState("");const [color,setColor]=useState("#99aab5");const [position,setPosition]=useState(0);const [permissions,setPermissions]=useState<string[]>([]);
 const [mentionable,setMentionable]=useState(false);const [hoist,setHoist]=useState(false);
 const [categoryName,setCategoryName]=useState("");const [selectedCategory,setSelectedCategory]=useState("");const [categoryEditName,setCategoryEditName]=useState("");const [newRole,setNewRole]=useState(false);const [newChannelName,setNewChannelName]=useState("");const [newChannelType,setNewChannelType]=useState<"text"|"voice">("text");const [renameChannelName,setRenameChannelName]=useState("");
 const [notice,setNotice]=useState("");const [error,setError]=useState("");const [busy,setBusy]=useState(false);
 const activeRole=roles.find(r=>r.id===selectedRole);
 const selectedChannelInfo=channels.find(c=>c.id===selectedChannel);\n const selectedCategoryInfo=categories.find(c=>c.id===selectedCategory);

 async function load(){
  const [r,m,ch,cat]=await Promise.all([
   request<Role[]>(`/servers/${serverId}/roles`,token),
   request<Member[]>(`/servers/${serverId}/members`,token),
   request<Channel[]>(`/servers/${serverId}/channels`,token),
   request<{categories:Category[];channels:ChannelMeta[]}>(`/servers/${serverId}/channel-categories`,token)
  ]);
  setRoles(r);setMembers(m);setChannels(ch);setCategories(cat.categories);setMeta(cat.channels);
  if(!selectedRole&&r[0])setSelectedRole(r[0].id);
  if(!selectedMember&&m[0])setSelectedMember(m[0].id);
  if(!selectedChannel&&ch[0])setSelectedChannel(ch[0].id);
 }
 useEffect(()=>{void load().catch(e=>setError(e instanceof Error?e.message:"Chargement impossible."));},[serverId,token]);
 useEffect(()=>{if(activeRole){setName(activeRole.name);setColor(activeRole.color);setPosition(activeRole.position);setPermissions(activeRole.permissions);setMentionable(activeRole.mentionable);setHoist(activeRole.hoist);}},[selectedRole,roles]);
 useEffect(()=>{setAssignmentIds(members.find(m=>m.id===selectedMember)?.role_ids??[]);},[selectedMember,members]);
 useEffect(()=>{setRenameChannelName(selectedChannelInfo?.name??"");},[selectedChannelInfo?.id]);\n useEffect(()=>{setCategoryEditName(selectedCategoryInfo?.name??"");},[selectedCategoryInfo?.id]);
 useEffect(()=>{if(!selectedChannel||!selectedChannelInfo)return;void request<Overwrite[]>(`/servers/${serverId}/channels/${selectedChannel}/overrides?channel_type=${selectedChannelInfo.type}`,token).then(rows=>setOverwrite(rows.find(x=>x.target_type==="role"&&x.target_id===selectedRole)??{target_type:"role",target_id:selectedRole,allow_permissions:[],deny_permissions:[]})).catch(e=>setError(e.message));},[selectedChannel,selectedRole,selectedChannelInfo?.type,serverId,token]);
 async function run(action:()=>Promise<unknown>,message:string){setBusy(true);setError("");setNotice("");try{await action();setNotice(message);await load();}catch(e){setError(e instanceof Error?e.message:"Action impossible.");}finally{setBusy(false);}}
 async function saveRole(){const payload={name,color,position,permissions,mentionable,hoist};await run(async()=>{if(newRole){const r=await request<Role>(`/servers/${serverId}/roles`,token,{method:"POST",body:JSON.stringify(payload)});setSelectedRole(r.id);setNewRole(false);}else if(selectedRole){await request(`/servers/${serverId}/roles/${selectedRole}`,token,{method:"PUT",body:JSON.stringify(payload)});}},"Rôle enregistré.");}
 function togglePermission(key:string){setPermissions(old=>old.includes(key)?old.filter(x=>x!==key):[...old,key]);}
 async function saveAssignments(){await run(()=>request(`/servers/${serverId}/members/${selectedMember}/roles`,token,{method:"PUT",body:JSON.stringify({role_ids:assignmentIds})}),"Rôles du membre mis à jour.");}
 async function createCategory(){if(!categoryName.trim())return;await run(()=>request(`/servers/${serverId}/channel-categories`,token,{method:"POST",body:JSON.stringify({name:categoryName,position:categories.length})}),"Catégorie créée.");setCategoryName("");}\n async function saveCategory(){if(!selectedCategory||!categoryEditName.trim())return;await run(()=>request(`/servers/${serverId}/channel-categories/${selectedCategory}`,token,{method:"PUT",body:JSON.stringify({name:categoryEditName,position:selectedCategoryInfo?.position??0})}),"Catégorie modifiée.");}\n async function deleteCategory(){if(!selectedCategory||!window.confirm("Supprimer cette catégorie ?"))return;await run(()=>request(`/servers/${serverId}/channel-categories/${selectedCategory}`,token,{method:"DELETE"}),"Catégorie supprimée.");setSelectedCategory("");}
 async function moveChannel(channel:Channel,category_id:string){await run(()=>request(`/servers/${serverId}/channels/${channel.id}/config`,token,{method:"PUT",body:JSON.stringify({channel_type:channel.type,category_id:category_id||null,position:meta.filter(m=>m.category_id===category_id).length,topic:""})}),"Organisation du salon enregistrée.");}
 async function createChannel(){if(!newChannelName.trim())return;await run(()=>request(`/servers/${serverId}/channels`,token,{method:"POST",body:JSON.stringify({name:newChannelName,channel_type:newChannelType})}),"Salon créé.");setNewChannelName("");}
 async function renameChannel(){if(!selectedChannelInfo||!renameChannelName.trim())return;await run(()=>request(`/servers/${serverId}/channels/${selectedChannel}/rename`,token,{method:"PUT",body:JSON.stringify({name:renameChannelName,channel_type:selectedChannelInfo.type})}),"Salon renommé.");}
 async function deleteChannel(){if(!selectedChannelInfo||!window.confirm(`Supprimer le salon ${selectedChannelInfo.name} ?`))return;await run(()=>request(`/servers/${serverId}/channels/${selectedChannel}?channel_type=${selectedChannelInfo.type}`,token,{method:"DELETE"}),"Salon supprimé.");setSelectedChannel("");}
 async function saveOverwrite(){if(!overwrite||!selectedChannelInfo||!selectedRole)return;await run(()=>request(`/servers/${serverId}/channels/${selectedChannel}/overrides`,token,{method:"PUT",body:JSON.stringify({...overwrite,channel_type:selectedChannelInfo.type,target_type:"role",target_id:selectedRole})}),"Permissions du salon enregistrées.");}
 function setOverwritePermission(key:string,value:"allow"|"deny"|"inherit"){setOverwrite(old=>{if(!old)return old;return {...old,allow_permissions:value==="allow"?[...old.allow_permissions.filter(x=>x!==key),key]:old.allow_permissions.filter(x=>x!==key),deny_permissions:value==="deny"?[...old.deny_permissions.filter(x=>x!==key),key]:old.deny_permissions.filter(x=>x!==key)};});}
 return <section className="discord-settings">
  <header className="discord-settings-header"><div><span>PARAMÈTRES DU SERVEUR</span><h2>Gestion du serveur</h2><p>Configure les rôles, les membres et les salons.</p></div></header>
  <nav className="discord-settings-tabs">{([["overview","Vue d'ensemble"],["roles","Rôles"],["members","Membres"],["channels","Salons"]] as const).map(([id,label])=><button key={id} className={tab===id?"active":""} onClick={()=>setTab(id)}>{label}</button>)}</nav>
  {error&&<p className="form-error" role="alert">{error}</p>}{notice&&<p className="success-note" role="status">{notice}</p>}
  {tab==="overview"&&<div className="discord-settings-empty"><h3>Paramètres du serveur</h3><p>Les réglages des rôles et des salons sont accessibles dans les onglets correspondants.</p></div>}
  {tab==="roles"&&<div className="discord-settings-grid">
   <aside className="discord-settings-list"><div className="discord-settings-list-head"><strong>Rôles</strong><button onClick={()=>{setNewRole(true);setSelectedRole("");setName("Nouveau rôle");setColor("#99aab5");setPosition(roles.length);setPermissions([]);setMentionable(false);setHoist(false);}}>＋</button></div>
    {roles.map(r=><button key={r.id} className={selectedRole===r.id&&!newRole?"selected":""} onClick={()=>{setNewRole(false);setSelectedRole(r.id);}}><i style={{background:r.color}}/><span>{r.name}</span><small>{members.filter(m=>m.role_ids?.includes(r.id)).length}</small></button>)}
   </aside>
   <div className="discord-settings-editor"><div className="discord-editor-title"><div><small>RÔLE</small><h3>{newRole?"Créer un rôle":activeRole?.name??"Sélectionne un rôle"}</h3></div>{activeRole&&<button className="discord-danger" disabled={busy} onClick={()=>void run(()=>request(`/servers/${serverId}/roles/${activeRole.id}`,token,{method:"DELETE"}),"Rôle supprimé.")}>Supprimer</button>}</div>
    {(activeRole||newRole)&&<><div className="discord-role-basic"><label>Nom du rôle<input value={name} maxLength={64} onChange={e=>setName(e.target.value)}/></label><label>Couleur du rôle<input type="color" value={color} onChange={e=>setColor(e.target.value)}/></label><label>Position<input type="number" min="0" max="250" value={position} onChange={e=>setPosition(Number(e.target.value))}/></label></div>
    <div className="discord-role-flags"><label><input type="checkbox" checked={hoist} onChange={e=>setHoist(e.target.checked)}/> Afficher séparément dans la liste des membres</label><label><input type="checkbox" checked={mentionable} onChange={e=>setMentionable(e.target.checked)}/> Autoriser les mentions de ce rôle</label></div>
    <div className="discord-permission-groups"><h3>Permissions du rôle</h3>{permissionGroups.map(group=><section key={group.title}><h4>{group.title}</h4>{group.items.map(([key,label])=><label key={key}><span>{label}</span><input type="checkbox" checked={permissions.includes(key)} onChange={()=>togglePermission(key)}/></label>)}</section>)}</div>
    <button className="discord-primary" disabled={busy||!name.trim()} onClick={()=>void saveRole()}>{busy?"Enregistrement…":"Enregistrer les modifications"}</button></>}
   </div>
  </div>}
  {tab==="members"&&<div className="discord-settings-grid"><aside className="discord-settings-list"><strong>Membres · {members.length}</strong>{members.map(m=><button key={m.id} className={selectedMember===m.id?"selected":""} onClick={()=>setSelectedMember(m.id)}><i className="discord-member-dot"/><span>{m.username}</span><small>@{m.handle}</small></button>)}</aside><div className="discord-settings-editor"><h3>Rôles attribués</h3><p>Sélectionne les rôles à attribuer à ce membre. Plusieurs rôles peuvent être cumulés.</p>{roles.map(r=><label className="discord-assignment-row" key={r.id}><span><i style={{background:r.color}}/>{r.name}</span><input value={r.id} type="checkbox" checked={assignmentIds.includes(r.id)} onChange={e=>setAssignmentIds(old=>e.target.checked?[...old,r.id]:old.filter(id=>id!==r.id))}/></label>)}<button className="discord-primary" disabled={!selectedMember||busy} onClick={()=>void saveAssignments()}>Enregistrer les rôles</button></div></div>}
  {tab==="channels"&&<div className="discord-channel-settings"><div className="discord-category-create"><input value={categoryName} onChange={e=>setCategoryName(e.target.value)} placeholder="Nom de la catégorie"/><button onClick={()=>void createCategory()} disabled={busy||!categoryName.trim()}>＋ Créer une catégorie</button></div><div className="discord-category-create"><input value={newChannelName} onChange={e=>setNewChannelName(e.target.value)} placeholder="Nom du nouveau salon"/><select value={newChannelType} onChange={e=>setNewChannelType(e.target.value as "text"|"voice")}><option value="text">Textuel</option><option value="voice">Vocal</option></select><button onClick={()=>void createChannel()} disabled={busy||!newChannelName.trim()}>＋ Créer un salon</button></div>
   <div className="discord-channel-columns"><aside className="discord-settings-list"><strong>Catégories</strong>{categories.map(cat=><button key={cat.id} className={selectedCategory===cat.id?"selected":""} onClick={()=>setSelectedCategory(cat.id)}><i>⌄</i><span>{cat.name}</span></button>)}<strong>Salons</strong>{channels.map(ch=><button key={ch.id} className={selectedChannel===ch.id?"selected":""} onClick={()=>setSelectedChannel(ch.id)}><i>{ch.type==="voice"?"◖":"#"}</i><span>{ch.name}</span></button>)}</aside>
   <div className="discord-settings-editor">{selectedCategoryInfo&&<><h3>Catégorie : {selectedCategoryInfo.name}</h3><label>Nom de la catégorie<input value={categoryEditName} onChange={e=>setCategoryEditName(e.target.value)}/></label><div className="discord-channel-actions"><button onClick={()=>void saveCategory()}>Enregistrer la catégorie</button><button className="discord-danger" onClick={()=>void deleteCategory()}>Supprimer la catégorie</button></div></>}<h3>{selectedChannelInfo?.name??"Choisis un salon"}</h3>{selectedChannelInfo&&<><label>Nom du salon<input value={renameChannelName} onChange={e=>setRenameChannelName(e.target.value)} maxLength={80}/></label><div className="discord-channel-actions"><button onClick={()=>void renameChannel()} disabled={busy||!renameChannelName.trim()}>Enregistrer le nom</button><button className="discord-danger" onClick={()=>void deleteChannel()} disabled={busy}>Supprimer le salon</button></div><label>Catégorie<select value={meta.find(m=>m.id===selectedChannel)?.category_id??""} onChange={e=>void moveChannel(selectedChannelInfo,e.target.value)}><option value="">Aucune catégorie</option>{categories.map(cat=><option key={cat.id} value={cat.id}>{cat.name}</option>)}</select></label><h3>Permissions du salon</h3><label>Rôle concerné<select value={selectedRole} onChange={e=>setSelectedRole(e.target.value)}>{roles.map(r=><option key={r.id} value={r.id}>{r.name}</option>)}</select></label>{permissionGroups.map(group=><section className="discord-channel-permissions" key={group.title}><h4>{group.title}</h4>{group.items.map(([key,label])=><div key={key}><span>{label}</span><select value={overwrite?.allow_permissions.includes(key)?"allow":overwrite?.deny_permissions.includes(key)?"deny":"inherit"} onChange={e=>setOverwritePermission(key,e.target.value as "allow"|"deny"|"inherit")}><option value="inherit">Neutre</option><option value="allow">Autoriser</option><option value="deny">Refuser</option></select></div>)}</section>)}<button className="discord-primary" onClick={()=>void saveOverwrite()} disabled={busy||!overwrite}>Enregistrer les permissions du salon</button></>}</div></div>
  </div>}
 </section>;
}
