"""Download one Hugging Face snapshot over IPv4 only.

AICR's login node has an IPv6 address with no route out (checked 2026-12-13 15:03 EST: IPv6 requests time out, IPv4
ones answer in about a second), and the client tries the IPv6 address first and stalls in its connect. This wrapper
makes every name lookup return IPv4 addresses, then calls huggingface_hub's snapshot_download, which resumes partial
files and checks each file's size. Nothing from the downloaded repository is imported or run.

  python -I hf4.py REPO REVISION LOCAL_DIR
"""
import socket
import sys

_getaddrinfo = socket.getaddrinfo


def _ipv4_only(host, port, family=0, type=0, proto=0, flags=0):
    return _getaddrinfo(host, port, socket.AF_INET, type, proto, flags)


socket.getaddrinfo = _ipv4_only

from huggingface_hub import snapshot_download  # noqa: E402  (after the patch, so its connections use it)

ALLOW = ["*.safetensors", "*.json", "*.jinja", "merges.txt", "LICENSE", "README.md", "USAGE_POLICY"]
IGNORE = ["original/*", "metal/*", "assets/*", "*.py"]


def main(argv):
    if len(argv) != 3:
        sys.exit(__doc__)
    repo, revision, local_dir = argv
    path = snapshot_download(repo_id=repo, revision=revision, local_dir=local_dir,
                             allow_patterns=ALLOW, ignore_patterns=IGNORE)
    print("DOWNLOADED", path, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
