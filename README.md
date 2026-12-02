# You Immo 2027 — Architecture en Sections Mères et Filles

Plateforme Python + SQLite structurée de manière ordonnée en **Sections Mères** et **Sections Filles** pour la campagne municipale 2027 de Keur Massar Nord.

## Arborescence du projet

```text
you-immo-2027/
├── main.py                     # Point d'entrée pour démarrer le serveur web
├── README.md                   # Documentation du projet
├── campagne_you_immo.db        # Base SQLite (créée automatiquement au lancement)
├── database/                   # Couche Données (SQLite)
│   ├── schema.sql              # Schéma ordonné par Blocs Mère -> Fille + triggers de synchro
│   ├── connection.py           # Connexion SQLite et données initiales
│   └── repositories.py         # Requêtes SQL regroupées par bloc fonctionnel
├── app/                        # Couche Application Web
│   ├── server.py               # Serveur HTTP Python & routeur principal
│   └── ui/                     # Interface HTML structurée Mère -> Fille
│       ├── layout.py           # Gabarit, barre latérale et composants section_mere / section_fille
│       ├── territorial.py      # Communes -> Sous-communes, Quartiers, Lieux de vote
│       ├── militants.py        # Cartes Non-Votants & Changements de lieu de vote
│       └── bureau.py           # Audiences -> Participants, Alliances & Recherche
└── tests/
    └── test_app.py             # Tests unitaires et d'intégration
```

## Organisation Mère → Fille de l'application

1. **Section Mère 1 : Territoire (`Communes`)**
   * **↳ Section Fille 1 :** Sous-communes
   * **↳ Section Fille 2 :** Quartiers *(devient Section Mère pour : Lieux de vote, Responsables, Militants)*
   * **↳ Section Fille 3 :** Lieux de vote *(devient Section Mère pour : Quartiers qui y votent, Militants affectés)*
2. **Section Mère 2 : Bureau & Partenaires**
   * **↳ Section Fille 1 :** Audiences au bureau *(devient Section Mère pour : Participants reçus)*
   * **↳ Section Fille 2 :** Alliances politiques & mouvements partenaires
3. **Section Mère 3 : Opérations Électorales (Synchronisation automatique)**
   * **↳ Section Fille 1 :** Cartes Non-Votants *(transformation en `Votant disponible` synchronisée vers le quartier)*
   * **↳ Section Fille 2 :** Changements de lieu de vote *(transferts Pikine, Thiès, etc. synchronisés après validation)*

## Lancement

Sur votre ordinateur :

```bash
cd /Users/mac/.gemini/antigravity/scratch/you-immo-2027
python3 main.py
```

Puis ouvrir `http://127.0.0.1:8000` dans votre navigateur.

Pour accéder depuis un **téléphone ou une tablette** sur le même réseau Wi-Fi :

```bash
HOST=0.0.0.0 python3 main.py
```

Puis ouvrir `http://<IP-DE-VOTRE-MAC>:8000` depuis Safari ou Chrome sur votre mobile/tablette.

## Déploiement sur PythonAnywhere

1. Importez le dossier `you-immo-2027` sur PythonAnywhere (par exemple dans `/home/<votre_user>/you-immo-2027`).
2. Dans l'onglet **Web** → **Add a new web app** → **Manual configuration** → choisissez **Python 3.10** (ou 3.9+).
3. Cliquez sur le lien **WSGI configuration file** et remplacez son contenu par :

```python
import os
import sys

path = "/home/<votre_user>/you-immo-2027"
if path not in sys.path:
    sys.path.insert(0, path)

os.environ["YOU_IMMO_USER"] = "admin"
os.environ["YOU_IMMO_PASS"] = "votre_mot_de_passe_securise"
os.environ["YOU_IMMO_SECRET"] = "une_cle_secrete_longue_et_aleatoire"

from wsgi import application  # noqa
```

4. Cliquez sur **Reload** en haut de la page Web : votre application est en ligne en HTTPS sur `https://<votre_user>.pythonanywhere.com`.

## Tests

```bash
python3 -m unittest discover -s tests -v
```
