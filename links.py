#!/usr/bin/env python3
"""Add qr.shklr.org short links and generate the static site. Standard library only."""

import argparse
import fcntl
import html
import json
import os
import secrets
import string
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
LINKS = ROOT / "links.json"
ALPHABET = "".join(c for c in string.ascii_uppercase + "23456789" if c not in "0O1IL")
LENGTH = 4


def fail(message):
    sys.exit("Error: " + message)


def js(value):
    text = json.dumps(value, ensure_ascii=True)
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            fail("duplicate key in links.json: " + key)
        result[key] = value
    return result


def parse(text):
    return json.loads(text, object_pairs_hook=unique_object)


def valid_code(code):
    return len(code) == LENGTH and all(c in ALPHABET for c in code)


def check_entry(url, label):
    if not isinstance(url, str) or not url or any(c.isspace() or ord(c) < 32 or ord(c) == 127 or c == "\\" for c in url):
        fail("target must be a public http(s) URL without whitespace")
    try:
        parts = urlsplit(url)
        host = parts.hostname
        parts.port
    except ValueError:
        fail("invalid target URL")
    if parts.scheme not in ("https", "http") or not host or parts.username is not None or parts.password is not None:
        fail("target must be a public http(s) URL without credentials")
    if host.lower().rstrip(".") == "qr.shklr.org":
        fail("target must not point back to qr.shklr.org")
    if not isinstance(label, str) or not label.strip():
        fail("a short public label is required")


def git(*args):
    if not (ROOT / ".git").exists():
        return None
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout


def history():
    """Every code ever committed, so none can be deleted, reassigned, or reused."""
    seen = {}
    log = git("log", "--all", "--format=%H", "--", "links.json")
    for commit in (log or "").split():
        exists = git("ls-tree", "--name-only", commit, "--", "links.json")
        if exists and exists.strip():
            for code, entry in parse(git("show", commit + ":links.json")).items():
                previous = seen.setdefault(code, entry["url"])
                if previous != entry["url"]:
                    fail("git history reassigned code " + code)
    return seen


def load():
    links = parse(LINKS.read_text(encoding="utf-8"))
    if not isinstance(links, dict):
        fail("links.json must be an object mapping codes to links")
    for code, entry in links.items():
        if not valid_code(code):
            fail("invalid code in links.json: " + code)
        if not isinstance(entry, dict) or set(entry) != {"url", "label"}:
            fail("entry " + code + " must contain exactly url and label")
        check_entry(entry["url"], entry["label"])

    past = history()
    for code, url in past.items():
        if code not in links or links[code]["url"] != url:
            fail("code " + code + " was deleted or reassigned; restore it from git history")

    # Protect generated codes that have not been committed yet, too.
    for path in ROOT.iterdir():
        code = path.name.upper()
        if path.is_dir() and valid_code(code) and code not in links:
            fail("existing code directory " + path.name + " is missing from links.json")
    return links


def page(title, body, head=""):
    return (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<meta name="robots" content="noindex, nofollow">\n'
        '<meta name="referrer" content="no-referrer">\n'
        "<title>" + html.escape(title) + "</title>\n"
        + head
        + "<style>body{font-family:system-ui,sans-serif;max-width:36rem;margin:15vh auto;"
          "padding:0 1.25rem;line-height:1.5;color:#222;background:#fff;overflow-wrap:anywhere}"
          "a{color:#245b8a}</style>\n"
        "</head>\n<body>\n<main>\n" + body + "\n</main>\n</body>\n</html>\n"
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def build(links):
    for code, entry in links.items():
        url = html.escape(entry["url"], quote=True)
        label = html.escape(entry["label"])
        head = (
            '<meta http-equiv="refresh" content="0; url=' + url + '">\n'
            "<script>location.replace(" + js(entry["url"]) + ");</script>\n"
        )
        body = (
            "<h1>" + label + "</h1>\n<p>Redirecting…</p>\n"
            '<p><a href="' + url + '">Continue to ' + label + "</a></p>"
        )
        write(ROOT / code / "index.html", page(entry["label"], body, head))

    targets = {code: entry["url"] for code, entry in links.items()}
    fallback = (
        "<script>\n(function () {\n"
        "  var targets = " + js(targets) + ";\n"
        '  var path = location.pathname.replace(/\\/+$/, "");\n'
        '  var parts = path.split("/");\n'
        '  var first = parts[1] || "";\n'
        "  var code = first.toUpperCase();\n"
        '  if (parts.length === 2 && parts[0] === "" && /^[A-Za-z0-9]+$/.test(first) &&\n'
        "      Object.prototype.hasOwnProperty.call(targets, code)) {\n"
        "    location.replace(targets[code]);\n"
        "  }\n"
        "})();\n</script>\n"
    )
    write(ROOT / "404.html", page(
        "Code not found — Vet 2 Vet Short Links",
        "<h1>Code not found</h1>\n<p>Check the code and try again.</p>",
        fallback,
    ))
    write(ROOT / "index.html", page(
        "Vet 2 Vet Short Links",
        "<h1>Vet 2 Vet Short Links</h1>\n<p>This service opens the link associated with a qr.shklr.org code.</p>",
    ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add", help="create a new link with a random code")
    add.add_argument("url", help="public target URL")
    add.add_argument("label", help="short public label")
    sub.add_parser("build", help="regenerate static pages from links.json")
    args = parser.parse_args()

    # Lock the directory itself to serialize concurrent additions without a lock file.
    fd = os.open(ROOT, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        links = load()
        if args.command == "add":
            url, label = args.url, args.label.strip()
            check_entry(url, label)
            used = set(links) | set(history()) | {p.name.upper() for p in ROOT.iterdir()}
            if sum(valid_code(c) for c in used) >= len(ALPHABET) ** LENGTH:
                fail("no unused codes remain")
            while True:
                code = "".join(secrets.choice(ALPHABET) for _ in range(LENGTH))
                if code not in used:
                    break
            links[code] = {"url": url, "label": label}
            write(LINKS, json.dumps(links, indent=2, ensure_ascii=False) + "\n")
        build(links)
        if args.command == "add":
            print("HTTPS://QR.SHKLR.ORG/" + code)
        else:
            print("Generated " + str(len(links)) + " link page(s).")
    finally:
        os.close(fd)


if __name__ == "__main__":
    main()
