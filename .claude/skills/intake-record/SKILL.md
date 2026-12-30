---
name: intake-record
description: Take one record from scan to profiles - read it in full, compare, get the user's approval, then write it up on everyone it names. Use when the user brings a scan, record, clipping or translation.
---
1. **Identify it.** Archive, collection, volume, act and page. Give it a unit id and frame. The image must be a file in `intake/`: copy an attached file there. A screenshot is not enough (E-3); if the image looks reduced, ask for the original.
2. **Read it.** Brief a `scan-reader` with the file, unit, frame, act, where on the page, and the `_working/` path. Do not tell it what you expect (R-3, R-4). Ask for evidence crops. For typed text or a person's translation, read it yourself.
3. **List everyone named,** with role, age and relationships. Find each one: `python scripts/people_graph.py --find "<name>"`, then a search of `people/` for spelling variants (M-1 to M-4).
4. **Compare** the reading with the profiles. New facts, better dates, conflicts.
5. **Ask for approval,** one item per person: what would change on each existing profile, and each new person to create. Wait.
6. **Write up what was approved,** each person in one pass: Evidence image and caption, Research bullet, then the Narrative with its footnote, then the frontmatter. A marriage image goes on both spouses. What was declined goes under Open questions.
7. **Finish:** `python scripts/profile_lint.py <ids>`, `python scripts/vital_conflicts.py --profile <ids>`, queue rows marked, log written (L-2, L-3).
8. **Report** what changed, conflicts, and who is still missing.
