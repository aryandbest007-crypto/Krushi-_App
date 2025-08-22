
import os, json, datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from dotenv import load_dotenv

# Load env
load_dotenv()
DEFAULT_LANG = os.getenv("DEFAULT_LANG", "en")
SECRET = os.getenv("FLASK_SECRET", "dev-secret")

app = Flask(__name__)
app.secret_key = SECRET

# ✅ Absolute path for SQLite database (cross-platform)
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "krushi.db")
os.makedirs(DATA_DIR, exist_ok=True)

app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{DB_PATH}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

# ---------------------- Models ----------------------
class Price(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    market = db.Column(db.String(64), nullable=False)
    commodity = db.Column(db.String(64), nullable=False)
    unit = db.Column(db.String(32), nullable=False, default="Quintal")
    price = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(8), nullable=False, default="INR")
    date = db.Column(db.String(16), nullable=False)

class Tip(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    crop = db.Column(db.String(64), nullable=False)
    season = db.Column(db.String(32), nullable=False)
    lang = db.Column(db.String(8), nullable=False, default="en")
    content = db.Column(db.Text, nullable=False)

class Pest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), nullable=False)
    # ✅ Store symptoms as JSON list (works on SQLite via TEXT + JSON serialization)
    symptoms = db.Column(db.JSON, nullable=False)
    remedy = db.Column(db.Text, nullable=False)

# ---------------------- i18n ----------------------
def load_i18n(lang):
    path = os.path.join("translations", f"{lang}.json")
    if not os.path.exists(path):
        path = os.path.join("translations", f"{DEFAULT_LANG}.json")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

@app.context_processor
def inject_globals():
    lang = session.get("lang", DEFAULT_LANG)
    txt = load_i18n(lang)
    return dict(txt=txt, lang=lang, available_langs=["en","hi","mr"])

# ---------------------- Routes ----------------------
@app.route("/setlang/<code>")
def setlang(code):
    session["lang"] = code
    ref = request.referrer or url_for("home")
    return redirect(ref)

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/advisory")
def advisory():
    q = request.args.get("q", "")
    season = request.args.get("season", "").strip()
    lang = session.get("lang", DEFAULT_LANG)
    query = Tip.query.filter_by(lang=lang)
    if q:
        query = query.filter(Tip.crop.ilike(f"%{q}%"))
    if season:
        query = query.filter(Tip.season.ilike(f"%{season}%"))
    tips = query.order_by(Tip.crop.asc()).all()
    return render_template("advisory.html", tips=tips, q=q, season=season)

@app.route("/prices", methods=["GET", "POST"])
def prices():
    if request.method == "POST":
        if not session.get("is_admin"):
            flash("Admin only", "error")
            return redirect(url_for("prices"))
        try:
            market = request.form["market"].strip()
            commodity = request.form["commodity"].strip()
            unit = request.form.get("unit","Quintal").strip() or "Quintal"
            price = float(request.form["price"])
            currency = request.form.get("currency","INR").strip() or "INR"
            date = request.form.get("date") or str(datetime.date.today())
            db.session.add(Price(market=market, commodity=commodity, unit=unit, price=price, currency=currency, date=date))
            db.session.commit()
            flash("Price added", "ok")
        except Exception as e:
            db.session.rollback()
            flash(f"Failed to add price: {e}", "error")
        return redirect(url_for("prices"))

    q = request.args.get("q","").strip()
    sort = request.args.get("sort","date_desc")
    query = Price.query
    if q:
        query = query.filter(
            db.or_(
                Price.market.ilike(f"%{q}%"),
                Price.commodity.ilike(f"%{q}%")
            )
        )
    # Simple sorting
    if sort == "price_asc":
        query = query.order_by(Price.price.asc())
    elif sort == "price_desc":
        query = query.order_by(Price.price.desc())
    elif sort == "date_asc":
        query = query.order_by(Price.date.asc())
    else:
        query = query.order_by(Price.date.desc())

    rows = query.all()
    return render_template("prices.html", rows=rows, q=q, sort=sort)

@app.route("/pests", methods=["GET", "POST"])
def pests():
    diagnosis = None
    if request.method == "POST":
        symptoms = [s.strip().lower() for s in request.form.get("symptoms","").split(",") if s.strip()]
        best = None
        best_score = 0
        for p in Pest.query.order_by(Pest.name.asc()).all():
            ps = [s.strip().lower() for s in (p.symptoms or [])]
            score = sum(1 for s in symptoms if s in ps)
            if score > best_score:
                best = p
                best_score = score
        if best:
            diagnosis = {"name": best.name, "remedy": best.remedy, "matched": best_score}
        else:
            diagnosis = {"name": None, "remedy": "No clear match. Consult local extension officer.", "matched": 0}
    pests = Pest.query.order_by(Pest.name.asc()).all()
    return render_template("pests.html", pests=pests, diagnosis=diagnosis)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        pwd = request.form.get("password","")
        if pwd == os.getenv("ADMIN_PASSWORD", "admin123"):
            session["is_admin"] = True
            flash(load_i18n(session.get('lang', DEFAULT_LANG))["logged_in"], "ok")
            return redirect(url_for("admin"))
        flash(load_i18n(session.get('lang', DEFAULT_LANG))["wrong_password"], "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.pop("is_admin", None)
    flash(load_i18n(session.get('lang', DEFAULT_LANG))["logged_out"], "ok")
    return redirect(url_for("home"))

@app.route("/admin", methods=["GET","POST"])
def admin():
    if not session.get("is_admin"):
        return redirect(url_for("login"))
    if request.method == "POST":
        kind = request.form.get("kind")
        try:
            if kind == "tip":
                db.session.add(Tip(
                    crop=request.form["crop"].strip(),
                    season=request.form["season"].strip(),
                    lang=request.form.get("lang","en"),
                    content=request.form["content"].strip()
                ))
                db.session.commit()
                flash("Tip added", "ok")
            elif kind == "pest":
                # Convert incoming comma separated to list
                symptoms_raw = request.form["symptoms"]
                symptoms = [s.strip() for s in symptoms_raw.split(",") if s.strip()]
                db.session.add(Pest(
                    name=request.form["name"].strip(),
                    symptoms=symptoms,
                    remedy=request.form["remedy"].strip()
                ))
                db.session.commit()
                flash("Pest record added", "ok")
        except Exception as e:
            db.session.rollback()
            flash(f"Failed to save: {e}", "error")

    tips = Tip.query.order_by(Tip.id.desc()).limit(10).all()
    pests = Pest.query.order_by(Pest.id.desc()).limit(10).all()
    return render_template("admin.html", tips=tips, pests=pests)

# ---------------------- Bootstrap/Seed ----------------------
def bootstrap_if_needed():
    with app.app_context():
        db.create_all()

        # Seed if tables are empty
        if not Price.query.first():
            try:
                # Seed Prices
                with open(os.path.join(DATA_DIR, "prices.json"), "r", encoding="utf-8") as f:
                    for r in json.load(f):
                        db.session.add(Price(**r))

                # Seed Tips
                with open(os.path.join(DATA_DIR, "tips.json"), "r", encoding="utf-8") as f:
                    for r in json.load(f):
                        db.session.add(Tip(**r))

                # Seed Pests (accepts list or string for symptoms)
                with open(os.path.join(DATA_DIR, "pests.json"), "r", encoding="utf-8") as f:
                    for r in json.load(f):
                        sym = r.get("symptoms", [])
                        if isinstance(sym, str):
                            sym = [s.strip() for s in sym.split(",") if s.strip()]
                        r["symptoms"] = sym
                        db.session.add(Pest(**r))

                db.session.commit()
                print("✅ Database seeded successfully")
            except FileNotFoundError as e:
                print(f"⚠️ Seed file missing: {e}")

if __name__ == "__main__":
    bootstrap_if_needed()
    app.run(host="0.0.0.0", port=5000, debug=True)
