from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models.settlement import Settlement
from app.models.user import User
from app.models.flat import Flat

settlements_bp = Blueprint("settlements", __name__)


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


@settlements_bp.route("", methods=["POST"])
@jwt_required()
def create_settlement():
    """Record a payment settlement between two flat members."""
    user_id = int(get_jwt_identity())
    user, flat, err = _get_user_flat(user_id)
    if err:
        return err

    data = request.get_json() or {}
    payee_id = data.get("payee_id")
    amount = data.get("amount")
    note = data.get("note", "").strip()

    if not payee_id:
        return jsonify({"success": False, "error": "payee_id is required"}), 400
    try:
        payee_id = int(payee_id)
        amount = float(amount)
        if amount <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "Valid payee_id and positive amount required"}), 400

    if payee_id == user_id:
        return jsonify({"success": False, "error": "Cannot settle with yourself"}), 400

    payee = User.query.get(payee_id)
    if not payee or payee.flat_id != flat.id:
        return jsonify({"success": False, "error": "Payee must be a member of the flat"}), 400

    settlement = Settlement(
        flat_id=flat.id,
        payer_id=user_id,
        payee_id=payee_id,
        amount=round(amount, 2),
        note=note or None
    )
    db.session.add(settlement)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Settlement recorded successfully",
        "settlement": settlement.to_dict()
    }), 201


@settlements_bp.route("", methods=["GET"])
@jwt_required()
def list_settlements():
    """List all settlements for the flat."""
    user_id = int(get_jwt_identity())
    user, flat, err = _get_user_flat(user_id)
    if err:
        return err

    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)

    paginated = Settlement.query.filter_by(flat_id=flat.id)\
        .order_by(Settlement.created_at.desc())\
        .paginate(page=page, per_page=per_page, error_out=False)

    return jsonify({
        "success": True,
        "settlements": [s.to_dict() for s in paginated.items],
        "total": paginated.total,
        "pages": paginated.pages,
        "page": page
    }), 200


@settlements_bp.route("/<int:settlement_id>", methods=["GET"])
@jwt_required()
def get_settlement(settlement_id):
    """Get a single settlement."""
    user_id = int(get_jwt_identity())
    user, flat, err = _get_user_flat(user_id)
    if err:
        return err

    settlement = Settlement.query.filter_by(id=settlement_id, flat_id=flat.id).first()
    if not settlement:
        return jsonify({"success": False, "error": "Settlement not found"}), 404

    return jsonify({"success": True, "settlement": settlement.to_dict()}), 200


@settlements_bp.route("/<int:settlement_id>", methods=["DELETE"])
@jwt_required()
def delete_settlement(settlement_id):
    """Delete a settlement (only payer or creator can)."""
    user_id = int(get_jwt_identity())
    user, flat, err = _get_user_flat(user_id)
    if err:
        return err

    settlement = Settlement.query.filter_by(id=settlement_id, flat_id=flat.id).first()
    if not settlement:
        return jsonify({"success": False, "error": "Settlement not found"}), 404

    if settlement.payer_id != user_id and flat.created_by_id != user_id:
        return jsonify({"success": False, "error": "Only payer or flat creator can delete settlement"}), 403

    db.session.delete(settlement)
    db.session.commit()
    return jsonify({"success": True, "message": "Settlement deleted"}), 200


@settlements_bp.route("/suggested", methods=["GET"])
@jwt_required()
def suggested_settlements():
    """Get suggested settlements to minimize transactions."""
    user_id = int(get_jwt_identity())
    user, flat, err = _get_user_flat(user_id)
    if err:
        return err

    from app.services.split_service import calculate_optimal_settlements
    suggestions = calculate_optimal_settlements(flat.id)
    return jsonify({"success": True, "suggestions": suggestions}), 200
