# Monorepo (#15): user-visible strings the docs use

Every string `references/projects.md` and `docs/monorepos.md` show as machine text, so the code
can match them. `<...>` is a placeholder. Strings marked **plan** are quoted from the plan;
strings marked **proposed** were written for the docs and need the code to adopt them, or the
docs to be changed to what the code prints.

## Placeholder conventions (proposed)

- `<parent>` and `<path>` in a line naming a project: its path from the git top folder. A
  project at the git top folder itself reads `the root` (`Part of: the root`,
  `Anchors from the root: 4, all pass`, `the project at the root`, `Nested project under the root.`).
- Singular and plural: `1 project`, `<k> projects`.

## Status and dashboard

| String | Source |
|---|---|
| `Projects: <n> · <m> met · <s> signed` | plan |
| table columns `Project`, `Tests`, `Sign-off`, `Rules`, `Next` | plan |
| `Rules` cell `<passing> of <n>` | plan |
| row suffix `· <k> projects, <j> not met` (`· 1 project, 0 not met`) | plan (singular proposed) |
| `→ purlin:init --update --project <name>` | plan |
| `<n> more projects: met and signed. purlin:status --projects lists them.` | plan |
| `Part of: <parent>` | plan |
| `Part of: the project at <path>, not in this checkout` | plan |
| `Anchors from <parent>` (section heading) | plan |
| `Anchors from <parent>: <n>, all pass` | plan |
| `out of date in <name>` (root anchor cell) | plan |
| `No Purlin project here. <n> projects below: <paths>. Run purlin:init here to see them together.` | plan |
| dashboard section label `Projects` | plan |
| dashboard row `no dashboard yet: run purlin:status --project <path>` | plan |
| dashboard child top bar `Part of <parent>` | plan |
| `purlin:status --rules <spec>`, `purlin:status --projects` | plan |

## Routing and the boundary

| String | Source |
|---|---|
| `<spec> is in the project <path>.` (example `detect is in the project components/vision.`) | plan, trailing period proposed |
| `<spec>: spec name in several projects. <path> and <path> each have one. Name it as <name>:<spec> or <name>:<spec>.` | code (`projects.route`) |
| `<qualifier>: no project below this one has that name or path. Run purlin:status to see the projects.` | code (`projects.named_project`) |
| `<path>: in the project at <owner>. Its code and rules are that project's. Run purlin:build --project <owner>.` | proposed |
| `<spec>: scope reaches into another project. <entry> is in the project at <path>; its files are that project's. Run purlin:spec <spec>.` | code (`specs.scope_reach_lines`), for an entry into a descendant and for a shared path a sibling or descendant owns |
| `<feature> <ID>: test comment to correct. <anchor> is an anchor of the project at <path>; its tests belong there. Run purlin:build.` | plan reason; line shape proposed after the existing test-comment line |
| `<name>: project name used twice. <path> and <path> both carry it. Change "name" in one .purlin/config.json.` | code (`projects.name_warnings`) |

## Runs

| String | Source |
|---|---|
| `<name>: met, <n> features run, <m> carried` | plan |
| `<name>: not met, <n> features run, <m> carried` | proposed (the not-met form) |
| `.purlin/runtime/run.log` | plan |
| `PURLIN_PARTS` (folders from the git top folder, separated by `:`) | plan name; separator proposed |
| `scripts/run/purlin_run.py --ci --commit --all-projects` | plan |
| `<feature> <RULE-N>: rule to fix. <file>::<test> fails. Run purlin:build <feature> --project <name>.` | proposed (`--project` in a fan-out detail line) |

## Init

| String | Source |
|---|---|
| `Nested project under <parent>. Its status lists this project from its next run.` | plan |
| `"name": "<folder name>"` | plan |
| `move these into <folder>, or keep them as root integration tests` | plan |
| `chore(init): split <folder> into project <name>` | plan |
| `Run purlin:test --all --project <name>` | plan |
| dry-run lines in `docs/monorepos.md` (`Project vision at ...`, `Specs to move: 3`, `Scope rewritten: ...`, `Tests to move: ...`, `Tests outside <folder> that cite these specs:`, `Suggested tests setting for <name>: ...`) | proposed, illustrative |

## Sign and commits

| String | Source |
|---|---|
| `signed/<name>/<version>`, root `signed/<version>` | plan |
| `<name>: purlin: evidence at <sha7>`, `<name>: sign(<version>): <email>` | plan |
| `No sign-off: the project at <path> is not signed at this code. Run purlin:sign --project <path>.` | plan |
| `Sign <path> first? yes / no` | plan |

## Drift

| String | Source |
|---|---|
| `inherited anchor changed` | plan |
| `<name>: <n> rules changed. Run purlin:drift --project <name>.` | plan |
