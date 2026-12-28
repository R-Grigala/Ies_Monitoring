# API Inventory (Implemented)

ეს დოკუმენტი აღწერს **ამჟამად იმპლემენტირებულ** API-ებსა და UI-ს. დაგეგმილი ფუნქციონალი მონიშნულია ცალკე.

Base URL: `http://localhost:5000/api`  
Swagger UI: `http://localhost:5000/docs/`

Flask-RESTX mounting: `Api` has no URL `prefix`; each namespace uses `path="/api"` and resource routes include the segment (e.g. `/auth/login`, `/seismic_events/`). Public paths stay `/api/...`.

---

## Implementation Status

| მოდული | სტატუსი |
|--------|---------|
| Auth (login/register/refresh/logout/reset) | Implemented |
| Accounts (profile + user admin) | Implemented |
| Service accounts + API keys (`/api/services`) | Implemented |
| Recipients (`/api/recips`) | Implemented |
| Seismic Events (`/api/seismic_events`) | Implemented |
| Publish Events (`/api/publish_events`) | Implemented |
| Seismic Stations (`/api/seismic_stations`) | Implemented |
| Permissions models + seed + runtime checks | Implemented |
| Permissions REST catalog (list/create/delete) | Implemented |
| User permission grant/revoke on accounts | Implemented |
| Register with optional permissions | Implemented |
| `PUT /api/auth/change_password` | Implemented |
| `GET /api/health` | Planned |
| SeisComP ingest / Push / Redis / Celery | Planned |

Seismic Events UI/API დეტალური აღწერა: [`10-seismic-events.md`](10-seismic-events.md).

---

## Authentication methods

| მეთოდი | Header / Cookie | გამოყენება |
|--------|-----------------|------------|
| JWT Access | `Authorization: Bearer <token>` | Web UI და მომხმარებლის API |
| JWT Refresh | HttpOnly cookie (`path=/api/auth`) | მხოლოდ `/api/auth/refresh` |
| Service API Key | `X-API-Key: ies_...` | Service accounts; უფლებები `service_permissions`-იდან |

ბევრი admin endpoint მხარდაჭერილია **JWT ან API key**-ით (`require_permissions`).

---

## Auth — `/api/auth`

| Method | Path | Auth | Notes |
|--------|------|------|--------|
| POST | `/api/auth/register` | JWT/API key + `can_users` | Admin creates users. Body: `first_name`, `last_name`, `email`, `password`, `passwordRepeat`, optional `permission_codes` / `permissions`. Granting codes on create also requires **`can_permissions`**. Error `email_already_registered` if email exists |
| POST | `/api/auth/login` | Public | `access_token`, `token_type`, `expires_in`. Refresh in HttpOnly cookie |
| POST | `/api/auth/refresh` | Refresh cookie | Rotation + family revoke on reuse |
| POST | `/api/auth/logout` | Optional | Revokes current session; clears cookies |
| POST | `/api/auth/logout_all` | JWT | All sessions; response has `revoked_sessions` |
| POST | `/api/auth/request_reset_password` | Public | Body: `email`. 60s cooldown (`users.last_sent_email`) |
| PUT | `/api/auth/reset_password` | Public | Body: `token`, `password`, `retype_password`. itsdangerous URL token, TTL 300s |
| PUT | `/api/auth/change_password` | JWT | Body: `current_password`, `password`, `retype_password`. Validates policy; revokes all refresh sessions and clears cookies |

Password policy: min 6 chars, upper + lower + digit + special. Hashing: Werkzeug.

---

## Accounts — `/api/accounts`

| Method | Path | Auth | Notes |
|--------|------|------|--------|
| GET | `/api/accounts/ourself` | JWT | Profile + flags `can_users`, `can_permissions`, `can_recips`, `can_event_view`, `can_event_edit`, `can_event_publish` |
| PUT | `/api/accounts/ourself` | JWT | Own `first_name`, `last_name` |
| GET | `/api/accounts/` | JWT/API key + `can_users` | `{ items, total }` |
| GET | `/api/accounts/<uuid>` | JWT/API key + `can_users` | Single user |
| PUT | `/api/accounts/<uuid>` | JWT/API key + `can_users` | `first_name`, `last_name`, `email`, `is_active`. Cannot deactivate self |
| DELETE | `/api/accounts/<uuid>` | JWT/API key + `can_users` | Hard delete when FK allows. Cannot delete self |

### User permission assignment

| Method | Path | Auth | Notes |
|--------|------|------|--------|
| GET | `/api/accounts/<uuid>/permissions` | JWT/API key + **`can_permissions`** | User's active permissions |
| POST | `/api/accounts/<uuid>/permissions` | **`can_permissions`** | Grant. Body: `permission_codes` and/or `permission_ids` (or `permissions` codes array). Soft history: re-grant creates new row |
| DELETE | `/api/accounts/<uuid>/permissions/<code>` | **`can_permissions`** | Soft revoke (`degranted_at`). Cannot revoke own `can_users` / `can_permissions` |

GET `/api/accounts/<uuid>` also returns `permissions: ["can_recips", ...]` for active codes when the caller has `can_users`.

---

## Permissions catalog — `/api/permissions`

Catalog management is separate from user assignment.

| Method | Path | Auth | Notes |
|--------|------|------|--------|
| GET | `/api/permissions/` | JWT/API key + `can_permissions` **or** `can_users` | Catalog list (assignment UI needs `can_permissions` to grant; list readable by `can_users` if needed). `{ items, total }` |
| POST | `/api/permissions/` | JWT/API key + `can_permissions` | Create. Body: `code`, `name`, optional `description`. Re-activates soft-deleted same `code` (200). Conflict if active duplicate (409) |
| GET | `/api/permissions/<code_or_id>` | `can_permissions` or `can_users` | Single permission by code or numeric id |
| DELETE | `/api/permissions/<code_or_id>` | `can_permissions` | Hard delete if unassigned; otherwise soft-deactivate (`is_active=false`) while referenced |

UI: `/permissions` page, catalog create/delete, and **user permission assignment** all require `can_permissions`. `can_users` alone can edit accounts but cannot grant/revoke codes.

---

## Services — `/api/services`

Service accounts hold hashed API keys and assigned permissions (`service_permissions`).

| Method | Path | Auth | Notes |
|--------|------|------|--------|
| GET | `/api/services/` | JWT/API key + `can_users` | List services + active permission codes |
| POST | `/api/services/` | JWT/API key + `can_users` | Register service. Body: `name`, optional `description`, `permissions` (array of codes). Returns **one-time** `api_key` |
| DELETE | `/api/services/<uuid>` | JWT/API key + `can_users` | Delete service + permission assignments |

Raw API key is shown only once at registration (`api_key_hash` is stored).

---

## Recipients — `/api/recips`

| Method | Path | Auth | Notes |
|--------|------|------|--------|
| GET | `/api/recips/` | JWT/API key + `can_recips` **or** `can_recips_read` | List with nested emails/numbers |
| GET | `/api/recips/<id>` | same | Detail |
| POST | `/api/recips/` | JWT/API key + `can_recips` | Create |
| PUT | `/api/recips/<id>` | `can_recips` | Update |
| DELETE | `/api/recips/<id>` | `can_recips` | Delete + cascade channels |
| POST | `/api/recips/<id>/emails` | `can_recips` | Add email |
| PUT | `/api/recips/emails/<email_id>` | `can_recips` | Update email |
| DELETE | `/api/recips/emails/<email_id>` | `can_recips` | Remove email |
| POST | `/api/recips/<id>/numbers` | `can_recips` | Add phone (`+9955XXXXXXXX`) |
| PUT | `/api/recips/numbers/<number_id>` | `can_recips` | Update phone |
| DELETE | `/api/recips/numbers/<number_id>` | `can_recips` | Remove phone |

---

## Seismic Events — `/api/seismic_events`

Requires JWT or API key with **`can_event_view`**, **`can_event_edit`**, or **`can_event_publish`** for read endpoints. Write endpoints require **`can_event_edit`**. Editors and publishers can also read.

| Method | Path | Auth | Notes |
|--------|------|------|--------|
| GET | `/api/seismic_events/` | `can_event_view` / `can_event_edit` / `can_event_publish` | გვერდებად. პარამეტრები: `limit` (ნაგულისხმევი 100, მაქს. 200), `offset` (ნაგულისხმევი 0), `sort` (`time` ნაგულისხმევი, `magnitude` = ML, თუ არა და პირველი ჩაწერილი, `depth`, `type`, `published`; ცარიელი მნიშვნელობები ბოლოში), `order` (`desc` ნაგულისხმევი, `asc`). პასუხი: `items`, `total`, `limit`, `offset` |
| POST | `/api/seismic_events/filter` | `can_event_view` / `can_event_edit` / `can_event_publish` | Filter by body fields: `event_id` (exact), `event_query` (substring on id or iesdata_id), `iesdata_id` (ზუსტი მთელი რიცხვი), `seiscomp_oid`, `location`, `area`, `magnitude` (code), `magnitude_min`, `magnitude_max`, `magnitudes` (list of `{magnitude, magnitude_min, magnitude_max}` for AND), `depth_min`, `depth_max`, `date_from`, `date_to`. All optional; AND combined. `seiscomp_oid`, `location`, `area` are substring matches. `limit` (ნაგულისხმევი 100, მაქს. 200), `offset` (ნაგულისხმევი 0), `sort` და `order` როგორც სიაში (ნაგულისხმევად უახლესი პირველი). პასუხი: `items`, `total` (ყველა დამთხვევა), `limit`, `offset` |
| POST | `/api/seismic_events/` | `can_event_edit` | Create. Required: `origin_time`, `latitude`, `longitude`. Optional: `depth`, `iesdata_id` (დადებითი მთელი რიცხვი), `seiscomp_oid`, `location_ge`, `location_en`, `area`, `is_automatic` (default false). **UI also requires `depth`.** |
| GET | `/api/seismic_events/event_id=<id>` | `can_event_view` / `can_event_edit` / `can_event_publish` | ერთი მიწისძვრა რიცხვითი id-ით (`is_published`, `published_at`) |
| GET | `/api/seismic_events/seiscomp_oid=<oid>` | `can_event_view` / `can_event_edit` / `can_event_publish` | ერთი მიწისძვრა ზუსტი `seiscomp_oid`-ით. იგივე სხეული, რაც `GET /<id>`. არ არსებობისას 404. OID-ში `/` დასაშვებია |
| GET | `/api/seismic_events/iesdata_id=<id>` | `can_event_view` / `can_event_edit` / `can_event_publish` | ერთი მიწისძვრა ზუსტი რიცხვითი `iesdata_id`-ით, მაგ. `/api/seismic_events/iesdata_id=539870`. იგივე სხეული, რაც `GET /<id>`. არ არსებობისას 404 |
| PUT | `/api/seismic_events/event_id=<id>` | `can_event_edit` | ნაწილობრივი განახლება: გამოტოვებული ველი არ იცვლება; `null` ასუფთავებს `depth`, `iesdata_id`, `seiscomp_oid`, `location_ge`, `location_en`, `area`; `null` `origin_time`/`latitude`/`longitude`-ზე — 400. თუ body-ში `is_automatic` არ არის, მიწისძვრა გადათვლილი ხდება (`is_automatic=false`); ავტომატურად დასატოვებლად ცალსახად უნდა გაიგზავნოს |
| DELETE | `/api/seismic_events/event_id=<id>` | `can_event_edit` | Delete event + cascade magnitudes/beachball |
| GET | `/api/seismic_events/magnitude_types` | `can_event_view` / `can_event_edit` / `can_event_publish` | Magnitude catalog (ML, MW, …) |
| POST | `/api/seismic_events/<id>/magnitudes` | `can_event_edit` | Add magnitude. Required: `value` + (`magnitude_id` or `magnitude_code`) |
| PUT | `/api/seismic_events/magnitudes/<em_id>` | `can_event_edit` | Update value and/or magnitude type |
| DELETE | `/api/seismic_events/magnitudes/<em_id>` | `can_event_edit` | Remove magnitude from event |
| GET | `/api/seismic_events/<id>/beachball` | `can_event_view` / `can_event_edit` / `can_event_publish` | Get beachball (404 if none) |
| POST | `/api/seismic_events/<id>/beachball` | `can_event_edit` | Create beachball (one per event; 409 if exists). `strike`/`dip`/`rake` must be **all three or none**. When all three are set, generates `/static/beachballs/beachball_<id>.png` and stores path (client `beachball_path` ignored) |
| PUT | `/api/seismic_events/<id>/beachball` | `can_event_edit` | Update mechanism: `strike`/`dip`/`rake` must be **all three or none**; regenerates PNG when all three present |
| DELETE | `/api/seismic_events/<id>/beachball` | `can_event_edit` | Remove beachball row and generated PNG |

---

## Seismic Stations — `/api/seismic_stations`

წაკითხვას სჭირდება **`can_station_view`** ან **`can_station_edit`**; ჩაწერას — **`can_station_edit`** (JWT ან სერვისის API key). `(network_code, station_code)` უნიკალურია; ორივე ინახება დიდი ასოებით და არ შეიძლება შეიცავდეს space-ს.

| Method | Path | Auth | Notes |
|--------|------|------|--------|
| GET | `/api/seismic_stations/` | view | სია დალაგებული ქსელით, შემდეგ სადგურის კოდით. Query: `limit` (default 100, max 500), `offset`, `network_code` (ზუსტი), `status`, `station_type` (ზუსტი), `is_visible`, `q` (`station_code`-ის ან `location`-ის ნაწილი). Response: `items`, `total`, `limit`, `offset` |
| POST | `/api/seismic_stations/` | edit | Body: `station_code`, `network_code`, `latitude`, `longitude` (სავალდებულო); `location`, `elevation` (მ), `open_date`, `close_date` (`YYYY-MM-DD`), `station_type`, `status` (`active` \| `inactive` \| `maintenance`, default `active`), `is_visible` (default `true`). დუბლიკატ კოდზე `409` |
| GET | `/api/seismic_stations/<id>` | view | ერთი სადგური |
| PATCH | `/api/seismic_stations/<id>` | edit | ნაწილობრივი განახლება: იცვლება მხოლოდ გაგზავნილი ველები; `null` ასუფთავებს არასავალდებულო ველებს; სავალდებულო ველზე, `status`-ზე ან `is_visible`-ზე `null` → `400`; `close_date` < `open_date` → `400`. დუბლიკატ კოდზე `409` |
| DELETE | `/api/seismic_stations/<id>` | edit | სადგურის წაშლა |
| GET | `/api/published_stations/` | Public (no auth) | სადგურები `is_visible = true`-ით, დალაგებული კოდით. თითოეულს აქვს მხოლოდ `station_code`, `open_date`, `close_date`, `location`, `latitude`, `longitude`; კოორდინატები სერვერზე მრგვალდება 0.1°-მდე. Response: `items`, `total`. იყენებს საჯარო გვერდი `/<lang>/published_stations` |

ყველა სადგური აბრუნებს `last_editor` / `last_edited_at`-საც (პირველ რედაქტირებამდე — შემქმნელი და `created_at`) სვეტებისთვის „ბოლო რედაქტორი / ბოლო რედაქტირება (UTC)“.

---

## Publish Events — `/api/publish_events`

Publish/unpublish require JWT or API key with **`can_event_publish`**. List is public.

| Method | Path | Auth | Notes |
|--------|------|------|--------|
| GET | `/api/publish_events/` | Public (no auth) | List published events by earthquake time (`origin_time`), newest first. Query: `limit` (default 100, max 200). Response: `items`, `total` (all published), `limit`; each item includes nested seismic `event` without the audit fields (`created_by`, `updated_by`, `updated_at`). Used by the public page `/<lang>/published_events` |
| POST | `/api/publish_events/publish/<id>` | `can_event_publish` | Publish/update on WordPress (no body). WP `id` = our event id; `type` = `A`/`M` from `is_automatic`; `description_*` and `region_*` both from `location_*`; mag prefers ML. Upserts `published_events` |
| `can_station_view` | სეისმური სადგურების სიის ნახვა |
| `can_station_edit` | სეისმური სადგურების შექმნა/განახლება/წაშლა |
| POST | `/api/publish_events/unpublish/<id>` | `can_event_publish` | Unpublish from WordPress and delete `published_events` row |

---

## Seeded permissions

| Code | Usage |
|------|--------|
| `can_users` | Register users, accounts admin, services; read catalog list |
| `can_permissions` | Permissions page, catalog create/delete, grant/revoke on users (and on register) |
| `can_recips` | Full recipients write + Notify UI |
| `can_recips_read` | Read-only recipients (typical for service API keys) |
| `can_event_view` | View seismic events, magnitudes, beachballs |
| `can_event_edit` | Create/update/delete seismic events, magnitudes, beachballs |
| `can_event_publish` | Publish/unpublish seismic events to WordPress (JWT or service API key); also allows read of seismic events for the details publish UI |

Admin seed (`flask populate_db`):

- email: `roma.grigalashvili@iliauni.edu.ge`
- password: `PASSWORD` (change before production)
- all seeded permissions assigned (including `can_event_view`, `can_event_edit`, `can_event_publish`)
- magnitude catalog: ML, MB, MS, MD, MW, K, MPV, MLH, MC, MLV, M

---

## Implemented data models

| Table | Purpose |
|-------|---------|
| `users` | Identity users |
| `permissions` | Permission catalog |
| `user_permissions` | User ↔ permission grants (with degrant history) |
| `refresh_tokens` | Refresh token sessions / rotation |
| `services` | Service accounts + API key hash/prefix |
| `service_permissions` | Service ↔ permission grants |
| `recips` | Notification recipients |
| `recip_emails` | Recipient emails |
| `recip_numbers` | Recipient phones |
| `seismic_events` | Earthquake events |
| `magnitudes` | Magnitude type catalog |
| `event_magnitudes` | Event ↔ magnitude values |
| `event_beachball` | Focal mechanism / beachball (0..1 per event) |
| `seismic_stations` | სეისმური სადგურების სია (კოდები, ადგილმდებარეობა, კოორდინატები, სიმაღლე, გახსნის/დახურვის დღე, ტიპი, სტატუსი, გამოჩენა) |
| `published_events` | WordPress publish state (0..1 per seismic event) |

---

## Web UI (server-rendered)

| Path | Purpose | Permission (navbar) |
|------|---------|---------------------|
| `/<lang>/login` | Login | Public |
| `/<lang>/accounts` | Accounts admin (+ links to Services / Permissions) | `can_users` |
| `/<lang>/registration` | Register new user (full page) | `can_users` (client-checked; API enforces) |
| `/<lang>/services` | Service registration / delete (from Accounts) | `can_users` |
| `/<lang>/permissions` | Permission catalog list/create/delete (from Accounts) | `can_permissions` only |
| `/<lang>/seismic_events` | Seismic events list, map, filters, create/edit modals | `can_event_view` / `can_event_edit` / `can_event_publish` |
| `/<lang>/seismic_events/<id>` | Event details (summary, publish panel, Overview / Magnitudes / Beachball / Map) | `can_event_view` / `can_event_edit` / `can_event_publish` |
| `/<lang>/published_stations` | სადგურების საჯარო სია: კოდი, გახსნის/დახურვის დღე, დასახლება, განედი/გრძედი (0.1°) | Public |
| `/<lang>/notify` | Recipients admin | `can_recips` |
| `/<lang>/change_password` | Change password page | Logged-in (JWT; API implemented) |
| `/<lang>/reset_password/<token>` | Reset password | Public |
| `/<lang>/forgot` (or auth forgot flow) | Request reset | Public |

Registration of users happens on `/<lang>/registration` (linked from Accounts → Add user). API: `POST /api/auth/register` with optional permissions from `GET /api/permissions/`.  
Service API keys are shown once after register on the Services page.

UI strings: EN/KA via `app/static/js/i18n.js`.

### საერთო UI კომპონენტები

**გვერდის შეტყობინებები — `window.showAlert(targetId, type, message)`** (`app/static/js/base.js`)

- `type`: Bootstrap alert-ის ტიპი — `success`, `danger`, `warning`, `info`.
- `targetId = "alertPlaceholder"` → **მცურავი შეტყობინება**. კონტეინერი არის `base.html`-ში (`#alertPlaceholder.app-floating-alerts`), `position: fixed`-ით ეკრანის ზედა ცენტრში, ამიტომ შეტყობინება ჩანს მიუხედავად იმისა, სად ხარ ჩამოსქროლილი. ღია მოდალის ზემოთაც ჩანს (`z-index: 1090`).
  - ტიპის მიხედვით ხატულა, ფერადი მარცხენა ზოლი, ჩრდილი და მოკლე ჩამოცურების ანიმაცია (`prefers-reduced-motion`-ისას გამორთულია).
  - `success` / `info` თავისით ქრება **5 წამში**; `danger` / `warning` რჩება, სანამ მომხმარებელი არ დახურავს — შეცდომა არ გამოგრჩება.
  - ახალი შეტყობინება წინას ცვლის (არ გროვდება). ცარიელი კონტეინერი გვერდზე კლიკებს არ ბლოკავს.
- ნებისმიერი სხვა `targetId` (მაგ. create/edit მოდალების შიგნით არსებული ადგილები, ივენთის დეტალების გვერდი) → **inline შეტყობინება** ამავე ელემენტში, როგორც ადრე.
- `message` ჩაისმება როგორც HTML; გადაეცი ჩვეულებრივი ტექსტი ან უკვე escape-ებული შინაარსი.
- სტილები: `.app-floating-alerts`, `.app-floating-alert*` — `app/static/css/styles.css`.

**დაბრუნების ღილაკი ქვეგვერდებზე — `.page-back-btn`**

- მომრგვალებული ღილაკი ისრის ხატულით, რომელიც hover-ზე მარცხნივ გადაიწევს; გამოიყენება ქვეგვერდებზე, რომლებზეც სხვა გვერდიდან გადადიხარ:
  - `/<lang>/seismic_events/<id>` → „მიწისძვრების სიაში დაბრუნება" (`events.details.back`)
- Markup — ხატულა და თარგმნადი ტექსტი ცალ-ცალკე ელემენტებში უნდა იყოს, რომ i18n-მა ხატულა არ გადააწეროს:

```html
<a href="..." class="btn btn-sm page-back-btn mb-2">
    <i class="fas fa-arrow-left page-back-btn-icon" aria-hidden="true"></i>
    <span data-i18n="...">Back to ...</span>
</a>
```

### Seismic Events UI notes

- List filtering is **server-side** (`GET /` when empty, `POST /filter` when criteria set) — see [`10-seismic-events.md`](10-seismic-events.md).
- Origin time in UI is plain text (`YYYY-MM-DD HH:mm:ss` / ISO); displayed as `YYYY-MM-DDTHH:mm:ss` without client timezone shift.
- Filter dates use Flatpickr `dd/mm/yyyy`.
- Beachball `strike`/`dip`/`rake`: UI validates all-three-or-none before submit (same rule as API).
- Details page Edit opens the edit modal in-place (does not redirect to the list).
- Details page **publish panel** (below summary): shows published / not published, optional `published_at`, and Publish / Update publish / Unpublish when the user has `can_event_publish`. Calls `POST /api/publish_events/publish|unpublish/<id>`. Event must have at least one magnitude before publish.

---

## Code layout (API)

| Area | Files |
|------|--------|
| Auth | `app/api/auth.py`, `app/api/nsmodels/auth.py` |
| Accounts | `app/api/accounts.py`, `app/api/nsmodels/accounts.py` |
| Services | `app/api/services.py`, `app/api/nsmodels/services.py` |
| Recips | `app/api/recips.py`, `app/api/nsmodels/recips.py` |
| Seismic Events | `app/api/seismic_events.py`, `app/api/nsmodels/seismic_events.py`, `app/utils/gen_beachball_img.py` |
| Publish Events | `app/api/publish_events.py`, `app/api/nsmodels/publish_events.py`, `app/utils/wp_publish_client.py` |
| Seismic Stations | `app/api/seismic_stations.py`, `app/api/nsmodels/seismic_stations.py`, `app/models/seismic_stations.py` |
