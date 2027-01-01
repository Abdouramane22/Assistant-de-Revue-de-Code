# Assistant de Revue de Code

Depot Git pour le projet Assistant de Revue de Code.

## Livrables

- [Présentation PowerPoint](./presentation-assistant-revue-code.pptx)
- [Rapport PDF](./rapport-revue-ia.pdf)

## Revue IA des pull requests

Le workflow `.github/workflows/ai-review.yml` analyse les diffs des pull requests
vers `main` depuis une branche du même dépôt. Il récupère le script depuis la
révision de base et le diff par l'API GitHub, ignore les fichiers binaires et les
fichiers de verrouillage, puis transmet le diff à un endpoint OpenAI-compatible
privé. Le code source de la PR n'est pas extrait ni exécuté. Un commentaire est
créé ou mis à jour sur la PR. Une remarque classée `Critique`, ou une erreur
empêchant l'analyse, fait échouer le job.

Configuration requise dans le dépôt GitHub :

- Ajouter le secret `AI_REVIEW_API_KEY`.
- Ajouter la variable `AI_REVIEW_API_BASE_URL`, par exemple
  `https://ai-gateway.internal/v1`. Le nom d'hôte doit résoudre vers une adresse
  privée depuis le runner.
- Ajouter la variable `AI_REVIEW_MODEL` avec le nom du modèle disponible.
- Configurer un runner GitHub Actions self-hosted qui peut joindre l'endpoint
  interne, dont le certificat TLS est approuvé, et dont l'API supporte Chat
  Completions avec le mode JSON.

Le workflow n'envoie le diff qu'à l'endpoint interne; l'API GitHub reçoit les
requêtes et le commentaire. Le runner traite un secret et doit être dédié à ce
workflow; les PR provenant de forks sont ignorées. Réservez la création de PR du
même dépôt aux contributeurs de confiance, car GitHub charge le fichier YAML de
workflow de la branche de PR.
