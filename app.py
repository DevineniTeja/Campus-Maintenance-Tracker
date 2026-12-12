import os
import mysql.connector

from flask import Flask, request, jsonify
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

app = Flask(__name__)

ALLOWED_STATUSES = ["open", "in_progress", "resolved"]


def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
        port=int(os.getenv("DB_PORT", 3306)),
        connection_timeout=10
    )
    


# Validate text fields
def valid_text(value, max_length):
    return (
        isinstance(value, str)
        and bool(value.strip())
        and len(value) <= max_length
    )


# API 1: Create a maintenance request
@app.route("/requests", methods=["POST"])
def create_request():

    if not request.is_json:
        return jsonify({"error": "JSON body required"}), 400

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON"}), 400

    location = data.get("location")
    description = data.get("description")

    if not valid_text(location, 100):
        return jsonify({"error": "Invalid location"}), 400

    if not valid_text(description, 255):
        return jsonify({"error": "Invalid description"}), 400

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        sql = """
            INSERT INTO maintenance_requests
            (location, description, status)
            VALUES (%s, %s, %s)
        """

        cursor.execute(
            sql,
            (location.strip(), description.strip(), "open")
        )

        connection.commit()

        new_id = cursor.lastrowid

        cursor.execute(
            "SELECT * FROM maintenance_requests WHERE request_id = %s",
            (new_id,)
        )

        result = cursor.fetchone()

        return jsonify(result), 201

    finally:
        cursor.close()
        connection.close()


# API 2: Get all requests or filter by status
@app.route("/requests", methods=["GET"])
def get_requests():

    status = request.args.get("status")

    if status is not None and status not in ALLOWED_STATUSES:
        return jsonify({"error": "Invalid status"}), 400

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        if status:
            cursor.execute(
                """
                SELECT * FROM maintenance_requests
                WHERE status = %s
                ORDER BY request_id
                """,
                (status,)
            )
        else:
            cursor.execute(
                "SELECT * FROM maintenance_requests ORDER BY request_id"
            )

        results = cursor.fetchall()

        return jsonify(results), 200

    finally:
        cursor.close()
        connection.close()


# API 3: Update request status using PATCH
@app.route("/requests/<int:request_id>/status", methods=["PATCH"])
def update_status(request_id):

    if not request.is_json:
        return jsonify({"error": "JSON body required"}), 400

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON"}), 400

    status = data.get("status")

    if not isinstance(status, str) or status not in ALLOWED_STATUSES:
        return jsonify({"error": "Invalid status"}), 400

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT * FROM maintenance_requests WHERE request_id = %s",
            (request_id,)
        )

        existing = cursor.fetchone()

        if existing is None:
            return jsonify({"error": "Request not found"}), 404

        cursor.execute(
            """
            UPDATE maintenance_requests
            SET status = %s
            WHERE request_id = %s
            """,
            (status, request_id)
        )

        connection.commit()

        cursor.execute(
            "SELECT * FROM maintenance_requests WHERE request_id = %s",
            (request_id,)
        )

        result = cursor.fetchone()

        return jsonify(result), 200

    finally:
        cursor.close()
        connection.close()


# Start Flask application
if __name__ == "__main__":
    app.run(debug=True)
