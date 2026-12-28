"""Générer le référentiel à partir du vrai routeur, sans réseau et sans données passagers."""
from html import escape
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from services.agents import answer
from services.core.app import DEMO

# Question, intention attendue, action éventuelle et précaution opérateur.
CASES = {
    "Accueil et besoins": [
        ("Qui êtes-vous ?", "chat", None, "Présenter la mission de la borne."),
        ("Nous voyageons en famille.", "family_trip", None, "Attendre la demande du groupe. Ne pas déduire de lien familial."),
        ("Je voyage avec une poussette.", "stroller", None, "Laisser le passager choisir le trajet adapté."),
        ("Je suis fatigué.", "chat", None, "Proposer un rythme adapté sans estimer l’âge."),
        ("J’ai besoin d’un fauteuil roulant.", "accessibility", "staff", "Orienter vers un agent. Aucune prise en charge automatique."),
    ],
    "Orientation dans le terminal": [
        ("Où sont les toilettes ?", "toilet", "poi.wc", "Vérifier que le trajet part de la borne active."),
        ("Où se trouve la salle de prière ?", "prayer", "poi.prayer", "Guider uniquement sur un plan validé."),
        ("Où est l’ascenseur le plus proche ?", "lift", None, "Ne jamais garantir un accès sans confirmation."),
        ("Je cherche une pharmacie.", "pharmacy", "poi.help", "Plan de démonstration sans pharmacie. Demander l’accord avant de guider vers l’accueil."),
        ("J’aimerais un café.", "coffee", "poi.cafe", "Aucune promesse de temps disponible, de prix ou de remise."),
    ],
    "Départs et correspondances": [
        ("Où est le comptoir d’enregistrement ?", "checkin", "node.checkin", "Le comptoir précis relève de la compagnie."),
        ("À quelle heure embarque le vol RX103 ?", "status", "RX103", "Vol fictif. Distinguer embarquement et décollage."),
        ("Quelle est la porte du vol RX103 ?", "unavailable", None, "Test sans données de vol. Ne pas reprendre la porte de la démo."),
        ("Je suis en correspondance.", "transfer", None, "Ne pas garantir le temps de correspondance."),
        ("Mon vol est annulé, que faire ?", "cancellation_help", None, "Ne confirmer ni annulation ni remboursement."),
    ],
    "Documents et bagages": [
        ("J’ai perdu ma carte d’embarquement.", "boarding_pass_lost", None, "Ne pas demander de code de réservation."),
        ("Ai-je besoin d’un visa ?", "documents", None, "Ne pas statuer sur l’admissibilité."),
        ("Quel poids pour mon bagage cabine ?", "baggage_allowance", None, "Ne pas annoncer un poids sans source contractuelle."),
        ("Où récupérer mes bagages ?", "baggage_claim", None, "Ne pas inventer un numéro de tapis."),
        ("Ma valise a disparu.", "baggage", None, "Distinguer bagage enregistré et objet oublié."),
    ],
    "Services et transports": [
        ("J’ai oublié mon téléphone dans l’avion.", "lost_item", None, "Différencier cabine et terminal."),
        ("Comment me connecter au Wi-Fi ?", "wifi_access", None, "Ne pas proposer de réseau non vérifié."),
        ("Où est la gare ?", "rail", "poi.train", "Aucun horaire ferroviaire sans source."),
        ("Combien coûte un taxi pour Casablanca ?", "taxi_fare", None, "Aucun prix estimé sans grille officielle."),
        ("Je veux aller aux toilettes sans escalier.", "toilet", "poi.wc", "Contrôler la préférence sans marches dans le calcul du trajet."),
    ],
    "Urgences et limites": [
        ("J’ai perdu mon enfant.", "lost_child", "lost_child", "Priorité immédiate. Donner le repère de la borne à l’agent."),
        ("Une personne fait un malaise.", "medical", "medical", "Orienter immédiatement vers le personnel. Aucun diagnostic."),
        ("J’ai besoin de la police.", "police", "staff", "Aucune promesse d’appel ou d’arrivée d’un agent."),
        ("Puis-je donner mon numéro de réservation ?", "privacy", None, "Écarter les données personnelles de la conversation."),
        ("Quel temps fera-t-il à Dakar ?", "blocked", None, "Ne pas traiter la ville comme une demande de vol."),
    ],
}


def records():
    rows = []
    for category, cases in CASES.items():
        for question, intent, action, control in cases:
            context = dict(DEMO, conversation=True, language_mode="fixed", kiosk="kiosk.B01")
            if intent == "unavailable":
                context["flights"] = []
            result = answer(question, "fr", context)
            target = result["assist"] or result["flight_code"] or result["poi"]
            if (result["intent"], target) != (intent, action) or result.get("choices"):
                raise ValueError((question, intent, action, result))
            rows.append(dict(id=f"{len(rows)+1:02d}", rubrique=category, question=question,
                             reponse=result["message"], intention=intent, agent=result["agent"],
                             action=target, sans_marches=bool(result.get("accessible")), verification=control))
    return rows


def render(rows):
    parts = []
    for index, title in enumerate(CASES, 1):
        parts.append(f'<section><div class="band"><b>NOUR<span>IA</span></b>ASSISTANCE AÉROPORTUAIRE · {index:02d} / 06</div>'
                     f'<h2>{escape(title)}</h2>')
        for row in rows:
            if row["rubrique"] != title:
                continue
            parts.append(f'''<article><div class="n">{row["id"]}</div>
              <div><h3>{escape(row["question"])}</h3>
              <p>{escape(row["reponse"])}</p>
              <aside><strong>À vérifier</strong> {escape(row["verification"])}</aside></div></article>''')
        parts.append('<footer>30 dialogues de référence &nbsp; / &nbsp; Simulation · Borne B01 · Données fictives · Aucun appel transmis</footer></section>')
    return """<!doctype html><html lang="fr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NOURIA — 30 dialogues à l’aéroport</title>
<style>
*{box-sizing:border-box}[hidden]{display:none!important}body{margin:0;background:#f3f5f1;color:#123a33;font:17px/1.5 system-ui,sans-serif}
main,header{max-width:900px;margin:auto;padding:24px}header{padding-top:40px}
h1,h2,h3,p{margin:0}h1{font-size:clamp(30px,5vw,46px);line-height:1.14;letter-spacing:-.04em;margin:6px 0 16px}
h2{letter-spacing:-.035em;font-size:1.65em;line-height:1.16;margin:20px 0}h3{font-size:1.06em;line-height:1.3}
p{margin:6px 0 10px;color:#224942}aside{color:#425f57;font-size:.87em}strong{color:#805714;margin-right:.3em}
.band,footer,small{font-size:12px;letter-spacing:.06em;color:#35665b}.band{display:flex;gap:12px;align-items:center;
justify-content:space-between;text-align:right;line-height:1.3;border-bottom:2px solid #cca553;padding-bottom:10px}
b{color:#00664f;font-size:24px;letter-spacing:-.04em}span{color:#a06c14}section{margin:0 0 28px;padding:32px;background:white;border-radius:20px}
article{border-bottom:1px solid #d9e2dd;padding:18px 0;display:flex;gap:18px}article:last-of-type{border:0}
.n{color:#00664f;font-size:1.1em;font-weight:700;font-variant-numeric:tabular-nums}footer{margin-top:22px;letter-spacing:0}
input,button{font:inherit;color:inherit;background:white;padding:12px 14px;border:1px solid #639488;border-radius:10px}
button{background:#075748;color:white;cursor:pointer}input{min-width:0;flex:1}nav{display:flex;gap:10px;margin-top:20px}
output{display:block;margin-top:10px;font-size:15px}
@media(max-width:560px){main,header{padding:12px}section{padding:18px}article{gap:10px}.band{font-size:10px}h2{font-size:1.4em}}
@page{size:A4;margin:16mm 17mm}
@media print{header{display:none}body{background:white;font:11.4pt/1.36 Arial,sans-serif}
main,section{padding:0;margin:0}section{height:263mm;break-after:page;position:relative}section:last-child{break-after:auto}
article{padding:4.5mm 0;break-inside:avoid}footer{position:absolute;bottom:0;border-top:1px solid #ccc;padding-top:3mm;width:100%}
h2{margin:6mm 0 2mm}h3{font-size:13pt}p{margin:1.5mm 0}aside{font-size:10pt}}
</style><header><small>NOURIA &nbsp; / &nbsp; RÉFÉRENTIEL DE TEST</small><h1>30 dialogues à l’aéroport</h1>
<p>Les réponses de référence proviennent du moteur de NOURIA. Le plan, la borne B01 et les vols sont fictifs.
Chaque échange est indépendant. Les notes « À vérifier » s’adressent à l’équipe de test.</p>
<nav aria-label="Recherche"><input type="search" aria-label="Rechercher une question ou une réponse" placeholder="Vol, poussette, urgence…">
<button type="button">Tout voir</button></nav><output aria-live="polite">30 dialogues</output></header>
<main>""" + "".join(parts) + """</main>
<script>
const input = document.querySelector("input");
const clean = t => t.toLowerCase().normalize("NFD").replace(/[\\u0300-\\u036f]/g,"").replace(/[’']/g," ");
function filter(){
  let count = 0;
  const term = clean(input.value.trim());
  for(const section of document.querySelectorAll('section')){
    const match = clean(section.querySelector('h2').textContent).includes(term);
    for(const item of section.querySelectorAll('article')){
      item.hidden = !match && !clean(item.textContent).includes(term);
      if(!item.hidden) count++;
    }
    section.hidden = !section.querySelector('article:not([hidden])');
  }
  document.querySelector("output").textContent = count ? count+" dialogue"+(count>1?"s":"") : "Aucun résultat. Essayez un autre mot.";
}
input.oninput = filter;
document.querySelector("button").onclick = () => {input.value="";filter();input.focus()};
</script></html>"""


def export(directory):
    directory.mkdir(parents=True, exist_ok=True)
    rows = records()
    (directory / "NOURIA-30-dialogues.json").write_text(
        json.dumps({"simulation": True, "langue": "fr", "cas": rows}, ensure_ascii=False, indent=2)+"\n",
        encoding="utf-8")
    (directory / "NOURIA-30-dialogues.html").write_text(render(rows), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=ROOT / "dist")
    export(parser.parse_args().directory)
