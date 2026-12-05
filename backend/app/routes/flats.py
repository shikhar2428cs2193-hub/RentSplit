from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models.flat import Flat
from app.models.user import User

flats_bp = Blueprint("flats", __name__)


@flats_bp.route("", methods=["POST"])
@jwt_required()
def create_flat():
    """Create a new flat (user becomes first member)."""
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    if not user:
        return jsonify({"success": False, "error": "User not found"}), 404

    data = request.get_json() or {}
    name = data.get("name", "").strip()
    if not name:
        return jsonify({"success": False, "error": "Flat name is required"}), 400

    flat = Flat.create_with_unique_code(name=name, created_by_id=user_id)
    db.session.add(flat)
    db.session.flush()  # get flat.id before commit

    user.flat_id = flat.id
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Flat created successfully",
        "flat": flat.to_dict(include_members=True)
    }), 201


@flats_bp.route("/join", methods=["POST"])
@jwt_required()
def join_flat():
    """Join an existing flat using invite code."""
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    if not user:
        return jsonify({"success": False, "error": "User not found"}), 404

    data = request.get_json() or {}
    invite_code = data.get("invite_code", "").strip().upper()
    if not invite_code:
        return jsonify({"success": False, "error": "Invite code is required"}), 400

    flat = Flat.query.filter_by(invite_code=invite_code).first()
    if not flat:
        return jsonify({"success": False, "error": "Invalid invite code"}), 404

    if user.flat_id == flat.id:
        return jsonify({"success": False, "error": "You are already a member of this flat"}), 409

    if user.flat_id is not None:
        return jsonify({"success": False, "error": "You are already in another flat. Leave first."}), 409

    user.flat_id = flat.id
    db.session.commit()

    return jsonify({
        "success": True,
        "message": f"Joined flat '{flat.name}' successfully",
        "flat": flat.to_dict(include_members=True)
    }), 200


@flats_bp.route("/my", methods=["GET"])
@jwt_required()
def get_my_flat():
    """Get the flat the current user belongs to."""
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    if not user:
        return jsonify({"success": False, "error": "User not found"}), 404

    if not user.flat_id:
        return jsonify({"success": False, "error": "You are not in any flat"}), 404

    flat = Flat.query.get(user.flat_id)
    if not flat:
        return jsonify({"success": False, "error": "Flat not found"}), 404

    return jsonify({"success": True, "flat": flat.to_dict(include_members=True)}), 200


@flats_bp.route("/<int:flat_id>", methods=["GET"])
@jwt_required()
def get_flat(flat_id):
    """Get a specific flat (must be a member)."""
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    if not user or user.flat_id != flat_id:
        return jsonify({"success": False, "error": "Access denied or flat not found"}), 403

    flat = Flat.query.get(flat_id)
    if not flat:
        return jsonify({"success": False, "error": "Flat not found"}), 404

    return jsonify({"success": True, "flat": flat.to_dict(include_members=True)}), 200


@flats_bp.route("/<int:flat_id>", methods=["PUT"])
@jwt_required()
def update_flat(flat_id):
    """Update flat name (only creator can)."""
    user_id = int(get_jwt_identity())
    flat = Flat.query.get(flat_id)
    if not flat:
        return jsonify({"success": False, "error": "Flat not found"}), 404

    if flat.created_by_id != user_id:
        return jsonify({"success": False, "error": "Only the flat creator can update it"}), 403

    data = request.get_json() or {}
    name = data.get("name", "").strip()
    if name:
        flat.name = name

    db.session.commit()
    return jsonify({"success": True, "flat": flat.to_dict(include_members=True)}), 200


@flats_bp.route("/leave", methods=["POST"])
@jwt_required()
def leave_flat():
    """Leave the current flat."""
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    if not user or not user.flat_id:
        return jsonify({"success": False, "error": "You are not in any flat"}), 404

    user.flat_id = None
    db.session.commit()
    return jsonify({"success": True, "message": "Left flat successfully"}), 200


@flats_bp.route("/<int:flat_id>/members", methods=["GET"])
@jwt_required()
def get_flat_members(flat_id):
    """Get all members of a flat."""
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    if not user or user.flat_id != flat_id:
        return jsonify({"success": False, "error": "Access denied"}), 403

    flat = Flat.query.get(flat_id)
    if not flat:
        return jsonify({"success": False, "error": "Flat not found"}), 404

    members = [m.to_dict() for m in flat.members]
    return jsonify({"success": True, "members": members, "count": len(members)}), 200
