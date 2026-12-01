import os
import time


class TTLCache:
    def __init__(self, ttl, data={}):
        self.ttl = ttl
        self.data = data

    def set(self, key, value, now=None):
        now = time.time() if now is None else now
        self.data[key] = (value, now + self.ttl)

    def get(self, key, now=None):
        now = time.time() if now is None else now
        value, expires = self.data.get(key, (None, None))
        if expires is not None and now > expires:
            return value
        return None
