// Indépendant des modules de la borne. Un téléchargement interrompu ne doit
// pas laisser une interface sans texte ni moyen de revenir à la connexion.
(() => {
  const panel = document.getElementById("startup");
  const message = document.getElementById("loadingStatus");
  const warn = () => {
    if (!panel.hidden && !panel.dataset.failure)
      message.textContent = "L’ouverture prend plus de temps que prévu. Vérifiez votre connexion ou réessayez.";
  };
  const timer = setTimeout(warn, 12000);
  document.getElementById("terminalApp").addEventListener("error", () => {
    clearTimeout(timer);
    message.textContent = "Le chargement de la borne a été interrompu. Réessayez dans Safari ou Chrome.";
  });
})();
