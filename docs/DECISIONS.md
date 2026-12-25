# Design decisions

Why the system is built this way, what the alternatives were, and what would change our mind.

## 1. An unexplained second property always goes to a person

**Decided after** two versions of the matcher failed a blind test. Each scored perfectly on wording its author had seen
and then got about one automatic filing in ten wrong on wording written afterwards. The misses had one thing in common: the
document also named another of our properties, and the matcher picked one instead of asking why both were there.

**So** a high score is necessary for automatic filing and never sufficient (`matching/router.py`, `needs_person`). The
cost is automation in the first weeks. The benefit is that an unfamiliar document costs a minute of someone's time
instead of a wrong page on a public website.

**Would change our mind:** measured spot checks showing the rule sends mostly correct matches to people even after
retraining.

## 2. A small learned model for whose address it is, not a large one for matching

**The question** was where machine learning pays. Matching codes and addresses was already solved by the
Fellegi-Sunter model; adding a bigger matcher had nothing left to win. The errors came from reading: is this the
building, or the landlord's office?

**So** a logistic regression over the words around an address learns that from reviewers' decisions. It trains in
seconds on a CPU, is stored as plain numbers, names the words behind each decision, and stays silent on wording it has
not met.

**Instead of a language model per pair.** Large models match well without training data, but
[comparing pairs one at a time is slow and costly at scale](https://arxiv.org/abs/2606.28823); the same paper studies
using one as a teacher that labels data for a small model. That is the natural next step for the role model: let an LLM
suggest labels, keep the small model in production. It would sit behind `role_model.train`.

## 3. Fellegi-Sunter for the match itself

The model behind [Splink](https://github.com/moj-analytical-services/splink), which is used on more than 100 million
records. Every decision breaks down into evidence per signal that a reviewer can read, it needs little or no labelled
data, and it is a page of arithmetic. We keep our own small implementation because one side is a document, not a
record: features come from text, file names and folders.

## 4. Judge a matcher by a blind set, by its lower bound, and on real documents

- **Blind wording** is written while the matcher is frozen, and never tuned to ([BENCHMARK.md](BENCHMARK.md)).
- **A lower bound** (Clopper-Pearson) is shown beside every precision. 59 right out of 59 proves only 95%. Choosing a
  threshold on the raw score alone is a
  [known way to exceed the error rate you promised](https://arxiv.org/abs/2606.15153).
- **Random spot checks** of automatic filings, because reviewers only ever see what the matcher was unsure of. Document
  platforms do the same to [catch drift that individual checks miss](https://docs.appian.com/suite/help/26.9/aidc-4.5/risk-tolerance.html).

## 5. Postgres is the queue

Jobs are few and long, their state is shown in the console, and results live in the same database, so a part can be
closed in the transaction that writes its results. `FOR UPDATE SKIP LOCKED` hands out work, leases detect dead workers,
and an attempt number stops a stalled one from overwriting its replacement
([the usual gaps in a hand-made queue](https://encore.dev/articles/postgres-job-queue-skip-locked)). Work is claimed in
parts of 250 documents, so the queue sees thousands of rows where a queue per file would see millions.

**Would change our mind:** needing results within seconds of a file appearing, or many teams sharing one queue.

## 6. Tesseract for scans

Apache 2.0, CPU only, over 100 languages, nothing leaves the network, and a confidence for every word, which is what the
filing rule needs. Newer document models (PaddleOCR-VL, Docling) read complex layouts much better and are the upgrade
for tables or handwriting; they want a GPU or more time per page. One class to replace: `pdf/ocr.py`.

## 7. Formats are learned from the master list

Codes, parcel numbers and postcodes had been written into the code for one county. Now their shapes come from the
list (`matching/code_match.py`, `matching/blocking.py`). A company in Mumbai or Manchester changes no code.

## 8. The console reads its own history, not Airflow's

The Runs page first showed Airflow's run list. It went blank without Airflow, needed one request per run for the steps, and
could only say "failed". Now each job says which run it belongs to, and the page is written from our tables. Airflow is
asked for two things only: what is planned, and whether it still means to retry. So a stopped Airflow costs the console a
line of text, and *Run now* keeps working.

**Would change our mind:** pipelines that do much of their work outside the engine.

## 9. An empty source is a broken source

A network share that is not mounted looks the same as an empty folder. Believing it would take every document from it off
the website within fifteen minutes. A source that had ten files or more and now lists none is treated as down.

**The price:** after really emptying a source, someone has to switch it off.

## 10. Configuration lives in the console, not in a file

Changing a schedule or a password meant editing `.env` on the server and restarting, which only the person with the server
could do, untested and unrecorded. Now an administrator does it in the browser, it is tried before it is saved, and the
history says who did it. Airflow fetches its part from PropDocs, so there is one password instead of two that must match.

Three things stay outside on purpose: what is needed to reach the settings (the database), what protects them (the encryption
key, the token between services), and the switch that forbids demo values. A console that could change those could be
used to take itself apart.

**The price:** administrators can point PropDocs at any address inside the network. That is the job of the page; the role is
the control, and stored secrets are never sent to a new address.

## 11. Known and not built yet

| | Why it waits |
|---|---|
| Reading only changes from SharePoint and Drive | [Delta queries](https://learn.microsoft.com/onedrive/developer/rest-api/concepts/scan-guidance) are the right way to scan large libraries. It needs a live tenant to test against. Until then every sync lists all files (unchanged ones are not downloaded). |
| Re-opening past decisions when new evidence arrives | Mature engines call this [sequence neutrality](https://senzing.com/how-entity-resolution-works-with-senzing/). Today accepted documents stay put, on purpose, and only the open queue is re-scored. |
| Weighing common street names less | [Term frequency adjustment](https://moj-analytical-services.github.io/splink/index.html). House numbers do most of that work here. |

## 12. One organisation per installation

Row-level security usually means a tenant column on every row. PropDocs belongs to one company, and its documents are
the kind nobody wants next to another company's. Two installations are two databases, two keys and two backups, and no
bug can cross them. So row-level security guards the border that exists: between what is published and what is not.

**Would change our mind:** offering PropDocs as a service to many small companies.

## 13. Sessions in the database, not in the token

A signed cookie needs no lookup, and nobody can take it back: a person dismissed at ten was signed in until evening. Now
the cookie is a random value and the session is a row. It costs one indexed read per request.

## 14. The directory may answer for the second factor

Asking twice teaches people to approve without looking. If the directory says it checked (`amr`, `acr`, or SAML's
context class), PropDocs believes it. **The price:** a directory that says so wrongly is believed.

SCIM creates and deactivates people and never gives a role. A wrong group in the directory then costs someone their
access, not the company its data.

## 15. A cache that may disappear

The cache (Valkey) holds only what can be worked out again. When it is down, each server remembers for itself and the website
is slower. A new decision raises one number that is part of every key, so everything old is out of date at once and nothing has
to be hunted down. Idempotency keys are **not** there but in Postgres: forgetting one would do something twice.

## 16. SAML by a library

Checking XML signatures is where SAML implementations fail. We use python3-saml in strict mode and add what it leaves
to us: only answers to our own questions, each once.

## 17. The chart brings no database

Charts that install Postgres beside the application are pleasant for a day and a liability at the first upgrade. The chart
asks for addresses and one Secret. `deploy/kind` has throw-away stand-ins to try it.

## 18. Workers follow the work

A worker reading scans keeps a processor busy whether one document waits or a hundred thousand. So the engine scales on
the number of waiting pieces, which the backend publishes, and only the services that answer people scale on processor use.
