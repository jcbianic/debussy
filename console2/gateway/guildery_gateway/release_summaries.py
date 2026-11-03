"""Les résumés de release, « ce que ça change pour l'utilisateur » : `guildery.service.release_summaries.Summaries` porte tout (le rythme, l'empreinte, l'appel
du modèle par une session `summary-<version>`, operating/release-summaries.json) ; la règle pure est `guildery.domain.release_summary`. Rien de la passerelle
ne s'y ajoute (le contrat HTTP n'a pas de route pour eux : les boucles les lancent, jamais sur le chemin d'un rendu) : les noms restent ceux que loops.py
importe, avec le même constructeur et les mêmes verbes (`auto`, `generate`).
"""
from guildery.domain.release_summary import fingerprint
from guildery.service.release_summaries import Summaries

__all__ = ["Summaries", "fingerprint"]
