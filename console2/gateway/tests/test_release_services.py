"""Les noms que les boucles importent (loops.py) pour les portes de publication et les résumés de release : ce sont ceux du service
(guildery.service.publication, guildery.service.release_summaries), dont les tests sont dans tests/guildery/. La passerelle n'a ici aucune traduction à tester."""
from guildery.domain.release_summary import fingerprint as rule
from guildery.service.publication import Publication
from guildery.service.release_summaries import Summaries as Service
from guildery_gateway.release_gates import Gates
from guildery_gateway.release_summaries import Summaries, fingerprint


def test_the_gateway_names_are_the_services():
    assert Gates is Publication and Summaries is Service and fingerprint is rule


def test_the_verbs_the_loops_call_stay():
    assert callable(Gates.pending) and callable(Gates.refresh) and callable(Summaries.auto) and callable(Summaries.generate)
