"""
split_service.py
Handles expense split calculations and balance computation.
"""
from collections import defaultdict
from app import db
from app.models.expense import Expense, ExpenseSplit
from app.models.settlement import Settlement


def calculate_splits(total_amount, split_type, members, custom_splits=None):
    """
    Returns dict {user_id: amount} for a given split type.

    split_type:
        "equal"   - evenly among all members
        "custom"  - custom_splits = [{user_id, amount}, ...]
        "percent" - custom_splits = [{user_id, percent}, ...]
    """
    result = {}
    member_ids = [m.id for m in members]

    if split_type == "equal":
        per_person = total_amount / len(member_ids) if member_ids else 0
        for uid in member_ids:
            result[uid] = per_person

    elif split_type == "custom":
        if not custom_splits:
            raise ValueError("custom_splits required for split_type='custom'")
        for item in custom_splits:
            uid = int(item["user_id"])
            if uid not in member_ids:
                raise ValueError(f"User {uid} is not a flat member")
            result[uid] = float(item["amount"])

    elif split_type == "percent":
        if not custom_splits:
            raise ValueError("custom_splits required for split_type='percent'")
        total_pct = sum(float(item["percent"]) for item in custom_splits)
        if abs(total_pct - 100) > 0.01:
            raise ValueError(f"Percentages must sum to 100, got {total_pct}")
        for item in custom_splits:
            uid = int(item["user_id"])
            if uid not in member_ids:
                raise ValueError(f"User {uid} is not a flat member")
            result[uid] = total_amount * float(item["percent"]) / 100.0

    return result


def calculate_balances(flat_id):
    """
    For a flat, compute net balance per user (positive = owed money, negative = owes money).
    Returns list of {user_id, user_name, balance}.
    """
    # Balance: how much net each person is owed
    # Payer of expense is "owed" their own split amount back from others
    net = defaultdict(float)

    expenses = Expense.query.filter_by(flat_id=flat_id).all()
    for expense in expenses:
        for split in expense.splits:
            if split.user_id == expense.paid_by_id:
                # Payer: they paid total but owe their own split
                # Net gain = total_amount - their split
                net[expense.paid_by_id] += (expense.amount - split.amount)
            else:
                # Non-payer: they owe their split to payer
                net[split.user_id] -= split.amount
                net[expense.paid_by_id] += split.amount

    # Adjust for payer's own deduction already included above - recalculate cleanly
    net = defaultdict(float)
    for expense in expenses:
        payer_id = expense.paid_by_id
        if payer_id is None:
            continue
        # Payer paid for everyone
        net[payer_id] += expense.amount
        # Each person owes their split
        for split in expense.splits:
            net[split.user_id] -= split.amount

    # Adjust for settlements
    settlements = Settlement.query.filter_by(flat_id=flat_id).all()
    for s in settlements:
        if s.payer_id:
            net[s.payer_id] += s.amount   # payer paid, reduces their debt
        if s.payee_id:
            net[s.payee_id] -= s.amount   # payee received, reduces what they're owed

    from app.models.user import User
    members = User.query.filter_by(flat_id=flat_id).all()
    result = []
    for member in members:
        result.append({
            "user_id": member.id,
            "user_name": member.name,
            "balance": round(net.get(member.id, 0.0), 2)
        })
    return result


def calculate_optimal_settlements(flat_id):
    """
    Minimize number of transactions to settle all debts using greedy algorithm.
    Returns list of {from_user_id, from_user_name, to_user_id, to_user_name, amount}.
    """
    balances = calculate_balances(flat_id)

    # Separate into debtors (owe money, balance < 0) and creditors (owed money, balance > 0)
    debtors = [(b["user_id"], b["user_name"], -b["balance"]) for b in balances if b["balance"] < -0.01]
    creditors = [(b["user_id"], b["user_name"], b["balance"]) for b in balances if b["balance"] > 0.01]

    debtors = list(sorted(debtors, key=lambda x: -x[2]))
    creditors = list(sorted(creditors, key=lambda x: -x[2]))

    transactions = []
    i, j = 0, 0
    debtor_amounts = [d[2] for d in debtors]
    creditor_amounts = [c[2] for c in creditors]

    while i < len(debtors) and j < len(creditors):
        debtor_id, debtor_name, debt = debtors[i][0], debtors[i][1], debtor_amounts[i]
        creditor_id, creditor_name, credit = creditors[j][0], creditors[j][1], creditor_amounts[j]

        amount = min(debt, credit)
        if amount > 0.01:
            transactions.append({
                "from_user_id": debtor_id,
                "from_user_name": debtor_name,
                "to_user_id": creditor_id,
                "to_user_name": creditor_name,
                "amount": round(amount, 2)
            })

        debtor_amounts[i] -= amount
        creditor_amounts[j] -= amount

        if debtor_amounts[i] < 0.01:
            i += 1
        if creditor_amounts[j] < 0.01:
            j += 1

    return transactions
