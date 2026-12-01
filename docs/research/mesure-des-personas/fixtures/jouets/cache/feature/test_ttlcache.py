from ttlcache import TTLCache


def test_set_keeps_the_key():
    c = TTLCache(10)
    c.set("a", 1, now=0)
    assert "a" in c.data
