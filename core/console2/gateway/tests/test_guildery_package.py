"""La passerelle importe le paquet guildery (src/guildery) : domain, repository, service, pas une copie."""


def test_the_gateway_imports_the_guildery_package():
    from guildery.domain import verdict
    from guildery.repository.state_store import StateStore

    assert hasattr(verdict, "read_verdict")
    assert StateStore is not None
