#!/bin/sh
# Every check a pull request must pass, run side by side. Prints one line for each; exits 1 if any
# fails. The full output of a failed check is shown at the end.
cd "$(dirname "$0")/.." || exit 2
root=$(pwd)
out=$(mktemp -d) || exit 2
trap 'rm -rf "$out"' EXIT

run() { # name, folder, command...
    name=$1 folder=$2
    shift 2
    (
        cd "$root/$folder" || exit 2
        "$@" >"$out/$name.log" 2>&1
        echo $? >"$out/$name.code"
    ) &
}

# The tests in four groups of about the same size, so they finish together.
cd services/api || exit 2
ls -S tests/test_*.py | awk -v out="$out" '{ print > (out "/group" (NR % 4)) }'
for n in 0 1 2 3; do
    # shellcheck disable=SC2046 # one argument for each file name
    run "tests-$n" services/api uv run --no-sync python -m pytest -q -p no:cacheprovider $(cat "$out/group$n")
done
run lint services/api uv run --no-sync ruff check .
run format services/api uv run --no-sync ruff format --check .
run types services/api uv run --no-sync mypy
run intake services/api uv run --no-sync python -m app.cli intake-check
run doctor-selftest services/api uv run --no-sync python -m app.cli doctor-selftest
[ -d "$root/apps/web/node_modules" ] && run web-types apps/web npm run --silent typecheck
wait

failed=0
for code in "$out"/*.code; do
    name=$(basename "$code" .code)
    if [ "$(cat "$code")" = 0 ]; then
        printf 'ok      %-16s %s\n' "$name" "$(tail -n 1 "$out/$name.log" | cut -c1-90)"
    else
        printf 'FAILED  %s\n' "$name"
        failed=1
    fi
done
for code in "$out"/*.code; do
    [ "$(cat "$code")" = 0 ] && continue
    name=$(basename "$code" .code)
    printf '\n== %s\n' "$name"
    tail -n 60 "$out/$name.log"
done
exit $failed
