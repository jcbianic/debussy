"""Les portes de publication d'une release fusionnée (merged -> paquets -> publiée -> en ligne) : `guildery.service.publication.Publication` porte la règle
(`guildery.domain.release_publication`), la lecture de GitHub et de la page des notes, les archives, les événements `release.gate` et le message de
`live`. Rien de la passerelle ne s'y ajoute (le contrat HTTP n'a pas de route pour elles) : le nom `Gates` reste celui que les boucles (loops.py) importent,
avec le même constructeur et les mêmes verbes (`pending`, `refresh`).

Pas de `check_gates` (le clic « vérifier » de la page de l'ancienne console) : la passerelle n'a pas de route pour lui.
"""
from guildery.service.publication import Publication as Gates, fetch_page

__all__ = ["Gates", "fetch_page"]
