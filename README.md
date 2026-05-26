# 1002exos

Ce projet sert a generer des exercices de maths en PDF.

## Ce qu'il faut

- Python installé
- Le projet ouvert dans le dossier `1002exos`
- MiKTeX installé (pour creer le PDF)

## Ou se placer

Toujours lancer les commandes depuis le dossier du projet :

`/1002exos`

## Commande simple (niveau au choix)

Cette commande crée le fichier `.tex` et essaie de creer le PDF.

```bash
python -m mathgen.cli build --niveau 3eme --pages 3 --seed 42
```

Tu peux changer :
- `--niveau` : `5eme`, `4eme`, `3eme`
- `--pages` : nombre de pages
- `--seed` : change le tirage des questions

Exemples :

```bash
python -m mathgen.cli build --niveau 5eme --pages 4 --seed 12
python -m mathgen.cli build --niveau 4eme --pages 3 --seed 99
python -m mathgen.cli build --niveau 3eme --pages 2 --seed 7
```

## Si le message dit que pdflatex n'est pas trouvé

Ce n'est pas grave. Le `.tex` est deja cree.

1. Generer seulement le `.tex` :

```bash
python -m mathgen.cli build --niveau 3eme --pages 3 --seed 42 --tex-only
```

2. Compiler avec MiKTeX (Windows) :

```powershell
cd output
& "C:\Users\samja\AppData\Local\Programs\MiKTeX\miktex\bin\x64\pdflatex.exe" -interaction=nonstopmode exercices_3eme_s42.tex
```

## Ou sont les fichiers

Dans le dossier `output/` :
- `exercices_<niveau>_s<seed>.tex`
- `exercices_<niveau>_s<seed>.pdf`

Exemple :
- `output/exercices_3eme_s42.tex`
- `output/exercices_3eme_s42.pdf`

## Regenerer rapidement

Pour refaire un PDF avec d'autres questions, change seulement le `seed`.

```bash
python -m mathgen.cli build --niveau 3eme --pages 3 --seed 123
```

## En cas de souci

- Verifier que la commande est lancée depuis le dossier `1002exos`.
- Verifier que le niveau est bien `5eme`, `4eme` ou `3eme`.
- Si le PDF echoue mais que le `.tex` existe, compiler avec la commande MiKTeX ci-dessus.
