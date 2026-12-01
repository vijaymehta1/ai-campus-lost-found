# AI Campus Lost & Found

## Overview

AI Campus Lost & Found is a web app for a college campus. Students report
items they lost or found, with a photo and a short description. The app
uses AI image matching to compare a lost item with found items (and the
other way round) and ranks the closest matches. A claim workflow lets a
student claim an item, and the campus office verifies the claim before
handing anything over.

It is for students and campus staff of a college. It is a demo and
learning project, built with free tools only: Python, Streamlit, SQLite,
and the open CLIP model.

## Features

- **Report lost / found.** A form for title, category, description,
  location, date and time, optional contact, and an optional photo
  (JPG, JPEG, PNG, or WebP, up to 5 MB).
- **AI matching.** Upload a photo in AI Search and the app ranks
  opposite-side items by image similarity. Text-only search also works.
- **Browse / search.** List all items, newest first, with filters for
  type, status, category, location, date range, and free text.
- **Claim workflow.** Pick an open item, describe how you will prove it
  is yours, and submit a claim. The item moves to Pending Verification.
  The campus office approves or rejects it on the Admin Dashboard.
- **Admin dashboard.** Password-gated counts, items by category, recent
  items, status changes, delete, item lookup by ID, and demo-data
  controls. If no admin password is set, it opens in demo mode with a
  clear warning banner.
- **Seed data.** 12 fictional demo items (6 lost, 6 found) with
  generated placeholder images, loaded from the home page, the Admin
  Dashboard, or the command line.

## Architecture

```
ai-campus-lost-found/
├── streamlit_app.py          # Entry point, calls app.main
├── requirements.txt
├── .streamlit/
│   └── config.toml           # Theme and upload size (5 MB)
├── .gitignore
├── app/
│   ├── __init__.py
│   ├── main.py               # Navigation, home page, AI mode badge
│   ├── pages_report.py       # Report Lost / Report Found form
│   ├── pages_search.py       # AI Search page
│   ├── pages_browse.py       # Browse Items page with filters
│   ├── pages_claim.py        # Claim an Item page
│   ├── pages_admin.py        # Admin Dashboard
│   └── ui_helpers.py         # Item cards, status badges, masked contact
├── src/
│   ├── __init__.py
│   ├── config.py             # Paths, categories, limits, threshold
│   ├── db.py                 # SQLite storage (items table)
│   ├── matching.py           # CLIP embeddings, cosine ranking, fallback
│   ├── validation.py         # Image and report validation, contact masking
│   ├── images.py             # Upload saving, thumbnails, demo placeholders
│   └── seed.py               # 12 fictional demo items, reset
├── scripts/
│   └── seed_demo.py          # Command-line seeding (--reset to reseed)
└── data/                     # Created at runtime: lostfound.db, uploads/, thumbs/
```

One line per module:

- `streamlit_app.py` — thin entry point; all UI lives in `app/`.
- `app/main.py` — page navigation, home-page counts, CLIP/fallback badge.
- `app/pages_report.py` — validates and saves lost/found reports.
- `app/pages_search.py` — AI Search form and ranked results.
- `app/pages_browse.py` — filterable list of all items.
- `app/pages_claim.py` — claim form and pending-claims list.
- `app/pages_admin.py` — password-gated management and demo data.
- `app/ui_helpers.py` — shared item cards and status badges.
- `src/config.py` — constants: paths, 14 categories, 5 MB limit,
  match threshold 0.30, embedding size 512.
- `src/db.py` — SQLite: add, list, get, update status, delete, embeddings.
- `src/matching.py` — loads CLIP, encodes images, ranks by cosine
  similarity, falls back to text/category scoring.
- `src/validation.py` — checks images and report fields, masks contact.
- `src/images.py` — safe upload saving, thumbnails, demo placeholder art.
- `src/seed.py` — the 12 demo items and the reset function.
- `scripts/seed_demo.py` — seeds the database from the command line.

Data flow:

```
upload -> validate -> store -> embed -> cosine rank
```

1. A photo is uploaded and validated (type, size, real image file).
2. The report is stored in SQLite (`data/lostfound.db`); the photo is
   saved under `data/uploads/` with a random name.
3. When a search runs, the CLIP model encodes the query photo into a
   512-dim embedding. Items that have a photo but no stored embedding
   get one computed and saved at the same time.
4. Candidates on the opposite side (found items for a lost query, and
   the reverse) are ranked by cosine similarity to the query embedding.
   Only items scoring at or above the threshold are shown, highest
   first.

## Setup

### Fedora / Linux

```bash
git clone https://github.com/vijaymehta1/ai-campus-lost-found
cd ai-campus-lost-found
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Open the app at http://localhost:8501.

`requirements.txt` already points pip at the CPU PyTorch index, so the
install works without a GPU.

### Windows

Use Command Prompt or PowerShell:

```bash
git clone https://github.com/vijaymehta1/ai-campus-lost-found
cd ai-campus-lost-found
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Or use conda instead of venv:

```bash
conda create -n lostfound python=3.11
conda activate lostfound
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Then open the app at http://localhost:8501.

## Run commands

Local run:

```bash
streamlit run streamlit_app.py
```

Load the demo data (12 fictional items):

```bash
python scripts/seed_demo.py
```

Reseed from scratch (deletes all items first, then seeds again):

```bash
python scripts/seed_demo.py --reset
```

Reset without reseeding — delete all items and demo images — from the
Admin Dashboard ("Reset demo data"), or from Python:

```bash
python -c "from src.seed import reset_demo; print(reset_demo())"
```

Note: reset deletes **all** items in the database, not just demo items.

Run the tests:

```bash
python -m pytest tests/ -v
```

## Model details

- **Model:** `sentence-transformers/clip-ViT-B-32` from Hugging Face.
  It wraps the OpenAI CLIP model `openai/clip-vit-base-patch32`.
- **Licence:** the sentence-transformers wrapper is Apache-2.0; the
  OpenAI CLIP weights are under MIT. Both are free and open.
- **Embeddings:** 512 dimensions, L2-normalised.
- **Download:** about 579 MB on first use, from Hugging Face Hub.
- **Hardware:** CPU only. No GPU is needed.
- **Speed:** about 35 seconds to load the model the first time (cached
  after that), about 0.23 seconds to encode one image once warm.
- **Memory:** about 800 MB RAM while the model is loaded.
- **Scores are cosine similarity, not probability or certainty.** A
  score of 0.85 means the two images are visually close in the model's
  embedding space. It does not mean "85% sure this is the same item".
  A human must always check the match before an item is handed over.

If the model cannot load (no internet, download failure), the app does
not crash. It switches to fallback mode: a text/category score based on
category match (0.5), title word overlap (up to 0.3), and description
word overlap (up to 0.2). The sidebar shows "AI mode: Fallback
(text search)" and every search result says which mode was used.

## Configuration

| Setting | How to set it | Default |
|---|---|---|
| Admin password | `LOSTFOUND_ADMIN_PASSWORD` environment variable | Unset — Admin Dashboard opens in demo mode |
| Match threshold | Similarity slider on the AI Search page | 0.30 (range 0.10–0.90) |
| Database | `data/lostfound.db` (SQLite) | Created on first run |
| Uploads | `data/uploads/` | Created on first run |
| Thumbnails | `data/thumbs/` | Created on first run |
| Max image size | `MAX_IMAGE_MB` in `src/config.py` | 5 MB |
| Allowed image types | `ALLOWED_IMAGE_TYPES` in `src/config.py` | jpg, jpeg, png, webp |
| Categories | `CATEGORIES` in `src/config.py` | 14 categories, from Wallet/Purse to Other |

Set the admin password before a real deployment:

```bash
export LOSTFOUND_ADMIN_PASSWORD='choose-a-strong-password'
streamlit run streamlit_app.py
```

On Windows (PowerShell):

```powershell
$env:LOSTFOUND_ADMIN_PASSWORD='choose-a-strong-password'
streamlit run streamlit_app.py
```

On Streamlit Community Cloud, set it under the app's Settings →
Secrets as a TOML entry, or in the app settings environment variables.
Never put the password in the code or in the repository.

## Streamlit Community Cloud deployment

1. Push the repo to GitHub (`vijaymehta1/ai-campus-lost-found`,
   branch `main`).
2. Go to https://share.streamlit.io and sign in with GitHub.
3. Click **New app**.
4. Repository: `vijaymehta1/ai-campus-lost-found`.
5. Branch: `main`.
6. Main file path: `streamlit_app.py`.
7. Click **Deploy**.
8. Wait for the first load. The app downloads the CLIP model
   (about 579 MB) on first use, so the first search takes about
   35 seconds. Later searches are fast.
9. Load demo data from the home page ("Load demo data") to try it out.

> **IMPORTANT — data does not persist on Streamlit Cloud.**
> The Streamlit Cloud filesystem is ephemeral. Uploads and the SQLite
> database (`data/lostfound.db`) are reset when the app sleeps or
> restarts. Demo data and user reports do not survive a restart. This
> app is a demo; do not treat Streamlit Cloud as permanent storage.
> For real use, the data would need a hosted database and file store.

## GitHub instructions

Repository: https://github.com/vijaymehta1/ai-campus-lost-found

Clone it:

```bash
git clone https://github.com/vijaymehta1/ai-campus-lost-found
cd ai-campus-lost-found
```

The main branch is `main`. The app entry point is `streamlit_app.py`.

## Demo walkthrough

Do this after loading the demo data. Each step says what you should see.

1. **Open the app.** The home page shows the title, three counts
   (Lost — open, Found — open, Recovered), and 12 demo items behind
   the counts.
2. **Load demo data.** If the database is empty, click **Load demo
   data** on the home page. You should see "Loaded 12 fictional demo
   items." The counts become 6 lost open and 6 found open.
3. **Report a lost item.** Go to **Report Lost**. Fill in Title
   "Blue water bottle", Category "Water Bottle", Location "Gym",
   today's date, and tick the confirmation checkbox. Submit. You
   should see "Report submitted. Your item ID is #13." (The ID is 13
   because the 12 demo items come first.)
4. **AI Search with that item.** Click **Find matches with AI Search**
   on the success message. The search form is prefilled from your
   report. Click **Find matches**. The first search takes about
   35 seconds while the model loads. Expected outcome: the found
   "Blue water bottle" from the Gym appears in the results with a
   similarity score shown as a progress bar. In text/fallback mode it
   ranks at the top, because the title and category match exactly.
   If no results appear, lower the similarity threshold slider
   (default 0.30) and search again.
5. **Claim it.** On the matching found item, click **This could be
   mine — start claim**. Tick the confirmation checkbox, write how
   you would prove it is yours (at least 10 characters, for example
   "I can describe the dent on the cap"), and submit. You should see
   "Claim submitted" and the item status becomes Pending Verification.
6. **Admin dashboard.** Go to **Admin Dashboard**. You should see the
   counts (now 7 lost open, 5 found open, 1 pending), a bar chart of
   items by category, and the pending claim listed. Select the claimed
   item under "Manage an item", change its status to Recovered, and
   click **Update status**. The Recovered count goes up by one.

## Privacy & security

- **What is stored:** title, category, description, location, date
  and time, contact (optional), status, claim note, photo, and a
  512-dim image embedding — all in the local SQLite file
  `data/lostfound.db`, with photos in `data/uploads/`.
- **Contact is never shown publicly.** Item cards and the Browse page
  show no contact details. Only a masked form (first two characters
  plus `***`, for example `98***`) appears inside the claim flow.
  The full contact is used only by the campus office to reach the
  reporter about a match.
- **Image validation:** uploads must be JPG, JPEG, PNG, or WebP, at
  most 5 MB, and a real image file (checked with Pillow). Other files
  are rejected.
- **No path traversal:** uploaded files are saved under a random UUID
  name. Filenames containing `..`, `/`, or `\` are rejected.
- **No secrets in the repo:** the admin password comes only from the
  `LOSTFOUND_ADMIN_PASSWORD` environment variable. It is never
  hard-coded. `.gitignore` excludes `.streamlit/secrets.toml`,
  databases, and uploads.
- **Database safety:** all SQL queries are parameterised.
- **Disclaimer before claiming:** the claim form asks you to confirm
  the item is yours and to explain your proof of ownership. A claim
  only sets the status to Pending Verification — the campus office
  must verify the proof before the item is handed over. A similarity
  score is not proof of ownership.

## Limitations

- **CLIP similarity is not certainty.** A high score means the images
  look alike to the model. Similar-looking different items can score
  high, and the same item photographed differently can score low.
  Always verify by hand.
- **Real-photo matching is not validated.** The model was only verified
  on generated test images (the demo placeholders are generated
  colour-and-text images, not photos). How well it separates real
  photos of similar items has not been measured. Treat demo results
  as a guide, not a verdict.
- **Fallback mode.** When the model cannot load, search uses
  text/category overlap only. Photo content is then ignored.
- **Streamlit Cloud is ephemeral.** Uploads and the database reset
  when the app sleeps or restarts (see the deployment section).
- **SQLite is a single file.** It is fine for a campus demo and a
  small number of users. It is not a multi-user production database:
  there is no login for students, no concurrent-write handling beyond
  SQLite defaults, and no backup.
- **Demo data is fictional.** The 12 seed items, names, and locations
  are made up. Seed images are generated placeholders labelled
  "DEMO IMAGE", not real photos.

## Troubleshooting

- **Model download is slow or fails.** First load downloads about
  579 MB from Hugging Face Hub. Wait and retry; check that
  huggingface.co is reachable from your network. The app still works
  in fallback mode (text search) while the model is unavailable.
- **Torch CPU install fails.** `requirements.txt` already uses the CPU
  PyTorch index (`https://download.pytorch.org/whl/cpu`). If you
  install torch separately, use the CPU index URL:
  `pip install torch --index-url https://download.pytorch.org/whl/cpu`.
  Do not install the CUDA build unless you have a GPU.
- **Port already in use.** Streamlit's default port is 8501. If it is
  taken, run `streamlit run streamlit_app.py --server.port 8502`
  (or any free port).
- **Admin password not working.** Check that the
  `LOSTFOUND_ADMIN_PASSWORD` environment variable is set in the same
  terminal or app settings where the app runs, and that it matches
  exactly (no extra spaces or quotes). If the variable is unset, the
  dashboard opens in demo mode with a warning banner.
- **App asleep on Streamlit Cloud.** Free Streamlit Cloud apps sleep
  after inactivity. Open the app URL and wait — it wakes up and
  reloads. Note that waking up resets the ephemeral filesystem, so
  previously uploaded items and demo data are gone; reload the demo
  data if needed.
- **No matches in AI Search.** Lower the similarity threshold slider
  (default 0.30), check the category filter, or use Browse Items to
  look through every report by hand.
- **"Database already has items — nothing seeded."** The seed script
  skips seeding when the database is not empty. Use
  `python scripts/seed_demo.py --reset` to reseed.

## Licence

MIT. See [LICENSE](LICENSE).
