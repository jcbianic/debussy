"""La règle `prStage` de la v1 (retirée) vit dans guildery.domain.release_model ; ce module n'en est plus que le nom d'usage.

Les cas de tests/fixtures/pr_stage_cases.json, figés sur la v1 avant son retrait, sont rejoués par core/console2/gateway/tests/test_pr_stage.py.
"""
from guildery.domain.release_model import STAGES, pr_stage

__all__ = ["STAGES", "pr_stage"]
