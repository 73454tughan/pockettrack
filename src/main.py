from workers import WorkerEntrypoint, Response
from urllib.parse import urlsplit, parse_qs
from datetime import date
import hashlib, secrets, json, re


def reply(data, status=200):
    return Response(json.dumps(data), status=status, headers={
        "Content-Type": "application/json", "Cache-Control": "no-store"})


def error(message, status=400):
    return reply({"error": message}, status)


def valid_date(day):
    try:
        return isinstance(day, str) and date.fromisoformat(day).isoformat() == day and len(day) == 10
    except ValueError:
        return False


def digest(key):
    return hashlib.sha256(key.encode()).hexdigest()


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        try:
            return await self.route(request)
        except Exception as exc:
            print(type(exc).__name__, str(exc)[:120])
            return error("Service unavailable. Please try again.", 503)

    async def route(self, request):
        db = self.env.DB
        url = urlsplit(request.url)
        path, method = url.path, request.method

        if path == "/api/health":
            await db.prepare("SELECT id FROM users LIMIT 1").first()
            return reply({"status": "ok"})

        if path == "/api/accounts" and method == "POST":
            key = secrets.token_hex(24)
            await db.prepare("INSERT INTO users(key_hash) VALUES (?)").bind(digest(key)).run()
            return reply({"key": key}, 201)

        # Only the key determines whose data can be read or changed.
        auth = request.headers.get("Authorization") or ""
        if not re.fullmatch("Bearer [0-9a-f]{48}", auth):
            return error("Enter a valid access key.", 401)
        user = await db.prepare("SELECT id FROM users WHERE key_hash=?").bind(digest(auth[7:])).first()
        if not user:
            return error("Unknown access key.", 401)
        owner = user.id

        if method == "GET" and path == "/api/expenses":
            month = parse_qs(url.query).get("month", [""])[0]
            if not valid_date(month + "-01"):
                return error("Choose a month.")
            start, end = month + "-01", month + "-31"
            rows = await db.prepare("""
                SELECT id,title,category,day,cents FROM expenses
                WHERE owner=? AND day BETWEEN ? AND ? ORDER BY day DESC,id DESC
            """).bind(owner, start, end).all()
            totals = await db.prepare("""
                SELECT category, SUM(cents) AS total FROM expenses
                WHERE owner=? AND day BETWEEN ? AND ? GROUP BY category ORDER BY total DESC
            """).bind(owner, start, end).all()
            budget = await db.prepare("SELECT cents FROM budgets WHERE owner=? AND month=?").bind(owner, month).first()
            return reply({"items": rows.results.to_py(), "totals": totals.results.to_py(),
                          "budget": budget.cents if budget else 0})

        item = re.fullmatch(r"/api/expenses/([1-9][0-9]{0,14})", path)
        if item and method == "DELETE":
            result = await db.prepare("DELETE FROM expenses WHERE id=? AND owner=?").bind(item[1], owner).run()
            return reply({"deleted": True}) if result.meta.changes else error("Expense not found.", 404)

        if method not in ("POST", "PUT"):
            return error("Route not found.", 404)
        try:
            data = json.loads(await request.text())
        except ValueError:
            return error("Invalid JSON.")
        if not isinstance(data, dict):
            return error("Expected a JSON object.")
        cents = data.get("cents")
        if type(cents) is not int or not 1 <= cents <= 99999999:
            return error("Enter 0.01 to 999999.99 PLN.")

        if method == "PUT" and path == "/api/budget":
            month = data.get("month")
            if not isinstance(month, str) or not valid_date(month + "-01"):
                return error("Choose a month.")
            await db.prepare("""
                INSERT INTO budgets(owner,month,cents) VALUES(?,?,?)
                ON CONFLICT(owner,month) DO UPDATE SET cents=excluded.cents
            """).bind(owner, month, cents).run()
            return reply({"budget": cents})

        title, category, day = data.get("title"), data.get("category"), data.get("day")
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 60:
            return error("Enter a title of 1 to 60 characters.")
        if category not in ["Food", "Travel", "Home", "Study", "Other"] or not valid_date(day):
            return error("Check the category and date.")
        values = (title.strip(), category, day, cents, owner)
        if method == "POST" and path == "/api/expenses":
            result = await db.prepare("""
                INSERT INTO expenses(title,category,day,cents,owner) VALUES(?,?,?,?,?)
            """).bind(*values).run()
            return reply({"id": result.meta.last_row_id}, 201)
        if method == "PUT" and item:
            result = await db.prepare("""
                UPDATE expenses SET title=?,category=?,day=?,cents=? WHERE owner=? AND id=?
            """).bind(*values, item[1]).run()
            return reply({"updated": True}) if result.meta.changes else error("Expense not found.", 404)
        return error("Route not found.", 404)
