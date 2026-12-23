---
name: ship-clean
description: Cleans a project before it goes to GitHub, deployment or a client. Use when the user says final, finished, push, deploy, go live, launch, hand over or clean the project, or when ship-guard stops a push. Finds demos, unused variations, filler, test data and unused files, asks with clickable options, then removes them safely.
allowed-tools: Bash(git status *), Bash(git ls-files *), Bash(git grep *)
---

# Ship clean

Only what the real product uses goes to GitHub and the live site. Ask every
question with the AskUserQuestion tool. No long reports.

## 1. Ask what kind of push this is

- **Final:** clean everything, check, then push. Go to step 2.
- **Work in progress:** push to a branch that is not live. Remove nothing.
  Run the pass command from step 6, then push.
- **Show me first:** do step 2, show the list, change nothing.

## 2. Find what is not needed

Start from what the live product uses: its pages, imports, assets and settings.
Whatever nothing reaches is a candidate. Check each one by searching for its
name; files can also be loaded by a route, a config or a name built in code.

Look for:
- `_lab/`, lab routes, demos, unused variations, old copies
- fonts, images, videos, components, styles and packages nothing uses
- filler: `FILLER` marks, lorem ipsum, sample photos, invented numbers or reviews
- test data, debug prints, commented-out code, reference screenshots
- secrets: `.env` files or keys that git tracks

A demo that visitors use on the live site is a feature, not a leftover.

## 3. Ask with options

First give one line per group: what it is, how many files, total size. Then ask:
- **Unused files:** remove all (recommended) / let me choose / keep all
- **Not sure:** one question per item, saying what might break
- **Filler:** I will send the real content / remove that section / keep for now.
  "Keep for now" means it is not final; say so.

- **A private file or key:** remove it from every unpushed commit and change the key
  (recommended) / it is public on purpose. Never print the value.
- **There on purpose:** add that file to `.shipignore`, only after the user says so.

At most four questions at a time. If a question is about how something looks or
moves, open it for the user before asking.

## 4. Remove safely

1. Commit the current state first, so everything can come back.
2. Make sure `.gitignore` lists `_lab/`. Move removed files to
   `_lab/archive-<date>/`, so they stay on this computer only. Never archive
   secrets there; tell the user about them instead.
3. Remove their imports, routes, packages and settings.
4. Do not redesign, rename or tidy anything else.

If a secret was ever committed, removing the file is not enough: it stays in the
history. Tell the user to change that key.

## 5. Check nothing broke

- Run the build and tests. If the project has pages, compare the main ones with
  before, on desktop and phone width. They must look the same.
- For a website, open the live-ready version and check: links, forms, page
  title, icon, share image, phone layout, no test names or reviews, no private
  addresses.
- Look inside the build or deploy output. `_lab` and filler must not be there. If
  the tool uploads the whole folder, exclude `_lab` in its settings.
- If something fails, bring back that file and try again.

## 6. Push

Show the result in five lines or fewer: removed, kept, still missing. Commit the
clean-up on its own. Ask before pushing. Only after the user's answer, let this
commit through ship-guard, then push as a separate command:

`git rev-parse HEAD > "$(git rev-parse --git-dir)/ship-ok"`
