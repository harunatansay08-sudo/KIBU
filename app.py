"""KİBU entry point.

Start the development server with either:
    flask --app app run --debug
or:
    python app.py
"""

from kibu import create_app

app = create_app()

if __name__ == "__main__":
    # debug=True gives automatic reload + error pages. Never use it in production.
    app.run(debug=True)
