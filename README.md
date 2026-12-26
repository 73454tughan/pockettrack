# PocketTrack

[Live app](https://pockettrack73454.tuan-kurtulush1234.workers.dev) · [Database health](https://pockettrack73454.tuan-kurtulush1234.workers.dev/api/health) · [Source](https://github.com/73454tughan/pockettrack)

PocketTrack shows a student how much of a monthly budget is left and which categories cost the most. Use fictional expenses in PLN for this course demonstration.

## Try it

1. Choose **Create account...**. Save the private access key and open the dashboard. No email or shared lecturer password is needed.
2. Set a 100 PLN budget. Add Lunch for 25.50 under Food and Bus for 10 under Travel. Expect 35.50 spent and 64.50 left.
3. Filter by Food. The list changes while the chart still shows the whole month. Edit Lunch, delete Bus and switch months.
4. Sign out and paste your key to sign back in. A new account starts empty.

The key grants full account access. The browser keeps it in session storage until sign-out or the tab session ends. There is no recovery or revocation. Keep keys private and out of screenshots.

![Monthly dashboard](screenshots/dashboard.png)

[Sign-in screen](screenshots/login.png) · [Edit form screenshot](screenshots/edit.png)

## Architecture

```mermaid
flowchart LR
 Browser[HTML and JavaScript] -->|HTTPS JSON| API[Python Worker]
 API -->|Bound SQL queries| DB[(D1 SQLite)]
 DB --> API
 API --> Browser
```

- public/app.js handles forms, filters and progress bars. It converts 12.50 PLN into 1250 grosze. The field is called cents. Integer storage avoids floating-point errors when summing amounts.
- src/main.py registers random 192-bit keys and stores their SHA-256 digests. The key identifies the owner. The server scopes reads and writes to that owner. A foreign expense and a missing expense both return 404.
- schema.sql defines users, expenses and budgets. The composite primary key (owner, month) allows one budget per user per month. An upsert replaces the budget.
- Input checks cover real dates, integer amounts from 1 to 99999999 grosze, five allowed categories and trimmed titles of 1–60 characters.

### SQL behind the chart

```sql
SELECT category, SUM(cents) AS total FROM expenses
WHERE owner = ? AND day BETWEEN ? AND ?
GROUP BY category ORDER BY total DESC;
```

The parameters are the authenticated user and the selected month's lower and upper date bounds. Valid dates use YYYY-MM-DD, so text order matches date order. The upper bound ending in 31 covers shorter months too. An index on (owner, day) supports this lookup. The browser sums the category totals for the monthly figure.

## REST API

Send JSON and the header `Authorization: Bearer <your key>` except for health and account creation. Paths below start at /api.

| Request | Example input | Example output |
|---|---|---|
| GET /health | none | 200 `{"status":"ok"}` |
| POST /accounts | none | 201 `{"key":"<private key>"}` |
| GET /expenses?month=2026-12 | query month | 200 `{"items":[],"totals":[],"budget":0}` |
| POST /expenses | `{"title":"Lunch","category":"Food","day":"2026-12-24","cents":1250}` | 201 `{"id":7}` |
| PUT /expenses/7 | same fields as POST | 200 `{"updated":true}` |
| DELETE /expenses/7 | none | 200 `{"deleted":true}` |
| PUT /budget | `{"month":"2026-12","cents":50000}` | 200 `{"budget":50000}` |

Items contain the POST fields and id. Each totals row has category and total. Errors include 400 invalid input, 401 invalid key, 404 unknown expense and 503 service failure. An example is `{"error":"Expense not found."}`.

## Run locally

Install Node.js 24 and Python 3.11 or newer. Wrangler provides the Worker runtime. The first setup needs internet access.

```sh
git clone https://github.com/73454tughan/pockettrack.git
cd pockettrack
npx wrangler@4.173.1 d1 execute pockettrack73454 --local --file schema.sql
npx wrangler@4.173.1 dev --port 8787
```

Open http://localhost:8787 and run the following in a second terminal in the same folder.

```sh
python test_api.py http://127.0.0.1:8787
```

The integration suite tests real HTTP requests, account isolation, rejected writes, validation, monthly filtering, SQL sums, budget replacement and CRUD. Each run creates two disposable accounts, removes its expenses and leaves a budget.

## Deploy

For a fresh deployment choose a unique Worker name in wrangler.json. Run the first two commands, then replace database_id in wrangler.json with your D1 ID. Keep the binding DB. For the existing deployment use the authorized account and skip database creation.

```sh
npx wrangler@4.173.1 login
npx wrangler@4.173.1 d1 create pockettrack73454
npx wrangler@4.173.1 d1 execute pockettrack73454 --remote --file schema.sql
npx wrangler@4.173.1 deploy
```

Check /api/health for HTTP 200 and test a save and reload after deployment. Git pushes do not automatically deploy. Keep the Worker and database active through grading. Free-tier usage limits apply. The demo has no application-level rate limits and uses a single monthly list without pagination.

## Team and contribution record

Team Project IT · Tughanbulut Kutulush (73454) and Cihan Emre Karayigit (70407).

Both students worked together on the project using the same laptop. This split records the areas each student is responsible for explaining and reviewing; it does not claim that either worked alone.

| Student | Contribution area | Evidence |
|---|---|---|
| Tughanbulut · 73454 | Dashboard behavior, architecture and deployment walkthrough; README setup and deployment documentation | [README update PR #2](https://github.com/73454tughan/pockettrack/pull/2) |
| Cihan Emre Karayigit · 70407 | API integration checks for malformed JSON, non-object JSON and invalid budget months | [API test PR #1](https://github.com/73454tughan/pockettrack/pull/1) |

Both students should review the final code and be ready to explain the API, database queries, browser behavior and deployment during the practical defence. Update this record if the task split does not match the work completed.

