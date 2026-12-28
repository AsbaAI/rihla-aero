// Indépendant des modules de la borne. Un téléchargement interrompu ne doit
// pas laisser une interface sans texte ni moyen de revenir à la connexion.
(() => {
  // Les anciens WebKit disposent des modules ES mais pas encore de Object.hasOwn.
  if (!Object.hasOwn) Object.defineProperty(Object, "hasOwn", {
    value: (object, key) => Object.prototype.hasOwnProperty.call(object, key),
    configurable: true, writable: true,
  });
  const panel = document.getElementById("startup");
  const message = document.getElementById("loadingStatus");
  const warn = () => {
    if (!panel.hidden && !panel.dataset.failure)
      message.textContent = "L’ouverture prend plus de temps que prévu. Vérifiez votre connexion ou réessayez.";
  };
  const timer = setTimeout(warn, 12000);
  function failed() {
    if (panel.hidden || panel.dataset.failure) return;
    clearTimeout(timer);
    message.textContent = "Le chargement de la borne a été interrompu. Réessayez dans Safari ou Chrome.";
  }
  document.getElementById("terminalApp").addEventListener("error", failed);
  window.addEventListener("error", failed, { once: true });
})();
