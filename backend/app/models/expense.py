from datetime import datetime
from app import db


class Expense(db.Model):
    __tablename__ = "expenses"

    id = db.Column(db.Integer, primary_key=True)
    flat_id = db.Column(db.Integer, db.ForeignKey("flats.id", ondelete="CASCADE"), nullable=False)
    paid_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    title = db.Column(db.String(200), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(50), nullable=True, default="general")
    description = db.Column(db.Text, nullable=True)
    bill_url = db.Column(db.String(500), nullable=True)   # S3 or local URL
    split_type = db.Column(db.String(20), nullable=False, default="equal")  # equal | custom | percent
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    splits = db.relationship("ExpenseSplit", backref="expense", lazy=True, cascade="all, delete-orphan")

    def to_dict(self, include_splits=False):
        data = {
            "id": self.id,
            "flat_id": self.flat_id,
            "paid_by_id": self.paid_by_id,
            "title": self.title,
            "amount": self.amount,
            "category": self.category,
            "description": self.description,
            "bill_url": self.bill_url,
            "split_type": self.split_type,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_splits:
            data["splits"] = [s.to_dict() for s in self.splits]
        return data


class ExpenseSplit(db.Model):
    __tablename__ = "expense_splits"

    id = db.Column(db.Integer, primary_key=True)
    expense_id = db.Column(db.Integer, db.ForeignKey("expenses.id", ondelete="CASCADE"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    is_settled = db.Column(db.Boolean, default=False)
    settled_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "expense_id": self.expense_id,
            "user_id": self.user_id,
            "amount": self.amount,
            "is_settled": self.is_settled,
            "settled_at": self.settled_at.isoformat() if self.settled_at else None,
        }
