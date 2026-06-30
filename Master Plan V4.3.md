# 📑 MASTER PLAN : Modélisation du Budget Data & Compute (V4.3)

*Note de Frontière Budgétaire : Les coûts d'infrastructure Web pure (Serveurs Django, RAM Redis pour les WebSockets) sont gérés par le budget de l'équipe Web et exclus de ce périmètre. Ce Master Plan modélise strictement le Moteur Data, le Pipeline LLM et le Compute associé (y compris le seuil de bascule vers les GPU dédiés).*

---

## I. Système d'Unités Fondamentales

### Grandeurs de Base

| Symbole | Nom | Définition |
| :--- | :--- | :--- |
| $[o]$ | Octet | Volume de données binaires (stockées ou transférées). |
| $[tk]$ | Token | Unité minimale de traitement d'un LLM. $1 \, [tk] \approx 0{,}5 \text{ mot}$. |
| $[req]$ | Requête | Événement utilisateur déclenchant une action système. |
| $[inv]$ | Invocation | Appel unitaire à un outil externe ou sandbox par un agent. |
| $[doc]$ | Document | Unité de contenu ingéré (PDF, rapport, fichier uploadé). |
| $[s]$ | Seconde | Temps machine (latence, durée de calcul). |
| $[€]$ | Euro | Coût financier. |
| $[FLOP_c]$ | Flops Client | Puissance de calcul de l'appareil utilisateur (Edge Computing). Coût systémique = $0 \, [€]$. |
| $[dev]$ | Développeur | Unité de ressource humaine R&D. |
| $[utilisateurs]$ | Utilisateurs | Entités humaines actives sur la plateforme. |

### Grandeurs Dérivées

| Symbole | Nom | Définition | Unité |
| :--- | :--- | :--- | :--- |
| $\mu_{LLM}$ | Densité de Tokens par Tâche | Nombre moyen de tokens consommés pour résoudre une requête. | $[tk \cdot req^{-1}]$ |
| $\epsilon_{retry}$ | Taux de Retentative LLM | Proportion d'appels LLM échouant et nécessitant une réexécution. | $[\%]$ |
| $B_f$ | Facteur de Batching | Ratio de compression obtenu en regroupant les traitements asynchrones lourds (structuration de données par les techniciens). $B_f = 1$ pour les requêtes temps réel. | $[Adimensionnel]$ |
| $\alpha_{cache}$ | Taux de Hit Cache | Part des tokens d'entrée déjà en mémoire cache (Prompt Caching), facturés au tarif réduit. | $[\%]$ |
| $N_{boucles}$ | Profondeur Agentique | Nombre moyen d'itérations Pensée/Action d'un Agent autonome. $N_{boucles} = 1$ pour un Router déterministe. | $[Entier]$ |

*Note — $\mu_{LLM}$ est un indicateur de monitoring pour l'optimisation des prompts (si $\mu_{LLM} > 1000$, le prompt est trop verbeux). Il n'apparaît pas directement dans les équations de coût mais sert au pilotage opérationnel. Formule de dérivation : $\mu_{LLM} = N_{boucles} \times (V_{in} + V_{out} + V_{echo} \times N_{outils})\,[tk \cdot req^{-1}]$.*

### Convention de Notation

> **Pourcentages :** Les variables notées $[\%]$ sont exprimées pour la lisibilité. **Dans toutes les équations, elles sont utilisées comme des ratios adimensionnels entre 0 et 1.** Exemple : $\alpha_{cache} = 75\%$ → $\alpha_{cache} = 0{,}75$ dans les formules.
>
> **Harmonisation Matrice ↔ Équations :** La Matrice d'État (Section V) utilise les unités commerciales fournisseurs. Les équations utilisent les unités élémentaires. Conversions :
> $$C^{eq} \, [€ \cdot tk^{-1}] = C^{tarif} \, [€ \cdot 1M\,tk^{-1}] \times 10^{-6}$$
> $$C^{eq} \, [€ \cdot o^{-1}] = C^{tarif} \, [€ \cdot Go^{-1}] \times 10^{-9}$$
>
> *Lorsque les deux grandeurs d'un produit sont déjà en Go dans la Matrice (ex: Egress), aucune conversion n'est nécessaire — les Go s'annulent directement. La conversion ci-dessus n'est requise que lorsqu'une grandeur en $[o]$ est multipliée par un prix en $[€ \cdot Go^{-1}]$.*

---

## II. Cartographie de l'Infrastructure IA

### BLOC 1 : COGS (Cost of Goods Sold) — Coûts de Production Data

**A. Mémoire Vectorielle (Infrastructure Physique)**

*   **PostgreSQL Read Replica (*pgvector*) :** Clone dédié stockant les vecteurs mathématiques. Son coût $[€ \cdot mois^{-1}]$ évolue par paliers (fonction en escalier) lorsque la RAM est saturée par les vecteurs.

**B. Calcul Classique & Transfert**

*   **Moteur ETL :** Serveurs CPU transformant les documents bruts $[o]$ en texte exploitable $[tk]$.
*   **Transfert Réseau (Egress) :** Bande passante sortante $[o]$.
*   **Moteur de Recommandation :** Algorithme matriciel nocturne (batch). Son temps d'exécution $T_{batch} \, [s \cdot jour^{-1}]$ est un indicateur physique important : il croît avec le nombre d'utilisateurs $U(t)$ et détermine le taux d'utilisation du serveur ($T_{batch} / 86400$), ce qui alimente directement l'analyse Buy vs Rent (Graphique 6).

**C. Orchestrateur LLM (Architecture Hybride)**

L'architecture sépare deux types de traitement (Séparation des Préoccupations) :

*   **Router Déterministe ($N_{boucles} = 1$) :** Tâches simples en un seul appel LLM. Coût prévisible.
*   **Agent Autonome ($N_{boucles} > 1$) :** Raisonnement itératif manipulant les outils internes d'OHintouch. Coût variable.
*   **Algorithme de Bifurcation (Routage par Masse) :**
    *   Si $M_{doc}^{tk} [tk] < Seuil_{masse} [tk] \rightarrow$ *Injection Directe (Zero-RAG)*.
    *   Si $M_{doc}^{tk} [tk] \ge Seuil_{masse} [tk] \rightarrow$ *Indexation Asynchrone (RAG)*.
    *   La variable $Ratio_{RAG}$ capture la proportion de documents déclenchant le chemin RAG.
*   **Exécution d'Outils :** Au MVP, les outils (analyse CSV, calculs) s'exécutent **sur l'appareil de l'utilisateur** ($[FLOP_c]$, coût = $0 \, [€]$), cohérent avec l'architecture Edge Computing. La variable $C_{outil}$ est conservée dans le modèle pour anticiper une future migration serveur.

*Note — Le coupe-circuit temporel $T_{max\_outil} \, [s]$ protège la latence du serveur Web par un timeout sur chaque appel outil. C'est un paramètre d'implémentation (code), pas un paramètre de coût (équation). Il n'apparaît donc pas dans les formules budgétaires mais figure dans la Matrice comme spécification technique.*

**D. Filtre de Modération (ML Classique)**

*   **Modèle NLP léger** (ex: fast-text, Naive Bayes) scannant chaque requête avant activation du LLM. Coût : $C_{moderation} \, [€ \cdot req^{-1}]$. Ce n'est **pas** un LLM — c'est du Machine Learning classique, séparé du Pipeline LLM dans les équations.

**E. Observabilité (LLMOps)**

*   **Télémétrie :** Traçabilité de chaque requête (SaaS ou auto-hébergé). Qu'il soit SaaS (facturé à la trace) ou auto-hébergé (amortissement CPU/RAM/Stockage), le coût n'est jamais nul. Variable : $C_{obs} \, [€ \cdot req^{-1}]$.

---

## III. Équations du Système

### 1. Équation Budgétaire Totale

$$ \text{Budget Total} \, [€ \cdot mois^{-1}] = \mathbf{COGS} \, [€ \cdot mois^{-1}] + \mathbf{OpEx} \, [€ \cdot mois^{-1}] $$

### 2. Décomposition du COGS

Le COGS sépare trois types de flux : l'**infrastructure fixe**, l'**ingestion de documents** (ponctuelle par document), et le **pipeline LLM** (récurrent par requête).

$$ \mathbf{COGS} \, [€ \cdot mois^{-1}] = \underbrace{C_{DB} \, [€ \cdot mois^{-1}] + C_{Reco} \, [€ \cdot mois^{-1}]}_{\text{Infrastructure fixe}} + \underbrace{Q_{sim} \, [req \cdot mois^{-1}] \times \mathbf{0} \, [€ \cdot req^{-1}]}_{FLOP_c \text{ (Edge, coût nul)}} $$

$$ + \underbrace{Masse_{out} \, [Go \cdot mois^{-1}] \times C_{egress} \, [€ \cdot Go^{-1}]}_{\text{Transfert Réseau}} + \underbrace{Q_{LLM} \, [req \cdot mois^{-1}] \times C_{moderation} \, [€ \cdot req^{-1}]}_{\text{Filtrage ML (non-LLM)}} $$

$$ + \underbrace{Q_{docs} \, [doc \cdot mois^{-1}] \times C_{ingestion} \, [€ \cdot doc^{-1}]}_{\text{Ingestion de documents (ponctuel)}} + \underbrace{Q_{LLM} \, [req \cdot mois^{-1}] \times \left[ Coût_{requête} \, [€ \cdot req^{-1}] + C_{obs} \, [€ \cdot req^{-1}] \right]}_{\text{Pipeline LLM (par requête)}} $$

*Note — La séparation entre $Q_{docs}$ (documents ingérés) et $Q_{LLM}$ (requêtes utilisateurs) est essentielle : un document est parsé et vectorisé **une seule fois** à l'upload, puis sert de nombreuses requêtes futures. Confondre les deux flux créerait un double comptage massif.*

**Fonction en escalier de la Mémoire Vectorielle :**

$$C_{DB} \, [€ \cdot mois^{-1}] = \left\lceil \frac{RAM_{requise} \, [Go]}{RAM_{serveur} \, [Go]} \right\rceil \times Loyer_{base} \, [€ \cdot mois^{-1}]$$

**Variables dérivées du trafic :**

$$Q_{LLM}(t) \, [req \cdot mois^{-1}] = U(t) \, [utilisateurs] \times Activité_{moy} \, [req \cdot jour^{-1} \cdot utilisateurs^{-1}] \times 30 \, [jour \cdot mois^{-1}]$$

*$Q_{sim}(t)$ est calculé de manière analogue mais séparé de $Q_{LLM}$ (principe KISS).*

### 3. Coût d'Ingestion ($C_{ingestion}$)

Coût ponctuel par document uploadé. L'ETL s'applique à tous les documents. La vectorisation ne s'applique qu'aux documents dépassant le seuil de masse ($Ratio_{RAG}$).

$$ C_{ingestion} \, [€ \cdot doc^{-1}] = \underbrace{M_{doc}^{brut} \, [o \cdot doc^{-1}] \times C_{ETL} \, [€ \cdot o^{-1}]}_{\text{Extraction texte (tous les docs)}} + \underbrace{Ratio_{RAG} \times V_{vec} \, [tk \cdot doc^{-1}] \times C_{emb} \, [€ \cdot tk^{-1}]}_{\text{Vectorisation (docs lourds uniquement)}} $$

*Note — $M_{doc}^{brut}$ et $V_{vec}$ sont des **moyennes par document**. L'unité $[€ \cdot doc^{-1}]$ est vérifiée car ces variables représentent implicitement le volume d'**un** document moyen. $Ratio_{RAG}$ (ratio $[0,1]$) pondère la vectorisation : seuls les documents dont $M_{doc}^{tk} \ge Seuil_{masse}$ sont indexés. $M_{doc}^{tk}$ et $Seuil_{masse}$ déterminent donc la valeur de $Ratio_{RAG}$.*

### 4. Coût par Requête LLM ($Coût_{requête}$)

C'est ici que les tokens OVH sont consommés — **le poste de coût dominant**. Le taux de retentative $\epsilon_{retry}$ ne s'applique qu'à ces opérations LLM (l'ETL et la vectorisation, ponctuels, ne sont pas refaits lors d'un retry).

$$ Coût_{requête} \, [€ \cdot req^{-1}] = N_{boucles} \times \left[ \underbrace{\frac{V_{in} \, [tk] + V_{echo} \, [tk \cdot inv^{-1}] \times N_{outils} \, [inv]}{B_f} \times C_{lecture} \, [€ \cdot tk^{-1}]}_{\text{Lecture LLM}} + \underbrace{V_{out} \, [tk] \times C_{out} \, [€ \cdot tk^{-1}]}_{\text{Écriture LLM}} + \underbrace{N_{outils} \, [inv] \times C_{outil} \, [€ \cdot inv^{-1}]}_{\text{Outils (= 0€ au MVP)}} \right] \times (1 + \epsilon_{retry}) $$

*Notes :*
*— $V_{in}$ et $V_{out}$ sont des volumes **par appel LLM** (par itération), pas par requête utilisateur. Le contenu entre crochets est le coût d'**une** itération. $N_{boucles}$ l'agrège ensuite au niveau requête : $Coût_{requête} = N_{boucles} \times \text{coût par itération}$.*
*— $V_{out}$ n'est **pas** divisé par $B_f$ : le batching mutualise les lectures (prompt système partagé entre requêtes groupées), mais chaque requête produit sa propre réponse unique.*
*— $V_{in}$ est une **moyenne pondérée** sur les modes RAG et Zero-RAG. Les requêtes RAG ont un $V_{in}$ plus élevé (prompt + chunks récupérés) que les requêtes Zero-RAG (prompt seul). Pour le Monte Carlo (Graphique 9), cette variance peut être modélisée explicitement.*
*— **Subtilité batching ($B_f > 1$) :** Seule la partie mutualisable de $V_{in}$ (prompt système) bénéficie réellement du batching. $V_{echo}$ (retour outil, spécifique à chaque requête) est non-mutualisable. Au MVP ($B_f = 1$), l'impact est nul. Si le batching est déployé, envisager de séparer : $\frac{V_{in}^{sys}}{B_f} + V_{in}^{ctx} + V_{echo} \times N_{outils}$.*

**Coût de lecture mixte :**

$$C_{lecture} \, [€ \cdot tk^{-1}] = \alpha_{cache} \times C_{cache} \, [€ \cdot tk^{-1}] + (1 - \alpha_{cache}) \times C_{in} \, [€ \cdot tk^{-1}]$$

### 5. Décomposition de l'OpEx

*L'OpEx de ce document est strictement technique : le coût des outils IA de productivité utilisés par l'équipe de développement. Les salaires sont hors périmètre de cette évaluation technique.*

$$ \mathbf{OpEx} \, [€ \cdot mois^{-1}] = N_{dev} \, [dev] \times C_{IA\_dev} \, [€ \cdot dev^{-1} \cdot mois^{-1}] $$

*$C_{IA\_dev}$ = abonnement mensuel aux assistants IA de développement (Gemini/Antigravity IDE, Claude Code, Codex, etc.) par développeur.*

### 6. Hypothèses Simplificatrices du Modèle

Ce modèle repose sur les hypothèses suivantes, documentées pour transparence :

1. **Approximation linéaire du retry :** Le facteur $(1 + \epsilon_{retry})$ suppose qu'un appel LLM échoué est réexécuté **une seule fois**. Si les retries peuvent eux-mêmes échouer, le facteur exact serait $\frac{1}{1 - \epsilon_{retry}}$ (série géométrique). L'écart est négligeable tant que $\epsilon_{retry} \ll 1$ (ex: $\epsilon = 5\%$ → $1.05$ vs. $1.053$, soit $0.3\%$ d'écart). Pour le Graphique 5 (Stress Test), les valeurs élevées de $\epsilon$ doivent être interprétées avec prudence.
2. **Paramètres statiques dans le temps :** Les prix fournisseurs ($C_{in}$, $C_{out}$, etc.), le taux de cache ($\alpha_{cache}$), l'activité moyenne ($Activité_{moy}$), le volume d'egress ($Masse_{out}$), et le volume d'ingestion ($Q_{docs}$) sont traités comme des constantes. En réalité, les prix IA baissent tendanciellement, $\alpha_{cache}$ augmente avec la maturité du cache, et $Masse_{out}$ / $Q_{docs}$ croissent avec l'adoption $U(t)$. Ce modèle est donc un **snapshot** à paramètres fixes multiplié par une adoption dynamique $U(t)$. Pour des projections au-delà de 12 mois, envisager des scénarios intégrant l'évolution de ces paramètres.
3. **Moyennes représentatives :** Les variables $V_{in}$, $V_{out}$, $M_{doc}^{brut}$ sont des moyennes. La distribution réelle est bimodale (RAG vs. Zero-RAG, documents courts vs. longs). Le Monte Carlo (Graphique 9) peut capturer cette variabilité en tirant dans des distributions réalistes plutôt qu'en utilisant des constantes.

---

## IV. Tableau de Bord Prédictif (9 Graphiques)

Les graphiques doivent être générés via un moteur de calcul déterministe (Python/Streamlit) exploitant des vecteurs d'état (Scénario Nominal, Optimiste, Pessimiste).

### Catégorie 1 : Projections Temporelles

**📊 Graphique 1 : Projection Budgétaire vs. Adoption (Le "Runway")**
*   **Objectif :** Prédire l'épuisement du budget face à la courbe d'adoption logistique. *[Investisseur : viabilité financière dans le temps.]*
*   **Axe X :** Temps $T \, [mois]$.
*   **Axe Y principal (Gauche) :** Coût Total (COGS + OpEx) et Revenu Total (MRR basé sur $ARPU$) $[€ \cdot mois^{-1}]$.
*   **Axe Y secondaire (Droite) :** Utilisateurs actifs $U(t) \, [utilisateurs]$.

**📊 Graphique 2 : Économie du Edge Computing (Le "Moat")**
*   **Objectif :** Quantifier l'avantage structurel du déport de calcul vers le $[FLOP_c]$ du client. *[Investisseur : avantage compétitif vs. concurrents cloud-only.]*
*   **Axe X :** Volume cumulé de simulations $Q_{sim} \, [req]$.
*   **Axe Y :** Économie réalisée $[€]$ = coût hypothétique serveur $-$ coût Edge ($0 \, [€]$).
*   *Note — Le coût Edge est une constante à $0€$. Le graphique montre l'écart croissant avec un modèle serveur, ce qui rend l'avantage visible.*

### Catégorie 2 : Répartition et Flux de Coûts

**📊 Graphique 3 : Spectre du Coût Unitaire (Anatomie du Pipeline)**
*   **Objectif :** Identifier le poste de coût dominant. *[Investisseur : transparence sur la structure de coûts.]*
*   **Axe X :** Catégories d'opérations (ETL, Lecture In, Écriture Out, Vectorisation, Outils, Modération, Observabilité).
*   **Axe Y :** Coût par requête moyenne $[€ \cdot req^{-1}]$.

**📊 Graphique 4 : Effet de l'Algorithme de Bifurcation (Zero-RAG vs RAG)**
*   **Objectif :** Démontrer l'économie du routage intelligent par masse documentaire. *[Investisseur : optimisation architecturale.]*
*   **Axe X :** Masse documentaire totale stockée $[Go]$.
*   **Axe Y :** Coût d'infrastructure $[€ \cdot mois^{-1}]$.

### Catégorie 3 : Tests de Limites et Stress

**📊 Graphique 5 : Stress Test — Taux de Retentative LLM**
*   **Objectif :** Modéliser le risque financier face aux échecs du LLM. *[Investisseur : gestion quantitative du risque.]*
*   **Axe X :** Taux de retentative $\epsilon_{retry} \, [\%]$.
*   **Axe Y :** Budget quotidien $[€ \cdot jour^{-1}]$ (plafonné par $Quota_{max}$).

**📊 Graphique 6 : Point Mort d'Infrastructure (API Serverless vs GPU Dédié)**
*   **Objectif :** Déterminer le basculement mathématique vers les GPU internes. *[Investisseur : planification CAPEX.]*
*   **Axe X :** Débit de tokens $[tk \cdot s^{-1}]$.
*   **Axe Y :** Coût d'infrastructure $[€ \cdot mois^{-1}]$. L'API Serverless est une droite ; le GPU Dédié est une fonction en escalier.
*   *Note — Le GPU pour le compute LLM est dans le périmètre de ce document (Moteur Data + Pipeline LLM). Seuls les serveurs Web (Django, Redis) sont exclus.*

**📊 Graphique 7 : Isolation de Charge (Protection de la Latence)**
*   **Objectif :** Prouver le blindage architectural entre le serveur Web et l'IA. *[Investisseur : fiabilité de l'UX.]*
*   **Axe X :** Charge de l'Agent IA $[req \cdot s^{-1}]$.
*   **Axe Y :** Latence système $[s]$. La latence `DB_Primaire` reste constante ; seul le pipeline IA absorbe la charge.
*   *Note Critique : Ce graphique ne peut pas être généré mathématiquement par le simulateur et restera purement qualitatif/illustratif. L'API Serverless OVH étant une boîte noire, la dégradation de la latence sous forte charge ne peut être déterminée de manière expérimentale faute de données.*

**📊 Graphique 8 : Analyse de Sensibilité Globale (Diagramme Tornade)**
*   **Objectif :** Identifier les variables les plus impactantes sur le budget. *[Investisseur : leviers de pilotage.]*
*   **Axe X :** Variation budgétaire $\Delta \, [€ \cdot mois^{-1}]$.
*   **Axe Y :** Variables d'état (ex: $\Delta C_{in}$, $\Delta \alpha_{cache}$, $\Delta N_{boucles}$).

### Catégorie 4 : Quantification de l'Incertitude

**📊 Graphique 9 : Distribution des Issues Budgétaires (Monte Carlo)**
*   **Objectif :** Quantifier la plage de résultats possibles en faisant varier tous les paramètres incertains simultanément. *[Investisseur : intervalle de confiance sur le budget.]*
*   **Axe X :** Budget Total $[€ \cdot mois^{-1}]$.
*   **Axe Y :** Fréquence (histogramme).
*   **Méthode :** Simulation Monte Carlo (N > 10 000 tirages). Afficher P5, P50, P95.
*   *Avantage vs. Tornade (Graph. 8) : Monte Carlo capture les corrélations entre variables.*

### Catégorie 5 : Économie Unitaire (SaaS B2B)

**📊 Graphique 10 : Marge Brute par Taux d'Utilisation**
*   **Objectif :** Visualiser le "Point de Toxicité" d'un Power User par rapport à son abonnement. *[Directeur Financier : équilibre des quotas.]*
*   **Axe X :** Nombre de requêtes effectuées par un utilisateur dans le mois $[req \cdot mois^{-1}]$.
*   **Axe Y :** Marge Brute mensuelle générée par cet utilisateur $[€]$ (Revenu $ARPU$ - Coût LLM).

**📊 Graphique 11 : Stress Test — Emballement Agentique**
*   **Objectif :** Modéliser le risque financier majeur lié à l'autonomie de l'agent. *[CTO : sécurité algorithmique.]*
*   **Axe X :** Profondeur agentique moyenne $N_{boucles} \, [Entier]$.
*   **Axe Y :** Coût journalier par utilisateur $[€ \cdot jour^{-1} \cdot utilisateurs^{-1}]$.

---

## V. Matrice d'État Algébrique

Chaque variable doit recevoir une valeur numérique pour résoudre le système.

### Paramètres d'Entrée

| Catégorie | Symbole | Définition | Unité (Matrice) |
| :--- | :--- | :--- | :--- |
| **A. Constantes Fournisseurs** | $C_{in}$ | Prix de lecture token (tarif plein). | $[€ \cdot 1M\,tk^{-1}]$ |
| | $C_{cache}$ | Prix de lecture token en cache (tarif réduit). | $[€ \cdot 1M\,tk^{-1}]$ |
| | $C_{out}$ | Prix de génération de tokens (inférence). | $[€ \cdot 1M\,tk^{-1}]$ |
| | $C_{emb}$ | Prix de vectorisation (embedding). | $[€ \cdot 1M\,tk^{-1}]$ |
| | $C_{ETL}$ | Coût d'extraction de texte par volume de données brutes. | $[€ \cdot Go^{-1}]$ |
| | $C_{egress}$ | Prix du transfert réseau sortant. | $[€ \cdot Go^{-1}]$ |
| | $C_{outil}$ | Coût d'invocation d'un outil/sandbox. Au MVP : $= 0$ (exécution Edge). | $[€ \cdot inv^{-1}]$ |
| | $C_{moderation}$ | Coût du filtre de modération ML par requête. | $[€ \cdot req^{-1}]$ |
| | $C_{obs}$ | Coût d'observabilité/télémétrie par requête tracée. | $[€ \cdot req^{-1}]$ |
| | $Dim_{vecteur}$ | Dimensions du modèle de vectorisation (détermine la RAM). | $[Entier]$ |
| | $Loyer_{base}$ | Coût locatif d'un nœud de base de données. | $[€ \cdot mois^{-1}]$ |
| | $RAM_{serveur}$ | RAM disponible par nœud serveur DB. | $[Go]$ |
| | $C_{Reco}$ | Coût du serveur exécutant le batch de recommandation. | $[€ \cdot mois^{-1}]$ |
| | $RAM_{requise}$ | RAM totale nécessaire pour stocker les vecteurs. Estimée par l'ingénieur à partir du nombre de vecteurs attendus, de $Dim_{vecteur}$, et du format de stockage (4 octets/float32). | $[Go]$ |
| **B. Comportement** | $M_{doc}^{brut}$ | Volume moyen du document brut uploadé (avant ETL). Valeur **par document**. | $[o]$ |
| | $M_{doc}^{tk}$ | Volume moyen du document en tokens (après ETL). Pour la bifurcation. | $[tk]$ |
| | $V_{in}$ | Tokens d'entrée moyens **par appel LLM** (= par itération agent). Moyenne pondérée RAG/Zero-RAG. Une requête utilisateur totalise $N_{boucles} \times V_{in}$ tokens lus. | $[tk]$ |
| | $V_{out}$ | Tokens de sortie moyens **par appel LLM** (= par itération agent). Une requête utilisateur totalise $N_{boucles} \times V_{out}$ tokens générés. | $[tk]$ |
| | $V_{echo}$ | Volume moyen de tokens renvoyés par un outil au LLM. | $[tk \cdot inv^{-1}]$ |
| | $V_{vec}$ | Volume de tokens vectorisés par document indexé. | $[tk \cdot doc^{-1}]$ |
| | $N_{outils}$ | Nombre moyen d'appels outil par itération d'agent. | $[inv \cdot boucle^{-1}]$ |
| | $N_{boucles}$ | Profondeur agentique moyenne. | $[Entier]$ |
| | $Ratio_{RAG}$ | Part des documents nécessitant une indexation vectorielle ($M_{doc}^{tk} \ge Seuil_{masse}$). | $[\%]$ |
| | $Activité_{moy}$ | Fréquence d'activation IA par utilisateur. | $[req \cdot jour^{-1} \cdot utilisateurs^{-1}]$ |
| | $\alpha_{cache}$ | Taux de hit du cache prompt (Prompt Caching). | $[\%]$ |
| | $Masse_{out}$ | Volume de données sortantes par mois (egress). | $[Go \cdot mois^{-1}]$ |
| | $Q_{docs}$ | Volume de documents ingérés par mois. | $[doc \cdot mois^{-1}]$ |
| | $T_{batch}$ | Temps CPU du batch de recommandation par jour. Croît avec $U(t)$. Indicateur pour l'analyse Buy vs Rent. | $[s \cdot jour^{-1}]$ |
| **C. Contrôle Ingénierie** | $Quota_{max}$ | Coupe-circuit financier par utilisateur et par jour. | $[€ \cdot jour^{-1} \cdot utilisateurs^{-1}]$ |
| | $Seuil_{masse}$ | Point de bascule entre Zero-RAG et Indexation RAG. | $[tk]$ |
| | $\epsilon_{retry}$ | Taux de retentative LLM (échec nécessitant réexécution). | $[\%]$ |
| | $T_{max\_outil}$ | Timeout par appel outil (protège la latence serveur Web). | $[s]$ |
| | $N_{boucles}^{max}$ | Limite de sécurité : itérations max par requête agent. Empêche une boucle unique de consommer le quota entier. | $[Entier]$ |
| | $B_f$ | Facteur de batching (flux asynchrones lourds). $= 1$ en temps réel. | $[Adimensionnel]$ |
| **D. Adoption** | $U_0$ | Nombre d'utilisateurs au lancement ($T = 0$). | $[utilisateurs]$ |
| | $K$ | Capacité de charge : saturation du marché adressable. | $[utilisateurs]$ |
| | $r$ | Taux de croissance logistique intrinsèque. | $[mois^{-1}]$ |
| | $ARPU$ | Revenu moyen lissé par utilisateur (Average Revenue Per User). | $[€ \cdot mois^{-1} \cdot utilisateurs^{-1}]$ |
| **E. OpEx** | $N_{dev}$ | Nombre de développeurs dans l'équipe R&D. | $[dev]$ |
| | $C_{IA\_dev}$ | Coût mensuel des outils IA de productivité par développeur (Gemini, Claude Code, Codex...). | $[€ \cdot dev^{-1} \cdot mois^{-1}]$ |

*Note KISS — $Quota_{max}$, $N_{boucles}^{max}$ et $T_{max\_outil}$ sont des contraintes opérationnelles appliquées dans le code (gardes-fous), pas dans le modèle algébrique. Ils n'apparaissent pas dans les équations de coût mais sont essentiels à l'implémentation.*

### Variables Dérivées (calculées par les équations)

| Symbole | Formule | Unité |
| :--- | :--- | :--- |
| $U(t)$ | Fonction logistique (cf. Section VI) | $[utilisateurs]$ |
| $Q_{LLM}(t)$ | $U(t) \times Activité_{moy} \times 30$ | $[req \cdot mois^{-1}]$ |
| $Q_{sim}(t)$ | Analogue à $Q_{LLM}$, séparé (KISS) | $[req \cdot mois^{-1}]$ |
| $C_{DB}$ | $\lceil RAM_{requise} / RAM_{serveur} \rceil \times Loyer_{base}$ | $[€ \cdot mois^{-1}]$ |
| $C_{lecture}$ | $\alpha_{cache} \times C_{cache} + (1 - \alpha_{cache}) \times C_{in}$ | $[€ \cdot tk^{-1}]$ |
| $C_{ingestion}$ | $M_{doc}^{brut} \times C_{ETL} + Ratio_{RAG} \times V_{vec} \times C_{emb}$ | $[€ \cdot doc^{-1}]$ |
| $Coût_{requête}$ | Équation Section III.4 | $[€ \cdot req^{-1}]$ |

---

## VI. Modèle d'Adoption Logistique

$$U(t) = \frac{K}{1 + \left(\frac{K - U_0}{U_0}\right) \cdot e^{-r \cdot t}}$$

**Propriétés :**
*   $U(0) = U_0$ (condition initiale).
*   $\lim_{t \to \infty} U(t) = K$ (saturation vers la capacité de charge).
*   Point d'inflexion (croissance max) à $t^* = \frac{1}{r} \ln\left(\frac{K - U_0}{U_0}\right) \, [mois]$.
*   Taux de croissance instantané : $\frac{dU}{dt} = r \cdot U(t) \cdot \left(1 - \frac{U(t)}{K}\right)$.

---

## VII. Historique des Versions

| Version | Modifications |
| :--- | :--- |
| V4.0 | Modèle initial (Prompt Caching, Egress, Seuil de masse). |
| V4.1 | Ajout $V_{echo}$, coût d'outils. |
| V4.2 | Unités systématiques, $T_{max\_outil}$. |
| **V4.3** | **Corrections :** Annotations dimensionnelles COGS ($[€ \cdot mois^{-1}]$ systématique). $M_{doc}$ scindé en $M_{doc}^{brut} [o]$ / $M_{doc}^{tk} [tk]$. $\epsilon_{retry}$ restreint aux termes LLM. $V_{echo} \times N_{outils}$ corrigé (addition d'unités homogènes). Egress en $[Go]$ direct (pas de conversion). $V_{in}$, $V_{out}$ clarifiés comme valeurs **par itération** $[tk]$ (pas $[tk \cdot req^{-1}]$). $RAM_{requise}$ promu en paramètre d'entrée estimé. **Restructuration :** Séparation flux d'ingestion ($Q_{docs} \times C_{ingestion}$) et flux de requêtes ($Q_{LLM} \times Coût_{requête}$) — supprime le double comptage ETL/RAG. $C_{moderation}$ sorti du pipeline LLM (ML classique ≠ LLM). $Ratio_{RAG}$ intégré au coût d'ingestion et lié à $M_{doc}^{tk}$ / $Seuil_{masse}$. **Ajouts :** $N_{boucles}$ (profondeur agentique), $Q_{docs}$ (volume d'ingestion), $T_{batch}$ (batch recommandation), $K$ (capacité logistique), Graphique 9 (Monte Carlo). OpEx = outils IA de dev. Section **Hypothèses Simplificatrices** (retry linéaire, paramètres statiques, moyennes représentatives). Notes de contexte KISS ajoutées. Convention $[\%] \to [0,1]$ et facteur $10^6$ Matrice↔Équations documentés. **Audité** par 2 agents indépendants sans contexte (méthodologie anti-biais). |

---

## VIII. Initialisation Numérique (À Compléter)

*Chaque paramètre d'entrée de la Matrice d'État (Section V) doit recevoir une valeur numérique pour résoudre le système. Remplissez la colonne **Valeur MVP** avec vos données et ajoutez le lien source pour la traçabilité.*

*Convention : les valeurs en $[\%]$ sont écrites en pourcentage ici pour la lisibilité. Le code de calcul les convertira en ratio $[0, 1]$.*

### A. Constantes Fournisseurs (Tarifs)

*Où chercher : Page de tarification de votre fournisseur LLM (ex: OVH AI Endpoints, Mistral, OpenAI). Tarifs d'hébergement DB (ex: OVH Cloud Databases).*

| Symbole | Ce qu'il faut trouver | Unité | Valeur MVP | Source / Lien |
| :--- | :--- | :--- | :--- | :--- |
| $C_{in}$ | Prix d'**input** (lecture) du modèle LLM choisi. | $[€ \cdot 1M\,tk^{-1}]$ | 0.40 | OVH Qwen3.6-27B |
| $C_{cache}$ | Prix d'input **en cache** (Prompt Caching). Si le fournisseur ne le propose pas, mettre $= C_{in}$ et $\alpha_{cache} = 0\%$. | $[€ \cdot 1M\,tk^{-1}]$ | 0.04 | Réduction 90% (Hypothèse) |
| $C_{out}$ | Prix d'**output** (génération) du modèle LLM choisi. | $[€ \cdot 1M\,tk^{-1}]$ | 2.70 | OVH Qwen3.6-27B |
| $C_{emb}$ | Prix du modèle d'**embedding** (vectorisation). | $[€ \cdot 1M\,tk^{-1}]$ | 0.01 | OVH bge-m3 |
| $C_{ETL}$ | Coût d'extraction de texte brut (OCR / parsing PDF). Si auto-hébergé : estimer le coût CPU/Go. | $[€ \cdot Go^{-1}]$ | 0 | Auto-hébergé sur serveur Reco |
| $C_{egress}$ | Prix du **transfert réseau sortant**. OVH = 0€. AWS/GCP ~0.09€/Go. | $[€ \cdot Go^{-1}]$ | 0 | OVH Cloud Public |
| $C_{outil}$ | Coût par appel outil/sandbox. **Au MVP = 0** (exécution Edge). | $[€ \cdot inv^{-1}]$ | 0 | MVP Edge |
| $C_{moderation}$ | Coût du filtre de modération par requête. Si auto-hébergé (fasttext) : ≈ 0. Si API payante : voir tarif. | $[€ \cdot req^{-1}]$ | 0 | OVH Qwen3Guard |
| $C_{obs}$ | Coût d'**observabilité** par requête tracée. Langfuse SaaS : ~0.0001€/req. Langfuse self-hosted : estimer amortissement. | $[€ \cdot req^{-1}]$ | 0.0001 | Langfuse SaaS (estimation) |
| $Dim_{vecteur}$ | Nombre de **dimensions** du modèle d'embedding choisi. (ex: text-embedding-3-small = 1536). | $[Entier]$ | 1024 | bge-m3 |
| $Loyer_{base}$ | Prix mensuel d'un **nœud de base de données** PostgreSQL (Read Replica pour pgvector). | $[€ \cdot mois^{-1}]$ | 108 | OVH Essential DB1-7 |
| $RAM_{serveur}$ | **RAM disponible** par nœud serveur DB choisi. | $[Go]$ | 7 | OVH Essential DB1-7 |
| $C_{Reco}$ | Coût mensuel du **serveur** exécutant le batch de recommandation nocturne. | $[€ \cdot mois^{-1}]$ | 37 | OVH b3-8 |
| $RAM_{requise}$ | **RAM totale** estimée pour stocker vos vecteurs au MVP. Formule indicative : $Nb_{vecteurs} \times Dim_{vecteur} \times 4 \, octets \, / \, 10^9$. | $[Go]$ | 2 | 250k vecteurs * 1024 * 4 / 1e9 |

### B. Comportement Utilisateur (Estimations)

*Où chercher : Prototypes, tests utilisateurs, benchmarks internes, mesure de la taille de vos documents réels.*

| Symbole | Ce qu'il faut trouver | Unité | Valeur MVP | Source / Lien |
| :--- | :--- | :--- | :--- | :--- |
| $M_{doc}^{brut}$ | Taille **moyenne** d'un document uploadé (PDF, rapport). Mesurer sur un échantillon de documents réels. | $[o]$ | 5000000 | Hypothèse 5 Mo (PDF métier) |
| $M_{doc}^{tk}$ | Volume moyen d'un document **après conversion en tokens** (après ETL). Sert à la bifurcation RAG. | $[tk]$ | 15000 | Hypothèse (1 tk ≈ 3.3 octets brut) |
| $V_{in}$ | Tokens d'entrée moyens **par appel LLM** (prompt système + contexte + historique). Mesurer via les logs API ou estimer. | $[tk]$ | 3000 | Hypothèse prudente |
| $V_{out}$ | Tokens de sortie moyens **par appel LLM** (réponse générée). | $[tk]$ | 300 | Hypothèse (Thought/Action/Answer) |
| $V_{echo}$ | Tokens moyens renvoyés **par un outil** au LLM (résultat d'une analyse CSV, d'un calcul, etc.). | $[tk \cdot inv^{-1}]$ | 500 | Hypothèse |
| $V_{vec}$ | Tokens vectorisés **par document** indexé en RAG. ≈ taille du texte extrait en tokens. | $[tk \cdot doc^{-1}]$ | 15000 | = M_doc^tk |
| $N_{outils}$ | Nombre moyen d'appels outil **par itération** d'agent. (Router = 0, Agent typique = 1-2). | $[inv \cdot boucle^{-1}]$ | 1 | Hypothèse |
| $N_{boucles}$ | **Profondeur agentique** moyenne. Router = 1, Agent léger = 2-3, Agent autonome = 3-5. Estimer la moyenne pondérée de votre mix d'usage. | $[Entier]$ | 2 | 70% Router, 30% Agent Deep |
| $Ratio_{RAG}$ | **Part des documents** nécessitant une indexation vectorielle. Compter : combien de vos docs réels ont $M_{doc}^{tk} \ge Seuil_{masse}$ ? | $[\%]$ | 100 | Tous indexés |
| $Activité_{moy}$ | Combien de **requêtes IA par jour** un utilisateur typique fait-il ? (usage métier, pas grand public). | $[req \cdot jour^{-1} \cdot utilisateurs^{-1}]$ | 30 | Hypothèse métier |
| $\alpha_{cache}$ | Part des tokens d'entrée **déjà en cache** (prompt système réutilisé). Dépend de la longueur du prompt système vs. le contexte variable. | $[\%]$ | 80 | Hypothèse cache optimisé |
| $Masse_{out}$ | Volume de données **sortantes** par mois (réponses texte, fichiers envoyés au client). | $[Go \cdot mois^{-1}]$ | 50 | Hypothèse initiale |
| $Q_{docs}$ | Volume de **documents ingérés** par mois au MVP. Combien de documents vos premiers utilisateurs uploadent-ils ? | $[doc \cdot mois^{-1}]$ | 2500 | 10 docs onboarding x 250 users |
| $T_{batch}$ | Temps CPU du **batch de recommandation** par jour. Mesurer ou estimer à partir du prototype. | $[s \cdot jour^{-1}]$ | 3600 | 1h nocturne (hypothèse) |

### C. Contrôle Ingénierie (Décisions)

*Ce sont des décisions de conception, pas des données à chercher.*

| Symbole | Décision à prendre | Unité | Valeur MVP | Justification |
| :--- | :--- | :--- | :--- | :--- |
| $Quota_{max}$ | Budget max qu'**un utilisateur** peut consommer par jour avant de passer en payant. | $[€ \cdot jour^{-1} \cdot utilisateurs^{-1}]$ | 0.12 | = 30 requêtes. Freemium=0, puis PAYG |
| $Seuil_{masse}$ | Au-dessus de combien de tokens un document bascule en mode RAG ? | $[tk]$ | 2000 | Hypothèse |
| $\epsilon_{retry}$ | Taux d'échec LLM estimé (format invalide, hallucination nécessitant retry). Typiquement 3-10%. | $[\%]$ | 5 | Hypothèse |
| $T_{max\_outil}$ | Timeout par appel outil. Combien de temps max avant d'abandonner ? | $[s]$ | 10 | Hypothèse API |
| $N_{boucles}^{max}$ | Limite de sécurité : combien d'itérations max avant d'arrêter l'agent ? | $[Entier]$ | 5 | Sécurité |
| $B_f$ | Facteur de batching. **Au MVP = 1** (temps réel). Augmenter si flux asynchrones. | $[Adimensionnel]$ | 1 | MVP temps réel |

### D. Adoption (Projections Business)

*Où chercher : Business plan, étude de marché, taille du marché adressable.*

| Symbole | Ce qu'il faut trouver | Unité | Valeur MVP | Source / Lien |
| :--- | :--- | :--- | :--- | :--- |
| $U_0$ | Nombre d'utilisateurs **au lancement** (bêta-testeurs, early adopters). | $[utilisateurs]$ | 250 | Bêta testeurs |
| $K$ | **Marché adressable** : nombre maximum d'utilisateurs (saturation). | $[utilisateurs]$ | 10000 | Marché cible (hypothèse) |
| $r$ | Taux de **croissance** logistique intrinsèque. $r = 0.10$ = lent, $r = 0.30$ = rapide. | $[mois^{-1}]$ | 0.20 | Croissance modérée |
| $ARPU$ | Revenu moyen lissé par utilisateur. | $[€ \cdot mois^{-1} \cdot utilisateurs^{-1}]$ | 9.00 | Mix B2B (Expert Premium dominant) |

### E. OpEx (Équipe)

| Symbole | Ce qu'il faut trouver | Unité | Valeur MVP | Source / Lien |
| :--- | :--- | :--- | :--- | :--- |
| $N_{dev}$ | Nombre de développeurs dans l'équipe. | $[dev]$ | 1 | Actuel |
| $C_{IA\_dev}$ | Coût mensuel des **outils IA de productivité** par développeur (Gemini, Claude Code, Codex, etc.). | $[€ \cdot dev^{-1} \cdot mois^{-1}]$ | 21.99 | Google AI Pro (ou équivalent) |

---

### 🎯 Prochaine étape

Une fois ce tableau complété avec vos valeurs et sources, le modèle pourra être transposé dans un moteur de calcul Python pour générer les 9 graphiques du Tableau de Bord Prédictif (Section IV).
