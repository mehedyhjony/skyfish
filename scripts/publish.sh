#!/usr/bin/env bash
# Publish this repository to GitHub.
#
#   ./scripts/publish.sh --private              # default
#   ./scripts/publish.sh --public
#   ./scripts/publish.sh --name skyfish-lab --public
#
# Needs a token with the `repo` scope. Either export it or let the script ask:
#
#   GITHUB_TOKEN=ghp_xxxxxxxx ./scripts/publish.sh --public
#
# The token is passed to git through an askpass helper, so it never lands in
# the remote URL, .git/config, or the process argument list.
set -euo pipefail

NAME="skyfish"
DESCRIPTION="Social engineering campaign planner and classroom lab — authorised engagements only"
VISIBILITY="private"

while [ $# -gt 0 ]; do
    case "$1" in
        --public)  VISIBILITY="public" ;;
        --private) VISIBILITY="private" ;;
        --name)    NAME="${2:?--name needs a value}"; shift ;;
        --name=*)  NAME="${1#*=}" ;;
        --desc)    DESCRIPTION="${2:?--desc needs a value}"; shift ;;
        --desc=*)  DESCRIPTION="${1#*=}" ;;
        -h|--help)
            sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'
            exit 0 ;;
        *)
            echo "unknown flag: $1" >&2
            exit 2 ;;
    esac
    shift
done

cd "$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"

say() { printf '  %s\n' "$*"; }

# ------------------------------------------------------------------ local repo

if [ ! -d .git ]; then
    git init -q
    say "initialised repository in $PWD"
fi

git symbolic-ref -q HEAD >/dev/null 2>&1 || git checkout -q -b main
git branch -M main

if ! git rev-parse --verify -q HEAD >/dev/null; then
    git add -A
    git commit -q -m "skyfish 1.5.0 — campaign planner, classroom lab, document lab"
    say "committed $(git rev-list --count HEAD) commit"
fi

# ---------------------------------------------------------------------- token

TOKEN="${GITHUB_TOKEN:-}"
if [ -z "$TOKEN" ]; then
    printf '  GitHub token (repo scope, input hidden): '
    read -rs TOKEN || true
    echo
fi
if [ -z "$TOKEN" ]; then
    echo "no token given — nothing published" >&2
    exit 1
fi

api() {
    local method="$1" path="$2" body="${3:-}"
    if [ -n "$body" ]; then
        curl -sS -X "$method" \
            -H "Authorization: Bearer $TOKEN" \
            -H "Accept: application/vnd.github+json" \
            -H "X-GitHub-Api-Version: 2022-11-28" \
            -d "$body" "https://api.github.com$path"
    else
        curl -sS -X "$method" \
            -H "Authorization: Bearer $TOKEN" \
            -H "Accept: application/vnd.github+json" \
            -H "X-GitHub-Api-Version: 2022-11-28" \
            "https://api.github.com$path"
    fi
}

json() { python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get(sys.argv[1],""))' "$1"; }

WHO=$(api GET /user)
LOGIN=$(printf '%s' "$WHO" | json login)
if [ -z "$LOGIN" ]; then
    printf '%s\n' "$WHO" | head -5 >&2
    echo "authentication failed — check that the token has the repo scope" >&2
    exit 1
fi
say "authenticated as $LOGIN"

# ------------------------------------------------------------------ create repo

PRIVATE="true"
[ "$VISIBILITY" = "public" ] && PRIVATE="false"

BODY=$(python3 - "$NAME" "$DESCRIPTION" "$PRIVATE" <<'PY'
import json, sys
print(json.dumps({
    "name": sys.argv[1],
    "description": sys.argv[2],
    "private": sys.argv[3] == "true",
    "has_issues": True,
    "has_wiki": False,
    "auto_init": False,
}))
PY
)

CREATED=$(api POST /user/repos "$BODY")
HTML=$(printf '%s' "$CREATED" | json html_url)
if [ -z "$HTML" ]; then
    if printf '%s' "$CREATED" | grep -q "already exists"; then
        HTML="https://github.com/$LOGIN/$NAME"
        say "repository already exists — pushing into it"
    else
        printf '%s\n' "$CREATED" | head -20 >&2
        echo "could not create the repository" >&2
        exit 1
    fi
else
    say "created $HTML ($VISIBILITY)"
fi

# ------------------------------------------------------------------------ push

git remote remove origin 2>/dev/null || true
git remote add origin "https://github.com/$LOGIN/$NAME.git"

ASKPASS=$(mktemp)
chmod 700 "$ASKPASS"
trap 'rm -f "$ASKPASS"' EXIT
cat > "$ASKPASS" <<'EOS'
#!/bin/sh
case "$1" in
    *Username*) printf '%s\n' "x-access-token" ;;
    *Password*) printf '%s\n' "$GITHUB_TOKEN" ;;
esac
EOS

say "pushing $(git rev-list --count HEAD) commit(s) to main"
GIT_ASKPASS="$ASKPASS" GIT_TERMINAL_PROMPT=0 GITHUB_TOKEN="$TOKEN" \
    git push -q -u origin main

say "done"
echo
echo "  $HTML"
echo
echo "  future pushes: git push origin main   (configure a credential helper or gh auth login)"
