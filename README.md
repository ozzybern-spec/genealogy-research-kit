# Genealogy research kit

A family history research system that runs in [Claude Code](https://code.claude.com/docs/en/overview). You bring the questions and make the decisions. Claude searches, reads records, writes profiles and keeps the paperwork, under rules that are checked automatically.

It works from a phone, a browser or a computer. Everything it makes is plain Markdown and images in your own private GitHub repository, so each session picks up where the last one ended.

**Contents:** [What it does](#what-it-does) · [Set up](#set-up) · [Everyday use](#everyday-use) · [How it works](#how-it-works) · [Make it yours](#make-it-yours) · [Problems](#problems) · [Limits](#limits)

## What it does

AI research tends to fail in the same ways: a source cited but never read, a relative invented from a similar name, a note overwritten. Written rules alone don't prevent that, so this kit checks the ones that matter most:

- **Nothing is cited as read until it has been read.** Every line of a scan is logged, and every name, date and number is read again at 8x or more. Until then, Claude is stopped from citing it.
- **Adding a person needs your yes.** Claude is made to ask first.
- **Notes are not overwritten,** and every change to a profile is logged.
- **Profiles are checked as they are written** for missing footnotes, impossible dates, hedging and one-sided family links.

## Set up

You need a [GitHub](https://github.com) account and a paid Claude plan that includes Claude Code.

### 1. Make your own private copy

Your copy will hold your family's details, so it must be **private**. Don't put research in this public repository or in a public fork.

- **If you see a green "Use this template" button above:** press it, choose **Create a new repository**, and select **Private**.
- **If you don't:** open [GitHub's importer](https://github.com/new/import), paste `https://github.com/ozzybern-spec/genealogy-research-kit`, name your copy, and select **Private**.

### 2. Open it in Claude Code

**Phone or browser**

1. Go to [claude.ai/code](https://claude.ai/code), or the Code tab in the Claude app, and connect GitHub when asked.
2. [Install the Claude GitHub App](https://github.com/apps/claude/installations/new) and give it access to your new repository. Private repositories don't appear without it.
3. **Let sessions reach record sites.** By default a cloud session can reach only GitHub and software package sites. At [claude.ai/code](https://claude.ai/code), open the environment selector under the message box, edit your environment, and under **Network access** either:
   - keep **Limited** and list the sites you use under **Allowed domains**, one per line, such as `*.familysearch.org`, leaving **Allow package managers** ticked; or
   - choose **Full**, which allows any site.
4. Start a new session and select your repository.

**Computer**

1. Install [Claude Code](https://code.claude.com/docs/en/quickstart), [Python 3.9 or newer](https://www.python.org/downloads/) and, on Windows, [Git for Windows](https://git-scm.com/download/win).
2. Clone your repository and open a terminal in its folder.
3. Run `python -m pip install -r requirements.txt` (`python3` on a Mac or Linux).
4. Run `claude`, and accept the prompt to trust the folder. The checks don't run until you do.

### 3. Tell it about your family

Type:

```
/setup-kit
```

Claude checks the installation, then asks who the tree starts from, what you know about the parents and grandparents, your surnames and towns, which record sites you can use, and which languages you can read. It shows you the profiles it would create and waits for your yes.

### 4. Save

Say:

> Commit, push and merge this into main.

**Do this at the end of every cloud session.** New sessions start from `main`, so work left on another branch is not seen.

## Everyday use

| Say | What happens |
|---|---|
| `/research-person Anna Example: who were her parents?` | Claude plans the search, works through it, and gives one report with items for you to approve |
| `/intake-record`, with a scan attached | Claude reads it in full, shows what it would change on each person's profile, and writes up what you approve |
| "What should I research next?" | Lists the family links that most need a record |
| "Who is Anna Example related to?" | Shows parents, siblings, spouses and children |
| "Check my profiles" | Runs every checker |
| "What have we already searched for the Examples?" | Looks through the search log |

**A typical session**

1. Ask a question about one person.
2. Claude searches and reports. An index entry counts as a pointer, so it asks for the record image.
3. If the site needs a sign-in, download the original image yourself and attach it. Attach the file, not a screenshot.
4. Claude reads it and asks you to approve each change and each new person.
5. Say "Commit, push and merge this into main."

**Keep your own copies of downloaded scans.** The `intake/` folder is not saved to GitHub. Profiles, notes, readings and cropped evidence images are.

## How it works

### Folders

| Folder | Holds |
|---|---|
| `people/` | one profile per person |
| `research/` | research notes, by date |
| `evidence/` | cropped record images shown on profiles |
| `readings/` | the line-by-line record of what was read in each scan |
| `log/` | daily changes, to-do lists, and searches that found nothing |
| `sources/directory.md` | where to search |
| `intake/` | downloaded scans, kept only on that machine or session |
| `templates/` | blank forms, and [a finished example profile](templates/example-person.md) |

### From scan to profile

1. **Overview.** Every line of the record is cut out and logged, so none can be skipped unnoticed.
2. **Close reading.** Each name, place, date and number is read again at 8x or more, before Claude looks at what your tree says.
3. **Check.** The entry is compared with its neighbours in the register, where a misread date often shows.
4. **Your approval,** one item per person.
5. **Write-up** on everyone the record names, with a footnote and a cropped image.

### Automatic checks

| Check | Runs when | Does |
|---|---|---|
| `session_start` | a session opens | checks the setup; after a long conversation is shortened, points Claude back to the saved files |
| `on_prompt` | you mention records | reminds Claude of the intake rules |
| `before_write` | before a change | **blocks** citing unread scans and overwriting notes; asks you about new people |
| `after_write` | a profile changes | reports broken rules and impossible dates |
| `after_shell` | a command runs | reminds Claude to keep output short, which saves usage |
| `on_stop` | Claude finishes | files finished to-do lists, points out readings not yet on a profile, keeps ordered research going |

### Helpers

Claude hands work to three agents: `scan-reader` reads one scan at a time, `researcher` searches databases, and `maintenance` runs checkers on a cheaper model. Decisions about identity, and all writing, stay in your conversation.

## Make it yours

- **`CLAUDE.md`** is the rulebook. Change any rule by editing it, or by asking Claude to.
- **`sources/directory.md`** is a starter list. Add the archives for your regions.
- **`kit.config.json`** holds your settings:

| Setting | Meaning |
|---|---|
| `home_person` | the profile your tree starts from |
| `keywords` | your surnames and towns, which switch the intake reminder on |
| `intake_dir` | where your browser saves scans, if not `intake/` |
| `people_read_scripts` | handwriting left to a human reader; Cyrillic by default |
| `hooks` | `true` or `false` for each optional check |

The checks on unread scans, overwriting and new people have no switch. To remove them, delete the `PreToolUse` part of `.claude/settings.json`.

## Problems

| Problem | Fix |
|---|---|
| My repository isn't in the list | Give the [Claude GitHub App](https://github.com/apps/claude/installations/new) access to it |
| Claude can't open a record site | Allow the site under **Network access** (step 2), then start a new session. Some sites refuse automated visits: download the image and attach it |
| "Python 3.9 or newer was not found" | Install Python, then start a new session |
| The scan tools need two packages | Say "Install the requirements" |
| Last session's work is missing | It is on another branch. Ask Claude to find it and merge it into `main` |
| "BLOCKED (R-1)" | Working as intended: the scan hasn't been read in full yet |
| The checks don't seem to run | On a computer, accept the trust prompt. On Windows, install Git for Windows |

To test the kit itself, run `python tests/test_kit.py`.

## Limits

- **AI misreads old handwriting.** Reading at 8x catches much of it, not all. Check anything important against the image.
- **Checks catch slips, not every possible mistake.** They can't tell whether a conclusion is right.
- **Reading a page in full uses a lot of your Claude usage.** Use an index to choose which page is worth it.
- **Respect the sites you use.** Follow their terms, and don't bulk download where it isn't allowed.
- **Protect living people.** Keep your repository private, and record only what you need.
- **The checks are scripts that run on your machine.** Read `scripts/hooks/` before trusting this or any copy of it.

## Licence

[MIT](LICENSE): anyone may use, change and share this kit. Your own research stays yours.
