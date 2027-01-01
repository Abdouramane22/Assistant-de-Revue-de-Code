# TP 1 : Assistant de revue de code automatisé

## Fonctionnement
PR ouverte ou mise à jour → GitHub Actions → `git diff base...head` → flake8 (lignes modifiées)
+ LLM → commentaire unique sur la PR, mis à jour à chaque push.

## Mise en route (GitHub)
1. Créer une clé API sur https://console.groq.com
2. Dépôt → Settings → Secrets and variables → Actions → New repository secret :
   nom `LLM_API_KEY`.
3. Copier ces fichiers dans le dépôt (dossier `.github` compris) et pousser sur `main`.
4. Tester :

       git switch -c test-review
       cp exemples/code_defectueux.py app.py
       git add app.py
       git commit -m "Ajout de code à auditer"
       git push -u origin test-review

5. Ouvrir la Pull Request vers `main` et attendre le commentaire.

## Test en local (après un commit sur une branche)
    pip install -r requirements.txt
    export LLM_API_KEY=...          # PowerShell : $env:LLM_API_KEY="..."
    python scripts/review.py        # compare avec main et affiche le rapport
    python -m unittest discover tests

## Changer de LLM
Variables `LLM_URL` et `LLM_MODEL` (API compatible OpenAI). En CI, les ajouter au bloc `env`.
Ollama en local : `LLM_URL=http://localhost:11434/v1/chat/completions`, `LLM_MODEL` au choix.

## Choix de prompt engineering (à expliquer dans le rapport)
Rôle défini, format d'entrée numéroté, priorités explicites, sortie JSON imposée,
droit de répondre « rien à signaler », protection contre l'injection de prompt.
Le script vérifie ensuite que chaque remarque vise bien une ligne modifiée.

## Limites
- Seuls les fichiers `.py` sont analysés.
- Le masquage des secrets est basique : le code est envoyé à un service externe.
- Le script exécuté est celui de la branche de la PR : n'autoriser que des contributeurs fiables.
