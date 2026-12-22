export function DonationPage(){
  return <section className="feature-center">
    <div className="intro">
      <p>FAIRE VIVRE LE PROJET</p>
      <h1>Soutenir AGORA</h1>
      <label>AGORA est gratuit. Si tu apprécies le projet, tu pourras éventuellement contribuer à ses frais de fonctionnement.</label>
    </div>
    <section className="feature-panel class-server-panel">
      <h2>Un projet communautaire, accessible à tous</h2>
      <p>Les dons seront entièrement facultatifs. Ils ne débloqueront aucune fonctionnalité, aucun badge et aucun avantage : tout le monde utilisera AGORA dans les mêmes conditions.</p>
      <div className="settings-theme-actions" aria-label="Engagements AGORA">
        <span>✓ Aucun abonnement</span>
        <span>✓ Aucune fonctionnalité payante</span>
        <span>✓ Aucun avantage lié à un don</span>
      </div>
    </section>
    <section className="feature-panel">
      <h2>À quoi serviraient les dons ?</h2>
      <ul>
        <li>Hébergement et fonctionnement des serveurs.</li>
        <li>Stockage des fichiers et sauvegardes.</li>
        <li>Envoi des e-mails de sécurité et de compte.</li>
        <li>Infrastructure des salons vocaux.</li>
        <li>Sécurité, maintenance et développement.</li>
      </ul>
    </section>
    <section className="feature-panel">
      <h2>Les dons ne sont pas encore ouverts</h2>
      <p>Nous préparons un moyen de contribution transparent et sécurisé. Aucun paiement n'est actuellement accepté depuis AGORA.</p>
      <button type="button" disabled aria-disabled="true">Les dons seront bientôt disponibles</button>
      <small>Avant l'ouverture, le bénéficiaire et le cadre de collecte seront clairement présentés. Ne verse jamais d'argent à une personne qui prétend collecter des dons pour AGORA en dehors d'un canal officiel annoncé ici.</small>
    </section>
  </section>;
}
