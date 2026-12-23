"""HTTP GET through curl.

Python's own TLS check on this PC rejects some current certificate chains
(Wikimedia's Let's Encrypt chain fails as "certificate has expired" while
curl, using the Windows certificate store, accepts it), so downloads go
through curl, which ships with Windows."""
import subprocess


def get(url: str, user_agent: str, timeout: int = 60) -> tuple[bytes, str]:
    """Return (body, content type); raise on any HTTP error."""
    proc = subprocess.run(
        ["curl", "-sSL", "--fail", "--max-time", str(timeout), "-A", user_agent,
         "-w", "\n%{content_type}", url],
        capture_output=True, check=False)
    if proc.returncode != 0:
        raise OSError(f"curl failed for {url}: {proc.stderr.decode(errors='replace').strip()}")
    body, _, ctype = proc.stdout.rpartition(b"\n")
    return body, ctype.decode(errors="replace")
