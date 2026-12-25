# Test the platform end to end

A guided journey through PropDocs as the three people who use it, with what you should see at each step. It takes
about 20 minutes and needs nothing but Docker. Every figure below comes from a fresh reset of the demo data; the
corpus is synthetic and built to break the matcher, so treat the numbers as calibration, not a result.

## 0. Start clean

```powershell
docker compose up -d --build                                # first time, about 3 minutes
docker compose run --rm -e PDR_FORCE_RESEED=1 bootstrap      # reset the demo data, about 15 seconds
```

| Open | What it is |
|---|---|
| http://localhost:8080 | The public website visitors use |
| http://localhost:8081 | The staff console (one-click demo sign-in) |
| http://localhost:8090 | Airflow, the scheduler |
| http://localhost:8000/docs | The API reference |

**Expect** after the reset: 300 files read from two sources, 127 filed automatically, 113 waiting for a person,
2 conflicts, 16 unreadable files, and 54 documents on the website.

> Run the reset again whenever you want to repeat the journey. Retraining (step 9) changes the numbers on purpose.

## 1. The visitor's view

1. Open the website and search `19726 10th`.
2. Open **19726 10th St SE**.

**Expect:** the building page says its documents are being prepared. A brochure for it exists, but the system was not
sure enough to publish it on its own, so nothing is shown yet.

## 2. Sign in

Open the console. The sign-in card offers Microsoft and Google first.

1. Click **Continue with Microsoft**. **Expect:** a dialog explains that Microsoft sign-in is not set up yet and that
   an administrator turns it on. Close it.
2. Under *or try a demo account*, click **Sign in** next to **Documents team**.

## 3. Home: what needs you

**Expect:** a short list, most urgent first: 115 documents need your decision, some automatic filings to double-check, 16
files that could not be read. Below it, the last run as four steps, then the numbers, a decision trend and where every
document stands.

Click any line or number to open the page behind it. Click the **?** beside a page's title for a plain-language guide.
The console also works on a phone: the same menu opens from the top left.

## 4. Review a match the system was unsure about

1. Open **Review** and find `19726_10th_Street_Southeast_Brochure_FINAL.pdf` (search `19726`).
2. Read the panel: the PDF on one side; on the other, the candidate buildings with their photos and the evidence
   in sentences. Unlikely buildings are folded away. Point at a building's name for its photo card.

**Expect:** under *Scores*, 0.80, below the 0.85 auto-file line. The file was in `Google Drive - Marketing/Old` with no
property code, so only the address matched.

3. Press **A** (or click **Yes, file it here**).
4. Refresh the website page from step 1. **Expect:** the brochure is listed as verified and opens.

## 5. Properties and documents, both ways

1. Open **Properties**. **Expect:** chips with counts (No public documents, Documents waiting, Complete, Hidden), each row showing the document types on file. Under **Filters**, pick *Brochure* and *is missing it*. **Expect:** only
   buildings without a brochure. Clear filters.
2. Click **19726 10th St SE**. **Expect:** the brochure you approved, marked *On website*.
   Click it to read it in the small viewer inside the panel.
3. Click the *Documents waiting* chip and open a building. **Expect:** a *Suggested for this building* list; **Attach** files one with
   a person's approval. A lease attaches but stays *Internal*: only brochures, flyers, plans and photos go public.
4. Click **Add property**, fill in an address, save. Untick **Show on the website** on a building and save.
   **Expect:** the hidden building disappears from the website search.

## 6. Sources and runs

1. **Sources:** each source with its product logo (SharePoint, Google Drive, MCP), status and document
   count. **Test** checks a source without using it. The same logo marks each document's source in lists and the viewer.
2. **Sources → Read log:** every read the system made from your sources, page by page.
3. **Runs:** press **Run now**. **Expect:** four steps light up one after another (collect and read, match, safety checks,
   catalogue), each saying what it did. The run also shows in Airflow (**Open Airflow**, http://localhost:8090).
4. Open an older run under **History** to see its steps. **Pause schedule** stops new runs from starting by themselves;
   **Run now** still works, because the engine then does the work directly.
5. Stop Airflow (`docker compose stop airflow`) and reload. **Expect:** a line saying scheduled runs are on hold, the full
   history still there, and **Run now** still working. Start it again.

## 6b. Double-check what was filed automatically

**Review → Double-check.** One automatic filing in twenty is picked at random. Open one and click **Yes, this is
right**, or correct it. **Expect:** *Matching → How often it is right* counts it and says what the sample proves.

Now open any filed document, choose **Also covers…** and pick a second building. **Expect:** it is listed
under both, and a brochure shows on both pages of the website.

Find a file in the `2023 scans` folder. **Expect:** *Read from a scan. The reader was 9x% sure of the words.* The page is an
image with no text of its own.

## 7. How matching decides

**Matching → How it decides:** read the PDF, score the likely buildings, then the ways a document can leave
(filed automatically, a person checks, another building unexplained, near tie, conflict, set aside). **Settings** holds the thresholds, each
explained; every change is recorded.

## 8. The website team

Sign out (bottom of the menu) and sign in as **Website team**. **Expect:** Home, Properties, Website editor
and Enquiries; no review or matching. Calling those routes returns `403` from the backend.

1. **Website editor:** the page sits on the left like a document. Point at a part to see its name; click it to edit
   only that part on the right, or click a heading and type over it. Switch to tablet and phone.
2. **Review & publish** shows before and after. Publish, then reload the website. **Versions** restores the old text.
3. On the website, open **Contact** and send an enquiry. **Expect:** it appears in **Enquiries** in the console,
   where it can be marked contacted or closed with an internal note.

## 9. The administrator

Sign out and sign in as **Administrator**. **Expect:** everything, plus Activity, System health and Settings.

1. **Activity:** your approval from step 4, with your name and time.
2. **System health:** the first line says whether everything works. Below it, every service (PostgreSQL and whether its row-level
   security is on, the cache, MinIO, OpenSearch, Airflow, the engine, each source and sign-in provider) with what it does. Links open Airflow, MinIO and the API
   reference.
3. **Settings → Configuration:** open **Runs and Airflow**, choose *Every 30 minutes*, press **Test and save**. **Expect:** the
   test passes, and Runs says "every 30 minutes" within a few minutes. Then try a wrong Airflow address: nothing is saved, and
   it says why.
4. **Settings → Sign-in:** choose Microsoft, Google, OpenID Connect or SAML, paste what your directory gives you, **Test
   connection**, switch it on. SAML shows the two addresses the directory asks for.
   **Settings → Configuration → Security:** ask for a second step from nobody, administrators or everyone. With *everyone*, sign
   out and in again: **Expect** a code to scan with an authenticator app, then ten recovery codes, shown once.
   **Settings → People:** find a person, change their role, reset their second step or sign them out everywhere. **Expect:** their
   other browser is signed out at its next click.
5. **Matching → Learn now:** the matcher learns from the decisions made so far and goes live only if it beats the
   current one on documents it has never seen. **Expect:** Review drops sharply (to about 20 in our runs)
   while Home still says nothing is on the website without a confident match or approval.
6. **Help:** the *Pages* tab lists every page beside its guide; pick *Matching* and see its tabs and tip. The
   role filter shows only the pages one role uses; the *Roles* tab shows the three role cards, yours highlighted.

## 10. Prove the rules hold

```powershell
python -m pytest -q        # pipeline, scans, learning, queue, publishing rule, roles, MCP contracts, configuration, production mode
ruff check .
npm run typecheck
```

The database keeps the rules too. On the demo, ask it for documents as the website does:

```powershell
docker compose exec postgres psql -U propdocs -c "set role propdocs_public" -c 'select count(*) from "DOCUMENTS"' -c 'select text_excerpt from "DOCUMENTS"'
```

**Expect:** only the published ones are counted, and the text is refused with *permission denied*.

Or ask an AI assistant: create an access key in **Settings → AI tools** and connect any MCP client
to `http://localhost:8000/platform/mcp`. Every tool is read-only: it can look and explain, never approve or publish.
