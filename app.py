from flask import Flask, render_template, request, redirect, session
import os
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY")
if not app.secret_key:
    raise RuntimeError("FLASK_SECRET_KEY environment variable is required.")


# =========================================================
# IST TIMESTAMP HELPERS
# =========================================================

IST = ZoneInfo("Asia/Kolkata")
UTC = ZoneInfo("UTC")


def now_ist():
    return datetime.now(IST)


def current_ist_timestamp():
    """
    Timestamp used for all newly created Food and Water records.
    The +05:30 IST offset is stored explicitly.
    """
    return now_ist().isoformat(
        sep=" ",
        timespec="seconds"
    )


def parse_database_timestamp(value):
    """
    Convert a database timestamp into an aware IST datetime.

    New records:
        2026-10-08 19:58:44+05:30

    Old SQLite CURRENT_TIMESTAMP records:
        2026-10-08 14:28:44

    Old timestamps without timezone information are treated as UTC,
    because SQLite CURRENT_TIMESTAMP stores UTC.
    """

    if value is None:
        return None

    if isinstance(value, datetime):

        dt = value

    else:

        text = str(value).strip()

        if not text:
            return None

        try:

            dt = datetime.fromisoformat(
                text
            )

        except ValueError:

            dt = None

            formats = (
                "%Y-%m-%d %H:%M:%S.%f",
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S.%f",
                "%Y-%m-%dT%H:%M:%S"
            )

            for fmt in formats:

                try:

                    dt = datetime.strptime(
                        text,
                        fmt
                    )

                    break

                except ValueError:

                    pass

            if dt is None:

                raise ValueError(
                    f"Unsupported timestamp format: {value}"
                )

    # Old SQLite timestamps have no timezone.
    # They are UTC and must NOT be treated as IST.
    if dt.tzinfo is None:

        dt = dt.replace(
            tzinfo=UTC
        )

    return dt.astimezone(
        IST
    )


def format_ist_datetime(value):
    """
    User-facing timestamp format:

    8 Oct 2026, 7:30 PM
    """

    dt = parse_database_timestamp(
        value
    )

    if dt is None:
        return "-"

    time_text = dt.strftime(
        "%I:%M %p"
    ).lstrip("0")

    return (
        f"{dt.day} "
        f"{dt.strftime('%b %Y')}, "
        f"{time_text}"
    )


def format_ist_date(value):
    """
    User-facing report date:

    8 Oct 2026
    """

    if value is None:
        return "-"

    text = str(
        value
    ).strip()

    if not text:
        return "-"

    try:

        date_object = datetime.strptime(
            text,
            "%Y-%m-%d"
        )

        return (
            date_object
            .strftime("%d %b %Y")
            .lstrip("0")
        )

    except ValueError:

        dt = parse_database_timestamp(
            text
        )

        if dt is None:
            return "-"

        return (
            f"{dt.day} "
            f"{dt.strftime('%b %Y')}"
        )


# =========================================================
# JINJA FILTERS
# =========================================================

app.jinja_env.filters[
    "ist_datetime"
] = format_ist_datetime

app.jinja_env.filters[
    "ist_date"
] = format_ist_date


# =========================================================
# FOOD DATABASE
# =========================================================

FOOD_DATABASE = {

    "rice": {
        "name": "Rice",
        "calories": 130,
        "protein": 2.7,
        "carbs": 28.0,
        "fat": 0.3
    },

    "roti": {
        "name": "Roti",
        "calories": 120,
        "protein": 3.0,
        "carbs": 18.0,
        "fat": 3.0
    },

    "chapati": {
        "name": "Chapati",
        "calories": 120,
        "protein": 3.0,
        "carbs": 18.0,
        "fat": 3.0
    },

    "dal": {
        "name": "Dal",
        "calories": 180,
        "protein": 9.0,
        "carbs": 25.0,
        "fat": 4.0
    },

    "egg": {
        "name": "Egg",
        "calories": 78,
        "protein": 6.3,
        "carbs": 0.6,
        "fat": 5.3
    },

    "banana": {
        "name": "Banana",
        "calories": 105,
        "protein": 1.3,
        "carbs": 27.0,
        "fat": 0.4
    },

    "apple": {
        "name": "Apple",
        "calories": 95,
        "protein": 0.5,
        "carbs": 25.0,
        "fat": 0.3
    },

    "milk": {
        "name": "Milk",
        "calories": 120,
        "protein": 6.0,
        "carbs": 9.0,
        "fat": 5.0
    },

    "curd": {
        "name": "Curd",
        "calories": 100,
        "protein": 5.0,
        "carbs": 7.0,
        "fat": 5.0
    },

    "chicken": {
        "name": "Chicken Breast",
        "calories": 165,
        "protein": 31.0,
        "carbs": 0.0,
        "fat": 3.6
    },

    "paneer": {
        "name": "Paneer",
        "calories": 265,
        "protein": 18.0,
        "carbs": 6.0,
        "fat": 20.0
    },

    "poha": {
        "name": "Poha",
        "calories": 180,
        "protein": 4.0,
        "carbs": 30.0,
        "fat": 5.0
    },

    "upma": {
        "name": "Upma",
        "calories": 200,
        "protein": 5.0,
        "carbs": 30.0,
        "fat": 7.0
    },

    "idli": {
        "name": "Idli",
        "calories": 58,
        "protein": 2.0,
        "carbs": 12.0,
        "fat": 0.4
    },

    "dosa": {
        "name": "Dosa",
        "calories": 168,
        "protein": 4.0,
        "carbs": 25.0,
        "fat": 6.0
    },

    "oats": {
        "name": "Oats",
        "calories": 150,
        "protein": 5.0,
        "carbs": 27.0,
        "fat": 3.0
    },

    "salad": {
        "name": "Salad",
        "calories": 80,
        "protein": 2.0,
        "carbs": 12.0,
        "fat": 2.0
    },

    "orange": {
        "name": "Orange",
        "calories": 62,
        "protein": 1.2,
        "carbs": 15.0,
        "fat": 0.2
    },

    "almonds": {
        "name": "Almonds",
        "calories": 164,
        "protein": 6.0,
        "carbs": 6.0,
        "fat": 14.0
    },

    "bread": {
        "name": "Bread",
        "calories": 75,
        "protein": 3.0,
        "carbs": 13.0,
        "fat": 1.0
    }
}


# =========================================================
# DATABASE
# =========================================================

def get_db():

    conn = sqlite3.connect(
        "database.db"
    )

    conn.row_factory = sqlite3.Row

    return conn


def init_db():

    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS food (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            food_name TEXT NOT NULL,
            meal_type TEXT NOT NULL,
            quantity REAL NOT NULL,
            calories REAL NOT NULL,
            protein REAL DEFAULT 0,
            carbs REAL DEFAULT 0,
            fat REAL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS water (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS user_settings (
            user_id INTEGER PRIMARY KEY,
            calorie_goal REAL DEFAULT 2000,
            water_goal REAL DEFAULT 2500,
            protein_goal REAL DEFAULT 60
        )
    """)

    conn.commit()

    conn.close()


# =========================================================
# HOME
# =========================================================

@app.route("/")
def home():

    return redirect(
        "/login"
    )


# =========================================================
# REGISTER
# =========================================================

@app.route(
    "/register",
    methods=["GET", "POST"]
)
def register():

    if request.method == "POST":

        name = request.form.get(
            "name",
            ""
        ).strip()

        email = request.form.get(
            "email",
            ""
        ).strip().lower()

        password = request.form.get(
            "password",
            ""
        )

        if not name or not email or not password:

            return "All fields are required."

        hashed_password = generate_password_hash(
            password
        )

        conn = get_db()

        try:

            cursor = conn.execute("""
                INSERT INTO users
                (name, email, password)
                VALUES (?, ?, ?)
            """, (
                name,
                email,
                hashed_password
            ))

            user_id = cursor.lastrowid

            conn.execute("""
                INSERT INTO user_settings
                (user_id, calorie_goal, water_goal, protein_goal)
                VALUES (?, 2000, 2500, 60)
            """, (
                user_id,
            ))

            conn.commit()

        except sqlite3.IntegrityError:

            conn.close()

            return "Email already registered."

        conn.close()

        return redirect(
            "/login"
        )

    return render_template(
        "register.html"
    )


# =========================================================
# LOGIN
# =========================================================

@app.route(
    "/login",
    methods=["GET", "POST"]
)
def login():

    if request.method == "POST":

        email = request.form.get(
            "email",
            ""
        ).strip().lower()

        password = request.form.get(
            "password",
            ""
        )

        conn = get_db()

        user = conn.execute("""
            SELECT *
            FROM users
            WHERE email = ?
        """, (
            email,
        )).fetchone()

        conn.close()

        if user and check_password_hash(
            user["password"],
            password
        ):

            session["user_id"] = user["id"]

            session["user_name"] = user["name"]

            return redirect(
                "/dashboard"
            )

        return "Invalid email or password."

    return render_template(
        "login.html"
    )


# =========================================================
# DASHBOARD
# =========================================================

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:

        return redirect(
            "/login"
        )

    user_id = session["user_id"]

    today = now_ist().date()

    conn = get_db()

    all_foods = conn.execute("""
        SELECT *
        FROM food
        WHERE user_id = ?
        ORDER BY created_at DESC
    """, (
        user_id,
    )).fetchall()

    all_waters = conn.execute("""
        SELECT *
        FROM water
        WHERE user_id = ?
        ORDER BY created_at DESC
    """, (
        user_id,
    )).fetchall()

    foods = [
        row
        for row in all_foods
        if parse_database_timestamp(
            row["created_at"]
        ).date() == today
    ]

    waters = [
        row
        for row in all_waters
        if parse_database_timestamp(
            row["created_at"]
        ).date() == today
    ]

    settings = conn.execute("""
        SELECT *
        FROM user_settings
        WHERE user_id = ?
    """, (
        user_id,
    )).fetchone()

    if settings is None:

        conn.execute("""
            INSERT INTO user_settings
            (
                user_id,
                calorie_goal,
                water_goal,
                protein_goal
            )
            VALUES (?, 2000, 2500, 60)
        """, (
            user_id,
        ))

        conn.commit()

        settings = conn.execute("""
            SELECT *
            FROM user_settings
            WHERE user_id = ?
        """, (
            user_id,
        )).fetchone()

    conn.close()

    calories = round(
        sum(
            row["calories"] or 0
            for row in foods
        ),
        1
    )

    protein = round(
        sum(
            row["protein"] or 0
            for row in foods
        ),
        1
    )

    meals = len(
        foods
    )

    water = round(
        sum(
            row["amount"] or 0
            for row in waters
        ),
        1
    )

    calorie_goal = settings[
        "calorie_goal"
    ]

    water_goal = settings[
        "water_goal"
    ]

    protein_goal = settings[
        "protein_goal"
    ]

    if water_goal > 0:

        water_percentage = (
            water / water_goal
        ) * 100

    else:

        water_percentage = 0

    water_percentage = min(
        water_percentage,
        100
    )

    return render_template(
        "dashboard.html",
        user_name=session["user_name"],
        calories=calories,
        protein=protein,
        meals=meals,
        water=water,
        calorie_goal=calorie_goal,
        water_goal=water_goal,
        protein_goal=protein_goal,
        water_percentage=round(
            water_percentage,
            1
        ),
        foods=foods,
        waters=waters,
        food_database=FOOD_DATABASE,
        today_ist=now_ist()
    )


# =========================================================
# FOOD PAGE
# =========================================================

@app.route("/food")
def food_page():

    if "user_id" not in session:

        return redirect(
            "/login"
        )

    user_id = session["user_id"]

    today = now_ist().date()

    conn = get_db()

    all_foods = conn.execute("""
        SELECT *
        FROM food
        WHERE user_id = ?
        ORDER BY created_at DESC
    """, (
        user_id,
    )).fetchall()

    conn.close()

    foods = [
        row
        for row in all_foods
        if parse_database_timestamp(
            row["created_at"]
        ).date() == today
    ]

    calories = round(
        sum(
            row["calories"] or 0
            for row in foods
        ),
        1
    )

    protein = round(
        sum(
            row["protein"] or 0
            for row in foods
        ),
        1
    )

    carbs = round(
        sum(
            row["carbs"] or 0
            for row in foods
        ),
        1
    )

    fat = round(
        sum(
            row["fat"] or 0
            for row in foods
        ),
        1
    )

    meals = len(
        foods
    )

    return render_template(
        "food.html",
        user_name=session["user_name"],
        foods=foods,
        food_database=FOOD_DATABASE,
        calories=calories,
        protein=protein,
        carbs=carbs,
        fat=fat,
        meals=meals,
        today_ist=now_ist()
    )


# =========================================================
# WATER PAGE
# =========================================================

@app.route("/water")
def water_page():

    if "user_id" not in session:

        return redirect(
            "/login"
        )

    user_id = session["user_id"]

    today = now_ist().date()

    conn = get_db()

    all_waters = conn.execute("""
        SELECT *
        FROM water
        WHERE user_id = ?
        ORDER BY created_at DESC
    """, (
        user_id,
    )).fetchall()

    settings = conn.execute("""
        SELECT water_goal
        FROM user_settings
        WHERE user_id = ?
    """, (
        user_id,
    )).fetchone()

    conn.close()

    waters = [
        row
        for row in all_waters
        if parse_database_timestamp(
            row["created_at"]
        ).date() == today
    ]

    water = round(
        sum(
            row["amount"] or 0
            for row in waters
        ),
        1
    )

    if settings:

        water_goal = settings[
            "water_goal"
        ]

    else:

        water_goal = 2500

    if water_goal > 0:

        percentage = min(
            (
                water /
                water_goal
            ) * 100,
            100
        )

    else:

        percentage = 0

    return render_template(
        "water.html",
        user_name=session["user_name"],
        waters=waters,
        water=water,
        water_goal=water_goal,
        percentage=round(
            percentage,
            1
        ),
        today_ist=now_ist()
    )


# =========================================================
# ADD WATER
# =========================================================

@app.route(
    "/add-water",
    methods=["POST"]
)
def add_water():

    if "user_id" not in session:

        return redirect(
            "/login"
        )

    try:

        amount = float(
            request.form.get(
                "amount",
                0
            )
        )

    except ValueError:

        return "Invalid water amount."

    if amount <= 0:

        return (
            "Water amount must be "
            "greater than zero."
        )

    conn = get_db()

    conn.execute("""
        INSERT INTO water
        (
            user_id,
            amount,
            created_at
        )
        VALUES (?, ?, ?)
    """, (
        session["user_id"],
        amount,
        current_ist_timestamp()
    ))

    conn.commit()

    conn.close()

    next_page = request.form.get(
        "next",
        "/water"
    )

    return redirect(
        next_page
    )


# =========================================================
# ADD FOOD
# =========================================================

@app.route(
    "/add-food",
    methods=["POST"]
)
def add_food():

    if "user_id" not in session:

        return redirect(
            "/login"
        )

    food_key = request.form.get(
        "food_key",
        ""
    )

    meal_type = request.form.get(
        "meal_type",
        ""
    )

    try:

        quantity = float(
            request.form.get(
                "quantity",
                0
            )
        )

    except ValueError:

        return "Invalid quantity."

    if food_key not in FOOD_DATABASE:

        return "Invalid food."

    if not meal_type:

        return "Meal type is required."

    if quantity <= 0:

        return (
            "Quantity must be "
            "greater than zero."
        )

    food = FOOD_DATABASE[
        food_key
    ]

    calories = (
        food["calories"]
        * quantity
    )

    protein = (
        food["protein"]
        * quantity
    )

    carbs = (
        food["carbs"]
        * quantity
    )

    fat = (
        food["fat"]
        * quantity
    )

    conn = get_db()

    conn.execute("""
        INSERT INTO food
        (
            user_id,
            food_name,
            meal_type,
            quantity,
            calories,
            protein,
            carbs,
            fat,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        session["user_id"],
        food["name"],
        meal_type,
        quantity,
        round(
            calories,
            2
        ),
        round(
            protein,
            2
        ),
        round(
            carbs,
            2
        ),
        round(
            fat,
            2
        ),
        current_ist_timestamp()
    ))

    conn.commit()

    conn.close()

    next_page = request.form.get(
        "next",
        "/food"
    )

    return redirect(
        next_page
    )


# =========================================================
# DELETE FOOD
# =========================================================

@app.route(
    "/delete-food/<int:food_id>",
    methods=["POST"]
)
def delete_food(food_id):

    if "user_id" not in session:

        return redirect(
            "/login"
        )

    conn = get_db()

    conn.execute("""
        DELETE FROM food
        WHERE id = ?
        AND user_id = ?
    """, (
        food_id,
        session["user_id"]
    ))

    conn.commit()

    conn.close()

    next_page = request.form.get(
        "next",
        "/food"
    )

    return redirect(
        next_page
    )


# =========================================================
# DELETE WATER
# =========================================================

@app.route(
    "/delete-water/<int:water_id>",
    methods=["POST"]
)
def delete_water(water_id):

    if "user_id" not in session:

        return redirect(
            "/login"
        )

    conn = get_db()

    conn.execute("""
        DELETE FROM water
        WHERE id = ?
        AND user_id = ?
    """, (
        water_id,
        session["user_id"]
    ))

    conn.commit()

    conn.close()

    next_page = request.form.get(
        "next",
        "/water"
    )

    return redirect(
        next_page
    )


# =========================================================
# REPORTS
# =========================================================

@app.route("/reports")
def reports():

    if "user_id" not in session:

        return redirect(
            "/login"
        )

    user_id = session["user_id"]

    today = now_ist().date()

    conn = get_db()

    all_foods = conn.execute("""
        SELECT *
        FROM food
        WHERE user_id = ?
    """, (
        user_id,
    )).fetchall()

    all_waters = conn.execute("""
        SELECT *
        FROM water
        WHERE user_id = ?
    """, (
        user_id,
    )).fetchall()

    conn.close()

    # Last 7 IST calendar dates.
    report_dates = [
        today - timedelta(days=i)
        for i in range(
            6,
            -1,
            -1
        )
    ]

    food_by_date = {}

    water_by_date = {}

    for row in all_foods:

        local_date = (
            parse_database_timestamp(
                row["created_at"]
            ).date()
        )

        if local_date in report_dates:

            bucket = food_by_date.setdefault(
                local_date,
                {
                    "calories": 0.0,
                    "protein": 0.0,
                    "meals": 0
                }
            )

            bucket["calories"] += (
                row["calories"] or 0
            )

            bucket["protein"] += (
                row["protein"] or 0
            )

            bucket["meals"] += 1

    for row in all_waters:

        local_date = (
            parse_database_timestamp(
                row["created_at"]
            ).date()
        )

        if local_date in report_dates:

            water_by_date[
                local_date
            ] = (
                water_by_date.get(
                    local_date,
                    0.0
                )
                + (
                    row["amount"]
                    or 0
                )
            )

    daily_data = []

    for report_date in report_dates:

        food_data = food_by_date.get(
            report_date,
            {
                "calories": 0.0,
                "protein": 0.0,
                "meals": 0
            }
        )

        daily_data.append({
            "date": report_date.isoformat(),

            "calories": round(
                food_data["calories"],
                1
            ),

            "protein": round(
                food_data["protein"],
                1
            ),

            "meals": food_data[
                "meals"
            ],

            "water": round(
                water_by_date.get(
                    report_date,
                    0.0
                ),
                1
            )
        })

    labels = []

    calories = []

    water = []

    protein = []

    meals = []

    for row in daily_data:

        date_object = datetime.strptime(
            row["date"],
            "%Y-%m-%d"
        )

        labels.append(
            date_object.strftime(
                "%d %b"
            )
        )

        calories.append(
            row["calories"]
        )

        water.append(
            row["water"]
        )

        protein.append(
            row["protein"]
        )

        meals.append(
            row["meals"]
        )

    return render_template(
        "reports.html",

        user_name=session[
            "user_name"
        ],

        daily_data=daily_data,

        labels=labels,

        calories=calories,

        water=water,

        protein=protein,

        meals=meals,

        total_calories=round(
            sum(calories),
            1
        ),

        total_protein=round(
            sum(protein),
            1
        ),

        total_meals=sum(
            meals
        ),

        total_water=round(
            sum(water),
            1
        ),

        today_ist=now_ist()
    )


# =========================================================
# SETTINGS
# =========================================================

@app.route(
    "/settings",
    methods=["GET", "POST"]
)
def settings():

    if "user_id" not in session:

        return redirect(
            "/login"
        )

    user_id = session["user_id"]

    conn = get_db()

    if request.method == "POST":

        name = request.form.get(
            "name",
            ""
        ).strip()

        try:

            calorie_goal = float(
                request.form.get(
                    "calorie_goal",
                    2000
                )
            )

            water_goal = float(
                request.form.get(
                    "water_goal",
                    2500
                )
            )

            protein_goal = float(
                request.form.get(
                    "protein_goal",
                    60
                )
            )

        except ValueError:

            conn.close()

            return (
                "Please enter valid numbers."
            )

        if not name:

            conn.close()

            return "Name is required."

        if calorie_goal <= 0:

            conn.close()

            return (
                "Calories goal must be "
                "greater than zero."
            )

        if water_goal <= 0:

            conn.close()

            return (
                "Water goal must be "
                "greater than zero."
            )

        if protein_goal <= 0:

            conn.close()

            return (
                "Protein goal must be "
                "greater than zero."
            )

        conn.execute("""
            UPDATE users
            SET name = ?
            WHERE id = ?
        """, (
            name,
            user_id
        ))

        existing = conn.execute("""
            SELECT user_id
            FROM user_settings
            WHERE user_id = ?
        """, (
            user_id,
        )).fetchone()

        if existing:

            conn.execute("""
                UPDATE user_settings
                SET
                    calorie_goal = ?,
                    water_goal = ?,
                    protein_goal = ?
                WHERE user_id = ?
            """, (
                calorie_goal,
                water_goal,
                protein_goal,
                user_id
            ))

        else:

            conn.execute("""
                INSERT INTO user_settings
                (
                    user_id,
                    calorie_goal,
                    water_goal,
                    protein_goal
                )
                VALUES (?, ?, ?, ?)
            """, (
                user_id,
                calorie_goal,
                water_goal,
                protein_goal
            ))

        conn.commit()

        conn.close()

        session[
            "user_name"
        ] = name

        return redirect(
            "/settings?saved=1"
        )

    user = conn.execute("""
        SELECT *
        FROM users
        WHERE id = ?
    """, (
        user_id,
    )).fetchone()

    user_settings = conn.execute("""
        SELECT *
        FROM user_settings
        WHERE user_id = ?
    """, (
        user_id,
    )).fetchone()

    if user_settings is None:

        conn.execute("""
            INSERT INTO user_settings
            (
                user_id,
                calorie_goal,
                water_goal,
                protein_goal
            )
            VALUES (?, 2000, 2500, 60)
        """, (
            user_id,
        ))

        conn.commit()

        user_settings = conn.execute("""
            SELECT *
            FROM user_settings
            WHERE user_id = ?
        """, (
            user_id,
        )).fetchone()

    conn.close()

    saved = (
        request.args.get(
            "saved"
        ) == "1"
    )

    return render_template(
        "settings.html",
        user=user,
        settings=user_settings,
        saved=saved
    )


# =========================================================
# LOGOUT
# =========================================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(
        "/login"
    )


# =========================================================
# START
# =========================================================

if __name__ == "__main__":

    init_db()

    app.run(
        debug=False
    )
