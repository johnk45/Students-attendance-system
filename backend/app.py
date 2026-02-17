from fpdf import FPDF      #helps in producing the report in pdf format
import base64               #email(HANDLES EMAIL)
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import sqlite3
from datetime import datetime
import numpy as np
from scipy.spatial import distance
import json
import os
import io
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# ----------------- Flask App Initialization -----------------
app = Flask(__name__)
CORS(app, supports_credentials=True, resources={r"/*": {"origins": "*"}})

DATABASE = 'database.db'

# ----------------- Email Setup -----------------
EMAIL_ADDRESS = 'your_email@gmail.com'  # Replace with your Gmail(im supposed to replace it with my email)
EMAIL_PASSWORD = 'yzfn xeeu dkqx nilt'  # Replace with app password(admin email password)

def send_email_to_parent(to_email, student_name, date):
    subject = "Attendance Alert"
    body = f"Dear Parent,\n\nYour child {student_name} did not attend class on {date}.\nPlease follow up with them.\n\nThank you."

    msg = MIMEMultipart()
    msg['From'] = EMAIL_ADDRESS
    msg['To'] = to_email
    msg['Subject'] = subject
    msg.attach(MIMEText(body, 'plain'))

    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
        server.send_message(msg)
        server.quit()
        print(f"Email sent to {to_email}")
    except Exception as e:
        print(f"Error sending email: {e}")

# ----------------- Utility Functions -----------------

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def initialize_database():
    schema_path = os.path.join(os.path.dirname(__file__), 'db_schema.sql')
    if os.path.exists(schema_path):
        with open(schema_path, 'r') as f:
            schema = f.read()
        conn = get_db_connection()
        conn.executescript(schema)
        conn.commit()
        conn.close()

# ----------------- API Endpoints -----------------

@app.route('/')
def home():
    return "✅ Attendance Backend is Running"

@app.route('/register-student', methods=['POST'])
def register_student():
    data = request.get_json()
    reg_no = data.get('reg_no')
    name = data.get('name')
    face_encoding = data.get('face_encoding')
    parent_email = data.get('parent_email')
    parent_phone = data.get('parent_phone')
    image_data = data.get('image')

    face_encoding_str = json.dumps(face_encoding) if face_encoding else None

    if image_data:
        image_bytes = base64.b64decode(image_data.split(',')[-1])
        photo_filename = f"{reg_no}.jpg"
        image_path = os.path.join('static', 'student_photos', photo_filename)
        os.makedirs(os.path.dirname(image_path), exist_ok=True)
        with open(image_path, 'wb') as f:
            f.write(image_bytes)
    else:
        photo_filename = None

    conn = get_db_connection()
    try:
        conn.execute(
            """
            INSERT INTO students (reg_no, name, face_encoding, parent_email, parent_phone, photo_filename)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (reg_no, name, face_encoding_str, parent_email, parent_phone, photo_filename)
        )
        conn.commit()
        return jsonify({"message": "Student registered successfully!"}), 200
    except sqlite3.IntegrityError:
        return jsonify({"error": "Student already exists."}), 400
    finally:
        conn.close()

@app.route('/submit-attendance', methods=['POST'])
def submit_attendance():
    data = request.get_json()
    method = data.get('method')
    now = datetime.now()
    today = now.strftime('%Y-%m-%d')
    current_time = now.strftime('%H:%M:%S')
    conn = get_db_connection()

    if method == 'face':
        try:
            input_encoding = np.array(data.get('face_encoding'))
        except Exception:
            return jsonify({"error": "Invalid face encoding"}), 400

        students = conn.execute(
            "SELECT id, reg_no, name, face_encoding, parent_email FROM students WHERE face_encoding IS NOT NULL"
        ).fetchall()

        for student in students:
            try:
                db_encoding = json.loads(student['face_encoding'])
                dist = distance.euclidean(input_encoding, np.array(db_encoding))
                if dist < 0.6:
                    existing = conn.execute(
                        "SELECT * FROM attendance WHERE student_id = ? AND date = ?",
                        (student['id'], today)
                    ).fetchone()

                    if not existing:
                        conn.execute(
                            "INSERT INTO attendance (student_id, date, time, method) VALUES (?, ?, ?, ?)",
                            (student['id'], today, current_time, method)
                        )
                        conn.commit()
                        return jsonify({"message": f"Attendance marked for {student['reg_no']}"}), 200
                    else:
                        return jsonify({"message": "Already marked for today"}), 200
            except:
                continue

        return jsonify({"error": "No matching face found."}), 404

    else:
        reg_no = data.get('reg_no')
        student = conn.execute(
            "SELECT id, name, parent_email FROM students WHERE reg_no = ?",
            (reg_no,)
        ).fetchone()

        if student:
            existing = conn.execute(
                "SELECT * FROM attendance WHERE student_id = ? AND date = ?",
                (student['id'], today)
            ).fetchone()

            if not existing:
                conn.execute(
                    "INSERT INTO attendance (student_id, date, time, method) VALUES (?, ?, ?, ?)",
                    (student['id'], today, current_time, method)
                )
                conn.commit()
                return jsonify({"message": "Attendance recorded"}), 200
            else:
                return jsonify({"message": "Already marked for today"}), 200
        else:
            student_info = conn.execute(
                "SELECT name, parent_email FROM students WHERE reg_no = ?",
                (reg_no,)
            ).fetchone()

            if student_info and student_info['parent_email']:
                send_email_to_parent(student_info['parent_email'], student_info['name'], today)

            return jsonify({"error": "Student not found"}), 404

@app.route('/attendance-report', methods=['GET'])
def attendance_report_pdf():
    conn = get_db_connection()
    data = conn.execute('''
        SELECT s.reg_no, s.name, COUNT(a.id) AS total_days
        FROM students s
        LEFT JOIN attendance a ON s.id = a.student_id
        GROUP BY s.id
    ''').fetchall()
    conn.close()

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", 'B', 16)
    pdf.cell(200, 10, txt="Attendance Report", ln=True, align='C')
    pdf.ln(10)

    pdf.set_font("Arial", 'B', 12)
    pdf.cell(50, 10, "Reg No", 1)
    pdf.cell(80, 10, "Name", 1)
    pdf.cell(40, 10, "Days Present", 1)
    pdf.ln()

    pdf.set_font("Arial", '', 12)
    for row in data:
        reg_no = str(row['reg_no'] or '')
        name = str(row['name'] or '')
        total_days = str(row['total_days'] or '0')

        pdf.cell(50, 10, reg_no, 1)
        pdf.cell(80, 10, name, 1)
        pdf.cell(40, 10, total_days, 1)
        pdf.ln()

    pdf_output = io.BytesIO()
    pdf_bytes = pdf.output(dest='S').encode('latin-1', errors='ignore')
    pdf_output.write(pdf_bytes)
    pdf_output.seek(0)

    return send_file(pdf_output, download_name="attendance_report.pdf", as_attachment=True, mimetype='application/pdf')

@app.route('/attendance/all', methods=['GET'])
def get_all_attendance():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT s.name, s.reg_no, a.date, a.time, a.method
        FROM attendance a
        JOIN students s ON s.id = a.student_id
    ''')
    rows = cursor.fetchall()
    conn.close()

    records = [{
        'name': row[0],
        'reg_no': row[1],
        'date': row[2],
        'time': row[3],
        'method': row[4]
    } for row in rows]

    return jsonify(records)

@app.route('/attendance/summary', methods=['GET'])
def attendance_summary():
    conn = get_db_connection()
    summary = conn.execute('''
        SELECT s.reg_no, s.name, COUNT(a.id) AS total_days
        FROM students s
        LEFT JOIN attendance a ON s.id = a.student_id
        GROUP BY s.id
    ''').fetchall()
    conn.close()

    result = [{
        "reg_no": row["reg_no"],
        "name": row["name"],
        "days_present": row["total_days"]
    } for row in summary]

    return jsonify(result), 200

# ----------------- Run the Flask App -----------------
if __name__ == '__main__':
    initialize_database()
    app.run(debug=True)
