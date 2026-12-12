# 🤖 Revizo Agent — ton serveur IA personnel

Ce serveur garde ta clé API Mistral **sur ton ordinateur** : elle ne circule
jamais dans le navigateur ni dans les réglages de l'app. L'application Revizo
appelle ce serveur, qui parle à Mistral pour elle.

## Lancement (3 commandes)

```bash
cd agent
export MISTRAL_API_KEY="ta-clé-mistral"   # reste sur CETTE machine
uv run python main.py                     # ou : pip install -r requirements.txt && python main.py
```

Le serveur affiche `Revizo Agent — http://0.0.0.0:8010 (clé présente : True)`.
Note l'adresse IP de l'ordinateur (ex. `192.168.1.23`) : c'est elle que tu
mettras dans l'app.

## Connexion depuis Revizo

1. Ouvre l'app → **Options** → Fournisseur : **🤖 Agent (serveur)**
2. URL du serveur agent : `http://192.168.1.23:8010` (l'IP de TON ordinateur)
3. **Enregistrer** puis **🔌 Tester la connexion**
   → « ✅ Agent connecté — clé Mistral prête côté serveur »

Astuce iPhone : l'ordinateur et l'iPhone doivent être sur le **même Wi-Fi**.
Sur Mac, autorise Python dans Réglages → Pare-feu si besoin.

## Endpoints

| Endpoint | Rôle |
|---|---|
| `GET /health` | État du serveur (clé présente ? modèles) — utilisé par « 🔌 Tester » |
| `POST /v1/chat/completions` | Relais compatible OpenAI : toute l'IA de l'app (Prof Revi, quiz, import « réflexion avancée ») passe par ici |
| `POST /agent/summary` | Pipeline « professeur » autonome : 📖 Lecture (cartographie verbatim, modèle de raisonnement) → ✍️ Rédaction (fiche bristol ≈20 %) → 🔍 Vérification adversariale (rejet de l'inventé) |

## Sécurité intégrée

- **Mappage des modèles** : seuls `magistral-medium-latest` (réflexion) et
  `mistral-small-latest` (rapide) sont appelables — aucun modèle coûteux
  ne peut être déclenché depuis l'app.
- La température est retirée automatiquement pour les modèles de raisonnement.
- Les erreurs Mistral sont traduites en français clair : 401 clé refusée,
  402 crédits épuisés, 429 quota dépassé.
- `src_ok` : tout élément de la fiche doit être une citation verbatim du cours
  ou recouvrir ≥70 % des mots du texte — sinon il est écarté (miroir du filtre
  anti-hallucination de l'app).
