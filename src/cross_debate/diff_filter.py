"""Drop lockfiles, binaries and build output from a git diff, and cap its size."""

from __future__ import annotations

import re

NOISY = re.compile(
    r"(^|/)(package-lock\.json|npm-shrinkwrap\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb?|uv\.lock|poetry\.lock"
    r"|Pipfile\.lock|Cargo\.lock|composer\.lock|Gemfile\.lock|go\.sum)$"
    r"|(^|/)(dist|build|out|target|node_modules|\.next|__pycache__|\.venv|\.cross-debate)/"
    r"|\.(min\.js|min\.css|map|png|jpe?g|gif|webp|ico|bmp|pdf|zip|gz|tgz|7z|woff2?|ttf|otf|eot|exe|dll|so|dylib|pyc|class|jar|mp[34]|wav)$",
    re.IGNORECASE,
)
SECRET = re.compile(r"(^|/)(\.env(\.[^/]*)?|id_rsa[^/]*|id_ed25519[^/]*|[^/]*\.(pem|key|p12|pfx))$|(^|/)\.aws/credentials$", re.IGNORECASE)
HEADER = re.compile(r"diff --git a/(.+?) b/(.+)")
BINARY = re.compile(r"^(Binary files |GIT binary patch)", re.MULTILINE)


def filter_diff(diff: str, max_file_chars: int = 20_000, max_total_chars: int = 150_000) -> str:
    kept, skipped, total = [], [], 0
    for part in re.split(r"(?m)^(?=diff --git )", diff):
        if not part.strip():
            continue
        header = HEADER.match(part.splitlines()[0])
        path = header.group(2) if header else ""
        if path and SECRET.search(path):  # never ship credentials to another agent
            skipped.append(f"{path} (possible secret)")
            continue
        if (path and NOISY.search(path)) or BINARY.search(part):
            skipped.append(path or "binary")
            continue
        if len(part) > max_file_chars:
            part = part[:max_file_chars] + f"\n[cross-debate: truncated {len(part) - max_file_chars} chars of {path}]\n"
        if total + len(part) > max_total_chars:
            skipped.append(f"{path} (size limit)")
            continue
        kept.append(part)
        total += len(part)
    if skipped:
        kept.append("\n[cross-debate: omitted from review: " + ", ".join(skipped) + "]\n")
    return "".join(kept)
