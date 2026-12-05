"""Entry point for running the Flask development server."""
import os
from app import create_app, db

app = create_app()

with app.app_context():
    # Ensure database tables exist on first startup
    db.create_all()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True, use_reloader=False)
