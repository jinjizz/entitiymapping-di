# Use it with your own documents

From a clean server to your first matched documents. You need Docker, a CSV of your properties, and read access to
wherever the documents live.

## 1. Try your list first (two minutes, nothing is stored)

Only a **code** and an **address** are required. Common column names are recognised, in any order, with commas,
semicolons or tabs. [`examples/buildings.csv`](../examples/buildings.csv) shows the shape.

```bash
python -m pip install -r requirements-dev.txt
python -m propdocs_engine.cli.import_properties buildings.csv --check
```

The report shows which columns were understood, the code formats found, and every problem with its line number:

```
Columns: property_code <- Asset ID, address <- Property Address, city <- Town, zipcode <- PIN Code
Code formats (9 = digit, A = letter): AAA-9999 x5
```

If a column was missed, name it: `--map property_code=AssetRef --map address="Address line 1"`.

**You do not configure formats.** The matcher learns what your codes and postcodes look like from the list itself:
`MUM-0014`, `98103-004417` and `WH/2024/19` all work, with their usual typos.

| Good to know | Why |
|---|---|
| Codes shorter than four characters are not searched for | "B1" appears by chance in almost every document |
| A property without a house number always needs a person when only its address matches | a street name alone fits many buildings |
| Two properties at the same address can only be told apart by code | the documents rarely say which |

## 2. Start it

```bash
python scripts/new_env.py https://console.example.com --website https://www.example.com --api https://api.example.com
cp buildings.csv import/buildings.csv
docker compose -f docker-compose.yml -f docker-compose.tls.yml up -d --build
```

The first line writes `.env` with random secrets; keep a copy in your password store. The second file adds HTTPS with
certificates that renew themselves. With your own proxy instead, leave it out and point the proxy at port 8081 (console) and 8080
(website). For Kubernetes see [KUBERNETES.md](KUBERNETES.md). In production mode the platform refuses to
start with any demo password, and the console is closed until someone signs in.

## 3. Let the first person in

```bash
docker compose exec backend python -m propdocs_api.cli.setup_link
```

Open the link once, within half an hour. Under **Settings → Sign-in** connect Microsoft Entra ID, Google Workspace, or any
other directory with OpenID Connect or SAML, sign out, and sign in with your own account: the first person to arrive through the directory becomes the
administrator. Administrators are asked for a code from an authenticator app, unless the directory already checked one
(**Settings → Configuration → Security**).

Then open **Settings → Configuration**:

- **Organisation:** your name and the public website's address.
- **Runs and Airflow:** Airflow got a random password by itself. To open Airflow, press **Make one for me**, copy it, save.
- The rest works as installed. Change it when you want your own S3 storage, DataHub or another schedule.

## 4. Connect the documents

**Sources → Add a source**: SharePoint, Google Drive, a mounted folder, or any MCP server. Access is read-only and every
read is logged. **Test** first, then switch it on. The next scheduled run (every 15 minutes, unless you change it) reads the files.

Scans are read with Tesseract. For other languages, install them once (this line in `.env`, then
`docker compose up -d --build`) and choose them under **Settings → Configuration → Reading scans**:

```bash
OCR_PACKAGES="tesseract-ocr tesseract-ocr-hin tesseract-ocr-mar"
```

**Before anyone relies on it:** run `bash scripts/backup.sh` every night and [try a restore](OPERATIONS.md#back-up-and-restore) once.

## 5. The first two weeks

The matcher starts careful. Expect it to file documents that carry a code, and to ask about most of the rest.

1. **Review the queue.** Every approval, correction and discard teaches it.
2. Press **Learn now** under Matching after about 100 decisions, then weekly (Airflow does it by itself). A new matcher goes live only if it
   beats the current one on documents it has not seen.
3. **Do the spot checks.** One in twenty automatic filings is picked at random for someone to confirm. This, not any
   benchmark, is your real accuracy: **Matching → How often it is right**.
4. **Then relax.** With a few hundred clean spot checks, lower the share that is double-checked in **Matching →
   Settings**.

In the [benchmark](BENCHMARK.md), with wording it had never met, the matcher went from filing about a third of
documents by itself on day one to more than four fifths after some 300 reviewed documents. Yours will differ.

## 6. Keep the list current

Run the import again whenever the list changes. Rows are updated by property code; nothing is ever deleted (hide a
property in the console instead). To have it picked up on every start, keep `import/buildings.csv` up to date.

## What to change for something other than buildings

Codes, aliases, retraining, review, spot checks and the audit log do not care what the entity is. Two things are
written for property: the document types (`propdocs_core/constants.py`, `propdocs_engine/pdf/doc_type.py`) and the
words that say whose address an address is (`propdocs_engine/matching/address_roles.py`).
