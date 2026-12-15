[← README](../README.md)

# Limitations and ethics

## Limitations and next steps

- Location parsing uses a built-in list of cities, countries and regions; an unknown city is
  ranked `unknown` (not `visa`). Run `jobhunt locations` to see how your real data is
  classified and report/extend anything misread.
- Visa logic is country-level: it cannot know about special programmes or sponsorship offered
  in a posting. Read the posting before discarding something you really want.
- Heuristics (internship detection, date parsing, language detection) are keyword-based and
  will miss unusual phrasings. The score is a triage aid, not a verdict: read the postings.
- Skill names are printed as written in your profile (they are not translated).

## Ethics

This tool exists to save you time on the boring parts, not to mass-apply. Recruiters can tell
when applications are spammed, and many platforms (including LinkedIn) prohibit automation.
Apply selectively, tailor what the copilot drafts, and only send things that are true.
