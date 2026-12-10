# Design

The browser loads HTML, CSS, and JavaScript from `ui/`. Those files call the Flask API. Flask does not serve the pages.

When run locally, Flask and MySQL run on one machine. On AWS, an Application Load Balancer in a public subnet sends each API request to a Flask instance in an Auto Scaling group (one to three instances) in private subnets. Every Flask instance uses MySQL on Amazon RDS in those private subnets and reads the database password from Secrets Manager. A jump box in a public subnet is the only SSH entry to a Flask instance.


## Pages and the API

`ui/config.js` begins with `DEPLOY_URL`. Replace `YOUR_DNS_NAME` with your hostname and leave the `http://` in place. Do not add a port.

When the page is served from `127.0.0.1` or `localhost`, it calls `http://127.0.0.1:5000`. That is the laptop. Any other host calls `DEPLOY_URL`.

Links between pages include the `.html` suffix (`index.html`, `reserved.html`, `members.html`, `book.html?id=`). The static file server and the S3 website endpoint both serve the object key you request.

A request for `/` on the API is a 404. Flask does not return an HTML error page. The routes are:

| Method | Path | Role |
|--------|------|------|
| `GET` | `/health` | Whether MySQL and the `members` table are reachable |
| `GET` | `/tee-times?date=YYYY-MM-DD` | The sixteen slots for that day |
| `GET` | `/tee-times/{slotId}` | One slot for the book page |
| `POST` | `/tee-times/{slotId}/bookings` | Add a member to a slot |
| `GET` | `/reserved` | Booked slots, split into upcoming and past |
| `GET` | `/members` | The roster |
| `POST` | `/members` | Add a member |

`slotId` looks like `2026-09-19T07:00:00`.

The pages and the API are different origins. The browser will not let the page read the API response unless the API allows that origin. Flask sends `Access-Control-Allow-Origin: *`, so any page may call this API. This API has no login and sets no cookies, so the header does not expose a session. An API that kept a user logged in would name the one allowed origin and would not use `*`.

The bucket has no CORS configuration. The header comes from Flask.


## Modules

Pages live in `ui/`. Python lives in `src/tee_time/`.

| Module | Role |
|--------|------|
| `app.py` | HTTP. `create_app` builds the routes. `launch` wires settings, MySQL, and Flask, and is what `python -m tee_time.app` runs. |
| `tee_time.py` | `TeeTimeApp`. Club rules: the sixteen daily times, booking checks, member ids. It calls a `ClubStore` and never sees SQL rows. |
| `store.py` | The `ClubStore` protocol and the storage exceptions (`DatabaseUnavailableError`, `SlotFullError`, and the rest). |
| `db.py` | `ClubStorage`, the MySQL `ClubStore`. `launch` uses this one. `create_schema` applies the `CREATE TABLE` statements from `scripts/schema.sql` and skips the `DROP TABLE` lines. |
| `memory_store.py` | `MemoryClubStore`, a `ClubStore` kept in dictionaries. Tests use it. `launch` does not. |
| `types.py` | `MemberData`, `TeeTimeData`, and the views the JSON responses are built from. |
| `settings.py` | Loads `.env`. On AWS, `MYSQL_SECRET_ID` makes it read the database user and password from Secrets Manager. |

A JSON request follows one path:

**app.py → TeeTimeApp → ClubStore**

On the laptop and on AWS the store is `ClubStorage`. A test that does not need MySQL passes a `MemoryClubStore` instead. The API does not import `pymysql`.


## Concurrent bookings (race condition)

In production, several gunicorn workers on up to three EC2 instances share one RDS database, so two people can book the same tee time at the same moment. `TeeTimeApp.book()` checks the rules (not full, not already booked) against a slot it read earlier. Two requests can both pass that check and both try to fill the same open spot.

`ClubStorage.add_player()` closes that gap with one transaction, following the `order-lock` example:

1. `INSERT ... ON DUPLICATE KEY UPDATE` makes sure the `tee_times` row exists (two first bookings for a new slot do not collide).
2. `SELECT ... FOR UPDATE` locks that one `tee_times` row. Any other booking for the same slot waits here until this transaction ends. Bookings for other slots are not blocked.
3. The players are read again under the lock, and the rules are checked again: a full foursome raises `SlotFullError`, a member already on the slot raises `PlayerAlreadyBookedError`. If the player number the request saw as open was taken in the meantime, the first open number is used.
4. The booking is inserted, and the commit releases the lock. Any error rolls the whole transaction back.

The API returns 400 "foursome full" or 400 "already booked on this slot" for the losing request, not a 503. The unique and check constraints on `bookings` remain as a last safety net.

`tests/test_club_storage.py` has two tests that start several bookings in separate threads at once (with a short sleep inside the lock, like `ORDER_DELAY_SECONDS` in `order-lock`): eight players for one slot end with exactly four booked, and one member booking twice ends with one booking.


## Tables

Members, tee times, and bookings are three InnoDB tables. A player's name lives on `members`. A booking points at a member and a tee time.

### members

| Column | Type | Constraints |
|--------|------|-------------|
| id | `VARCHAR(50)` | `PRIMARY KEY` |
| name | `VARCHAR(100)` | `NOT NULL` |
| phone | `VARCHAR(20)` | `NOT NULL` |

A member id is eight hex characters, such as `a1b2c3d4`. `TeeTimeApp.add_member` generates that id and stores it in `members.id`.

```text
id        name              phone
a1b2c3d4  William Hargrove  (610) 332-1044
```

### tee_times

| Column | Type | Constraints |
|--------|------|-------------|
| id | `INT` | `PRIMARY KEY AUTO_INCREMENT` |
| slot_date | `DATE` | `NOT NULL` |
| slot_time | `TIME` | `NOT NULL` |

`uq_slot` is unique on (`slot_date`, `slot_time`). The integer `id` stays inside the database. The public slot id is the date and time joined as `2026-09-19T07:00:00`.

```text
id  slot_date   slot_time
52  2026-09-19  07:00:00
```

### bookings

| Column | Type | Constraints |
|--------|------|-------------|
| id | `INT` | `PRIMARY KEY AUTO_INCREMENT` |
| tee_time_id | `INT` | `NOT NULL`, foreign key to `tee_times(id)` `ON DELETE CASCADE` |
| member_id | `VARCHAR(50)` | `NOT NULL`, foreign key to `members(id)` `ON DELETE CASCADE` |
| player_position | `INT` | `NOT NULL`, `CHECK (player_position BETWEEN 1 AND 4)` |

`uq_booking_position` is unique on (`tee_time_id`, `player_position`). `uq_booking_member` is unique on (`tee_time_id`, `member_id`). A slot holds at most four players, each position once, and each member once.

```text
tee_time_id  member_id  player_position
52           a1b2c3d4   1
52           e5f6g7h8   2
```

An open slot is a `tee_times` row with no bookings, or one of the sixteen default times with no row yet. A full slot has `player_position` values 1 through 4.


## Data representations

`ClubStorage` returns `MemberData` and `TeeTimeData`. `TeeTimeApp` picks the fields for the request. `app.py` turns that into HTTP.

### Stored records

`ClubStorage` maps `members` rows to **`MemberData`**. It maps a `tee_times` row plus its `bookings` (joined to `members` for the name) to **`TeeTimeData`**. Dates are `YYYY-MM-DD`. Times are `HH:MM`. Players are in `player_position` order.

```python
MemberData(
    id="a1b2c3d4",
    name="William Hargrove",
    phone="(610) 332-1044",
)
```

```python
TeeTimeData(
    date="2026-09-19",
    time="07:00",
    players=(
        PlayerData(number=1, member_id="a1b2c3d4", name="William Hargrove"),
        PlayerData(number=2, member_id="e5f6g7h8", name="Margaret Ashford"),
    ),
)
```

List members: every `members` row, sorted by name, then id. List a day: the sixteen default times from 07:00 through 14:30, every 30 minutes. A default time with no row is an empty slot. A stored time outside those sixteen, such as `07:10` in `scripts/seed-data.sql`, is not on the day grid. Reserved still lists it when it has a booking. Add member: insert a new eight-hex id from `secrets.token_hex(4)`. Load one slot: match `slot_date` and `slot_time`, or treat a default time with no row as an empty slot. Book: insert a `bookings` row, creating the `tee_times` row when that date and time are not stored yet.


### Member view

Name and phone. **`MemberView`**:

```python
MemberView(
    id="a1b2c3d4",
    name="William Hargrove",
    phone="(610) 332-1044",
)
```


### Tee time slot

A card grid. Each card is the time and a 4-mark fullness indicator. Click a card with `player_count` under 4 to book it, when the slot has not started yet. A full card and a past slot are not clickable. Reserved bookings, past and upcoming, are a separate list. **`TeeTimeSlot`**:

```python
TeeTimeSlot(
    id="2026-09-19T07:00:00",
    date="2026-09-19",
    time="07:00",
    player_names=("William Hargrove", "Margaret Ashford"),
    player_count=2,
    bookable=True,
)
```

Bookable when `player_count < 4` and the slot's start is still ahead of the club clock. Open: no names, `player_count` 0.

### Tee time booking view

`GET /tee-times/{slotId}` (and the same JSON after `POST .../bookings`) is what the book page loads. It sends two lists: who is already playing, then who can still be picked.

```python
TeeTimeView(
    id="2026-09-19T07:00:00",
    date="2026-09-19",
    time="07:00",
    players=(
        PlayerData(number=1, member_id="a1b2c3d4", name="William Hargrove"),
        PlayerData(number=2, member_id="e5f6g7h8", name="Margaret Ashford"),
    ),
    player_count=2,
    bookable=True,
    available_members=(
        MemberView(id="c4e91a26", name="Charles Beaumont", phone="(610) 691-4482"),
        MemberView(id="d5f02b37", name="Eleanor Whitfield", phone="(610) 258-7731"),
    ),
)
```

`available_members` is the roster minus anyone already in `players`. The book page shows booked names as read-only rows and fills the empty rows from `available_members`.


## Sample data

`scripts/seed-data.sql` loads twelve members, tee times for Oct 7–13, 2026, and their bookings.

| Use case | Rows |
|----------|------|
| List / add members | twelve `members` rows below |
| Open (`0/4`) | `2026-10-07` `08:00:00`, no bookings |
| One player | `2026-10-07` `08:30:00`, Thomas Langley |
| Two players | `2026-10-12` `07:00:00`, William Hargrove, Margaret Ashford |
| Three players | `2026-10-08` `08:00:00`, Priya Shah, Robert Vance, Diana Cole |
| Full (`4/4`) | `2026-10-09` `07:00:00`, William Hargrove, Margaret Ashford, Charles Beaumont, Eleanor Whitfield |

| id | Name | Phone |
|----|------|-------|
| `a1b2c3d4` | William Hargrove | (610) 332-1044 |
| `e5f6g7h8` | Margaret Ashford | (610) 867-2210 |
| `c4e91a26` | Charles Beaumont | (610) 691-4482 |
| `d5f02b37` | Eleanor Whitfield | (610) 258-7731 |
| `e6013c48` | Thomas Langley | (484) 821-0095 |
| `f7124d59` | James Whitaker | (610) 974-3360 |
| `08235e6a` | Helen Cho | (610) 419-8827 |
| `19346f7b` | Robert Vance | (484) 635-1108 |
| `2a45708c` | Priya Shah | (610) 746-2294 |
| `3b56819d` | Arthur Quinn | (610) 882-5401 |
| `4c6792ae` | Diana Cole | (484) 201-6673 |
| `5d78a3bf` | Frank Moretti | (610) 317-0946 |