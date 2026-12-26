# Architecture du banc de migration Mule vers Camel

Ce document décrit l'outil m2c : ses grands blocs, l'enchaînement d'une migration, les filtres et validations, les agents, les skills et les dossiers. La première partie donne la vue d'ensemble, la seconde le détail.

Les schémas s'ouvrent et se modifient dans draw.io : chaque image a son fichier `.drawio` du même nom dans [`architecture/`](architecture/).

**Couleurs** : bleu, agent ou Claude Code ; orange, décision d'une personne ; vert, contrôle réussi ; rouge, refus ; violet, programme qui tourne ; blanc, fichier.

# Partie 1. Architecture de haut niveau

## 1.1 Le principe

L'application Mule d'origine sert de référence. On écrit des tests qui passent sur elle, on les fige, puis on construit le projet Camel jusqu'à ce que **les mêmes tests** passent dessus.

Trois règles portent tout le reste :

1. **Un script juge, pas l'agent.** Chaque étape finit par une porte : `GATE OPEN` ou `GATE CLOSED` avec la liste des problèmes.
2. **Celui qui écrit Camel ne voit pas les tests.** Sinon il pourrait recopier les réponses attendues.
3. **Une personne tranche ce qui engage le métier** : contournements, cas de test, gel, résultat final.

## 1.2 Les grands blocs

![Les grands blocs](architecture/01-grands-blocs.png)

| Bloc | Rôle |
|---|---|
| Meneur | la session Claude Code qui applique le skill `migrate` : il délègue, relance chaque porte lui-même, demande les accords |
| Agents | six spécialistes, chacun avec ses droits d'écriture |
| Skills | dix-neuf savoir-faire : une méthode, des scripts, une porte |
| Savoir commun | catalogue Camel Quarkus, équivalences Mule, pièges déjà rencontrés, exemples Camel |
| Espace de travail | les projets, leurs analyses et leur suivi, en simples fichiers |
| Banc | Mule CE, Camel et Citrus, lancés comme des programmes ordinaires. Docker ne sert que si un test exige une vraie base ou une vraie file de messages |

## 1.3 L'enchaînement d'une migration

![L'enchaînement des douze étapes](architecture/02-enchainement.png)

Les projets de `input/` sont migrés **l'un après l'autre**, un seul ou tous. Le suivant démarre quand le précédent est terminé ou mis de côté avec une raison. Après une interruption, `state.json` indique où reprendre.

## 1.4 Les filtres à l'entrée et l'adaptation

![Filtres d'entrée et adaptation](architecture/11-filtres-et-adaptation.png)

**La version de Mule vient du projet.** L'outil lit `app.runtime` dans le POM ou ses parents, sinon `minMuleVersion`. Il télécharge le Mule CE correspondant et prend le JDK adapté.

| Mule | JDK |
|---|---|
| jusqu'à 4.5 | 8 |
| 4.6 à 4.8 | 17 si l'application le déclare, sinon 8 |
| 4.9 et plus | 17 |

MuleSoft ne publie pas chaque correctif Enterprise en CE. L'outil prend alors la version publiée la plus proche dans la même lignée 4.x et affiche les deux numéros. Si la production tourne sur une autre version que celle du projet, on la donne avec `preflight.py … --mule <version>`.

**Les connecteurs maison sont remplacés par des règles.** Le JSON Logger devient le `logger` ordinaire. Un journal étant secondaire par rapport au code métier, son format n'a plus à être identique ; le message, le niveau, l'identifiant de corrélation et le masquage des données sensibles restent. Pour tout autre connecteur, la règle porte une raison et le nom de la personne qui l'accepte, car les tests jugent alors le remplacement et non l'original.

## 1.5 L'organisation des dossiers

![Organisation des dossiers](architecture/09-dossiers.png)

L'outil est partagé par GitHub. Les projets, leurs données et leur suivi restent sur la machine qui migre.

## 1.6 Comptes et accès

| Élément | Compte nécessaire |
|---|---|
| Meneur et agents | celui de la session Claude Code. Les agents n'ont pas de compte à eux : ce sont des sous-tâches de cette session |
| Scripts, Mule CE, Camel, Citrus | aucun |
| Connecteur gardé dans un Exchange privé | identifiants Maven d'Anypoint, sauf si une règle le remplace |

Sur un VPS, on y connecte Claude Code séparément : `/login` pour un usage personnel, ou une clé API dans `ANTHROPIC_API_KEY` pour un serveur d'équipe. Il faut un utilisateur Linux dédié, car qui accède à ce compte Linux peut utiliser la connexion. Aucune clé ne va dans le dépôt.

# Partie 2. Architecture de bas niveau

## 2.1 Une étape, de l'ouverture à la validation

![Portes et validations](architecture/03-portes-et-validations.png)

| Validation | Faite par | Ce qu'elle empêche |
|---|---|---|
| Porte de l'étape | le script du skill | avancer avec un problème connu |
| Preuves sur le disque | `state.py done` | déclarer une étape finie sans résultat |
| Compte rendu complet | `state.py done` | laisser vide « fait », « contourné » ou « remarques » |
| Accord humain | `state.py approve --by` | faire passer un contournement en silence |
| Tests figés | `freeze.py`, empreinte de chaque fichier | modifier un test pour qu'il passe |
| Livraison | `state.py`, à `parity` | livrer avec un test rouge non expliqué, ou écraser une livraison modifiée |

## 2.2 Les douze étapes

| Étape | Agent | Preuve exigée dans `work/<projet>/` | Accord |
|---|---|---|---|
| 1. `preflight` | mule-analyst | `analysis/preflight.json` (verdict, version de Mule) | |
| 2. `inventory` | mule-analyst | `analysis/inventory.json` | |
| 3. `adapt` | bench-operator | `analysis/ce-adaptations.json`, `dist/mule/app.jar` | |
| 4. `map` | mule-analyst | `flow-map.md`, `errors.json`, `logs.json`, `dependencies.json` | oui |
| 5. `cases` | test-designer | `analysis/obligations.json`, `analysis/test-cases.yaml` | oui |
| 6. `tests` | test-designer | `tests/` | |
| 7. `mule-green` | bench-operator | `runs/`, deux passages verts | |
| 8. `freeze` | bench-operator | `baseline/LOCK` | oui |
| 9. `contract` | mule-analyst | `contract/openapi.yaml` | |
| 10. `translate` | translator | `analysis/transformations.json`, `analysis/verified-on-mule.json` | |
| 11. `camel` | camel-builder | `camel/pom.xml`, `dist/camel/quarkus-run.jar` | |
| 12. `parity` | bench-operator, puis parity-judge si un cas est rouge | `REPORT.md` | oui |

## 2.3 Les agents et leur enchaînement

![Enchaînement des agents](architecture/04-agents-enchainement.png)

| Agent | Rôle | Écrit dans |
|---|---|---|
| `mule-analyst` | comprend l'application : contenu, flux, erreurs, journaux, dépendances, contrat | `analysis/`, `contract/` |
| `bench-operator` | adapte la copie Mule, lance le banc, fige les tests ; ne corrige ni test, ni route | `mule-ce/`, `bench/`, `dist/`, `runs/`, `baseline/` |
| `test-designer` | conçoit les cas et écrit les tests Citrus en YAML | `test-cases.yaml`, `obligations.json`, `tests/` |
| `translator` | traduit DataWeave et prouve l'égalité des résultats | `mapping/`, `xslt/` du projet Camel |
| `camel-builder` | écrit les routes YAML ; Java en dernier recours, justifié dans `JAVA.yaml` | `camel/`, `dist/camel/` |
| `parity-judge` | trouve la cause unique d'un écart et dit qui corrige | rien, il n'a pas les outils d'écriture |

### L'indépendance entre tests et Camel

![Indépendance des agents](architecture/05-independance-des-agents.png)

Ces interdictions sont des consignes données aux agents : aucun verrou technique ne les impose encore. Les tests figés, eux, sont protégés par leur empreinte.

## 2.4 Les skills

![Les skills de chaque agent](architecture/06-skills-par-agent.png)

| Skill | Script principal | Rôle dans le banc |
|---|---|---|
| `migrate` | `state.py` | ordre des étapes, suivi, reprise, livraison |
| `capitalize` | `pitfalls.py` | reconnaît un piège déjà vu dans un journal, enregistre les nouveaux |
| `preflight` | `preflight.py` | dit si le projet entre dans le banc, choisit la version de Mule, trie un portefeuille |
| `mule-inventory` | `inventory.py` | liste tout le contenu ; les autres étapes le lisent |
| `mule-flow-map` | `flow_map.py` | dessine les flux, liste les branches à tester |
| `mule-error-map` | `error_map.py` | relie chaque erreur possible à son traitement et à sa réponse |
| `mule-log-map` | `log_map.py` | relève format et journaux, signale les données sensibles |
| `camel-dependency-map` | `map_dependencies.py` | donne l'équivalent Camel, vérifié dans le catalogue officiel |
| `raml-to-openapi` | `convert.py` | convertit RAML en OpenAPI, ou normalise l'existant |
| `mule-ce-adapt` | `adapt.py`, `build.py` | prépare la copie pour Mule CE, remplace les connecteurs maison, construit le JAR |
| `bench-env` | `bench.py` | installe les programmes, lance Mule ou Camel avec les tests |
| `parity-run` | `collect.py` | lit les résultats et donne le verdict |
| `baseline-freeze` | `freeze.py` | fige les tests après deux passages verts, vérifie leur intégrité |
| `test-case-design` | `obligations.py` | déduit ce qu'il faut couvrir et refuse un oubli |
| `citrus-author` | `generate.py` | génère les tests Citrus et les systèmes simulés |
| `dataweave-to-jsonata` | `try.py`, `verify_transform.py` | essaie une transformation, compare avec Mule |
| `camel-project` | `scaffold.py`, `pom.py` | crée le projet, génère le POM, contrôle et construit |
| `camel-examples` | `find.py` | trouve la partie d'exemple à réutiliser |
| `parity-diagnose` | aucun | méthode pour trouver la cause d'un écart |

## 2.5 Un passage du banc

![Un passage du banc](architecture/07-execution-du-banc.png)

- Langue, fuseau horaire et encodage sont imposés, car ils changent ce que DataWeave écrit.
- `bench.py` n'arrête que ce qu'il a démarré. Un port occupé est signalé, jamais libéré de force.
- Rien n'isole l'application du réseau : toutes ses adresses doivent pointer vers `localhost` avant le premier passage.

## 2.6 La preuve des transformations

![Preuve des transformations](architecture/08-preuve-des-transformations.png)

| Transformation | Traduction |
|---|---|
| JSON vers JSON | fichier JSONata du classpath |
| XML vers JSON | XPath ou composant Camel (`xj`…), puis JSONata |
| JSON vers XML | JSONata, puis `xj` |
| XML vers XML | XSLT |

Le DataWeave CLI donne une réponse en quelques secondes pendant le travail. La preuve qui ferme l'étape se fait sur Mule CE, dans la version du projet. `--gaps` retire chaque champ un par un, parce que JSONata se tait là où DataWeave s'arrête en erreur.

## 2.7 Le suivi d'un projet

![États d'un projet](architecture/10-etats-d-un-projet.png)

| Commande de `state.py` | Effet |
|---|---|
| `scan` | enregistre les projets de `input/` |
| `next [projet]` | dit quoi faire maintenant ; sert aussi à reprendre |
| `start`, `done` | ouvre et ferme une étape avec son compte rendu |
| `approve --by` | enregistre l'accord d'une personne |
| `block --reason`, `unblock` | met un projet de côté, le reprend |
| `show [projet]` | montre où en sont les projets |

## 2.8 Ce que le banc ne prouve pas

- la charge et les temps de réponse ;
- les politiques de la passerelle API (quotas, contrôle des clients) ;
- le comportement des vrais systèmes, qui sont simulés ;
- ce qui exige Mule Enterprise, comme `batch` ;
- le comportement d'un connecteur maison, une fois remplacé.
