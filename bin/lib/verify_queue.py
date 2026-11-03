"""verify_queue — the verification queue's state, now guildery.service._verify_queue (its one user is
guildery.service.pull_requests, bin/verify's service). `import verify_queue` still answers, with that very
module (not a copy: patching a name here patches it there), for what imports it by this name: bin/console,
bin/release-watch, bin/lib/factory.py, the gateway, the tests. It goes with them."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))   # the guildery package (src/)
from guildery.service import _verify_queue   # noqa: E402

sys.modules[__name__] = _verify_queue
