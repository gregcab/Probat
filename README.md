# Probat

**Capturez vos preuves de test d'un raccourci clavier et obtenez un document Word prêt à joindre.**

Probat est un petit outil Windows pour les testeurs IT. Pendant un test, un raccourci
clavier capture une **zone sélectionnée** ou la **fenêtre active**. Chaque capture devient
une étape numérotée que vous pouvez décrire, marquer Réussi / Échec, annoter et flouter.
À la fin, vous exportez toute la session dans un **document Word (.docx)** de preuve de test.

Il s'installe et fonctionne **sans droits administrateur**.

---

## 📥 Installation (sans droits administrateur)

### Option 1 : télécharger `Probat.exe` (le plus simple)

| | Lien |
|---|---|
| **Dernière version publiée** (sans compte GitHub) | https://github.com/gregcab/Probat/releases/latest |
| **Toutes les versions** | https://github.com/gregcab/Probat/releases |
| **Dernière compilation automatique** (compte GitHub requis) | https://github.com/gregcab/Probat/actions/workflows/build.yml |

**Depuis une version publiée (Releases)**
1. Ouvrez https://github.com/gregcab/Probat/releases/latest.
2. Dans la section **Assets**, cliquez sur **`Probat.exe`** pour le télécharger.

**Depuis une compilation automatique (Actions)**, tant qu'aucune version n'est publiée :
1. Connectez-vous sur https://github.com (le compte est gratuit).
2. Ouvrez https://github.com/gregcab/Probat/actions/workflows/build.yml et cliquez sur la
   première ligne avec une coche verte ✅.
3. Descendez **tout en bas de la page**, jusqu'à la section **Artifacts**, et cliquez sur
   **Probat-windows-portable**.
4. Clic droit sur le fichier `.zip` téléchargé, puis **Extraire tout**.

**Ensuite**
1. Copiez `Probat.exe` dans un dossier à vous, par exemple
   `C:\Users\<vous>\AppData\Local\Probat\` ou `Documents\Probat\`.
2. Double-cliquez sur `Probat.exe`.
3. Si Windows affiche « Windows a protégé votre ordinateur », cliquez sur
   **Informations complémentaires**, puis **Exécuter quand même**. Ce message apparaît
   parce que l'application n'est pas signée.
4. Facultatif : clic droit sur `Probat.exe`, puis **Épingler à la barre des tâches**.

Rien n'est écrit dans le registre ni dans `Program Files`. Pour désinstaller, supprimez
simplement `Probat.exe`.

> **Sur un PC d'entreprise**, la sécurité informatique peut bloquer les `.exe` inconnus.
> Dans ce cas, utilisez l'option 2.

### Option 2 : lancer depuis le code source

1. Installez Python depuis https://www.python.org/downloads/windows/. Pendant
   l'installation, **décochez** « Use admin privileges when installing py.exe » et
   **cochez** « Add python.exe to PATH ». Aucun droit administrateur n'est nécessaire.
2. Téléchargez le code : https://github.com/gregcab/Probat/archive/refs/heads/main.zip,
   puis clic droit, **Extraire tout**.
3. Dans le dossier extrait, cliquez sur la barre d'adresse de l'Explorateur, tapez `cmd`
   et appuyez sur Entrée. Une invite de commandes s'ouvre dans ce dossier.
4. Installez les dépendances (une seule fois) :
   ```bat
   pip install --user -r requirements.txt
   ```
5. Lancez Probat :
   ```bat
   pythonw -m probat
   ```

### Option 3 : compiler `Probat.exe` vous-même

Avec Python installé comme à l'option 2, double-cliquez sur `build.bat` dans le dossier du
code. Le fichier `dist\Probat.exe` est créé au bout d'une à deux minutes.

---

## 🚀 Utilisation

1. Remplissez les **informations du test** : projet, ID du cas de test, titre, testeur,
   environnement, version, objectif.
2. Faites votre test. À chaque étape, appuyez sur un raccourci, depuis n'importe quelle
   application :

   | Raccourci | Action |
   |---|---|
   | `Ctrl+Maj+A` | sélectionner une **zone** à la souris (Échap pour annuler) |
   | `Ctrl+Maj+W` | capturer la **fenêtre active** |
   | `Ctrl+Maj+F` | capturer le **plein écran** (tous les écrans) |

   Un message vert « ✔ Étape n capturée » confirme chaque capture. Avec les boutons de la
   fenêtre, Probat se cache et attend 2 secondes pour que vous cliquiez sur la fenêtre à
   capturer.
3. Sélectionnez une étape pour indiquer sa **description**, son **statut**
   (Réussi / Échec / Bloqué / Info) et un **commentaire** (résultat attendu / obtenu).
   Le résultat global passe en **Échec** dès qu'une étape échoue.
4. **Double-cliquez** sur une capture pour l'annoter :

   | Touche | Outil |
   |---|---|
   | `R` | Cadre |
   | `A` | Flèche |
   | `H` | Surligner |
   | `T` | Texte |
   | `B` | **Flouter** (mots de passe, données personnelles : irréversible) |
   | `M` | Masquer (rectangle plein) |
   | `C` | Rogner |
   | `Ctrl+Z` | Annuler |
   | `Entrée` | Enregistrer |

   Pour ouvrir l'éditeur automatiquement après chaque capture, cochez *Ouvrir l'éditeur
   après chaque capture*.
5. `Ctrl+E` (ou **Exporter vers Word**) crée le document de preuve. Il contient les
   informations du test, le résultat global, un tableau récapitulatif avec les statuts en
   couleur, puis une section par étape avec son image.

Tout est enregistré automatiquement dans `Documents\Probat\<date>_<cas de test>\`
(`session.json` et les images PNG). Une session se rouvre par
*Fichier › Ouvrir une session de test*.

Les raccourcis, le délai des boutons et le dossier d'enregistrement se règlent dans
*Fichier › Paramètres*. Ils sont stockés dans `%APPDATA%\Probat\settings.json`. Si un
raccourci est déjà utilisé par une autre application, Probat vous le signale au démarrage.

---

## 🏷️ Publier une nouvelle version (mainteneurs)

1. Allez sur https://github.com/gregcab/Probat/releases/new.
2. **Choose a tag** : tapez par exemple `v1.0.0` (ou `v1.0.0-beta.1` pour une
   pré-version), puis **Create new tag**.
3. Cliquez sur **Publish release**.

Environ 3 minutes plus tard, GitHub Actions a compilé l'application et `Probat.exe`
apparaît dans les **Assets** de la version.

---

## 🛠️ Notes techniques

- Python + Tkinter. Les seules dépendances sont Pillow et python-docx.
- L'intégration Windows passe par des appels Win32 en mode utilisateur (`ctypes`) :
  `RegisterHotKey` (pas de hook clavier), `GetForegroundWindow`,
  `DwmGetWindowAttribute(DWMWA_EXTENDED_FRAME_BOUNDS)` pour retirer les bordures
  invisibles de Windows 10/11, et la prise en charge du DPI par écran pour des captures
  nettes à 125 % et 150 %.

### Développement

```bash
pip install -r requirements.txt pytest
python -m pytest
```

| Module | Rôle |
|---|---|
| `probat/app.py` | Fenêtre principale et déroulement des captures |
| `probat/capture.py`, `probat/winapi.py` | Captures d'écran, fenêtre active, DPI |
| `probat/hotkeys.py` | Raccourcis globaux |
| `probat/region_selector.py` | Sélection d'une zone |
| `probat/annotator.py`, `probat/imageops.py` | Éditeur d'annotations et opérations sur l'image |
| `probat/session.py` | Sessions et étapes, enregistrement |
| `probat/report_docx.py` | Export Word |
