# Gauntlet Loop

A Codex skill for independent code review and automated testing. Agree on what a change must do, test it, then have a fresh reviewer inspect the result against the same criteria.

## Install in a Codex project

From the project root, use Node.js and the [skills CLI](https://github.com/vercel-labs/skills). The first command lists the available skill. The second installs it in this project.

```sh
npx skills add EcruandIndigo/gauntlet-loop --list
npx skills add EcruandIndigo/gauntlet-loop -a codex --skill gauntlet-loop
```

Prefer a manual install? [Download the v1.0.0 ZIP](https://github.com/EcruandIndigo/gauntlet-loop/releases/download/v1.0.0/gauntlet-loop-v1.0.0.zip), extract it and place the `gauntlet-loop` folder in `.agents/skills/`. For all projects, use `~/.agents/skills/` instead. Choose one location and back up an existing copy before replacing it.

Start a new Codex session in your project.

## Try a review

> $gauntlet-loop Review this CSV importer. A quoted comma must stay inside one field, and an empty final field must survive a round trip. Add tests, run them and have an independent reviewer check the saved output. Stop after two passes.

For example, the input `"Oak, CA",12,` contains three fields. A parser can handle the comma and still drop the empty field. Have the reviewer inspect the parsed values as well as the test log.

| Check | Evidence to keep |
|---|---|
| Set the target | Exact input, expected fields and review limit |
| Test the change | Command, result and saved output |
| Review independently | Which criterion failed and a reproducible example |
| Retest | The original checks against the revised files |

The included Python validators check the acceptance contract and recorded evidence. Independent review requires a separate reviewer. If one is unavailable, the loop reports the limitation.

## Verify a checkout

```sh
python3 -B -m unittest discover -s .agents/skills/gauntlet-loop/scripts -p "test_validate*.py"
```

[Read the review protocol](.agents/skills/gauntlet-loop/SKILL.md) · [Contract format](.agents/skills/gauntlet-loop/references/contracts.md)

---

**Related tools** · [Maximum Effort](https://github.com/EcruandIndigo/maximum-effort) · [Dr. Codex](https://github.com/EcruandIndigo/dr-codex) · [All six projects](https://github.com/EcruandIndigo#readme)
