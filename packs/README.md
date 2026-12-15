# Packs de sons communautaires

Boomsy lit `index.json` (branche `main`) pour afficher les packs dans **Explorer → Packs**.
Sans Internet, l'application utilise la liste intégrée dans `app/packs.py`.

Un pack ne contient aucun fichier audio : chaque son est une **recherche MyInstants**, et Boomsy
télécharge le premier résultat. Pour proposer un pack, ouvre une pull request qui ajoute une entrée :

```json
{
  "id": "mon-pack",
  "name": "Mon pack",
  "name_en": "My pack",
  "desc": "Une phrase pour le décrire.",
  "desc_en": "One sentence to describe it.",
  "sounds": [
    {"name": "Vine boom", "query": "vine boom"}
  ]
}
```

Limites : 50 packs, 40 sons par pack, nom de 40 caractères. Vérifie sur myinstants.com que chaque
recherche donne bien le son voulu en premier résultat.
