from flask import Flask, request, jsonify
from datetime import datetime, date
from sqlalchemy import func
from models import db, User, Category, Transaction, Goal
from flask import render_template


app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///database.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

# Create tables once
with app.app_context():
    db.create_all()

# ---------------- HOME ----------------

@app.route("/dashboard")
def dashboard():
    return render_template("index.html")


@app.route("/")
def home():
    return jsonify({"message": "SmartSpend AI running"})

@app.route("/routes")
def routes():
    return jsonify([str(r) for r in app.url_map.iter_rules()])

# ---------------- USERS ----------------
@app.route("/users", methods=["POST"])
def create_user():
    d = request.get_json()
    user = User(
        name=d["name"],
        email=d["email"],
        monthly_income=d["monthly_income"]
    )
    db.session.add(user)
    db.session.commit()
    return jsonify({"user_id": user.id})

# ---------------- CATEGORIES ----------------
@app.route("/categories", methods=["POST"])
def create_category():
    d = request.get_json()
    cat = Category(
        user_id=d["user_id"],
        name=d["name"],
        planned_amount=d["planned_amount"]
    )
    db.session.add(cat)
    db.session.commit()
    return jsonify({"category_id": cat.id})

# ---------------- TRANSACTIONS ----------------
@app.route("/transactions", methods=["POST"])
def add_transaction():
    d = request.get_json()
    t = Transaction(
        user_id=d["user_id"],
        category_id=d["category_id"],
        amount=d["amount"],
        note=d.get("note", "")
    )
    db.session.add(t)
    db.session.commit()
    return jsonify({"transaction_id": t.id})

# ---------------- BUDGET ----------------
@app.route("/budget/<int:user_id>")
def budget(user_id):
    result = []
    cats = Category.query.filter_by(user_id=user_id).all()

    for c in cats:
        spent = db.session.query(
            func.coalesce(func.sum(Transaction.amount), 0)
        ).filter(
            Transaction.user_id == user_id,
            Transaction.category_id == c.id
        ).scalar()

        result.append({
            "category": c.name,
            "planned": c.planned_amount,
            "spent": spent,
            "remaining": c.planned_amount - spent
        })

    return jsonify(result)

# ---------------- GOALS ----------------
@app.route("/goals", methods=["POST"])
def create_goal():
    d = request.get_json()
    g = Goal(
        user_id=d["user_id"],
        title=d["title"],
        target_amount=d["target_amount"],
        deadline=datetime.strptime(d["deadline"], "%Y-%m-%d").date()
    )
    db.session.add(g)
    db.session.commit()
    return jsonify({"goal_id": g.id})

# ---------------- GOAL PROGRESS ----------------
@app.route("/goal-progress/<int:goal_id>")
def goal_progress(goal_id):
    goal = Goal.query.get_or_404(goal_id)

    spent = db.session.query(
        func.coalesce(func.sum(Transaction.amount), 0)
    ).filter(Transaction.user_id == goal.user_id).scalar()

    remaining = max(goal.target_amount - spent, 0)
    days_left = max((goal.deadline - date.today()).days, 1)

    return jsonify({
        "goal": goal.title,
        "remaining_amount": remaining,
        "days_left": days_left,
        "daily_saving_required": round(remaining / days_left, 2)
    })

# ---------------- USER FINANCIAL ADVISOR ----------------
@app.route("/advisor/user/<int:user_id>")
def user_advisor(user_id):
    user = User.query.get_or_404(user_id)

    total_spent = db.session.query(
        func.coalesce(func.sum(Transaction.amount), 0)
    ).filter(Transaction.user_id == user_id).scalar()

    savings = user.monthly_income - total_spent

    categories = Category.query.filter_by(user_id=user_id).all()
    warnings = []

    for c in categories:
        spent = db.session.query(
            func.coalesce(func.sum(Transaction.amount), 0)
        ).filter(
            Transaction.user_id == user_id,
            Transaction.category_id == c.id
        ).scalar()

        if spent > c.planned_amount:
            warnings.append(
                f"Overspending in {c.name} by ₹{round(spent - c.planned_amount, 2)}"
            )

    return jsonify({
        "user": user.name,
        "income": user.monthly_income,
        "spent": total_spent,
        "savings": savings,
        "warnings": warnings
    })

# ---------------- SMART GOAL ADVISOR ----------------
@app.route("/advisor/goal/<int:goal_id>")
def goal_advisor(goal_id):
    goal = Goal.query.get_or_404(goal_id)

    total_spent = db.session.query(
        func.coalesce(func.sum(Transaction.amount), 0)
    ).filter(Transaction.user_id == goal.user_id).scalar()

    remaining = max(goal.target_amount - total_spent, 0)
    days_left = max((goal.deadline - date.today()).days, 1)
    months_left = max(days_left // 30, 1)

    monthly_required = remaining / months_left

    if monthly_required <= 5000:
        status = "safe"
    elif monthly_required <= 15000:
        status = "moderate"
    else:
        status = "risky"

    return jsonify({
        "goal": goal.title,
        "remaining_amount": remaining,
        "months_left": months_left,
        "monthly_required": round(monthly_required, 2),
        "status": status
    })

# ---------------- ANALYTICS ----------------
@app.route("/analytics/<int:user_id>")
def analytics(user_id):
    cats = Category.query.filter_by(user_id=user_id).all()
    total = 0
    breakdown = []

    for c in cats:
        spent = db.session.query(
            func.coalesce(func.sum(Transaction.amount), 0)
        ).filter(
            Transaction.user_id == user_id,
            Transaction.category_id == c.id
        ).scalar()

        total += spent
        breakdown.append({
            "category": c.name,
            "spent": spent
        })

    for b in breakdown:
        b["percentage"] = round((b["spent"] / total) * 100, 2) if total > 0 else 0

    return jsonify({
        "total_spent": total,
        "breakdown": breakdown
    })

# -----------------------------
# ML: SPENDING PREDICTION
# -----------------------------
import numpy as np
from sklearn.linear_model import LinearRegression

@app.route("/ml/predict-spending/<int:user_id>")
def predict_spending(user_id):
    # Fetch user transactions ordered by time
    transactions = Transaction.query.filter_by(
        user_id=user_id
    ).order_by(Transaction.created_at).all()

    if len(transactions) < 3:
        return jsonify({
            "message": "Not enough data for prediction",
            "required_transactions": 3
        })

    # Prepare dataset
    X = np.array(range(len(transactions))).reshape(-1, 1)
    y = np.array([t.amount for t in transactions])

    # Train model
    model = LinearRegression()
    model.fit(X, y)

    # Predict next month spending
    next_index = np.array([[len(transactions)]])
    predicted = model.predict(next_index)[0]

    return jsonify({
        "model": "Linear Regression",
        "transactions_used": len(transactions),
        "predicted_next_spending": round(float(predicted), 2),
        "note": "Prediction based on past spending trend"
    })


# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)
