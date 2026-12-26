# Review a change

Before a commit is pushed or a pull request is opened. The person or tool that made the change can run
this, but step 3 is worth more from someone else.

## 1. Read what changed

`git status --short` and `git diff`. Every changed file belongs to this change; working files, exports
and other people's edits are left out. Nothing from `private/` and no key or token is in it.

## 2. Run the checks

`sh scripts/check.sh` from the top folder runs the tests, lint, format, types, intake records, the
doctor's self-test and the web types side by side.

For a change to data, also `uv run python -m app.cli doctor` in `services/api`, before and after: a new
error belongs to this change until shown otherwise.

## 3. Ask what the checks cannot

| Question | Rules |
|---|---|
| Does each new number have a source, a unit and a period? | 4, 8 |
| Is anything stored twice, or two different things called the same? | 16, 18 |
| Is a late start, a gap or a break explained by the producer? | 33, 40, 42 |
| Was a limit, a refusal or a check worked around? | 28, 45 |
| Is each judgement in the assumptions register? | 12 |
| Would the fault this fixes be caught if it came back? | 44 |
| Do the documents still say what the code does? | 24, 27 |
| Does it change a rule? Then the owner decides. | 26 |

## 4. Commit and open the pull request

1. Work on a branch, and add files by name.
2. The message says what changed and why, and credits no tool (rule 25). The hook checks it.
3. Fill the pull request template truthfully: a box not done stays empty, with the reason.
4. The owner merges.

## Done when

Every check passes, or a failure is explained in the pull request, and the questions above have been
answered from the change itself and not from memory.
