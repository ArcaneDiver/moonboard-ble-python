"""Copy the test vectors from a release of the protocol specification.

python scripts/update_vectors.py v0.1.0
"""

import json
import sys
from pathlib import Path
from urllib.request import urlopen

SOURCE = "https://raw.githubusercontent.com/ArcaneDiver/moonboard-protocol"
TARGET = Path(__file__).parent.parent / "tests" / "vectors"


def main(tag: str) -> None:
    for name in ("addressing", "encoding", "parsing", "pacing"):
        with urlopen(f"{SOURCE}/{tag}/vectors/{name}.json") as response:
            content = response.read()
        version = json.loads(content)["spec_version"]
        if tag != f"v{version}":
            sys.exit(f"{name}.json is from version {version}, not {tag}")
        (TARGET / f"{name}.json").write_bytes(content)
        print(f"updated {name}.json")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
