# Revizo v2

Application web de révision (français, mobile-first) qui transforme vos documents en cours structuré et fiches de révision intelligentes.

## Importer (onglet Créer)
- 📸 **Photo** : cours manuscrits/polycopiés → OCR (Tesseract.js, français)
- 📄 **Document** : PDF (pdf.js), Word (mammoth), PowerPoint (JSZip), TXT/MD
- 🎙️ **Audio** : dictée en direct (Web Speech API, fr-FR)
- ✨ **Génération IA** : décrivez le sujet — mode IA complet avec clé API (Mistral/OpenAI, optionnel, stockée localement), plan de travail en mode local
- ✍️ **Notes collées** : `terme : définition`, `terme = définition`, `Q: … A: …`, `terme - définition`, `tableau | colonne`, `terme; définition`

## Ce que l'app produit
- **Cours structuré** : chapitres détectés, sous-points, définitions
- **Fiches intelligentes** : définitions, faits clés, moyens mnémotechniques (acrostiches)
- **Carte mentale** : vue schématique cliquable du cours (SVG)
- **Quiz** : QCM, Vrai/Faux, texte à trous, quiz mélangé, quiz express multi-paquets
- **Audio** : synthèse vocale des cartes et du cours
- **Prof virtuel** (onglet Prof) : répond à partir de vos cours ; avec clé API → vrai tuteur IA

## Révision intelligente
Algorithme **SM-2 adaptatif** : chaque réponse (et sa rapidité) ajuste la facilité de la carte et programme la prochaine révision au moment optimal (1 j → 3 j → 1 sem → …). Streak quotidien, statistiques 7 jours, suivi de mémorisation à long terme.

## Utilisation
Ouvrir `index.html` ou la page GitHub Pages. Sur iPhone : Safari → Partager → *Sur l'écran d'accueil*. Les données restent sur l'appareil (localStorage) ; export/import JSON dans Options.

## 🧠 Atelier mémorisation (neurosciences)

Onglet **Atelier** dans chaque paquet — 13 techniques selon le besoin :

| Intégrées | Exercices guidés |
|---|---|
| 🃏 Flashcards (rappel actif) | 📄 Feuille blanche (récupération libre notée) |
| ⏳ Répétition espacée SM-2 | 🏛️ Palais mental (lieux + parcours) |
| 🗺️ Cartes mentales | 🧩 Chunking (blocs de 3) · 🔤 Acrostiches |
| 🖼️ Double codage (schémas Wikipedia + SVG) | 🎓 Feynman (explication notée) · 🔢 Système majeur |
| | 📚 Méthode des liens (histoire à trous) · ➡️ Ordre juste · 🔀 Entrelacement · 👤 Visage-nom |

Les associations, palais, chevilles et histoires sont enregistrés et réutilisés pendant les révisions.
