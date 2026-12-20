import React from "react";

const developers = [
  {
    name: "fox.zip",
    role: "Cofondateur · Développeur",
    subtitle: "Tech enthusiast · Développeur · Cybersécurité",
    avatar: "f",
    avatarClass: "fox",
    intro: "Salut ! Moi, c’est fox.zip, également connu sous le pseudo xøƒc. J’ai 15 ans et je suis passionné par l’informatique, les nouvelles technologies, les jeux vidéo et la cybersécurité.",
    extra: "J’ai un niveau en informatique situé entre intermédiaire et avancé. Je suis plutôt discret, mais toujours curieux d’apprendre et de découvrir de nouvelles choses.",
    passions: [
      ["Informatique", "nouvelles technologies et développement."],
      ["Cybersécurité", "pentest et réseaux."],
      ["Gaming", "Roblox et Minecraft."],
      ["Intelligence artificielle", "découverte et développement de projets IA."],
    ],
    projects: [
      "Je suis cofondateur et développeur de NovaAI au sein d’IMORTAL CORP. Je participe également à un serveur Discord communautaire.",
      "Mon objectif est de devenir pentester, d’approfondir mes connaissances en cybersécurité et, à long terme, de développer mes propres projets technologiques et de créer une entreprise.",
    ],
    tags: ["Développement", "Pentest", "Réseaux", "IA"],
    linkLabel: "Discord communautaire",
  },
  {
    name: "Nyvex",
    role: "Cofondateur · Développeur",
    subtitle: "Tech enthusiast · Full-stack developer · IA & game development",
    avatar: "N",
    avatarClass: "nyvex",
    intro: "Salut ! Moi, c’est Nyvex. Je suis passionné par l’informatique, le développement logiciel, les nouvelles technologies, les jeux vidéo et l’intelligence artificielle.",
    extra: "Je m’intéresse particulièrement à la création de projets technologiques, de la conception à la réalisation. J’aime comprendre comment les systèmes fonctionnent, expérimenter de nouvelles technologies et développer mes propres solutions.",
    passions: [
      ["Développement", "programmation, développement web et logiciel, création de langages."],
      ["Intelligence artificielle", "conception de modèles IA et développement de systèmes intelligents."],
      ["Gaming", "jeux vidéo, game design et développement de jeux."],
      ["Informatique", "systèmes d’exploitation, architecture informatique et nouvelles technologies."],
      ["Cybersécurité", "réseaux et sécurité informatique."],
    ],
    projects: [
      "Je suis cofondateur et développeur de NovaAI, un projet d’intelligence artificielle développé avec les autres membres d’IMORTAL CORP.",
      "Je travaille également sur plusieurs projets personnels, notamment NOVA, un langage de programmation que je souhaite développer, NovaOS, un projet de système d’exploitation, ainsi qu’Equilibrion, un jeu vidéo RPG sandbox semi open world.",
      "Mon ambition est de devenir développeur informatique, d’approfondir mes compétences en intelligence artificielle et en cybersécurité, puis de créer mon propre studio technologique et de développer des projets innovants.",
    ],
    tags: ["Développement", "Intelligence artificielle", "Game Dev", "Systèmes", "Cybersécurité"],
    linkLabel: "Discord",
  },
];

export function DevelopersPage() {
  return <main className="developers-page">
    <header className="developers-heading">
      <span className="developers-eyebrow">DERRIÈRE AGORA</span>
      <h1>Les développeurs</h1>
      <p>Les personnes qui imaginent, construisent et font évoluer le projet.</p>
    </header>
    <section className="developers-grid" aria-label="Équipe de développement">
      {developers.map(person => <article className="developer-card" key={person.name}>
        <div className={`developer-avatar ${person.avatarClass}`} aria-hidden="true"><span>{person.avatar}</span></div>
        <span className="developer-role">{person.role}</span>
        <h2>{person.name}</h2>
        <p className="developer-subtitle">{person.subtitle}</p>
        <div className="developer-bio"><p>{person.intro}</p><p>{person.extra}</p></div>
        <section className="developer-section">
          <h3>Mes passions</h3>
          <ul>{person.passions.map(([title, detail]) => <li key={title}><strong>{title} :</strong> {detail}</li>)}</ul>
        </section>
        <section className="developer-section developer-projects">
          <h3>Mes projets et ambitions</h3>
          {person.projects.map((paragraph, index) => <p key={index}>{paragraph}</p>)}
        </section>
        <div className="developer-tags">{person.tags.map(tag => <span key={tag}>{tag}</span>)}</div>
        <div className="developer-card-footer"><span>{person.linkLabel} <span aria-hidden="true">↗</span></span></div>
      </article>)}
    </section>
  </main>;
}
