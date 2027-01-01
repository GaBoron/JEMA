"""Check Revision 1 bit-plane decoding against the .NET 8 encoder."""

import base64
import os
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile


# Mode 5 (previous-word XOR), two lanes, 16 full groups and three tail frames.
# Keep the encoded bytes fixed so encoder changes cannot hide a decoder error.
ARCHIVE = base64.b64decode(
    "SkVNQQ0KGgoBAAAAq6t6jkSsAAAAIAAAgwAAAAAAAAB6AQAAAAAAAAEAAAAAAAAAAgAotS/9YBgD9QkA"
    "xBH/HDlOBKZOC9b/94YTARc1B0QDJtzRkzokCDsmuSQNmQABACTySK68sV9C14RfAvFXKhAkMCJJhl29"
    "WDUR0g8A7EyAAC5qKRjrXnIyqxIvhpnZpF7dlYGmDFftoHzb06iClJmXv1o7ZXKG3dXs0rbAFiRnA8jW"
    "cJaTXw3zHbSa3YjzELfWWJQoVyrsJGqMer19p31Dqji2fNu0/VGA6eyljXEPFHCTt03yUz6cxaYFT6wT"
    "zXnUvVVh89L+vZS/pp5r8Y8Tz+yLT/2qp6qW6hC0KY9cd8of6GY0JcvQX5Vfvb7jE37sLd9FtGVfoVPX"
    "cgleR9dYPJ0xoueveHG/R7GsVpEUoAEREBABARAAABAQEBEAEAERAQARERABEQsggAMT4+jpoaeHPj30"
    "9NCmh/70PRAUBHTfEAERp6NPMgAAAAAAAABIAQAAVuX4cQUAAACPmpUe"
)


def check(tool: str) -> None:
    rng = random.Random(17)
    expected = b"".join(
        struct.pack("<II", rng.getrandbits(32) & 0x11111111, rng.getrandbits(32) | 0xEEEEEEEE)
        for _ in range(131)
    )
    with tempfile.TemporaryDirectory() as directory:
        archive = Path(directory) / "bits.jema"
        archive.write_bytes(ARCHIVE)
        for mode in ("default", "scalar"):
            output = Path(directory) / mode
            env = os.environ.copy()
            if mode == "scalar":
                env["DOTNET_EnableAVX2"] = "0"
            subprocess.run(["dotnet", tool, "decode", archive, output], env=env, check=True)
            if output.read_bytes() != expected:
                raise AssertionError(f"Incorrect {mode} bit-plane decode")


if __name__ == "__main__":
    check(sys.argv[1])
