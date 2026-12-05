import os
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.utils import secure_filename
from app import db
from app.models.expense import Expense, ExpenseSplit
from app.models.user import User
from app.models.flat import Flat
from app.services.split_service import calculate_splits

expenses_bp = Blueprint("expenses", __name__)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "pdf", "webp"}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def _get_user_flat(user_id):
    user = User.query.get(user_id)
    if not user:
        return None, None, (jsonify({"success": False, "error": "User not found"}), 404)
    if not user.flat_id:
        return user, None, (jsonify({"success": False, "error": "You are not in any flat"}), 400)
    flat = Flat.query.get(user.flat_id)
    if not flat:
        return user, None, (jsonify({"success": False, "error": "Flat not found"}), 404)
    return user, flat, None


@expenses_bp.route("", methods=["POST"])
@jwt_required()
def create_expense():
    """Add a new expense to the flat."""
    user_id = int(get_jwt_identity())
    user, flat, err = _get_user_flat(user_id)
    if err:
        return err

    # Support both JSON and form-data (for file uploads)
    if request.is_json:
        data = request.get_json() or {}
        bill_file = None
    else:
        data = request.form.to_dict()
        bill_file = request.files.get("bill")

    title = data.get("title", "").strip()
    amount = data.get("amount")
    split_type = data.get("split_type", "equal").lower()
    category = data.get("category", "general").strip()
    description = data.get("description", "").strip()
    paid_by_id = int(data.get("paid_by_id", user_id))
    custom_splits = data.get("splits")  # list of {user_id, amount/percent}

    if not title:
        return jsonify({"success": False, "error": "Title is required"}), 400
    try:
        amount = float(amount)
        if amount <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "Valid positive amount is required"}), 400

    if split_type not in ("equal", "custom", "percent"):
        return jsonify({"success": False, "error": "split_type must be 'equal', 'custom', or 'percent'"}), 400

    # Validate payer is a flat member
    payer = User.query.get(paid_by_id)
    if not payer or payer.flat_id != flat.id:
        return jsonify({"success": False, "error": "Payer must be a member of the flat"}), 400

    # Handle bill file upload
    bill_url = None
    if bill_file and bill_file.filename and allowed_file(bill_file.filename):
        # Try S3 first, fall back to local
        try:
            from app.services.s3_service import upload_to_s3
            bill_url = upload_to_s3(bill_file, current_app.config)
        except Exception:
            filename = secure_filename(bill_file.filename)
            upload_folder = current_app.config["UPLOAD_FOLDER"]
            os.makedirs(upload_folder, exist_ok=True)
            filepath = os.path.join(upload_folder, filename)
            bill_file.save(filepath)
            bill_url = f"/uploads/{filename}"

    expense = Expense(
        flat_id=flat.id,
        paid_by_id=paid_by_id,
        title=title,
        amount=amount,
        category=category,
        description=description or None,
        bill_url=bill_url,
        split_type=split_type,
    )
    db.session.add(expense)
    db.session.flush()

    # Calculate and save splits
    members = flat.members
    split_amounts = calculate_splits(amount, split_type, members, custom_splits)
    for uid, split_amt in split_amounts.items():
        split = ExpenseSplit(expense_id=expense.id, user_id=uid, amount=round(split_amt, 2))
        db.session.add(split)

    db.session.commit()
    return jsonify({
        "success": True,
        "message": "Expense added successfully",
        "expense": expense.to_dict(include_splits=True)
    }), 201


@expenses_bp.route("", methods=["GET"])
@jwt_required()
def list_expenses():
    """List all expenses for the user's flat."""
    user_id = int(get_jwt_identity())
    user, flat, err = _get_user_flat(user_id)
    if err:
        return err

    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    category = request.args.get("category")

    query = Expense.query.filter_by(flat_id=flat.id)
    if category:
        query = query.filter_by(category=category)
    query = query.order_by(Expense.created_at.desc())

    paginated = query.paginate(page=page, per_page=per_page, error_out=False)
    expenses = [e.to_dict(include_splits=True) for e in paginated.items]

    return jsonify({
        "success": True,
        "expenses": expenses,
        "total": paginated.total,
        "pages": paginated.pages,
        "page": page,
    }), 200


@expenses_bp.route("/<int:expense_id>", methods=["GET"])
@jwt_required()
def get_expense(expense_id):
    """Get a single expense."""
    user_id = int(get_jwt_identity())
    user, flat, err = _get_user_flat(user_id)
    if err:
        return err

    expense = Expense.query.filter_by(id=expense_id, flat_id=flat.id).first()
    if not expense:
        return jsonify({"success": False, "error": "Expense not found"}), 404

    return jsonify({"success": True, "expense": expense.to_dict(include_splits=True)}), 200


@expenses_bp.route("/<int:expense_id>", methods=["PUT"])
@jwt_required()
def update_expense(expense_id):
    """Update an expense (only payer or flat creator can)."""
    user_id = int(get_jwt_identity())
    user, flat, err = _get_user_flat(user_id)
    if err:
        return err

    expense = Expense.query.filter_by(id=expense_id, flat_id=flat.id).first()
    if not expense:
        return jsonify({"success": False, "error": "Expense not found"}), 404

    if expense.paid_by_id != user_id and flat.created_by_id != user_id:
        return jsonify({"success": False, "error": "Only payer or flat creator can update this expense"}), 403

    data = request.get_json() or {}
    if "title" in data and data["title"].strip():
        expense.title = data["title"].strip()
    if "category" in data:
        expense.category = data["category"].strip() or "general"
    if "description" in data:
        expense.description = data["description"].strip() or None

    db.session.commit()
    return jsonify({"success": True, "expense": expense.to_dict(include_splits=True)}), 200


@expenses_bp.route("/<int:expense_id>", methods=["DELETE"])
@jwt_required()
def delete_expense(expense_id):
    """Delete an expense (payer or flat creator)."""
    user_id = int(get_jwt_identity())
    user, flat, err = _get_user_flat(user_id)
    if err:
        return err

    expense = Expense.query.filter_by(id=expense_id, flat_id=flat.id).first()
    if not expense:
        return jsonify({"success": False, "error": "Expense not found"}), 404

    if expense.paid_by_id != user_id and flat.created_by_id != user_id:
        return jsonify({"success": False, "error": "Only payer or flat creator can delete this expense"}), 403

    db.session.delete(expense)
    db.session.commit()
    return jsonify({"success": True, "message": "Expense deleted"}), 200


@expenses_bp.route("/summary", methods=["GET"])
@jwt_required()
def expense_summary():
    """Get summary of who owes whom in the flat."""
    user_id = int(get_jwt_identity())
    user, flat, err = _get_user_flat(user_id)
    if err:
        return err

    from app.services.split_service import calculate_balances
    balances = calculate_balances(flat.id)
    return jsonify({"success": True, "balances": balances}), 200
