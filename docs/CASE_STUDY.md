[← README](../README.md) &nbsp;·&nbsp; [En español](CASE_STUDY.es.md)

# What a posting says and what it means

A search for words finds *Madrid*, *remote* and *French* in a job posting. It does not know whether Madrid is the place or one of seven, whether *remote* is remote from here, or whether French is required or a plus. The score depends on knowing it, so these are the things the rules had to learn.

The examples are for the [candidate of the demo](../profile.example.yaml): lives in Madrid, can work anywhere in the EU, speaks Spanish and English. A [test](../tests/test_case_study.py) reads this page and tries its examples.

## 1. A place is more than its name

| It says | What it is |
|---|---|
| `Remote - EU` | **Possible.** From home |
| `US-Remote` | **Needs a visa.** Remote, but not from here |
| `San Francisco, CA` | **Needs a visa.** CA is California |
| `Toronto, ON, CA` | **Needs a visa.** And here CA is Canada |
| `Tres Cantos` | **Possible.** It is in Spain, though it does not say so |
| `Lisbon or Madrid` | **Madrid.** One of two is a real choice |
| `London, Madrid, Montreal, Bangalore, Singapore, Hong Kong, Warsaw` | **Possible,** but not Madrid: seven places are none in particular |
| `Hybrid; Austin, TX` | **Needs a visa.** *Hybrid* is how the work is done, not where |
| `Remote; New York, NY; Seattle, WA` | **Needs a visa.** Remote, from the United States |

## 2. A language is required, or it is not

| It says | Required |
|---|---|
| `Sales Intern, French Market (6 months)` | **French,** and nobody wrote *fluent* |
| `We are the leader in the German market` | **Nothing.** In the title a market is the job; here it is where the company sells |
| `Bilingual French/German` | **French, German** |
| `Fluent in French, Spanish, or German` | **French or Spanish or German.** One is enough, and this candidate speaks Spanish |
| `French is mandatory at a fluent level` | **French** |
| `You are fluent in English (no French required)` | **English** |
| `Fluent in English and Danish, other languages are a plus` | **English, Danish** |
| `Native speakers of French are preferred. German a bonus.` | **Nothing** |
| `Se valora el francés` | **Nothing** |
| `We are a cloud native company based in the French Quarter of the story` | **Nothing,** though it has *native* and *French* in it |

## 3. A job title has relatives

Looking for *software engineer*:

| The title | Is it one? |
|---|---|
| `Software Engineering Intern` | **Yes** |
| `Hardware Engineer Intern` | **No** |
| `Engine Room Technician` | **No,** and it starts with the same letters |

## 4. A posting has many dates, and one is the job's

| It says | When the job is |
|---|---|
| `Summer Analyst Program 2027` | **June to September 2027** |
| `2026 Summer Internship` | **June to September 2026.** It is over, so it goes out |
| `It starts in January or July 2027` | **January 2027 or July 2027** |
| `Starting January 2027, six months (until June 2027)` | **January 2027.** The other one is when it ends |
| `Applications close on 31 January 2027` | **It does not say.** That is the deadline |
| `You will graduate in June 2028` | **It does not say.** Those are the studies |
| `Founded in June 2015, we have offices in five cities` | **It does not say** |
| `You will make an immediate impact` | **It does not say.** Nobody starts at once |

What a date is about is decided by the closest word: *start*, *internship* and *programme* on one side; *deadline*, *graduate* and *founded* on the other.

Until December 2026 any date would do, and nobody noticed, because what it did was hide offers. An internship in Madrid scored **89.** With one more sentence, `Applications close on 31 January 2027`, it scored 40: the deadline was taken for the start, and in January this candidate can only work from home. *An immediate impact* did the same. No posting gave it away. It came out by reading the rules again with invented sentences, because an offer that does not appear is not missed.

## 5. Some facts are not worth points

They decide. The candidate is studying until the end of May and until then can only work from home. This is one real internship in Madrid that starts in February:

| The same internship | Score |
|---|---|
| Remote | **85** |
| On site | **40,** the most it can get |

On site it is not a worse option: it is no option. Taking points off would leave it near the top of the list, so what it gets is a ceiling, and the reason in writing. A language you do not speak and the wrong kind of contract work the same way.

## 6. What twelve real postings changed

The first rules, of 7 October 2026, were tried on made-up postings, and those say what you expect them to say. The next day they met real ones, from the public boards. Most of this page comes from there: the long lists of places, the languages, the relatives of a title and the ceiling. Twelve of those postings are now [part of the tests](../tests/test_scoring_real.py).

They also showed that the place weighed too little. For one and the same internship, Madrid was worth about 5 % more than Amsterdam. Now it is this:

| The same internship in | Score |
|---|---|
| Madrid | **100** |
| Barcelona | **88** |
| Remote from Spain | **82** |
| Amsterdam | **71** |

And that it was slow: scoring 13,000 postings took about twenty minutes, because it took the accents off the same words again and again. Now it remembers them.

Writing this page found one more. Hong Kong goes in the list of countries, and next to a list of cities it was taken for the country they were all in: a posting with Madrid among seven places was read as one in Asia. It has its test now.

## 7. What twelve thousand real postings changed

Twelve postings are few. On 29 December 2026 the rules read everything that 95 companies had on their boards that day, **12,539 postings,** and every answer that looked odd was compared with its posting.

Of the 25 that the candidate of the demo would have read first, **6 needed a visa,** and the score did not know:

| What the board says | What was read | Where it is |
|---|---|---|
| `In-Office` and `Austin, TX` | A place called In-Office | Austin |
| `São Paulo, Brazil` and `Remote` | Remote from anywhere | Remote from Brazil |
| `Intern - London`, and four offices with Warsaw among them | Warsaw, in the EU | London |

In the whole pile there were 889 like those. Another 541 asked for a language that this candidate does not speak and it had gone unnoticed, most of them because the posting itself is written in it. And three internships that end in June or in September were taken for ones that start then.

It works in the other direction too: 22 postings no longer say that they need a language which is only a plus, or one of several. In all, 408 scores moved and 12,131 are the same as before.

Reading them all took more than a minute and a half, and now it takes 26 seconds: most words are not in a posting, and that is quicker to see than where they are. The quick version and the slow one give the same 12,539 scores.

Seven of the 102 boards had closed or were empty. Four of those companies had only changed provider, so now [`check-boards`](usage.md#2-discover-offers-and-keep-the-company-list-healthy) looks for them at the others and gives their new line.

## 8. The drafts have to be read too

The letters had only been written for the dozen postings of the demo, and they looked right. So the same candidate wrote to everybody: **17,870 postings of 154 boards,** in English and in Spanish. That is 35,740 letters, and some of them said things that were not true:

| What the letter said | In how many | What it was |
|---|---|---|
| "Previously, as…" | 4,967 | The job the candidate has now |
| "Available from October 2026" | 5,364 | October had passed |
| The maths lessons, and not the engineering job | 15,018 | The posting asked for "communication", as nearly all do |

Now "previously" is only for what came before, and a period that has begun starts "now". The letter tells the latest experience, unless another one says clearly more to that job, and a soft skill counts a quarter of one like Python. Over the same letters, the first two are zero and the lessons appear in 568.

The CV had a promise to keep as well. "One page" was true for the candidate of the demo and false for anybody with two jobs and three projects to explain. Now the page comes first: the least relevant lines stay out, and you are told which.

## What it still does not know

- **Cities that are not in its list.** It says that it does not know them instead of guessing, unless everything around them needs a visa.
- **Sponsorship.** It works out visas by country. A company that offers one is not noticed.
- **Unusual ways of saying things.** The rules look for phrases, and somebody will always write another one.

The score decides what to read first, not what to think. [More limits](limitations-and-ethics.md).
