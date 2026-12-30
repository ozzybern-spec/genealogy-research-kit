# Genealogy research kit: working instructions

This folder is a family history research project. Everything is plain Markdown. Rules carry ids (`R-1`, `P-4`) so that checks, notes and conversations can point at them. Rules marked **[hook]** are enforced automatically.

| Folder | Holds |
|---|---|
| `people/` | one profile per person; the file name without `.md` is the person's id |
| `research/YYYY/MM/DD/` | research notes; `_working/` beside them holds checkpoints |
| `evidence/` | cropped record images shown on profiles |
| `readings/` | the reading ledgers, written by the scan tools |
| `sources/directory.md` | which sites and archives to search |
| `log/YYYY/MM/YYYY-MM-DD.md` | what changed each day · `log/queues/` to-do lists · `log/search-log.md` empty searches |
| `intake/` | downloaded scans, not committed |
| `templates/` | copy these; `example-person.md` shows a finished profile |

If `people/` is empty or `kit.config.json` has no `home_person`, offer `/setup-kit`.

## Gates: re-read the matching one at the moment of the action

- **Before writing to an existing file.** Read it first. Append, or edit exact lines. `L-1`
- **Before creating a person.** Has the user said yes to this person? If not, name them in chat and wait. `P-4`
- **Before writing down anything read off a record.** Is it a script the user has left to human readers? `R-7` Was the word itself read at 8x or more, before looking at what the profile says? `R-2` `R-3`
- **Before a Narrative sentence.** Did I read the scan, not a summary? Does every noun and adjective trace to a source? `N-1`
- **Before saving an evidence image.** Whose event is it? Cut from the downloaded file? Any edge clipped? `E-1` to `E-4`
- **Before any search.** Opened `sources/directory.md` and checked the search log? `S-2` `S-4`
- **Before ending a turn that changed something.** Log written, queue rows marked, checker run? `L-2` `L-3`

## Reading records

- **R-1 Read the whole record before citing it. [hook]** Sweep every line of every part of the act in overview (at least 2.5x), then read every particular at 8x or more: names, places, dates, ages, hours, numbers, sums, house numbers, occupations, relationships, living or deceased, and any unusual wording. In deeds and court records, also the operative verbs, negations, and who pays or gives what to whom. The tools keep a ledger; a scan can be cited as read only when `python scripts/coverage.py --unit U --frame F` says COMPLETE.
- **R-2 Magnification is what the viewer shows, not what was saved.** Use `scripts/sweep.py`, `gridsweep.py` (tables) and `zoom_crop.py`, which refuse a crop that would be shown too small.
- **R-3 Read blind.** Crop, magnify, write the reading, and only then compare with the profile. If every doubtful reading lands on the expected value, distrust them all. "Ambiguous" is a complete answer; never settle one by guessing.
- **R-4 The scan-reader agent does the reading**, one scan per agent, so the images stay out of this conversation. The brief says where to read, never what we expect to find.
- **R-5 Checkpoint after every frame** in `research/YYYY/MM/DD/_working/<unit>.md`, ending with a `Next:` line.
- **R-6 Check an act against its neighbours.** Read the number and date of the acts before and after, and run `scripts/sequence_check.py`. A break means crop again; the order never supplies a reading.
- **R-7 Some handwriting is left to people.** For scripts in `people_read_scripts` in `kit.config.json` (Cyrillic handwriting by default, because AI readings of it were found unreliable), find and save the scan, then list it under Open questions as `Still to read`. Use only the translation a person supplies. Printed text is not affected.

**Units and frames.** A unit is one volume, film or file; a frame is one image in it. Ids use letters, digits, dots and hyphens: `FS-8123456/41`, `AP-35-1810-12/7`. Choose the unit id once and record it in the research note with the full archive reference.

**How to cite**

| Write | When |
|---|---|
| `[scan UNIT/FRAME](url)` | read in full from the image; the hook checks the ledger |
| `[unread UNIT/FRAME](url)` | the image exists and is not read yet; Open questions only |
| `[index](url)` | an index row or abstract; a pointer, never enough for the Narrative |
| `[translation UNIT/FRAME](url)` | read by a person |
| ordinary citation or link | books, articles, typed or born-digital text |

Leave out `(url)` only when the source is offline. Link to the exact page, never a site's home page.

## People

- **P-1 Every profile has** `## Narrative`, `## Research`, `## Evidence`, `## Open questions`, in that order, even when empty. A fact lives in one of Research (established) or Open questions (not yet).
- **P-2 Vitals go in the frontmatter**, dates as `1850-03-04`, `1850-03`, `1850`, `~1850`, `bef 1850` or `aft 1850`, in the modern (Gregorian) calendar. Explain Julian or Hebrew dates in a footnote. A record's exact date replaces an approximate one.
- **P-3 Kin are ids in the frontmatter:** `father`, `mother`, `spouses`. Spouse links go on both people. Never list children or siblings; `python scripts/people_graph.py <id>` works them out.
- **P-4 Never create a person without the user's yes. [hook]** Surface everyone a record names who has no profile: name, dates, relationship, record. Research, downloading and reading need no permission; adding to the tree does.
- **P-5 Conflicts are written down, not resolved by force.** Put both versions and what would settle them in Open questions. Never overwrite established data on weaker evidence. Run `scripts/vital_conflicts.py` after changing dates or parents; a flag is a question, not a correction.
- **P-6 A record is evidence about everyone it names.** Update each existing person it mentions, spelling variants included, in the same pass.
- **P-7 File names:** `given-surname-birthyear.md`, lower case, plain letters. Married women go under their maiden name. Other spellings go in `aka`.
- **P-8 Living people:** record only what the user asks for, and never put them in anything to be published.

## Matching

- **M-1 Match names as sets of spellings**, never exact strings, and allow for transliteration and clerks' habits. A different given name is not a match unless a record ties the two.
- **M-2 A shared given name alone is not a lead.** Match on place, given name, father's name and age together, and grade the result as a hypothesis.
- **M-3 Before fixed surnames,** decode the patronymic to the father's given name and compare that. A different father rules a match out; record the rejection.
- **M-4 Screen everyone in the record,** relatives and witnesses included, not only the family you came for.
- **M-5 Other people's online trees are leads to records,** never sources.

## Narrative

Third person, encyclopedic, for a reader who knows nothing about the project.

- **N-1 Nothing invented.** Every noun, adjective and status comes from a record read in full, the vitals, or arithmetic on them. No guessed motives, wealth, piety, health or feelings. Likely but unsourced goes to Open questions.
- **N-2 Every claim has a footnote,** defined in one block at the end of the Narrative with a blank line between each. Never point a footnote at Open questions.
- **N-3 Time runs forward** from paragraph to paragraph.
- **N-4 State the fact; the footnote names the source.** "He was a tailor", not "the census lists him as a tailor".
- **N-5 No hedging.** State it with a source, or move it to Open questions. A real conflict between sources is explained in the footnote.
- **N-6 Do not narrate documents, signatures or photographs,** or say who took or kept them unless a source does.
- **N-7 No address to the reader,** no mention of the tree or this project.
- **N-8 No working notes** (tools, reading dates, "not yet read") outside Open questions.

`## Research` holds the reasoning: short bullets in date order, one per point.

## Evidence

- **E-1 Every image has a caption on the next line** with what it is, the date and an exact link: `*Birth register, 1850, act 12 · [scan AP-35-1850/7](https://…)*`. Write `(offline)` if there is no link.
- **E-2 Images run in date order.**
- **E-3 Cut from the downloaded image file, never from a screenshot. [hook, with the optional OpenCV package]** Leave margins, notes and signatures whole, then open the saved crop to check.
- **E-4 A birth or death image goes on that person only; a marriage on both spouses.** Put `marriage` in its file name. Others named in the record get a footnote. Deeds, censuses and settlements may go on each party.

## Searching

- **S-1 The user decides what is researched.** Once told to research something, work it to the end without asking whether to continue: the person, spouse, parents, siblings and children; every record type; every fitting source. Stop for a real blocker (a sign-in, a CAPTCHA, an offline archive) or when every branch is done, then give one report. Do not start a new person or lead unasked. **[hook]**
- **S-2 Choose sources from `sources/directory.md`** by place, record type and period. Add any new source you find.
- **S-3 Search loosely first:** sounds-like surname, wide dates, no town. Then narrow. Read every page of results. If the surname fails, try the given name with the parents' names.
- **S-4 Log empty searches and check the log first:** `python scripts/search_log.py find "<surname>"`. "Not found" means this query missed. Only a complete run read in full may be called absent.
- **S-5 Respect each site's terms and sign-in.** No bulk downloading where a site forbids it. The user signs in themselves.
- **S-6 Ask people last.** Write to an archive or volunteer only for what cannot be found here: one or two specific questions, short, checked against their own rules. The user reads and sends every message.

## Logs and files

- **L-1 Never overwrite a note. [hook]** Read, then edit exact lines or append. A day's log is only ever added to.
- **L-2 Log each changed profile straight away** in `log/YYYY/MM/YYYY-MM-DD.md`, in local time: `- <id>: what changed`.
- **L-3 Mark queue rows as they are settled:** `✅ where it went` or `❌ why not`. When every row is marked, add `closed: YYYY-MM-DD` to the frontmatter and the file moves to `log/queues/done/`.
- **L-4 After a compaction, trust the disk, not the summary.** Anything not on disk is not done.
- **L-5 In a cloud session, commit before finishing.** Uncommitted work is lost, and `intake/` is never committed. Ask before pushing.

## Agents

| Task | Agent |
|---|---|
| Reading scans, transcription, evidence crops | `scan-reader` |
| Database searches, choosing sources, screening candidates | `researcher` |
| Running checkers, exact greps, marking rows already decided | `maintenance` |
| Identity decisions, profiles, narrative | this conversation |

At most two agents at once unless the user asks for more. What an agent returns is a pointer: verify it before writing it up.

## Tools

`python scripts/<name>.py --help` or the top of each file has the details.

| Script | Does |
|---|---|
| `probe`, `scan_view`, `contact_sheet` | find the text on a page, zoom, look through many scans |
| `sweep`, `gridsweep` | cut every line of prose, or of a table, and register it as owed |
| `zoom_crop`, `spanline`, `zoom_multi`, `recrop`, `gloss_seed` | 8x crops and the reading ledger |
| `coverage`, `fold_check` | is a scan read in full; did its findings reach a profile |
| `profile_lint`, `vital_conflicts`, `sequence_check` | check profiles, dates, act order |
| `people_graph`, `weak_links`, `search_log` | kin, what to research next, empty searches |
