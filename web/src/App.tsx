const sections = [
 { title: "Scolaire", items: ["Mathématiques","Français","Histoire-Géographie","Anglais","Espagnol","Allemand","Physique-Chimie","SVT","Technologie","Informatique","Arts plastiques","Musique","EPS","Philosophie","SES","Autres matières"] },
 { title: "Études supérieures", items: ["Droit","Médecine et santé","Informatique","Ingénierie","Commerce et gestion","Économie","Sciences","Lettres et langues","Arts et design","Architecture","Sciences humaines","BTS et BUT","Classes préparatoires","Autres formations"] },
 { title: "Communautés", items: ["Gaming","Art et création","Clubs et associations","Communauté","Projets","Technologie","Autres"] }
];
export default function App() {
 return <main className="shell">
  <aside className="rail"><div className="brand-mark">A</div><nav>
   {["Annuaire","Mes serveurs","Messages privés","Amis","Profil","Paramètres","Suggestions"].map((x,i)=><a className={i===0?"active":""} href="#annuaire" key={x}>{x}</a>)}
  </nav><small>AGORA · PRÉVERSION</small></aside>
  <section className="content" id="annuaire">
   <header><span>ESPACE COMMUNAUTAIRE</span><span className="status">● Prototype d'interface</span></header>
   <div className="intro"><p>DÉCOUVRIR</p><h1>L'annuaire</h1><label>Des espaces pour apprendre, créer et échanger.</label></div>
   <div className="search"><label htmlFor="search">Rechercher un serveur</label><input id="search" placeholder="Nom, matière ou centre d'intérêt…" /><small>La recherche sera connectée à l'API dans une prochaine étape.</small></div>
   <div className="grid">{sections.map(s=><article key={s.title}><div className="cathead"><h2>{s.title}</h2><small>{String(s.items.length).padStart(2,"0")}</small></div><ul>{s.items.map(item=><li key={item}><a href="#annuaire">{item}<b>↗</b></a></li>)}</ul></article>)}</div>
   <footer><span>AGORA — Un lycée. Une communauté.</span><span>AGORA n'est pas affiliée à la Croix-Rouge de Brest et ne représente pas cet organisme.</span></footer>
  </section>
 </main>;
}
