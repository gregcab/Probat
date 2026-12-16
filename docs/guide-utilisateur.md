# Guide utilisateur de Probat

Probat sert à **prendre des preuves de test** (captures d'écran) pendant que vous testez
une application, puis à les **rassembler dans un document Word** prêt à joindre à un
ticket ou à un cahier de recette.

> Les captures d'écran de ce guide montrent la version Windows/Linux. Sur Mac, les
> fenêtres ont l'apparence macOS, mais les écrans sont les mêmes.

## Sommaire
1. [Installation](#1-installation)
   - [Windows](#windows)
   - [macOS](#macos)
2. [Premier lancement](#2-premier-lancement)
3. [La fenêtre principale](#3-la-fenêtre-principale)
4. [Faire un test pas à pas](#4-faire-un-test-pas-à-pas)
5. [Capturer : zone, fenêtre active, plein écran](#5-capturer--zone-fenêtre-active-plein-écran)
6. [Décrire chaque étape](#6-décrire-chaque-étape)
7. [Annoter et flouter une capture](#7-annoter-et-flouter-une-capture)
8. [Exporter le rapport Word](#8-exporter-le-rapport-word)
9. [Sessions et fichiers](#9-sessions-et-fichiers)
10. [Paramètres](#10-paramètres)
11. [Raccourcis clavier](#11-raccourcis-clavier)
12. [Questions fréquentes et problèmes](#12-questions-fréquentes-et-problèmes)

---

## 1. Installation

Probat n'a **pas besoin de droits administrateur**, ni pour l'installer ni pour
l'utiliser.

**Où télécharger :**

| | Lien |
|---|---|
| Dernière version publiée (sans compte GitHub) | https://github.com/gregcab/Probat/releases/latest |
| Toutes les versions | https://github.com/gregcab/Probat/releases |
| Compilations automatiques (compte GitHub requis) | https://github.com/gregcab/Probat/actions/workflows/build.yml |

Sur la page d'une version, les fichiers sont dans la section **Assets** :
- `Probat.exe` pour Windows ;
- `Probat-macos.zip` pour macOS.

Tant qu'aucune version n'est publiée, passez par les compilations automatiques :
1. Connectez-vous sur https://github.com (le compte est gratuit).
2. Ouvrez https://github.com/gregcab/Probat/actions/workflows/build.yml et cliquez sur la
   première ligne avec une coche verte ✅.
3. Descendez **tout en bas de la page**, jusqu'à la section **Artifacts**, et cliquez sur
   **Probat-windows-portable** (Windows) ou **Probat-macos** (Mac).
4. Le fichier téléchargé est un `.zip` : décompressez-le (voir ci-dessous).

### Windows

1. Si vous avez téléchargé un `.zip`, faites un clic droit dessus, puis **Extraire tout**.
2. Copiez `Probat.exe` dans un dossier à vous, par exemple `Documents\Probat\` ou
   `C:\Users\<vous>\AppData\Local\Probat\`.
3. Double-cliquez sur `Probat.exe`.
4. Si Windows affiche **« Windows a protégé votre ordinateur »**, cliquez sur
   **Informations complémentaires**, puis sur **Exécuter quand même**. Ce message
   apparaît parce que l'application n'est pas signée par un éditeur payant.
5. Facultatif : clic droit sur `Probat.exe`, puis **Épingler à la barre des tâches**.

Pour désinstaller, supprimez simplement `Probat.exe`.

### macOS

Cette version fonctionne sur les Mac à puce Apple (M1, M2, M3, M4…).

1. Double-cliquez sur `Probat-macos.zip` pour le décompresser. Vous obtenez `Probat.app`.
   Si vous avez téléchargé l'artefact depuis GitHub Actions, le zip contient un autre
   zip : double-cliquez aussi sur celui-ci.
2. Glissez `Probat.app` dans votre dossier **Applications personnel** (`~/Applications`,
   c'est-à-dire *Départ › Applications* dans votre dossier de départ). Le dossier
   Applications principal peut demander un mot de passe administrateur, pas celui-ci.
   Si ce dossier n'existe pas, créez-le, ou mettez simplement l'application dans
   *Documents*.
3. Premier lancement : macOS bloque les applications qui ne viennent pas de l'App Store
   ou d'un développeur identifié.
   - Faites un **clic droit** sur `Probat.app`, choisissez **Ouvrir**, puis **Ouvrir** à
     nouveau.
   - Sur macOS 15 (Sequoia) et plus récent, si ce n'est pas proposé : essayez d'ouvrir
     l'application une fois, puis allez dans **Réglages Système › Confidentialité et
     sécurité**, descendez et cliquez sur **Ouvrir quand même**.
   - Si macOS indique que l'application est « endommagée », ouvrez l'application
     **Terminal** et tapez la commande suivante (aucun mot de passe n'est demandé) :
     ```bash
     xattr -dr com.apple.quarantine ~/Applications/Probat.app
     ```
4. Autorisez l'**enregistrement de l'écran** (voir la partie suivante).

---

## 2. Premier lancement

**Sur Windows**, Probat démarre directement. Si un raccourci clavier est déjà pris par
une autre application, un message vous le dit : changez-le dans
*Fichier › Paramètres* (voir [Paramètres](#10-paramètres)).

**Sur Mac**, macOS doit autoriser Probat à voir l'écran. À la première capture :
1. Probat affiche un message et propose d'ouvrir les réglages : cliquez sur **Oui**.
2. Dans **Réglages Système › Confidentialité et sécurité › Enregistrement de l'écran**
   (ou « Enregistrement de l'écran et de l'audio système »), activez **Probat**.
3. **Quittez Probat** (⌘Q) et relancez-le. L'autorisation n'est prise en compte
   qu'après un redémarrage de l'application.

Sans cette autorisation, macOS ne fournit que le fond d'écran, sans les fenêtres.

---

## 3. La fenêtre principale

![Fenêtre principale de Probat](images/fenetre-principale.png)

| Zone | Rôle |
|---|---|
| **Boutons du haut** | *Capturer une zone*, *Fenêtre active*, *Plein écran*. Le raccourci clavier est écrit sous chaque bouton. |
| **Résultat** (en haut à droite) | Résultat global du test, calculé à partir des étapes : rouge si une étape est en échec. |
| **Exporter vers Word** | Crée le document de preuve. |
| **Informations du test** (à gauche) | Projet, ID du cas de test, titre, testeur, environnement, version, objectif. Tout cela apparaît en tête du rapport. |
| **Étapes** (au centre) | La liste des captures, dans l'ordre, avec une miniature, le statut et l'heure. |
| **Étape sélectionnée** (à droite) | L'aperçu de la capture, sa description, son statut et un commentaire. |

---

## 4. Faire un test pas à pas

1. **Ouvrez Probat** et laissez-le ouvert pendant tout le test. Il peut rester derrière
   les autres fenêtres.
2. **Remplissez les informations du test** à gauche : au minimum l'*ID du cas de test*
   et le *titre*. Le nom du dossier et du rapport en dépendent.
3. **Faites votre test** dans l'application à tester. À chaque étape importante,
   **appuyez sur un raccourci** (voir la partie suivante). Un message vert
   **« ✔ Étape n capturée »** confirme chaque capture.
4. **Revenez dans Probat** et, pour chaque étape, indiquez une description, un statut
   et un commentaire si besoin.
5. Si nécessaire, **annotez ou floutez** les captures.
6. **Exportez vers Word** (`Ctrl+E` sous Windows, `⌘E` sur Mac).

Tout est **enregistré automatiquement** au fur et à mesure : vous ne perdez rien si
vous fermez Probat.

---

## 5. Capturer : zone, fenêtre active, plein écran

| Capture | Windows | Mac | Ce qui est capturé |
|---|---|---|---|
| **Zone** | `Ctrl+Maj+A` | `⌃⌥A` (Ctrl+Option+A) | Le rectangle que vous dessinez à la souris |
| **Fenêtre active** | `Ctrl+Maj+W` | `⌃⌥W` | La fenêtre dans laquelle vous travaillez, sans le reste de l'écran |
| **Plein écran** | `Ctrl+Maj+F` | `⌃⌥F` | Tous les écrans |

Les raccourcis fonctionnent **depuis n'importe quelle application** : pas besoin de
revenir dans Probat.

### Capturer une zone

L'écran se fige et s'assombrit. Cliquez et faites glisser pour dessiner le rectangle à
capturer : la taille s'affiche pendant que vous dessinez. Relâchez le bouton pour
capturer. Appuyez sur **Échap** (ou faites un clic droit) pour annuler.

![Sélection d'une zone](images/selection-zone.png)

Sur Mac, c'est la sélection habituelle de macOS (curseur en croix) : faites glisser
pour sélectionner, **Échap** pour annuler.

### Capturer la fenêtre active

Cliquez dans la fenêtre à capturer, puis appuyez sur le raccourci. Seule cette fenêtre
est capturée, et **son titre est enregistré** avec l'étape (et repris dans le rapport).

### Avec les boutons plutôt que les raccourcis

Si vous cliquez sur un bouton de Probat, Probat se cache pour ne pas apparaître sur la
capture.
- Pour **Fenêtre active** et **Plein écran**, il attend **2 secondes** : cliquez
  pendant ce temps dans la fenêtre à capturer. Le délai se règle dans les
  [Paramètres](#10-paramètres).
- Pour **Zone**, la sélection s'affiche tout de suite.

### Importer une image existante

*Capture › Importer une image…* ajoute comme étape une image déjà enregistrée (PNG,
JPG…).

---

## 6. Décrire chaque étape

Cliquez sur une étape dans la liste, puis remplissez à droite :

- **Description de l'étape** : ce que vous avez fait, par exemple « Clic sur
  Enregistrer ». Par défaut, c'est le titre de la fenêtre capturée.
- **Statut** :

  | Statut | Quand l'utiliser | Effet sur le résultat global |
  |---|---|---|
  | **Réussi** | Le comportement est conforme | Résultat « Réussi » si aucune étape n'est en échec ni bloquée |
  | **Échec** | Le comportement n'est pas conforme (bug) | Le résultat global passe en **Échec** |
  | **Bloqué** | Impossible de continuer (environnement indisponible…) | Résultat « Bloqué », sauf si une étape est en échec |
  | **Info** | Simple capture de contexte | Aucun effet |

- **Commentaire** : le résultat attendu et le résultat obtenu, un numéro de ticket…

Pour réorganiser les étapes, utilisez les boutons **▲ ▼** sous la liste.
**🗑 Supprimer** retire l'étape et son image (touche **Suppr** également).

---

## 7. Annoter et flouter une capture

**Double-cliquez** sur une capture (dans la liste ou dans l'aperçu), ou cliquez sur
**✎ Annoter / flouter**. L'éditeur s'ouvre :

![Éditeur d'annotations](images/editeur.png)

Choisissez un outil en haut, puis dessinez sur l'image :

| Outil | Touche | Usage |
|---|---|---|
| **▭ Cadre** | `R` | Encadrer un élément (ici, le message d'erreur) |
| **➜ Flèche** | `A` | Pointer un élément |
| **▮ Surligner** | `H` | Marqueur jaune transparent |
| **T Texte** | `T` | Cliquer à un endroit, puis taper le texte |
| **▒ Flouter** | `B` | Rendre illisibles les **données sensibles** (mots de passe, IBAN, noms…) |
| **■ Masquer** | `M` | Recouvrir d'un rectangle plein |
| **⌗ Rogner** | `C` | Ne garder que la partie sélectionnée |

- **Couleur** et **Épaisseur** se règlent dans la barre d'outils.
- **↶ Annuler** (`Ctrl+Z`, ou `⌘Z` sur Mac) annule la dernière action, y compris un
  rognage.
- **✔ Enregistrer** (`Entrée`) applique les modifications. **Fermer** (`Échap`) quitte
  sans enregistrer.

> 🔒 **Données sensibles** : le flou est **définitif**. Par défaut, Probat **ne garde
> pas** l'image d'origine, pour que les données floutées ne restent nulle part sur le
> disque. Vous pouvez changer ce comportement dans les Paramètres.

Pour ouvrir l'éditeur automatiquement après chaque capture, cochez
**« Ouvrir l'éditeur après chaque capture »** sous les boutons du haut.

---

## 8. Exporter le rapport Word

Cliquez sur **📄 Exporter vers Word** (ou *Fichier › Exporter vers Word…*, `Ctrl+E` /
`⌘E`). Choisissez l'emplacement : par défaut, le dossier de la session. Le document
s'ouvre automatiquement dans Word.

Le rapport contient :
1. le **titre** et le **résultat global** en couleur ;
2. les **informations du test** ;
3. la **description / l'objectif** ;
4. un **résumé** : tableau de toutes les étapes, avec l'heure et le statut en couleur ;
5. les **preuves** : pour chaque étape, son titre, son statut, l'heure, la fenêtre, le
   commentaire et la capture, adaptée à la largeur de la page.

| Page 1 : informations et résumé | Page 2 et suivantes : preuves |
|---|---|
| ![Rapport, page 1](images/rapport-page1.png) | ![Rapport, page 2](images/rapport-page2.png) |

Le document est un `.docx` normal : vous pouvez le modifier, l'enregistrer en PDF depuis
Word (*Fichier › Enregistrer sous › PDF*) ou le joindre à un ticket.

> Si l'export indique *« Impossible d'écrire le fichier »*, le document est
> probablement déjà ouvert dans Word : fermez-le et recommencez.

---

## 9. Sessions et fichiers

Chaque test est une **session**, enregistrée dans un dossier :

```
Documents/Probat/
└── 2026-12-16_TC-042_Création_d_un_client/
    ├── session.json                 ← informations du test et des étapes
    ├── step_20261216_172700_….png   ← une image par étape
    └── Preuve_TC-042_….docx         ← le rapport exporté
```

- **Nouvelle session** : *Fichier › Nouvelle session de test* (`Ctrl+N` / `⌘N`). Le
  projet, l'environnement et la version sont repris de la session précédente.
- **Rouvrir une session** : *Fichier › Ouvrir une session de test…* (`Ctrl+O` / `⌘O`),
  puis choisissez le fichier `session.json` du dossier.
- **Voir les fichiers** : *Fichier › Ouvrir le dossier de la session*.

L'emplacement exact est affiché en bas à gauche de la fenêtre (« Enregistré dans »).

---

## 10. Paramètres

*Fichier › Paramètres…*

![Paramètres](images/parametres.png)

| Réglage | Rôle |
|---|---|
| **Nom du testeur par défaut** | Pré-rempli dans chaque nouvelle session |
| **Dossier d'enregistrement** | Où les sessions sont créées (par défaut `Documents/Probat`) |
| **Raccourci – zone / fenêtre active / plein écran** | Les trois raccourcis globaux |
| **Délai des boutons de capture** | Le temps laissé pour cliquer dans la fenêtre à capturer quand on utilise les boutons (0 à 10 s) |
| **Garder une copie non annotée** | Conserve l'image d'origine (`….orig.png`) quand vous annotez. Désactivé par défaut, pour ne pas garder les données floutées |
| **Ouvrir le document Word après l'export** | Ouvre le rapport automatiquement |

**Écrire un raccourci** : les touches séparées par `+`.
- Touches de modification : `Ctrl`, `Maj` (ou `Shift`), `Alt` (ou `Option` sur Mac),
  `Win` (ou `Cmd` sur Mac).
- Exemples Windows : `Ctrl+Maj+A`, `Alt+F9`, `Ctrl+Alt+Impr`.
- Exemples Mac : `Ctrl+Option+A`, `Cmd+Maj+F9`.

Une lettre ou un chiffre doit toujours être combiné avec au moins une touche de
modification.

Les réglages sont enregistrés dans `%APPDATA%\Probat\settings.json` (Windows) ou
`~/.config/Probat/settings.json` (Mac).

---

## 11. Raccourcis clavier

**Dans toutes les applications**

| Action | Windows | Mac |
|---|---|---|
| Capturer une zone | `Ctrl+Maj+A` | `⌃⌥A` |
| Capturer la fenêtre active | `Ctrl+Maj+W` | `⌃⌥W` |
| Capturer le plein écran | `Ctrl+Maj+F` | `⌃⌥F` |

**Dans Probat**

| Action | Windows | Mac |
|---|---|---|
| Nouvelle session | `Ctrl+N` | `⌘N` |
| Ouvrir une session | `Ctrl+O` | `⌘O` |
| Exporter vers Word | `Ctrl+E` | `⌘E` |
| Supprimer l'étape sélectionnée | `Suppr` | `Suppr` (fn+⌫) |
| Annoter l'étape | double-clic | double-clic |

**Dans l'éditeur d'annotations**

| Action | Touche |
|---|---|
| Cadre / Flèche / Surligner / Texte | `R` / `A` / `H` / `T` |
| Flouter / Masquer / Rogner | `B` / `M` / `C` |
| Annuler | `Ctrl+Z` (Mac : `⌘Z`) |
| Enregistrer | `Entrée` ou `Ctrl+S` (Mac : `⌘S`) |
| Fermer sans enregistrer | `Échap` |

---

## 12. Questions fréquentes et problèmes

**« Certains raccourcis n'ont pas pu être activés »**
Une autre application (outil de capture, gestionnaire de presse-papiers…) utilise déjà
ce raccourci. Choisissez-en un autre dans *Fichier › Paramètres*.

**Le raccourci ne fait rien**
- Vérifiez que Probat est bien ouvert : il peut être réduit, mais pas fermé.
- Sur Mac avec un clavier AZERTY, les raccourcis suivent les lettres écrites sur les
  touches : `⌃⌥A` est bien la touche « A ».

**Sur Mac, la capture ne montre que le fond d'écran**
L'autorisation d'enregistrement de l'écran manque, ou Probat n'a pas été relancé après
l'avoir donnée. Voir [Premier lancement](#2-premier-lancement).

**Windows bloque `Probat.exe` (SmartScreen) ou l'antivirus le signale**
L'application n'est pas signée. Cliquez sur *Informations complémentaires › Exécuter
quand même*. Sur un PC d'entreprise, la sécurité informatique peut bloquer les `.exe`
inconnus : demandez-leur de l'autoriser, ou utilisez la version « code source » décrite
dans le [README](../README.md).

**La capture de fenêtre prend aussi Probat**
Avec les boutons, cliquez dans la fenêtre à capturer pendant le délai de 2 secondes. Ou
utilisez les raccourcis depuis l'application testée.

**Les captures sont floues ou décalées sur un écran à 125 % / 150 %**
Probat gère la mise à l'échelle de Windows et les écrans Retina. Si un décalage
apparaît, signalez-le avec la taille d'écran et le niveau de zoom.

**Où sont mes captures ?**
Dans le dossier affiché en bas à gauche (« Enregistré dans »), ou via *Fichier › Ouvrir
le dossier de la session*.

**Signaler un problème ou proposer une amélioration**
https://github.com/gregcab/Probat/issues
