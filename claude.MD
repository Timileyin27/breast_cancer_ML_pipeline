# Coding Standards: Full-Stack FastAPI (Server-Rendered)

How I build and write full-stack Python apps: **FastAPI on the back end, HTML + CSS + Jinja2 templates on the front end, rendered on the server.** No separate JavaScript framework, no separate frontend repo. One app, one deploy.

This file doesn't belong to any one project. Drop it into any repo (or hand it to an AI agent as `CLAUDE.md` / `AGENTS.md`) and follow it whatever the project does.

It was distilled from my own repositories. Where my older code and newer code disagree, this file follows the newer, better version. Section 17 lists the habits I've deliberately left behind.

> If a project brief or an existing convention in the repo conflicts with this file, point out the conflict and ask before going ahead. The brief decides **what** to build; this file decides **how** it's written.

---

## 1. Stack

| Layer | Default |
|---|---|
| Language | Python 3.12+ |
| Web framework | FastAPI (+ Starlette `SessionMiddleware`, `StaticFiles`) |
| Templates | Jinja2 via `fastapi.templating.Jinja2Templates` |
| Styling | HTML5 + CSS; Bootstrap 5 from the CDN for layout and components, my own stylesheet in `static/css/` |
| JavaScript | Small amounts of vanilla JS only where HTML can't do it (toasts, confirm dialogs). No build step. |
| ORM / DB | SQLAlchemy 2.x + PostgreSQL (`psycopg2-binary`) |
| Migrations | Alembic |
| Validation & settings | Pydantic v2 + `pydantic-settings` (`.env`) |
| Forms | `python-multipart`, FastAPI `Form(...)`, validated with Pydantic |
| Auth | JWT in an `httponly` cookie (`python-jose`), `passlib[bcrypt]` for passwords, email OTP where it fits |
| Package manager | `uv` with `pyproject.toml` + committed `uv.lock` |
| Lint / format | Ruff via pre-commit |
| Tests | pytest + FastAPI `TestClient` |
| Containers | Dockerfile (`python:3.12-slim`) + `compose.yaml` with Postgres |
| Hosting | Render / Railway |
| Integrations | Resend (email), Paystack (payments), Gemini (AI), each behind one module |

---

## 2. Core principles

1. **Server-rendered first.** The server owns the data and the HTML. Every page works with a plain form post and a full page load; JS is an enhancement, never a requirement.
2. **Post/Redirect/Get.** Every successful form `POST` ends in a `303` redirect to a `GET` page. Refreshing never resubmits a form.
3. **Thin routes, fat services, dumb templates.** Routes handle HTTP. Services hold business logic and do the calculations. Templates only display what they're given: loops, conditionals, formatting. No queries or maths in templates.
4. **Readable first.** Clear beats clever. Someone new should follow the code without asking me.
5. **One module per outside service.** Exactly one file talks to Paystack, one to the email provider, one to the AI provider. Swapping a provider means rewriting one file.
6. **Validate at the boundary, trust inside.** Every form field, query param, cookie, env var and third-party response is validated where it enters.
7. **Fail loudly, degrade gracefully.** Never swallow errors silently. But a non-critical side effect (a welcome email) must never break the main action.
8. **No half-finished state.** Multi-step writes (order + items + stock) happen in one transaction. If step 2 fails, step 1 is rolled back or invalidated.
9. **Secure by default.** Ownership checks on every resource, CSRF tokens on every form, `httponly` cookies, rate limits on anything guessable, no secrets in code, nothing sensitive in logs.
10. **Named constants, not magic numbers.** Timeouts, limits, lifetimes and prices live in UPPER_CASE constants or settings, each with a short comment saying why.
11. **Comments explain why, not what.**
12. **Build what's needed now.** No layers or abstractions "just in case".
13. **Done means tested.** Lint and tests pass before anything is called finished or committed.

---

## 3. Project structure

```
project/
├── app/
│   ├── __init__.py
│   ├── main.py               # create app, middleware, static, routers, error handlers. Nothing else.
│   ├── config.py             # Settings(BaseSettings): the ONLY place env vars are read
│   ├── database.py           # engine, SessionLocal, Base, get_db()
│   ├── templating.py         # the ONE Jinja2Templates instance, filters, globals, flash helpers
│   ├── security.py           # password hashing, JWT create/verify, CSRF
│   ├── dependencies.py       # get_current_user, require_user, require_admin, verify_csrf
│   ├── models/               # SQLAlchemy models, one file per domain
│   │   ├── __init__.py
│   │   ├── users.py
│   │   └── <domain>.py
│   ├── schemas/              # Pydantic form/input models + any JSON output models
│   │   ├── __init__.py
│   │   └── <domain>.py
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── public/           # pages anyone can see (home, cart, checkout)
│   │   │   └── <resource>.py
│   │   ├── admin/            # pages behind login (dashboard, orders)
│   │   │   └── <resource>.py
│   │   ├── auth.py           # login, register, logout
│   │   └── api/              # JSON endpoints (only if needed: webhooks, fetch calls)
│   ├── services/             # business logic; takes Session + plain values, no Request objects
│   │   └── <domain>_service.py
│   ├── integrations/         # one module per external API
│   │   ├── paystack.py
│   │   ├── email.py
│   │   └── ai/
│   ├── jobs/                 # scheduled jobs (cart expiry, cleanup), idempotent
│   ├── utils/                # small generic helpers (rate_limit, money, time)
│   ├── templates/
│   │   ├── base.html         # the one HTML skeleton: <head>, CSS/JS links, blocks
│   │   ├── partials/         # included fragments: _navbar.html, _footer.html, _flash.html
│   │   ├── macros/           # reusable Jinja macros: forms.html, ui.html
│   │   ├── public/           # one template per public page
│   │   ├── admin/            # admin_base.html (extends base) + admin pages
│   │   ├── auth/             # login.html, register.html
│   │   ├── errors/           # 404.html, 500.html
│   │   └── emails/           # HTML email bodies, rendered with the same engine
│   └── static/
│       ├── css/              # main.css (+ admin.css if it differs a lot)
│       ├── js/               # main.js, small and vanilla
│       └── img/              # logos, icons, images
├── alembic/
│   └── versions/
├── tests/
│   ├── conftest.py
│   └── test_<resource>.py
├── scripts/                  # seed data, create admin user, one-off checks
├── .env.example
├── .gitignore
├── .pre-commit-config.yaml
├── alembic.ini
├── compose.yaml
├── Dockerfile
├── pyproject.toml
├── uv.lock
└── README.md
```

Rules:
- All file and folder names are `snake_case`, lowercase, **no spaces**. Every Python package has an `__init__.py`.
- Template folders mirror router folders: `routers/admin/orders.py` renders `templates/admin/orders.html`.
- Partials start with an underscore (`_flash.html`) so it's obvious they're never rendered on their own.
- Images go in `static/img/` with descriptive names (`cart_icon.png`, not `3pic.png` or `SVG.png`).

---

## 4. Layer responsibilities

| Layer | Does | Never does |
|---|---|---|
| **routers/** | Path, method, dependencies, read form fields, call a service, then render a template or redirect. Set flash messages and cookies. | Business calculations, aggregate queries, third-party calls, `print()` |
| **services/** | Business rules, totals, stock checks, multi-step transactions. Returns plain data or raises domain errors. | Touch `Request`, `Response`, cookies, sessions or templates |
| **schemas/** | Pydantic models for form input (`LoginForm`, `AccountCreate`) and any JSON output. Field constraints and validators. | Touch the DB |
| **models/** | Tables, relationships, enums. | Business logic |
| **integrations/** | Wrap one external API: timeouts, retries, map errors to one exception (`PaymentError`). | Leak provider response shapes to the rest of the app |
| **templating.py** | The one `templates` object, custom filters (`money`, `datetime`), globals (`csrf_token`, `get_flashed_messages`). | Create a second `Jinja2Templates` anywhere else |
| **templates/** | Display data. Loops, `if`, filters, macros, inheritance. | Queries, maths beyond trivial display, business decisions |
| **static/** | CSS, JS, images. | Hold secrets or config |

---

## 5. App wiring

### 5.1 `main.py`

```python
"""Application entry point: wiring only."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.config import settings
from app.errors import register_error_handlers
from app.routers import auth
from app.routers.admin import dashboard, orders
from app.routers.public import cart, home, payment

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(title=settings.app_name)

app.add_middleware(
    SessionMiddleware,
    secret_key=settings.session_secret_key,
    https_only=settings.cookie_secure,
    same_site="lax",
)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

for router in (home.router, cart.router, payment.router, auth.router, dashboard.router, orders.router):
    app.include_router(router)

register_error_handlers(app)


@app.get("/healthz", include_in_schema=False)
def health_check() -> dict[str, str]:
    return {"status": "alive"}
```

- Directories are built from `Path(__file__)`, never relative strings like `"app/templates"` that depend on where the server was started.
- No `Base.metadata.create_all()`: Alembic owns the schema.

### 5.2 `templating.py`: one templates object

```python
"""The single Jinja2 environment. Routers import `templates` from here."""
from datetime import datetime
from pathlib import Path

from fastapi import Request
from fastapi.templating import Jinja2Templates

from app.security import get_csrf_token

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=TEMPLATES_DIR)  # autoescape is on for .html


# ---------------------------------------------------------------- flash messages
FLASH_KEY = "_flashes"


def flash(request: Request, message: str, category: str = "info") -> None:
    """Queue a one-time message for the next page. Category matches a Bootstrap
    alert colour: success, info, warning, danger."""
    request.session.setdefault(FLASH_KEY, []).append({"message": message, "category": category})


def get_flashed_messages(request: Request) -> list[dict[str, str]]:
    return request.session.pop(FLASH_KEY, [])


# ---------------------------------------------------------------- filters
def money(amount_minor: int, symbol: str = "₦") -> str:
    """Prices are stored in minor units (kobo/pence); display them as 1,250.00."""
    return f"{symbol}{amount_minor / 100:,.2f}"


def format_datetime(value: datetime | None, fmt: str = "%d %b %Y, %H:%M") -> str:
    return value.strftime(fmt) if value else ""


templates.env.filters["money"] = money
templates.env.filters["datetime"] = format_datetime
templates.env.globals["get_flashed_messages"] = get_flashed_messages
templates.env.globals["csrf_token"] = get_csrf_token
```

### 5.3 Rendering

Always use the current signature, with `request` first:

```python
return templates.TemplateResponse(request, "public/cart.html", {"cart": cart_view})
```

Not `TemplateResponse("cart.html", {"request": request, ...})`. That form is deprecated.

---

## 6. Routes & page patterns

### 6.1 Naming and URLs
- URLs are lowercase, plural nouns, `kebab-case`: `/admin/orders`, `/cart/items/{item_id}/remove`. Never `/Dashboard`.
- One `APIRouter` per resource with `prefix` and `tags`. Admin routers use `prefix="/admin/..."` and depend on `require_user` at router level:
  ```python
  router = APIRouter(prefix="/admin/accounts", tags=["Admin: Accounts"], dependencies=[Depends(require_user)])
  ```
- Handler names are unique and descriptive (they become route names for `url_for`): `list_accounts`, `new_account_form`, `create_account`, `edit_account_form`, `update_account`, `delete_account`.
- Page routes set `response_class=HTMLResponse` and `include_in_schema=False` so they stay out of `/docs`.
- Plain `def` handlers (sync SQLAlchemy is blocking; FastAPI runs them in a thread pool). `async def` only when everything inside is awaited.

### 6.2 The standard page set for a resource

| Method | URL | Handler | Result |
|---|---|---|---|
| GET | `/admin/accounts` | `list_accounts` | render list |
| GET | `/admin/accounts/new` | `new_account_form` | render empty form |
| POST | `/admin/accounts` | `create_account` | 303 → list, or re-render form with errors (400) |
| GET | `/admin/accounts/{id}/edit` | `edit_account_form` | render filled form |
| POST | `/admin/accounts/{id}` | `update_account` | 303 → list, or re-render with errors |
| POST | `/admin/accounts/{id}/delete` | `delete_account` | 303 → list |

HTML forms only send GET and POST, so updates and deletes are `POST` to explicit URLs. Destructive actions are never `GET` links.

### 6.3 Form handling: validate, re-render on error, redirect on success

```python
# schemas/accounts.py
class AccountForm(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    amount_in_stock: int = Field(ge=0)
```

```python
# utils/forms.py
def validate_form(schema: type[T], data: dict) -> tuple[T | None, dict[str, str]]:
    """Return (model, {}) on success, or (None, {field: message}) to show in the form."""
    try:
        return schema.model_validate(data), {}
    except ValidationError as exc:
        return None, {str(err["loc"][0]): err["msg"] for err in exc.errors()}
```

```python
# routers/admin/accounts.py
@router.post("", response_class=HTMLResponse, include_in_schema=False, dependencies=[Depends(verify_csrf)])
def create_account(
    request: Request,
    name: str = Form(""),
    price: str = Form(""),
    amount_in_stock: str = Form(""),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
):
    raw = {"name": name, "price": price, "amount_in_stock": amount_in_stock}
    form, errors = validate_form(AccountForm, raw)
    if errors:
        # Re-render with what they typed so nothing is lost.
        return templates.TemplateResponse(
            request, "admin/account_form.html",
            {"form": raw, "errors": errors},
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    account_service.create_account(db, owner_id=current_user.id, data=form)
    flash(request, "Account added.", "success")
    return RedirectResponse(request.url_for("list_accounts"), status_code=status.HTTP_303_SEE_OTHER)
```

Rules:
- Form fields are read as strings with defaults and validated through a Pydantic schema, so a bad value shows a friendly message on the page instead of a raw 422 JSON error.
- On error: re-render the **same template**, status `400`, with the submitted values (never passwords) and a field → message dict.
- On success: `flash(...)` then `303` redirect.
- Business work happens in the service, not the route.

### 6.4 Flash messages
- Set with `flash(request, "message", "success" | "info" | "warning" | "danger")`.
- Rendered once by `partials/_flash.html` included in `base.html`. Pages never handle flash messages themselves.
- Never pass messages through the query string.

### 6.5 Auth for pages

```python
# dependencies.py
class LoginRequired(Exception):
    """Raised by require_user; the handler redirects to the login page."""


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    token = request.cookies.get(AUTH_COOKIE)
    user_id = verify_access_token(token) if token else None
    return db.get(User, user_id) if user_id else None


def require_user(request: Request, user: User | None = Depends(get_current_user)) -> User:
    if user is None:
        raise LoginRequired(request.url.path)
    return user
```

```python
# errors.py
@app.exception_handler(LoginRequired)
def redirect_to_login(request: Request, exc: LoginRequired):
    login_url = request.url_for("login_form").include_query_params(next=str(exc))
    return RedirectResponse(login_url, status_code=status.HTTP_303_SEE_OTHER)
```

- Page routes redirect to login; they never return a 401 JSON body to a browser.
- After login, redirect to `next` **only if it's a relative path on this site** (starts with `/`, not `//`), otherwise to the dashboard.
- Templates get `current_user` from the route; use it to show or hide nav links, never as the only access check.

---

## 7. Templates (Jinja2)

### 7.1 Inheritance

```
base.html                     ← <html>, <head>, CSS, navbar, flash, footer, JS
├── public/home.html          {% extends "base.html" %}
├── auth/login.html
└── admin/admin_base.html     {% extends "base.html" %}  ← sidebar layout
    ├── admin/dashboard.html  {% extends "admin/admin_base.html" %}
    └── admin/orders.html
```

`base.html`:

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{% block title %}{{ app_name }}{% endblock %}</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css">
  <link rel="stylesheet" href="{{ url_for('static', path='css/main.css') }}">
  {% block head %}{% endblock %}
</head>
<body class="{% block body_class %}{% endblock %}">
  {% include "partials/_navbar.html" %}
  <main class="container py-4">
    {% include "partials/_flash.html" %}
    {% block content %}{% endblock %}
  </main>
  {% include "partials/_footer.html" %}
  <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js" defer></script>
  <script src="{{ url_for('static', path='js/main.js') }}" defer></script>
  {% block scripts %}{% endblock %}
</body>
</html>
```

Standard blocks: `title`, `head`, `body_class`, `content`, `scripts`. Child templates only fill blocks.

`partials/_flash.html`:

```html
{% for flash in get_flashed_messages(request) %}
  <div class="alert alert-{{ flash.category }} alert-dismissible fade show" role="alert">
    {{ flash.message }}
    <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
  </div>
{% endfor %}
```

### 7.2 Form macros

`macros/forms.html`:

```html
{% macro field(name, label, form={}, errors={}, type="text", placeholder="", required=true, attrs="") %}
  <div class="mb-3">
    <label for="{{ name }}" class="form-label">{{ label }}</label>
    <input type="{{ type }}" id="{{ name }}" name="{{ name }}"
           class="form-control {% if errors.get(name) %}is-invalid{% endif %}"
           value="{{ form.get(name, '') if type != 'password' else '' }}"
           placeholder="{{ placeholder }}" {% if required %}required{% endif %} {{ attrs }}>
    {% if errors.get(name) %}<div class="invalid-feedback">{{ errors[name] }}</div>{% endif %}
  </div>
{% endmacro %}

{% macro csrf(request) %}
  <input type="hidden" name="csrf_token" value="{{ csrf_token(request) }}">
{% endmacro %}
```

Using it:

```html
{% extends "admin/admin_base.html" %}
{% from "macros/forms.html" import field, csrf %}
{% block title %}Add account{% endblock %}
{% block content %}
<h1 class="h3 mb-4">Add account</h1>
<form method="post" action="{{ url_for('create_account') }}" novalidate>
  {{ csrf(request) }}
  {{ field("name", "Account name", form, errors, placeholder="TikTok account") }}
  {{ field("price", "Price (₦)", form, errors, type="number", attrs='step="0.01" min="0"') }}
  {{ field("amount_in_stock", "In stock", form, errors, type="number", attrs='min="0"') }}
  <div class="d-flex justify-content-between">
    <a href="{{ url_for('list_accounts') }}" class="btn btn-outline-secondary">Back</a>
    <button type="submit" class="btn btn-primary">Save</button>
  </div>
</form>
{% endblock %}
```

### 7.3 Template rules
- **Every link and asset uses `url_for`**: `url_for('view_cart')`, `url_for('static', path='img/logo.png')`. No hard-coded `/static/...` or `/cart/view` strings.
- **No logic beyond display.** Totals, counts, permissions and statuses are worked out in the service and passed in. A template may do `{{ item.quantity * item.unit_price | money }}` at most.
- **Autoescaping stays on.** Never use `|safe` on anything that came from a user or a database.
- **Context variable names are `snake_case`** and describe the content: `accounts`, `order`, `cart_total`, `stats`. Pass a small dict or dataclass (`stats`) rather than ten loose totals.
- Indent template markup by 2 spaces. Use `{# comments #}` in templates, not `<!-- -->` (HTML comments ship to the browser).
- Empty states are handled explicitly: `{% for order in orders %}…{% else %}<p>No orders yet.</p>{% endfor %}`.
- Repeated markup becomes a macro (`macros/ui.html`: status badge, stat card, pagination) or a partial.
- Email bodies are templates in `templates/emails/`, rendered with the same environment. No HTML strings built in Python.

---

## 8. HTML & CSS style

### 8.1 HTML
- Semantic elements: `<header>`, `<nav>`, `<main>`, `<section>`, `<footer>`, `<table>` for tabular data. One `<h1>` per page.
- Every `<input>` has a `<label for>` matching its `id`. Use the right `type`: `email`, `number` (with `min`/`step`), `password`, `tel`.
- Every `<img>` has a meaningful `alt` (empty `alt=""` only for decoration).
- Buttons that submit are `type="submit"`; buttons that don't are `type="button"`. A "Back" control is a link (`<a>`), not a submit button with `onclick`.
- Add `required`, `minlength`, `maxlength` and `min` in HTML for quick feedback, **and** validate on the server, which is what actually counts.
- No inline `style="…"` and no inline `onclick="…"`. Styles go in CSS, behaviour in `static/js`.

### 8.2 CSS
- Bootstrap 5 handles the grid, spacing and components. Use its utility classes (`d-flex`, `gap-3`, `mb-4`) before writing custom CSS.
- Custom styles live in `static/css/main.css` (+ `admin.css` if needed), never in `<style>` blocks in templates.
- Brand values are CSS custom properties, defined once:
  ```css
  :root {
    --color-primary: #ff3c3c;
    --color-text: #1c2a4a;
    --color-muted: #6c757d;
    --radius-lg: 20px;
    --shadow-soft: 0 20px 40px rgb(0 0 0 / 0.08);
    --font-body: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  }
  ```
- Class names are `kebab-case` and describe the thing, not its look: `.account-row`, `.account-card__price`, `.stat-card`. Don't override Bootstrap class names (`.btn`) globally; extend with your own (`.btn-pill`).
- Mobile first: base styles for small screens, `@media (min-width: …)` to enhance. Test at 375px wide.
- File order inside `main.css`: variables → base/typography → layout → components → utilities → media queries, with a comment header per section.
- Units: `rem` for font sizes and spacing, `px` only for borders and shadows.

### 8.3 JavaScript
- Vanilla, small and in `static/js/main.js`, loaded with `defer`.
- Attach behaviour with `data-` attributes and `addEventListener`, not inline handlers:
  ```html
  <form method="post" action="…" data-confirm="Delete this account?">
  ```
  ```js
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!confirm(form.dataset.confirm)) event.preventDefault();
    });
  });
  ```
- The page must still work if the JS fails to load.

---

## 9. Python coding style

### 9.1 Tooling
- Ruff for lint and format via pre-commit. Default line length (88).
- Type hints on every function signature, including return types. Modern syntax: `list[str]`, `str | None`, not `List`, `Optional`.
- f-strings for formatting; `%s` placeholders inside `logger` calls.

### 9.2 Naming
| Thing | Convention | Example |
|---|---|---|
| Modules, functions, variables | `snake_case` | `cart_service.py`, `get_or_create_cart` |
| Models, schemas, classes | `PascalCase`, singular | `User`, `OrderItem`, `CartStatus` |
| Form / input schemas | `<Thing>Form` or `<Thing>Create` / `<Thing>Update` | `LoginForm`, `AccountCreate` |
| JSON output schemas | `<Thing>Out` | `OrderOut` |
| Constants | `UPPER_SNAKE_CASE` | `CART_LIFETIME_MINUTES = 50` |
| Enums | `str, Enum`, members match stored value | `class OrderStatus(str, Enum): PENDING = "PENDING"` |
| Private helpers | leading underscore | `_cart_total` |
| Tables | plural `snake_case` | `users`, `cart_items` |
| Templates | `snake_case.html` | `account_form.html` |
| Cookies / session keys | `snake_case`, constant-defined | `AUTH_COOKIE = "access_token"` |

### 9.3 Imports
Grouped (stdlib → third-party → local) and sorted by Ruff. Import the names you need instead of repeating long dotted paths (`from app.models.accounts import Account`, not `app.models.Account` everywhere). No duplicate or unused imports.

### 9.4 Module layout
1. Module docstring: what it's for and any important rule.
2. Imports.
3. `logger = logging.getLogger(__name__)`.
4. Constants, each with a comment explaining the value.
5. Private helpers, then public functions.

Long modules use section dividers:

```python
# --------------------------------------------------------------------------
# Checkout
# --------------------------------------------------------------------------
```

### 9.5 Functions & comments
- Short and single-purpose; split past ~40 lines.
- Docstrings where behaviour or return values aren't obvious.
- Pass `now` into time-dependent logic so tests can fix the clock.
- Return early on invalid input.
- Comment the why: *"Snapshot the price so later price changes don't rewrite old orders."*
- No commented-out code, no debug `print()`.

---

## 10. Database conventions

- Primary keys: `UUID(as_uuid=True)` with `default=uuid.uuid4` for anything that appears in a URL; integers are fine for internal tables.
- Every table has `created_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text("now()"))`; mutable tables also get `updated_at` with `onupdate`.
- Store UTC; use `datetime.now(timezone.utc)`, never `datetime.utcnow()`. Convert to local time only in the `datetime` template filter.
- Foreign keys set `ondelete="CASCADE"` (or `SET NULL` deliberately) and parents that own children use `relationship(..., cascade="all, delete-orphan")`.
- Statuses are `str` Enums stored with `SqlEnum`.
- **Money is an integer in minor units** (`price_kobo`, `amount_minor`) or `Numeric(12, 2)`. Never `Float`. Cart and order items snapshot `unit_price` at the time they're added.
- `nullable=False` by default. Add `unique` and indexes for lookups and sort columns.
- Soft rules become DB rules where possible (`CheckConstraint("amount_in_stock >= 0")`).
- **Alembic owns the schema.** Every model change gets a migration with a clear message: `alembic revision --autogenerate -m "add cart expiry index"`.
- `get_db()` yields a session and closes it in `finally`. Outside requests (jobs, scripts) use `with SessionLocal() as db:`.
- One commit per logical operation. Multi-step writes run in one transaction; lock rows that are read then changed (stock) with `.with_for_update()`.
- Filter by owner in the same query as the ID: `.filter(Account.id == account_id, Account.owner_id == user.id)`.
- Aggregate queries for dashboards live in the service and return one small object (`DashboardStats`), not five separate scalar queries inline in the route.
- Don't delete rows that orders still refer to (e.g. a product that sold out): mark them inactive.

---

## 11. Security

**Cookies & sessions**
- Auth token in a cookie set with `httponly=True`, `secure=settings.cookie_secure` (true in production), `samesite="lax"`, and `max_age` matching the token expiry.
- `SessionMiddleware` secret from settings, `https_only` in production. The session holds small things only (flash messages, CSRF token, checkout name/email), never secrets.
- Logout is a `POST` that deletes the cookie and redirects.

**CSRF**
- Every state-changing form includes `{{ csrf(request) }}`, and its route depends on `verify_csrf`:
  ```python
  def get_csrf_token(request: Request) -> str:
      token = request.session.get(CSRF_SESSION_KEY)
      if not token:
          token = secrets.token_urlsafe(32)
          request.session[CSRF_SESSION_KEY] = token
      return token

  def verify_csrf(request: Request, csrf_token: str = Form("")) -> None:
      expected = request.session.get(CSRF_SESSION_KEY, "")
      if not expected or not hmac.compare_digest(csrf_token, expected):
          raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Your session expired. Please reload the page and try again.")
  ```
- Webhooks (Paystack) are exempt from CSRF and verified by signature instead.

**Passwords & codes**
- bcrypt via `passlib.CryptContext(schemes=["bcrypt"], deprecated="auto")`. `Field(min_length=8, max_length=64)`; confirm-password checked with a `model_validator(mode="after")`.
- Login failures always say "Invalid email or password" whether the email exists or not.
- OTPs: generate with `secrets`, compare with `hmac.compare_digest`, ~5 minute lifetime, single use, invalidate older codes, rate-limit sending and verifying.
- Rate-limit login and registration per IP and per email; respond `429` with a friendly page.

**Access**
- Every admin route depends on `require_user` (or `require_admin`). Every query on owned data filters by owner. Return 404, not 403, for other people's records.
- Registration pages that create admins are closed or protected in production. Create the first admin with a script.
- Only redirect to `next` URLs that are relative paths on this site.

**Data**
- Secrets only in `.env` → `settings`. `.env.example` lists every key with no values.
- Never log passwords, tokens, OTPs or full payment responses. Log IDs and references.
- Payments: verify server-side with the provider (or a signed webhook) before marking anything paid, check the amount matches, and make "mark as paid" idempotent so a refresh or a repeat webhook can't create a second order.
- CSV exports: prefix cells starting with `=`, `+`, `-` or `@` to stop formula injection.

---

## 12. Errors, logging & error pages

```python
# errors.py
def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    def http_error(request: Request, exc: StarletteHTTPException):
        if request.url.path.startswith("/api/"):
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
        template = "errors/404.html" if exc.status_code == 404 else "errors/error.html"
        return templates.TemplateResponse(
            request, template, {"status_code": exc.status_code, "detail": exc.detail},
            status_code=exc.status_code,
        )

    @app.exception_handler(Exception)
    def unhandled_error(request: Request, exc: Exception):
        logger.exception("Unhandled error on %s", request.url.path)
        return templates.TemplateResponse(request, "errors/500.html", status_code=500)
```

- Browsers always get a styled HTML error page. `/api/` paths get JSON. Nobody sees a stack trace.
- Expected user mistakes (bad form input, out of stock) are **not** exceptions: re-render the form with a message, or flash and redirect.
- `logger = logging.getLogger(__name__)` everywhere; `logger.exception` inside `except` for tracebacks; no `print()`.
- Critical vs non-critical side effects:
  ```python
  # A failed welcome email must not break a successful sign-up.
  try:
      email.send_welcome(user.email)
  except EmailError:
      logger.warning("Welcome email failed for user %s", user.id, exc_info=True)
  ```
- Integrations convert provider errors to one app exception, raised `from` the original.

---

## 13. External services

Every integration module follows the same shape:

```python
"""The only module that talks to Paystack. Everything else calls these functions."""
import httpx

from app.config import settings

BASE_URL = "https://api.paystack.co"
TIMEOUT = httpx.Timeout(10.0)  # seconds; Paystack normally answers in < 2s


class PaymentError(Exception):
    """Anything that went wrong talking to Paystack."""


def initialize_payment(email: str, amount_minor: int, reference: str, callback_url: str) -> str:
    """Start a payment. Returns the URL to redirect the customer to."""
    try:
        response = httpx.post(
            f"{BASE_URL}/transaction/initialize",
            json={"email": email, "amount": amount_minor, "reference": reference, "callback_url": callback_url},
            headers={"Authorization": f"Bearer {settings.paystack_secret_key}"},
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        body = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise PaymentError("Could not start payment") from exc
    if not body.get("status"):
        raise PaymentError(body.get("message", "Payment initialisation failed"))
    return body["data"]["authorization_url"]
```

- Every network call has a timeout.
- Keys and URLs come from `settings`, never `os.getenv` or `load_dotenv()` inside the module.
- Generate our own payment `reference` and store a `Payment` row **before** redirecting to the provider, so the callback can look it up.
- Retry only retryable errors (timeouts, 429, 5xx) with backoff.
- AI: a client module with timeouts and a fallback model, prompts in `prompts.py`, one in-flight request per user.

---

## 14. JSON endpoints (when a page needs them)

Most of the app is pages. When JSON is genuinely needed (webhooks, a live search box, a polling widget):
- Put them in `routers/api/` under the `/api` prefix.
- Declare `response_model` and an explicit `status_code` (`201` create, `204` delete).
- Bound list endpoints: `limit: int = Query(20, ge=1, le=100)`, `offset: int = Query(0, ge=0)`.
- Errors are `HTTPException` with a short message; webhooks verify the provider's signature header before reading the body.

---

## 15. Testing

- pytest with `TestClient`, a separate test database (override `get_db` in `conftest.py`), and fixtures for a logged-in client.
- Override `verify_csrf` in tests that aren't about CSRF; keep one test that proves a missing token gets `403`.
- Page tests check status, content type and key content:
  ```python
  def test_cart_page_shows_items(client, cart_with_item):
      response = client.get("/cart")
      assert response.status_code == 200
      assert "text/html" in response.headers["content-type"]
      assert "TikTok account" in response.text
  ```
- Form tests check both paths:
  ```python
  def test_create_account_redirects_on_success(admin_client):
      response = admin_client.post("/admin/accounts", data={...}, follow_redirects=False)
      assert response.status_code == 303
      assert response.headers["location"].endswith("/admin/accounts")

  def test_create_account_rerenders_with_errors(admin_client):
      response = admin_client.post("/admin/accounts", data={"name": "", "price": "-1"})
      assert response.status_code == 400
      assert "is-invalid" in response.text
  ```
- Auth tests: an anonymous request to an admin page gets a `303` to `/login?next=...`; a user can't see or change another user's records (404).
- Service tests run without HTTP: totals, stock rules, payment verification with the Paystack module mocked.
- Every rule gets tests for when it applies, when it doesn't, and the exact boundaries. Bug fixes come with a test that would have caught the bug.
- Test names describe behaviour: `test_expired_cart_is_not_reused`.
- Never delete or weaken a failing test to get green.

---

## 16. Config, tooling & deployment

**`config.py`**

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    app_name: str = "My App"
    base_url: str = "http://localhost:8000"
    database_url: str
    secret_key: str                      # signs JWTs
    session_secret_key: str              # signs the session cookie
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    cookie_secure: bool = True           # set False only for local http
    paystack_secret_key: str = ""
    resend_api_key: str = ""


settings = Settings()
```

- Missing required variables stop the app at start-up. That's the point.
- `.gitignore` from day one: `.venv/`, `__pycache__/`, `*.py[oc]`, `.env`, `.DS_Store`, `*.egg-info`, `build/`, `dist/`, local DB files, editor folders.
- `.pre-commit-config.yaml`: `ruff-check --fix`, `ruff-format`, `pytest`.
- Dockerfile:
  ```dockerfile
  FROM python:3.12-slim
  RUN pip install uv
  WORKDIR /app
  COPY pyproject.toml uv.lock ./
  RUN uv sync --frozen --no-cache
  COPY . .
  CMD ["sh", "-c", "uv run alembic upgrade head && uv run uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
  ```
- `compose.yaml`: app + `postgres` with a named volume; credentials from `.env`.
- `--proxy-headers` so `request.url_for` builds `https://` links behind Render/Railway.
- Scheduled jobs (expire carts, clean old OTPs) live in `app/jobs/`, are idempotent and log what they did.

---

## 17. Anti-patterns I've left behind

| Instead of… | Do… |
|---|---|
| `Jinja2Templates(directory="app/templates/admin")` inside every route | One `templates` in `templating.py`, imported everywhere |
| `TemplateResponse("x.html", {"request": request, ...})` | `TemplateResponse(request, "admin/x.html", {...})` |
| `<style>` blocks in `layout.html`, `style="…"` attributes | `static/css/main.css` + CSS variables |
| `onclick="window.history.back()"` on a submit button | An `<a href>` back link |
| `<label for="text">` on every field, `type="text"` for prices | Matching `for`/`id`, correct input types |
| Hard-coded `/static/cart.png`, `/cart/view` | `url_for(...)` |
| `/Dashboard` capitalised routes | Lowercase `/admin/dashboard` |
| `request.session["message"] = ...` popped manually per page | `flash()` + `_flash.html` partial |
| Returning a dict / JSON from a page route on failure | Re-render the page or flash + redirect |
| 401 JSON when a browser isn't logged in | `303` redirect to `/login?next=…` |
| Forms without CSRF tokens | `{{ csrf(request) }}` + `verify_csrf` |
| `GET /logout` | `POST /logout` |
| Cookie without `secure` / `samesite` | `httponly`, `secure`, `samesite="lax"`, `max_age` |
| `SessionMiddleware(secret_key="your_secret_key_here")` | Secret from `settings` |
| Five aggregate queries inline in the dashboard route | `dashboard_service.get_stats()` returning one object |
| `os.getenv` / `load_dotenv()` in a service | `settings.<field>` |
| `requests.post(...)` with no timeout | `httpx` with a timeout, wrapped in an integration module |
| `print("Paystack Response:", response)` | `logger.info("Payment %s initialised", reference)` |
| `Float` prices, `amount * 100` sprinkled around | Integer minor units + `money` filter |
| Creating the order before checking stock, deleting the product when stock hits 0 | Lock and check stock first, in one transaction; mark sold-out items inactive |
| Verify route that can run twice and double-order | Idempotent verify keyed on the payment reference |
| `Base.metadata.create_all()` alongside Alembic | Migrations only |
| `.dict()`, `class Config:` | `.model_dump()`, `model_config = SettingsConfigDict(...)` |
| `datetime.utcnow()` | `datetime.now(timezone.utc)` |
| `random.randint` codes compared with `==` | `secrets` + `hmac.compare_digest` |
| Fetch by ID, check owner afterwards | Filter by ID **and** owner in the query |
| Committing `.venv`, `__pycache__`, `.DS_Store` | `.gitignore` from day one |
| File names with spaces, images called `3pic.png` | `snake_case`, descriptive names |
| Commits like `not perfect`, `fixes` | Specific conventional commits |

---

## 18. Git & commits

- Branch per change: `feat/cart-expiry`, `fix/payment-double-order`, `style/checkout-page`.
- Commit after each working, tested step. One logical change per commit.
- Conventional messages, imperative mood:
  - `feat(cart): expire inactive carts after 50 minutes`
  - `fix(payment): make verify idempotent on reference`
  - `style(admin): move dashboard styles into admin.css`
  - `chore(db): add migration for order status index`
- Before committing: Ruff and tests pass; `git diff --staged` checked for secrets, prints and junk files.
- Never commit `.env` or real credentials. If one is ever committed, rotate it; deleting the file isn't enough.
- Never rewrite shared history.

## 19. README

Every repo's README has:
1. One-paragraph description + live link.
2. Features.
3. Tech stack.
4. Setup: clone → `uv sync` → copy `.env.example` to `.env` → `alembic upgrade head` → `uv run python scripts/create_admin.py` → `uv run fastapi dev app/main.py`.
5. Running tests.
6. Main pages / routes and who can see them.
7. Deployment notes (env vars, build and start commands).

Non-obvious decisions go in `docs/DECISIONS.md`: date, decision, options considered, reason.

---

## 20. Definition of done

- [ ] Structure, naming and layers follow this file
- [ ] Page routes render via the shared `templates`; successful POSTs redirect with `303`
- [ ] Forms: CSRF token, server-side validation, errors re-rendered with submitted values
- [ ] Templates extend `base.html`, use `url_for`, contain no business logic or inline styles
- [ ] Admin pages require login; owned data filtered by owner
- [ ] No secrets, prints, commented-out code or magic numbers
- [ ] External calls have timeouts and go through one integration module
- [ ] Migration added for any model change
- [ ] Tests cover success, validation failure, auth redirect and edge cases; all pass
- [ ] `ruff check` and `ruff format` pass
- [ ] README / `.env.example` / `DECISIONS.md` updated if behaviour or config changed
- [ ] Committed on a feature branch with a clear message