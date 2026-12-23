# ship-clean

**Keeps demos, filler and private files out of your GitHub and your live site.** For [Claude Code](https://code.claude.com/docs).

![Files moving into GitHub. ship-guard stops four leftovers, asks if the push is final, removes them, and only the real code ships.](assets/ship-clean.gif)

## The problem

When I build a site with Claude Code, I ask for variations and live demos before I choose one. Those files stay in the project. Then I push everything, and the unused versions, sample text and test pages go to GitHub and sometimes to the live site.

## What it does

It has two parts that work together:

| Part | Job |
|---|---|
| **`ship-clean`** (skill) | Finds what the real product does not use, asks you with clickable options, removes it safely, then checks nothing broke |
| **`ship-guard`** (hook) | Checks every push and deploy Claude makes, and stops it if leftovers are still inside |

The skill is instructions, so Claude can miss one. The hook is code, so it runs every time.

## Install

In Claude Code:

```
/plugin marketplace add SARIM008/ship-clean
/plugin install ship-clean@sarim-skills
```

Needs `git` and `python3`. Start a new session after installing.

<details>
<summary>Only want the skill, without the hook?</summary>

```bash
git clone https://github.com/SARIM008/ship-clean
mkdir -p ~/.claude/skills
cp -R ship-clean/skills/ship-clean ~/.claude/skills/
```

</details>

## Use

Nothing to remember. Work as usual and say:

> This is final, clean it before pushing.

Claude asks which kind of push it is:

- **Final:** clean everything, check, then push
- **Work in progress:** push to a branch that is not live
- **Show me first:** list the leftovers and change nothing

Removed files move to `_lab/` on your computer, so you can bring them back.

## What the guard stops

- **private files:** `.env` files (`.env.example` is fine), private keys, service account files
- **keys inside code:** the known formats of AWS, GitHub, Google, Stripe, Razorpay, OpenAI and Anthropic keys
- **private files you deleted, but that are still in commits you have not pushed**
- **leftovers:** anything inside `_lab/`, `lab/` or `.impeccable/`, `.DS_Store`, local databases, and old versions such as `agent_old.py`, `card-copy.css` or `hero-variant2.html`
- **filler:** a `FILLER` comment, a `<Filler>` component, or lorem ipsum

It watches `git push`, `gh repo create --push`, `npm run deploy`, and deploys with Kamal, Wrangler, Vercel (`--prod`), Netlify, Firebase, Railway and Fly.

**A file is there on purpose?** List it in a `.shipignore` file in the project, one name or pattern per line. The guard will skip it.

**Tip:** add these lines to your `CLAUDE.md`, so leftovers are easy to find later:

```
- Put every demo, variation and test page in _lab/. The real site never imports from it.
- Mark every filler text, image or number with a FILLER comment beside it.
```

## Limits

- It only sees pushes that Claude makes. A push you type in your own terminal is not checked.
- The guard goes by names and marks. A demo called `page2.html` will pass it; asking for a final clean-up is what finds those.
- It does not see pushes made another way, such as through a GitHub connector or inside a script file.
- Key search knows common formats only. It is not a full secret scanner.
- Removing a secret from the project does not remove it from Git history. Change that key.

## Privacy

The hook reads Git data on your computer. It sends nothing anywhere and changes nothing. It is about 100 lines of plain Python: [read it](hooks/ship-guard.py).

## Test

```bash
python3 -m unittest discover tests
```

## About

Made by [Mohammad Sarim](https://github.com/SARIM008), with Claude, after finishing Anthropic's *Introduction to agent skills* course. Ideas and fixes are welcome in Issues.

MIT licence.
