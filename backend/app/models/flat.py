import random
import string
from datetime import datetime
from app import db

def generate_invite_code(length=6):
    characters = string.ascii_uppercase + string.digits
    # Exclude easily confused characters like O, 0, I, 1
    characters = characters.replace("O", "").replace("0", "").replace("I", "").replace("1", "")
    return "".join(random.choice(characters) for _ in range(length))

class Flat(db.Model):
    __tablename__ = "flats"
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    invite_code = db.Column(db.String(10), unique=True, nullable=False, index=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    members = db.relationship("User", backref="flat", lazy=True, foreign_keys="User.flat_id")
    expenses = db.relationship("Expense", backref="flat", lazy=True, cascade="all, delete-orphan")
    settlements = db.relationship("Settlement", backref="flat", lazy=True, cascade="all, delete-orphan")
    
    @staticmethod
    def create_with_unique_code(name, created_by_id):
        while True:
            code = generate_invite_code()
            if not Flat.query.filter_by(invite_code=code).first():
                break
        flat = Flat(name=name, invite_code=code, created_by_id=created_by_id)
        return flat
        
    def to_dict(self, include_members=False):
        data = {
            "id": self.id,
            "name": self.name,
            "invite_code": self.invite_code,
            "created_by_id": self.created_by_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "member_count": len(self.members)
        }
        if include_members:
            data["members"] = [member.to_dict() for member in self.members]
        return data
