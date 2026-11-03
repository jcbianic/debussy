"""La règle `prStage` de la v1 (bridge/console/app.js) vit dans guildery.domain.release_model ; ce module n'en est plus que le nom d'usage.

Le test de concordance (tests/console2_prstage.test.mjs fige les cas sur app.js, console2/gateway/tests/test_pr_stage.py les rejoue
ici sur tests/fixtures/pr_stage_cases.json) casse quand l'un des deux change sans l'autre.
"""
from guildery.domain.release_model import STAGES, pr_stage

__all__ = ["STAGES", "pr_stage"]
