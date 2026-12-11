# Decisions

## 2026-12-11: Random sign-in codes instead of TOTP

**Decision:** Codes come from `secrets.randbelow`, are stored as an HMAC (keyed by `SECRET_KEY`, bound to the user id) in `sign_in_codes`, and are deleted on use.

**Options considered:** Keep the per-user TOTP secret (`pyotp`) with a 5-minute step.

**Reason:** The TOTP secret sat in plain text in `users.otp_secret`, so anyone who could read the table could mint valid codes. Within one time step every request also returned the *same* code, so "send a new code" didn't actually replace anything. A random code per request fixes both.

## 2026-12-11: Wrong guesses burn the code

**Decision:** A code is deleted after 5 wrong guesses (`MAX_FAILED_CODE_ATTEMPTS`), on top of per-IP and per-email rate limits.

**Reason:** The old flow only limited guesses per IP, so an attacker rotating IPs could keep guessing at a six-digit code.

## 2026-12-11: The JSON auth API was removed

**Decision:** `/auth/register`, `/auth/request-otp`, `/auth/verify-otp` and `/auth/me`, the bearer-token dependency and the `auth.html` JS console were deleted. The legacy `/ui` and `/auth/ui` redirects went with them.

**Options considered:** Keep them under `/api/`.

**Reason:** No page or client uses them; the HTML pages cover the whole flow. CLAUDE.md asks for JSON endpoints only when genuinely needed. Add them back under `/api/` when the model-prediction API needs authenticated clients.

## 2026-12-11: The global rate-limit middleware was removed

**Decision:** Rate limits apply only to the routes that can be abused (sign-up, code requests, code guesses), per IP and per email.

**Reason:** The global limiter counted every static file, returned JSON 429s to browsers, and existed mainly to feed the removed JS console's `X-RateLimit-*` display.

## 2026-12-11: Sign-in doesn't reveal whether an email has an account

**Decision:** Requesting a code always shows "If an account uses that email, a sign-in code is on its way."

**Reason:** "We couldn't find an account with that email" let anyone check who had signed up. Sign-up still says an email is taken, since there's no way to avoid that on a registration form.

## 2026-12-11: The pending email lives in the session

**Decision:** Between "send code" and "enter code" the email is stored in the signed session, not in a hidden form field.

**Reason:** A hidden field could be edited to aim guesses at another account. The session also lets both steps redirect (Post/Redirect/Get) instead of rendering on POST.

## 2026-12-11: Emails keep inline styles

**Decision:** `templates/emails/*.html` use inline `style="…"`, against the usual no-inline-styles rule.

**Reason:** Most mail clients strip `<link>` and many strip `<style>`. Every email also has a plain-text `.txt` twin.

## 2026-12-11: Form macro takes explicit attributes

**Decision:** `macros/forms.html` `field()` takes `autocomplete`, `inputmode`, `minlength`, `maxlength`, `pattern` and `autofocus` as parameters instead of one raw `attrs` string.

**Reason:** With autoescaping on, a raw `attrs='step="0.01"'` string renders as `step=&#34;0.01&#34;` and silently breaks; the only other fix would be `|safe`.

## 2026-12-11: Verification enum values are upper case

**Decision:** Migration `0003` renamed the Postgres enum `verifiedrole` to `verification_status`, with values `VERIFIED` / `UNVERIFIED`.

**Reason:** SQLAlchemy stores enum *member names*. CLAUDE.md wants member names to match the stored value, so the values had to match the upper-case names.

## 2026-12-11: Account page lives at `/admin/account`

**Decision:** Pages behind login live in `routers/admin/` with an `/admin/...` prefix, per CLAUDE.md. There's only one such page, so there is no `admin_base.html` sidebar layout yet.

**Reason:** Follows the house layout without building a sidebar for a single page.
