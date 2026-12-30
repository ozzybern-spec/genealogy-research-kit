"""UserPromptSubmit: put the intake checklist in front of Claude when a message is about records.

Rules get missed forty steps into a session, not because they are unknown but because they
are no longer in mind. The full list is given on the first such message and every 20th after;
in between, one line.
"""
import re, sys
from common import event, kit, load_state, on, save_state

EVERY = 20
CHECKLIST = """<intake-checklist>
For every record and person this turn touches (rule ids: CLAUDE.md):
1. Read the whole record: every line in overview, then every name, place, date, age, number, occupation and relationship at 8x or more. An index row or summary is a pointer, never a source. (R-1, N-1)
2. Read first, compare after. "Ambiguous" is a complete answer. (R-3)
3. Never create a person without the user's yes. Name them in chat and wait; meanwhile put them under ## Open questions. (P-4)
4. A record is evidence about everyone it names: write it up on each existing person's profile. A marriage image goes on both spouses. (P-6, E-4)
5. A conflict goes to ## Open questions. Never overwrite established data on weaker evidence. (P-5)
6. Narrative: plain third person, in time order, every fact footnoted, nothing invented. (N-1 to N-8)
7. Mark the queue row and log each changed profile in the same pass. (L-2, L-3)
</intake-checklist>"""
WORDS = (r"genealog\w*|ancest\w+|descend\w+|famil(?:y|ies) (?:tree|history)|profile|intake|scans?|transcri\w+|census|parish|"
         r"regist(?:er|ry)|archiv\w+|microfilm|metryk\w*|born|birth|baptism\w*|marriage|death|burial|cemetery|gravestone|obituar\w+|"
         r"naturali[sz]ation|passenger|manifest|surname|patronymic|maiden name|record|evidence|narrative|footnote|"
         r"(?:grand|great-)\w*(?:father|mother|parents)")


def main():
    d = event()
    mine = [re.escape(str(k)) for k in kit.config()["keywords"] if str(k).strip()]
    if not on("intake_checklist") or not re.search(r"\b(?:%s)\b" % "|".join([WORDS] + mine), str(d.get("prompt", "")), re.I):
        return
    sid = str(d.get("session_id", ""))
    n = 0
    try:
        seen = load_state("intake_checklist.json")
        n = seen.pop(sid, 0)
        seen[sid] = n + 1
        save_state("intake_checklist.json", dict(list(seen.items())[-50:]))
    except OSError:
        pass
    print(CHECKLIST if n % EVERY == 0 else
          "<intake-checklist>The intake checklist given earlier still applies. Re-read the matching gate in CLAUDE.md at each action.</intake-checklist>")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        sys.stderr.write("on_prompt hook failed: %r\n" % e)
        sys.exit(1)          # 1 never blocks the message; 2 would
