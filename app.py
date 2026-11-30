import sqlite3, requests, os
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from functools import wraps

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY")

db = "database.db"

token = os.getenv("token")

def unauthorized():
    if request.is_json:
        return jsonify({
            "success": False,
            "message": "You must be logged in!"
        }), 401

    flash("User not logged in!", "error")
    return redirect(url_for("index"))

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("user_id") is None:
            return unauthorized()

        with sqlite3.connect(db) as conn:
            user = conn.execute(
                "SELECT id FROM users WHERE id = ?",
                (session["user_id"],)
            ).fetchone()
        if user is None:
            session.clear()
            
            return unauthorized()

        return f(*args, **kwargs)

    return decorated_function

def tmdb_request(endpoint, params):
    response = requests.get(
        f"https://api.themoviedb.org/3/{endpoint}",
        headers={"Authorization": f"Bearer {token}"},
        params=params,
        timeout=10
    )

    return jsonify(response.json()), response.status_code

@app.route("/api/discover")
def discover_movies():
    lang = request.args.get("lang", "en")
    sort_by = request.args.get("sort_by", "popularity")
    order = request.args.get("order", "desc")
    page = request.args.get("page", "1")

    return tmdb_request("discover/movie", {
        "with_original_language": lang,
        "sort_by": f"{sort_by}.{order}",
        "page": page
    })

@app.route("/api/search")
def search_movies():
    query = request.args.get("query", "")
    lang = request.args.get("lang", "en-US")

    return tmdb_request("search/movie", {
        "query": query,
        "language": lang,
        "page": 1
    })

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    session.clear()
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        with sqlite3.connect(db) as conn:
            user = conn.execute(
                "SELECT id, password FROM users WHERE username = ?",
                (username,)
            ).fetchone()

        if user and check_password_hash(user[1], password):
            session["user_id"] = user[0]
            return redirect(url_for("index"))
        else:
            flash("Wrong username or password!", "error")
            return redirect(url_for("login"))
    
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        hashed_password = generate_password_hash(password)

        with sqlite3.connect(db) as conn:
            conn.execute(
                "INSERT INTO users (username, password) VALUES (?, ?)",
                (username, hashed_password)
            )

        return redirect(url_for("login"))

    return render_template("register.html")

@app.route("/movie")
def movie():
    return render_template("movie.html")

@app.route("/profile")
@login_required
def profile():
    with sqlite3.connect(db) as conn:
        user = conn.execute(
            "SELECT username FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        movies = conn.execute(
            "SELECT movie FROM movies WHERE user_id = ?",
            (session["user_id"],)
        ).fetchall()

    return render_template(
        "profile.html",
        username=user[0],
        movies=movies
    )

@app.route("/add_movie", methods=["POST"])
@login_required
def add_movie():
    movie = request.json["movie"]

    with sqlite3.connect(db) as conn:
        conn.execute(
            "INSERT INTO movies (movie, user_id) VALUES (?, ?)",
            (movie, session["user_id"])
        )

    return jsonify({"success": True, "message": "Movie added to list!"})

@app.route('/delete_movie', methods=['POST'])
def delete_movie():
    movie_name = request.form['movie_name']

    with sqlite3.connect(db) as conn:
        conn.execute(
            "DELETE FROM movies WHERE movie = ? AND user_id = ?",
            (movie_name, session["user_id"])
        )

    return redirect(url_for('profile'))

with sqlite3.connect(db) as conn:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            password TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS movies (
            movie TEXT,
            user_id INTEGER,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

if __name__ == "__main__":
    app.run(debug = False)

# http://127.0.0.1:5000/login