[← README](../README.md)

# Usage

To see it work before writing anything, `jobhunt demo` runs everything offline with made-up postings and a made-up candidate, in a folder of its own (`output/demo`).

## 1. Create your profile

```bash
jobhunt init
```

It copies `profile.template.yaml` to `profile.yaml`, which is git-ignored. Fill in every field marked `TODO`. The template explains each one. A few rules:

- **Write only what is true** and you can defend in an interview. Numbers only if you measured them.
- **Languages**: `level` is your real CEFR level; `certificate` only if you actually hold it
  (e.g. `Cambridge C1 Advanced (2022)`). Leave it empty otherwise.
- **Bilingual text**: any free-text field can be `"text"` or `{en: "...", es: "..."}`. Spanish
  letters never mix languages: untranslated sentences are left out (and reported).
- **Work authorization**: `personal.work_authorization: ["EU"]` means EU + EEA + Switzerland.
  Add `UK`, `US`… only if you really can work there without sponsorship.
- `jobhunt prepare` / `jobhunt run --prepare` **refuse to generate anything while any `TODO`
  remains**, so a half-filled template can never end up in front of a recruiter.

## 2. Discover offers and keep the company list healthy

```bash
# every board of companies.yaml
jobhunt discover

# just a few
jobhunt discover -c Stripe \
  -c Monzo

# is any of them gone or empty?
jobhunt check-boards
```

`check-boards` also counts the postings in Spain and in the EU of each board. Companies change
provider and most of them keep the name, so it looks for the boards that are gone or empty at the
other providers and gives you their new line.

`companies.yaml` lists the employers that are read on every run (ATS, board slug, sector). It holds **154 boards**, every one verified against the live APIs
(startups and scale-ups based in Madrid/Barcelona, fintech, quant/trading, consulting, AI).
On 29 December 2026 they had 17,870 postings, and the first run took a little under two minutes.

**Your own companies** go in `companies.mine.yaml`, next to it. Git ignores that file, so updating
the project never touches it:

```yaml
companies:
  - name: Acme
    ats: ashby
    slug: acme
    sector: fintech

# shared ones you do not want:
# their name or their slug
skip: [Stripe, datadog]
```

One of yours with the board of a shared one takes its place: with another sector, for example.
`jobhunt check-boards --file companies.mine.yaml` tells which ones work.

When a company leaves the list, its postings leave the shortlist that day; if its board fails,
after a week without seeing them. What you prepared or sent stays in `jobhunt status`; what you
never touched is forgotten three months after it left its board, so the file stops growing.

`companies.candidates.yaml` is the staging area for new employers of the shared list: put the
public board URL in `notes`, verify the entry against the live API and append only the ones that
work and have postings an EU citizen can take without a visa:

```bash
jobhunt check-boards \
  --file companies.candidates.yaml \
  --promote companies.yaml

# stricter
jobhunt check-boards \
  --file companies.candidates.yaml \
  --min-eu-jobs 3
```

Investment banks and MBB consultancies recruit through Workday/Oracle/in-house portals with
no public API (Madrid off-cycle programmes at Citi, BofA, Barclays, Goldman, Nomura, Alantra,
Arcano…). Track those offers manually (paste the description into a file):

```bash
jobhunt add \
  --company "Example Bank" \
  --title "IBD Off-Cycle 2027" \
  --url "https://example.com/123" \
  --sector investment_banking \
  --location "Madrid, Spain" \
  --workplace onsite \
  --description-file desc.txt
```

## 3. Score

```bash
# the new ones, and why
jobhunt score

# filters
jobhunt score --no-visa \
  --location Madrid
jobhunt score --remote-only \
  --location "Remote - EU" \
  --limit 10

# all of them again
jobhunt score --rescore

# how each place was understood
jobhunt locations
```

Scores are stored in the tracker together with a fingerprint of `profile.yaml` and of the
scoring rules: when either changes, the next `score`/`run`/bot search re-scores every job.
This also covers a database created by an older version (no fingerprint stored yet): its old
scores are recomputed once, automatically — no `--rescore` needed.

| Component | How it is judged |
| --- | --- |
| `role`<br>20 points | Your `preferences.roles` in the title (1.0) or only in the description (0.4). Matching is by word root, so "Software Engineering Intern" matches `software engineer` and "Data Science" matches `data scientist` |
| `contract`<br>20 points | Internship detected from the ATS field or title (intern, off-cycle, summer analyst, prácticas, beca, werkstudent, stage…) |
| `location`<br>20 points | Location level, see below |
| `skills`<br>15 points | Your skills/tags found in the posting (5 matches = full marks) |
| `sector`<br>10 points | Company sector (from `companies.yaml`) is in your `preferences.sectors` |
| `dates`<br>10 points | "Summer 2027", "2027 Summer", "June to August 2027", "off-cycle 2027", "Start ASAP" (EN/ES/FR/DE)… matched against your availability windows. The day it ends, the deadline, your graduation and the history of the company are other dates, and do not count |
| `remote`<br>5 points | Remote jobs fit everything; on-site jobs only fit availability windows without `remote_only` |

**Location levels.** `preferences.locations` has three lists (`preferred`, `acceptable`,
`avoid`). Entries can be cities (`Madrid`), countries (`Spain`, `España`), regions (`EU`,
`Europe`, `EMEA`), `Remote`, or a remote/hybrid place (`Remote - Spain`, `Remote - EU`,
`Hybrid - Madrid`). Job locations such as `Madrid; Remote - EU`, `Spain/España`,
`New York, NY | Barcelona, Spain` or `Madrid, London` are split, and **a job is ranked by the
best place it offers**. The priority is strong — a perfect Amsterdam offer cannot beat a
decent Madrid one:

Not everything that a board writes there is a way in:

- `Hybrid`, `In-Office` or `N/A` is not a place, so `Hybrid; Austin, TX` is Austin.
- `Remote` next to other places is remote from there: `Remote; New York, NY` needs a visa.
- If the title names the city, that is the one: `Intern - London`, published in four offices, is London.
- A town that is not in the [list of places](../src/jobhunt/gazetteer.py) needs a visa if everything around it does.

The first number is the location component; the second one multiplies the final score.

| Level | What it is, with the default profile |
| --- | --- |
| 1. `home` | Your `preferred` city: Madrid, Hybrid - Madrid<br>1.0 · × 1.00 |
| 2. `country` | Rest of its country, on site: Barcelona, Valencia<br>0.8 · × 0.92 |
| 3. `remote` | Remote from there or the EU: Remote - Spain, Remote - EU<br>0.65 · × 0.88 |
| 4. `abroad` | EU/EEA/CH on site, no visa: Amsterdam, Paris, Zurich<br>0.45 · × 0.80 |
| 5. `other` | Anywhere else you may work: places added to `work_authorization`<br>0.2 · × 0.55 |
| unknown | No usable location<br>0.4 · × 0.80 |
| avoided | Anything in `avoid`<br>0.1 · × 0.50 |
| **visa** | Every listed place needs a permit you lack (London, New York, Remote - US…)<br>0.0 · **capped at 30** |

A posting that lists **more than 5 places** is not "Madrid" just because Madrid is one of
them: it is demoted to the next level and the explanation says so.

**Hard requirements.** Some things are not a matter of degree. An offer that fails any of
these can never score above **40**, so it never reaches the shortlist, and the explanation
says why (`max 40: …`):

- **Availability.** On-site (or unspecified-workplace) work that starts while you can only
  work remotely — i.e. only inside an availability window with `remote_only: true`, like the
  academic year — is capped. The same internship in summer 2027, or remote, is not.
- **Contract.** If your profile wants an `internship`: full-time, part-time and contract
  roles, "new grad"/"graduate"/"junior" titles, postings asking 2+ years of experience, and
  postings with no sign of an internship at all are capped.
- **Language.** If the posting *requires* a language your profile does not cover at B2 or
  better ("Italian Fluent", "Portuguese speaking", "fluent in German and English", "dominio
  del italiano"…, or "French Market" in the title), it is capped. Of "French, Spanish or German"
  one is enough. "… is a plus", "nice to have", "no French required" and "se valora" are not
  requirements, and "fluent in German (French is a plus)" asks only for German. A posting that is
  all written in a language you do not speak is capped too. A profile language still marked `TODO`
  is not held against the offer.

Titles containing an excluded keyword (`senior`, `staff`, `lead`…) or a past season
("Summer 2026") are capped at 15. Weights live in `profile.yaml → scoring.weights`.
Duplicates (same company + normalized title + city) are dropped. If one is taken down and posted
again, the tracker keeps its place and its state, with the new link.

> If your `profile.yaml` was created from an older template it still has `location: 5` in
> `scoring.weights`; raise it to `20` (or delete the `weights` block to use the defaults).
> The level multiplier and the caps apply either way.

Two explanations, as it writes them:

> **91** · internship ✓ · role 'strategy' ✓ · fintech ✓ · junio 2027 fits 'Summer / off-cycle internship 2027' · on-site OK · skills: SQL, Excel · Madrid, Spain (preferred)

> **40** · max 40: on-site but starts in 'Remote internship during the academic year' (remote only until 2027-05-31) · internship ✓ · role 'software engineer' ✓ · ai_tech ✓ · february 2027 fits 'Remote internship…' · Madrid, Spain (preferred)

## 4. Prepare material (and review it!)

```bash
# these two
jobhunt prepare 12 15

# the five best of the new ones
jobhunt prepare --top 5

# in Spanish
jobhunt prepare 12 --lang es
```

Each job gets a folder like `output/0012-company-role/`:

- `cv_en.pdf`: one-page CV, with your relevant bullets first within each role, the most relevant projects, job keywords in **bold** and matching skills listed first. If it does not fit, the bullets that matter least for that job stay out and `warnings.txt` lists them; no job of yours ever disappears. `preferences.cv_pages: 2` gives it two pages
- `cover_letter_en.txt`: 150–200 words built from your degree, your latest experience (or another one that says clearly more to that job), the best-matching project, skills, languages, sector motivation and availability window
- `linkedin_note_en.txt`: ≤ 300-character connection note with a `[Name]` placeholder for you to fill in
- `job.md`: the posting, its score, the link to apply **manually**, and a pre-send checklist
- `warnings.txt`: what the CV leaves out, lines of your profile that do not read well after an "I", missing translations, length issues, rejected LLM edits… (only if any)

### Optional LLM polishing

```bash
pip install -e ".[llm]"
export ANTHROPIC_API_KEY=...
jobhunt prepare 12 --llm anthropic
```

The model is `claude-opus-5-5`; `JOBHUNT_LLM_MODEL` picks another one.

The LLM only *rephrases* the template output. Its result is discarded (and you are told why)
if it adds a number, name or URL that is not in your profile or the posting, breaks the
150–200 word / 300 character limits, or the call fails. The default `--llm none` mode is
complete on its own.

## 5. The daily routine: `jobhunt run`

```bash
# find, score, show what is new
jobhunt run

# and draft the best ones
jobhunt run --prepare

# and keep the list in a file
jobhunt run --export shortlist.md

# and send it to your Telegram
jobhunt run --prepare \
  --notify telegram
```

`run` shows only offers **first seen since the previous run**, with score ≥
`scoring.min_score_to_prepare`, that pass `preferences.locations.run_filter` (by default: no
offers that need a visa you lack; tiers preferred/acceptable/other). Jobs that were already in
the tracker before your first `run` are never reported. The shortlist markdown has company,
title, location, score, reason, link and a description excerpt.

An offer you had already seen comes back once if it did not pass and now it does: because the
company edited the posting, or because your profile or the scoring rules changed. The ones that
a board takes down stop being offered; if you had done something with them they stay, with the
day they were missed. A board that comes back empty, or that does not answer, changes nothing.

Add `--report output/report.html` to get the [page to go through them](#6-go-through-them-jobhunt-report) too.

With `--prepare`, nothing is generated if `profile.yaml` still has `TODO` fields: you get a
warning and the rest of the run (listing, export, notifications) still happens.

## 6. Go through them: `jobhunt report`

```bash
# in your browser
jobhunt report --open

# only the ones worth preparing
jobhunt report --min-score 65

# with the discarded ones too,
# in another file
jobhunt report shortlist.html --all
```

One HTML page with every posting: search, filter by state or by score, and open one to see how its
score adds up criterion by criterion, copy the letter and the LinkedIn note, open the CV, tick off
what to check before sending and copy the next command.

It is a file on your disk. It loads nothing from the internet, and what you tick is remembered only
by your browser. It has your letters in it, so keep it to yourself: `output/` is git-ignored.

Scores are worked out again for today, so an offer whose dates have gone by can show less than in
`jobhunt status`. By default it takes the best 200 (`--limit`), and every one you have started.

## 7. Track your pipeline

```bash
# how many are in each state
jobhunt status

# one of them, with its history
jobhunt status 12

# once you have applied
jobhunt status 12 applied \
  --note "via careers site"

# who is due a follow-up
jobhunt followups

# once you have sent it
jobhunt status 12 follow-up

# for Excel or Google Sheets
jobhunt export output/jobs.csv
```

A follow-up is due 7 days after you apply, and again 7 days after each one you send. The other states are `interview`, `rejected` and `discarded`; in Spanish, `aplicado`, `entrevista`, `rechazado` and `descartado` work too.

Global options (or env vars): `--profile` (`JOBHUNT_PROFILE`), `--db` (`JOBHUNT_DB`),
`--companies` (`JOBHUNT_COMPANIES`), `--out` (`JOBHUNT_OUTPUT`).
