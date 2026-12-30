---
name: setup-kit
description: First-time setup of this genealogy kit - checks the install, asks about the family, and creates the first profiles. Use when people/ is empty, or the user asks to set up or start.
---
1. **Check the install.** Run `python scripts/coverage.py --all` and `python -c "import PIL, numpy"` (`python3` or `py` if `python` is missing). If the packages are missing, ask, then `python -m pip install -r requirements.txt`.
2. **Ask, in one message:**
   - who the tree starts from, and what they know of the parents and grandparents (names, dates, places)
   - the main surnames and towns, with other spellings
   - which record sites they can sign in to
   - which languages and handwriting they, or someone they know, can read
   - what they most want to find out
3. **Fill in `kit.config.json`:** `home_person` (the id), `keywords` (surnames and towns), and `people_read_scripts` if their answer changes it.
4. **Show the list of profiles you would create** from what they said. On their yes, copy `templates/person.md` for each. Record only what they told you, as given; put what is uncertain under Open questions. For living people, see P-8.
5. **Update `sources/directory.md`:** mark the sites they can use and add any for their regions. Check that each address opens before adding it.
6. **Log it** (L-2), run `python scripts/profile_lint.py`, and suggest one first research question.

If they have a GEDCOM file, offer to bring in the direct line first instead of the whole tree, and still show the list before creating anyone.
