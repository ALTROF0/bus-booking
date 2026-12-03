# MATWANA ADVENTERS Bus Booking

MATWANA ADVENTERS is a Flask bus-booking application. Passengers can find scheduled trips, choose an available seat, create a reservation, and view or cancel their bookings. It uses Flask, SQLAlchemy, Flask-Login, Flask-Migrate, and Flask-WTF.

> **Project status:** passenger bookings use operator-directed manual payments. Operators enter Paybill, Till, or bank instructions; passengers submit transaction references and optional proof; the operator confirms payment before ticket issuance. Payment and full-trip departure updates are stored in the in-app notification center. Operator and driver licences are uploaded for manual administrator review. Route stops and active trip GPS are displayed on maps. Refunds and production hardening are not implemented.

## What the system models

```text
User ── Passenger ── Booking ── Trip ── Route ── RouteStop
  │                       │        │
  └── Operator ── Bus ── Seat     ├── Driver
                          │        └── TripLocation
                          └── SeatAvailability

Booking ── Payment
Booking ── Ticket
```

- **User** stores login identity, a password hash, and a role.
- **Passenger** holds the traveler's profile and owns bookings.
- **Operator** represents a bus company; **Bus** belongs to an operator.
- **Route** holds origin/destination and ordered map coordinates for passenger pickup/drop-off stops; **Trip** schedules an operator bus and optionally an approved driver.
- Operators choose route endpoints from a catalog of 50 Kenyan towns; their map coordinates are added automatically, and optional intermediate stops can be added in travel order.
- **Seat** is a physical seat on a bus. **SeatAvailability** tracks that seat for a specific trip.
- **Booking** reserves a passenger, trip, and seat together.
- **Payment** stores the operator-selected payment instructions, passenger-submitted transaction reference, optional private proof, review status, and confirming operator.
- **TripLocation** stores only the latest shared GPS point. It is returned only while sharing is on and the point is no more than two minutes old.
- **Ticket** is created as pending and issued only after the operator confirms a submitted payment.

## Passenger journey

1. Register at `/auth/register` or log in at `/auth/login`.
2. Browse scheduled departures on `/` or search at `/search`. Search matches partial origin/destination names without case sensitivity and suggests locations already in the system.
3. Open a trip to review its route, schedule, operator, and fare.
4. Choose an available seat. The server checks availability again before reserving it.
5. The booking, pending payment, pending ticket, seat reservation, and an operator in-app booking notification are saved together.
6. Select a saved pickup and later drop-off on the route map.
7. Pay externally using the operator's Paybill, Till, or bank instructions, then submit the transaction reference and optional proof.
8. The operator reviews and confirms the payment. Only then is the booking confirmed and ticket issued; both passenger and operator receive in-app notifications.
9. Review the booking under `/bookings/`; a submitted external payment must be reviewed before cancellation.

## Operator workflow

Operators apply at `/auth/operator-register` with a private licence document (PDF/JPG/PNG, 5 MB maximum). An administrator reviews the licence in `/admin/`, then separately approves the operator application. Applicants can sign in only to view application status and resubmit a rejected licence; fleet management stays blocked until approval. Approved operators configure public payment instructions at `/operator/settings`, add buses, create routes with ordered map stops, add drivers with private licence documents, and schedule trips. Only administrator-approved drivers can be assigned. Operators confirm submitted payments from each trip manifest. They can share device GPS while their scheduled trip is active; passengers see a point only while updates remain fresh. Private licence and payment-proof files are stored outside the static directory and served through owner/admin-authorized routes. Vehicle photos remain public and are not independently verified.

## Vehicle image credits

- `static/images/matatu-stage-33.jpg`: “A 33 seater matatu (Bus) at a main stage in Kenya ready for passengers,” by Loise W. Macharia, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Source](https://commons.wikimedia.org/wiki/File:A_33_seater_matatu_(Bus)_at_a_main_stage_in_Kenya_ready_for_passengers.jpg).
- `static/images/matatu-conductors.jpg`: “Bus conductors guiding passengers into a matatu in Kenya,” by Loise W. Macharia, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Source](https://commons.wikimedia.org/wiki/File:Bus_conductors_guiding_passengers_into_a_matatu_in_Kenya.jpg).
- `static/images/matatu-xperia-sacco.jpg`: “Colorful Xperia Sacco matatu van in Kenya,” by Lebu Ayiga, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Source](https://commons.wikimedia.org/wiki/File:Colorful_Xperia_Sacco_matatu_van_in_Kenya.jpg).
- `static/images/matatu-manyanga.jpg`: “Matatu Manyanga,” by Scovyeli, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Source](https://commons.wikimedia.org/wiki/File:Matatu_Manyanga.jpg).
- `static/images/minibus-manyange.jpg`: “Minibus Manyange,” by Deeniques, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Source](https://commons.wikimedia.org/wiki/File:Minibus_Manyange.jpg).
- `static/images/matatu-voi-2022.jpg`: “2022Matatu,” by Anon a mouse Lee, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The source describes it near Voi, Kenya. [Source](https://commons.wikimedia.org/wiki/File:2022Matatu.jpg).
- `static/images/matatu-generic-a.jpg`: “A matatu,” by Jociku, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Source](https://commons.wikimedia.org/wiki/File:A_matatu.jpg).
- `static/images/matatu-mombasa-colorful.jpg`: “Colorful Matatu in Mombasa,” by Tmaokisa, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Source](https://commons.wikimedia.org/wiki/File:Colorful_Matatu_in_Mombasa.jpg).
- `static/images/matatu-mombasa-minibus.jpg`: “MatatuMombasa,” by Metroskop, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). [Source](https://commons.wikimedia.org/wiki/File:MatatuMombasa.JPG).
- `static/images/matatu-public-02.jpg`: “Matatu 02,” by Francis Akuka for the Wikimedia Foundation, dedicated to the public domain under CC0. [Source](https://commons.wikimedia.org/wiki/File:Matatu_02.jpg).
- `static/images/matwana-sound-system.jpg`: “MATATU MATWANA CULTURE KENYA 01,” by Mikenautomobile, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Source](https://commons.wikimedia.org/wiki/File:MATATU_MATWANA_CULTURE_KENYA_01.jpg).
- `static/images/matwana-pink-sacco.jpg`: “MATATU MATWANA CULTURE KENYA 02,” by Mikenautomobile, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Source](https://commons.wikimedia.org/wiki/File:MATATU_MATWANA_CULTURE_KENYA_02.jpg).
- `static/images/matwana-blue-bus.jpg`: “MATATU MATWANA CULTURE KENYA 04,” by Mikenautomobile, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Source](https://commons.wikimedia.org/wiki/File:MATATU_MATWANA_CULTURE_KENYA_04.jpg).
- `static/images/matwana-green-bus.jpg`: “MATATU MATWANA CULTURE KENYA 05,” by Mikenautomobile, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Source](https://commons.wikimedia.org/wiki/File:MATATU_MATWANA_CULTURE_KENYA_05.jpg).
- `static/images/matwana-red-bus.jpg`: “MATATU MATWANA CULTURE KENYA 06,” by Mikenautomobile, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Source](https://commons.wikimedia.org/wiki/File:MATATU_MATWANA_CULTURE_KENYA_06.jpg).
- `static/images/matatu-kiambu-road.jpg`: “Matatu on road outside Nairobi, KE,” by Daniel Case, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The source describes it on Kiambu Road. [Source](https://commons.wikimedia.org/wiki/File:Matatu_on_road_outside_Nairobi,_KE.jpg).
- `static/images/matatu-embakasi-terminal.jpg`: “Matatu Terminus,” by Deeniques, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The source identifies the terminus as Embakasi. [Source](https://commons.wikimedia.org/wiki/File:Matatu_Terminus.jpg).
- `static/images/matatu-embassava.jpg`: “One Way root From Embakasi,” by Trevor Bake, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Source](https://commons.wikimedia.org/wiki/File:One_Way_root_From_Embakasi.jpg).
- `static/images/matatu-sparxx-profile-01.jpg` and `static/images/matatu-sparxx-profile-02.jpg`: “Profile view of the Ongataline Sparxx matatu” photos, by Lebu Ayiga, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The Commons entries do not verify a specific neighborhood. [Photo 1](https://commons.wikimedia.org/wiki/File:Profile_view_of_the_Ongataline_Sparxx_matatu_01.jpg) · [Photo 2](https://commons.wikimedia.org/wiki/File:Profile_view_of_the_Ongataline_Sparxx_matatu_02.jpg).

The 20-photo gallery and bus samples are illustrative only; they do not prove that an operator owns or operates any vehicle. Some images are resized for display. Commons searches did not provide verifiable Umoja photos; neighborhood names are shown only when supported by the photo source. Operators without an uploaded image get a sample chosen consistently by bus ID. Operators should upload a current photo of their own bus; uploaded images are displayed as operator-provided and are not independently verified by the application.

Trip schedule values are entered and displayed in UTC. Operators can only schedule buses belonging to their company, and manifest URLs check trip ownership before showing passenger contact information.

## Platform administrator

After initializing/seeding the database, create the first administrator from the project directory:

```bash
FLASK_APP=app venv/bin/python -m flask create-admin --username siteadmin --email admin@example.com
```

The command securely prompts for and confirms a password of at least 12 characters. The password is not placed in shell history or printed. The command refuses to create another administrator once one exists. Log in to open `/admin/`.

The admin overview provides platform totals, operator-company status, private operator/driver licence review queues, recent bookings, paid volume, and account suspension/reactivation controls. The system-settings page reports booking email configuration without showing secrets. Admins cannot suspend themselves or other admins from the dashboard.

## Payment and trip notifications

New passenger bookings create an in-app notification for the operator. Manual payment confirmation notifies the passenger and operator, and sends the existing confirmation email. The operator manifest shows the number of paid, confirmed seats compared with active bus seats. Only when every active seat is paid and confirmed can the operator mark the trip "Ready to depart"; this closes new bookings, creates a trip-start notification for every confirmed passenger, and records the trip start for the operator. Passengers and operators can review, mark individual notifications read, or mark all read from the notification center. Authenticated passenger, operator, and administrator accounts use a responsive retractable sidebar that links to their role-specific pages and displays the unread notification count.

Configure email with `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_TLS` or `MAIL_USE_SSL`, and `MAIL_DEFAULT_SENDER`; authentication can use `MAIL_USERNAME` and `MAIL_PASSWORD`. Do not commit provider credentials.

## Project layout

```text
app.py                    Application factory, extension setup, CLI, blueprint registration
config.py                 Environment-driven Flask and database configuration
extentions.py             Shared SQLAlchemy, LoginManager, and Migrate instances
models/                   SQLAlchemy model classes and relationships
blueprints/auth/           Registration, login, logout, and profile
blueprints/main/           Home page, search, trip detail
blueprints/booking/        Passenger reservation and cancellation workflow
blueprints/operators/      Operator fleet, route, schedule, and manifest workflow
blueprints/admin/           Platform overview, account controls, and system settings
blueprints/api/            Read-only JSON trip and seat availability endpoints
templates/                 Jinja pages, extending base.html
static/css/                Main and responsive visual styles
static/js/                 Optional progressive-enhancement scripts
demo_models.py             Demo data seeding and additive demo inventory
```

## Run locally

The project currently includes a local virtual environment. From the project directory:

```bash
venv/bin/python -m pip install -r requirements.txt
FLASK_APP=app venv/bin/python -m flask init-db
FLASK_APP=app venv/bin/python -m flask db stamp head
FLASK_APP=app venv/bin/python -m flask seed-demo
FLASK_DEBUG=1 venv/bin/python app.py
```

Open <http://127.0.0.1:5000/>.

Demo accounts:

```text
Passenger: jane / PassengerPass123!
Operator:  quickcoach / OperatorPass123!
```

**Warning:** `flask seed-demo` calls `db.drop_all()` before inserting data. It deletes every existing table and its data. Run it only against a disposable local database.

To add extra sample buses, routes, and departures without deleting or replacing existing records, run:

```bash
FLASK_APP=app venv/bin/python -m flask add-demo-trips
```

This repeatable command expects the `quickcoach` demo operator to exist (create it with `seed-demo` only on a disposable database). It adds four buses and seven upcoming trips the first time, then reports zero new trips on later runs. Search `/search` for routes such as Nairobi–Nakuru, Nairobi–Kisumu, or Mombasa–Nairobi; open **View trip** to review details before choosing a seat.

The default SQLite database is stored under Flask's `instance/` folder. To use a different database, set `SQLALCHEMY_DATABASE_URI` before starting Flask. Set `SECRET_KEY` to a new, private random value outside local development. `FLASK_DEBUG=1` is for local development only; never use debug mode on a public server.

## Legacy M-Pesa Daraja support

Daraja STK Push and callback verification remain enabled only for existing/legacy M-Pesa payment records. New bookings do not initiate an STK Push; they use the operator's manual payment instructions.

1. Register an application in Safaricom's Daraja developer portal and obtain consumer credentials, a shortcode, and the matching passkey for the selected environment.
2. Copy `.env.example` to `.env` and fill in the values. The application does not load `.env` automatically. On Linux/macOS, load it in your terminal with `set -a; . ./.env; set +a` before running Flask.
3. Use `MPESA_ENVIRONMENT=sandbox` and sandbox credentials for testing.
4. Set `MPESA_CALLBACK_URL` to a public HTTPS URL ending in `/payments/mpesa/callback`. Daraja cannot call `localhost`; use an HTTPS staging deployment or a secure development tunnel.
5. Restart the Flask app after changing environment variables.
6. Use a provider-approved sandbox test number only if testing a legacy M-Pesa payment record.

The callback verifies the checkout identifier, transaction result, amount, and phone against the stored payment. It cannot confirm a new manual payment.

**Do not use sandbox credentials in production.** Production requires Safaricom approval, production credentials, a real shortcode/passkey, a public HTTPS domain, monitoring, and an operator-supported refund process. A successful payment is not automatically refundable by this app.

### Legacy local payment simulation

The debug-only simulation is retained for legacy M-Pesa payment records and is not available for new manual bookings. It does not create an M-Pesa request, hosted payment link, or real charge. Leave `MPESA_DEMO_MODE=0` outside local development.

## Route reference

### HTML pages

| Method | URL | Purpose |
|---|---|---|
| GET | `/` | Upcoming scheduled trips |
| GET | `/search?origin=...&destination=...` | Search upcoming trips |
| GET | `/trips/<trip_id>` | Trip details |
| GET, POST | `/auth/register` | Create passenger account |
| GET, POST | `/auth/operator-register` | Apply as an operator with a licence document |
| GET, POST | `/auth/login` | Start login session |
| GET, POST | `/operator/application` | View application status or resubmit a rejected licence |
| POST | `/auth/logout` | End login session |
| GET, POST | `/auth/profile` | View or update passenger profile |
| GET | `/bookings/` | Signed-in passenger booking history |
| GET, POST | `/bookings/new/<trip_id>` | Select and reserve a seat |
| GET | `/bookings/<booking_id>` | Booking, ticket, and payment details |
| POST | `/bookings/<booking_id>/cancel` | Cancel a booking and release its seat |
| POST | `/bookings/<booking_id>/pay/manual` | Submit a manual payment reference and optional proof |
| POST | `/bookings/<booking_id>/pay` | Legacy Daraja STK Push only |
| POST | `/bookings/<booking_id>/pay/demo` | Legacy debug-only payment simulation |
| POST | `/payments/mpesa/callback` | Receive and verify a legacy Daraja callback |
| GET | `/operator/` | Operator-owned fleet, schedules, and latest bookings |
| GET, POST | `/operator/buses/new` | Add a bus and generate its seats |
| GET, POST | `/operator/routes/new` | Add a shared route with ordered mapped stops |
| GET, POST | `/operator/routes/<route_id>/stops` | Add or update saved passenger stops |
| GET, POST | `/operator/trips/new` | Schedule a trip and optionally assign an approved driver |
| GET | `/operator/trips/<trip_id>/bookings` | View the manifest, review payment, and share GPS |
| POST | `/operator/trips/<trip_id>/bookings/<booking_id>/confirm-payment` | Confirm a submitted payment and issue the ticket |
| POST | `/operator/trips/<trip_id>/location` | Update/stop authenticated operator GPS sharing |
| GET | `/operator/drivers` | Manage operator-owned drivers |
| GET, POST | `/operator/drivers/new` | Add a driver and private licence document |
| GET, POST | `/operator/settings` | Update company, payment instructions, and licence document |
| GET, POST | `/operator/buses/<bus_id>` | Manage an owned bus and view image/seat previews |
| GET | `/operator/buses/<bus_id>/image` | Serve an uploaded vehicle photo |
| GET | `/admin/` | Platform administration dashboard |
| GET | `/admin/operator-licenses/<operator_id>` | Download an operator licence (admin only) |
| GET | `/admin/driver-licenses/<driver_id>` | Download a driver licence (admin only) |
| POST | `/admin/operators/<operator_id>/license-review` | Approve/reject an operator licence |
| POST | `/admin/drivers/<driver_id>/license-review` | Approve/reject a driver licence |
| GET | `/admin/settings` | Read-only system configuration status |
| POST | `/admin/accounts/<user_id>/toggle` | Suspend/reactivate a non-admin account |

### JSON API

| Method | URL | Purpose |
|---|---|---|
| GET | `/api/trips` | List upcoming scheduled trips |
| GET | `/api/trips/<trip_id>` | Get a trip |
| GET | `/api/trips/<trip_id>/availability` | List seat state for a trip |
| GET | `/api/trips/<trip_id>/location` | Get a current bus location only while sharing and fresh |

Maps use Leaflet and OpenStreetMap tiles, so map display requires browser connectivity to the public tile service. Passengers can select only stops saved on the trip's route. GPS updates are accepted only from the owning operator during the active trip window and expire from the public API after two minutes without an update.

## Database development

`flask init-db` creates missing tables for a fresh local database. It does not update tables that already exist. The `db stamp head` command in the fresh setup records that the latest schema was created by `init-db`.

For an existing database, apply the included schema migrations:

```bash
FLASK_APP=app venv/bin/python -m flask db upgrade
```

For future schema changes, use Flask-Migrate:

```bash
FLASK_APP=app venv/bin/python -m flask db migrate -m "Describe schema change"
FLASK_APP=app venv/bin/python -m flask db upgrade
```

Run the backend web-flow tests with:

```bash
venv/bin/python -m unittest discover -s tests -v
```

## Important implementation notes

- `create_app(test_config=None)` creates an app and supports isolated test configuration.
- `extentions.py` creates extension instances once; the app factory binds each to the app with `init_app`.
- `models/__init__.py` imports all model classes so SQLAlchemy can register tables and relationships.
- Blueprints group endpoints by feature; `url_for("blueprint.endpoint")` avoids hard-coded route URLs.
- Flask-Login loads users through the `@login_manager.user_loader` callback in `models/user.py`.
- Passwords are stored as Werkzeug hashes, never as plaintext.
- Flask-WTF validates CSRF tokens on state-changing HTML forms.
- Forms are server-rendered and continue to work if the enhancement scripts are unavailable.
- A conditional database update prevents two requests from both reserving the same seat.

## Before public deployment

This is a development project, not a production-ready ticketing service. Before deploying publicly:

1. Configure HTTPS, a strong secret key, secure cookie flags, and a production WSGI server.
2. Add stronger validation, rate limiting, email verification, password recovery, and monitoring.
3. Implement a supported refund flow with Safaricom and the operator's cancellation policy.
4. Run test payments against the production onboarding process before accepting customer payments.
