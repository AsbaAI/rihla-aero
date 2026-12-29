# Fiche d’implantation · à copier dans le dossier privé du site

| Information | Valeur validée | Responsable et date |
|---|---|---|
| Site, secteur, zone, horaires et périmètre interdit | | |
| Profil, SHA du logiciel, révision et origine du plan | | |
| Identifiant, emplacement, orientation et point d’aide | | |
| Langues, lecture de droite à gauche, signes et accessibilité | | |
| Matériel, hauteur écran, CPU, mémoire, stockage et alimentation de secours | | |
| OS, navigateur administré, clavier, carte son, micro et caméra autorisés | | |
| Niveau de bruit, contre-jour, distance et angle d’approche | | |
| Référent de sûreté, emplacement du relais humain et procédure de fermeture | | |
| Fenêtre de maintenance, délai de reprise et perte de configuration acceptable | | |
| Objectifs de disponibilité, p95, erreurs d’intention et faux déclenchements | | |
| Durées de conservation, base légale, information, autorisations et droits | | |
| Licences, droits des médias et approbation accessibilité | | |

## Flux à approuver séparément

| Origine → destination | Protocole et port | Données et finalité | Responsable, région et conservation | Repli et preuve du test |
|---|---|---|---|---|
| Navigateur → frontal | HTTPS 443 avec certificat client | | | |
| Frontal → processus | Boucle locale 8765 ou 8770 | | | |
| Hôte → DNS, temps et PKI du site | | | | |
| Kit plan → départs facultatifs | | | | |
| Kit plan → sélecteur facultatif | | | | |
| Gestion et supervision | | | | |

Joindre le [registre des liaisons](liaisons.csv), le plan signé et les dérogations. Indiquer uniquement les références du coffre et les dates de rotation, jamais la valeur d’un secret.
