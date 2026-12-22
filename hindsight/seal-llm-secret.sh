#!/usr/bin/env bash
set -euo pipefail

# Create or rotate the OpenGateway key without writing plaintext to the repo.
umask 077

secret_name="hindsight-llm-credentials"
namespace="hindsight"
key_name="HINDSIGHT_API_LLM_API_KEY"
repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
target="${repo_root}/hindsight/sealed-secret.yaml"

for command_name in kubectl kubeseal python3 grep; do
    if ! command -v "$command_name" >/dev/null 2>&1; then
        printf 'Required command not found: %s\n' "$command_name" >&2
        exit 1
    fi
done

if [[ ! -f "$target" ]]; then
    printf 'SealedSecret file not found: %s\n' "$target" >&2
    exit 1
fi

read -rsp "OpenGateway API key: " api_key
printf '\n'
if [[ -z "$api_key" ]]; then
    printf 'No API key entered.\n' >&2
    exit 1
fi
if [[ "$api_key" =~ [[:space:]] ]]; then
    printf 'API key contains whitespace. Paste the raw key only.\n' >&2
    exit 1
fi
if printf '%s' "$api_key" | LC_ALL=C grep -q '[^ -~]'; then
    printf 'API key contains control or non-ASCII characters. Paste the raw key only.\n' >&2
    exit 1
fi

temporary_dir="$(mktemp -d)"
trap 'rm -rf -- "$temporary_dir"' EXIT
printf '%s=%s\n' "$key_name" "$api_key" > "${temporary_dir}/secret.env"
unset api_key

kubectl create secret generic "$secret_name" \
    --namespace "$namespace" \
    --from-env-file="${temporary_dir}/secret.env" \
    --dry-run=client \
    --output yaml |
kubeseal \
    --controller-name sealed-secrets-controller \
    --controller-namespace kube-system \
    --format yaml > "${temporary_dir}/sealed.yaml"

python3 - "$target" "${temporary_dir}/sealed.yaml" "$secret_name" <<'PY'
from pathlib import Path
import re
import sys

target = Path(sys.argv[1])
sealed = Path(sys.argv[2]).read_text(encoding="utf-8").strip()
secret_name = sys.argv[3]
sealed = re.sub(r"\A---\s*\n", "", sealed)

documents = re.split(r"(?m)^---\s*$", target.read_text(encoding="utf-8"))
prefix = documents[0].rstrip()
updated = []
replaced = False

for document in documents[1:]:
    is_target = (
        "kind: SealedSecret" in document
        and re.search(
            rf"^\s+name:\s*{re.escape(secret_name)}\s*$",
            document,
            re.MULTILINE,
        )
    )
    if is_target:
        if not replaced:
            updated.append(sealed)
            replaced = True
        continue
    if document.strip():
        updated.append(document.strip())

if not replaced:
    updated.append(sealed)

output = ""
if prefix:
    output = prefix + "\n"
output += "".join(f"---\n{document}\n" for document in updated)
target.write_text(output, encoding="utf-8")
PY

printf 'Sealed %s into %s\n' "$secret_name" "$target"
printf 'Review the encrypted diff before committing.\n'