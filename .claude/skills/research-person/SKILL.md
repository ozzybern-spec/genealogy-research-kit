---
name: research-person
description: Plan and carry out research on one ancestor, family or question, from the source plan through to a single report. Use when the user asks to research, find records for, or dig into someone.
---
1. **Start from what is known.** Read the profile, `python scripts/people_graph.py <id>`, their Open questions, and `python scripts/search_log.py find "<surname>"`. No profile yet: work from what the user said and create nothing (P-4).
2. **State the question** in one sentence: who, what fact, where, when. If the user gave only a name, ask what they want to know.
3. **Plan the whole search** in a new note from `templates/research-note.md`: the person, spouse, parents, siblings and children; each record type that could answer it; the sources from `sources/directory.md`. Show the plan in a few lines and carry on.
4. **Work every branch to the end** (S-1). Give each separate search to a `researcher`, two at most at a time. Add branches when a find opens one. Tick them off in the note.
5. **For each record found:** download the image into `intake/`, then follow `/intake-record` up to its approval step.
6. **Report once:** the answer and how firm it is; what each record adds, person by person, for the user to approve; new people to approve; what was searched and came back empty; what remains, including anything that needs a sign-in, an archive visit or a human reader.
