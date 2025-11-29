#!/usr/bin/env python
# -*- coding: utf-8 -*-

from flask import Flask, request, jsonify, render_template, send_file,redirect ,url_for,session ,send_from_directory
from flask_restful import Api, Resource
from pyzbar.pyzbar import decode
from PIL import Image
import cv2
import sqlite3
import csv
import io
import os
import requests

app = Flask(__name__)
api = Api(app)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///C:/WineStock/wines.db'
app.secret_key = "supersecretkey"  # ใช้ session ต้องมี key

DB_PATH = r"C:\WineStock\wines.db"

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# Database Initialization
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS wines_888 (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            year INTEGER,
            wine_type TEXT,
            country TEXT,
            cost_price REAL,
            sell_price REAL,
            quantity INTEGER DEFAULT 0,
            barcode TEXT,
            note TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS wines_999 (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            year INTEGER,
            wine_type TEXT,
            country TEXT,
            cost_price REAL,
            sell_price REAL,
            quantity INTEGER DEFAULT 0,
            barcode TEXT,
            note TEXT
        )
    """)
    conn.commit()
    conn.close()

init_db()

# Helper function
def dict_factory(cursor, row):
    d = {}
    for idx, col in enumerate(cursor.description):
        d[col[0]] = row[idx]
    return d

# Flask-RESTful Resource
class WineList(Resource):
    def get(self):
        if session.get("warehouse") == "888":
          Table_name = "wines_888"
        else:
          Table_name = "wines_999" 
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = dict_factory
        wines = conn.execute(f"SELECT * FROM {Table_name}").fetchall()
        conn.commit()
        conn.close()
        return jsonify(wines)

    def post(self):
        if session.get("warehouse") == "888":
          Table_name = "wines_888"
        else:
          Table_name = "wines_999"
        data = request.get_json()
        name = data.get('name')
        year = data.get('year')
        wine_type = data.get('wine_type')
        country = data.get('country')
        cost_price = data.get('cost_price')
        sell_price = data.get('sell_price')
        quantity = data.get('quantity')
        #barcode = data.get('barcode')
        note = data.get('note')
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute(f"""
            SELECT id, quantity FROM {Table_name}
            WHERE name=? AND year=? AND wine_type=? AND country=?
        """, (name, year, wine_type, country))
        existing = c.fetchone()

        if existing: # ถ้ามีแล้ว → อัปเดตจำนวน (บวกเพิ่ม)
            wine_id, old_qty = existing
            new_qty = old_qty + int(quantity)
            c.execute(f"UPDATE {Table_name} SET quantity=? WHERE id=?", (new_qty, wine_id))
            conn.commit()
            conn.close()
            return {"status": "Wine already exists, quantity updated", "new_quantity": new_qty}, 200 
         
        else :
            c.execute(f"""
            INSERT INTO {Table_name} (name, year, wine_type, country, cost_price, sell_price, quantity, barcode, note)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data.get('name'),
            data.get('year'),
            data.get('wine_type'),
            data.get('country'),
            data.get('cost_price'),
            data.get('sell_price'),
            data.get('quantity', 0),
            data.get('barcode'),
            data.get('note', '')
        ))
        conn.commit()
        conn.close()
        return {"status": "Wine added successfully"}

class Wine(Resource):
    def put(self, wine_id):
        if session.get("warehouse") == "888":
          Table_name = "wines_888"  
        else:
          Table_name = "wines_999"
        data = request.get_json()
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()

        c.execute(f"SELECT quantity FROM {Table_name} WHERE id=?", (wine_id,))
        old = c.fetchone()

        if not old:
            conn.close()
            return {"error": "Wine not found"}, 404

        old_qty = old[0]
        new_qty = int(data.get('quantity', old_qty))

        c.execute(f"""
            SELECT id FROM {Table_name}
            WHERE name=? AND year=? AND wine_type=? AND country=? AND id<>?
        """, (data.get('name'), data.get('year'), data.get('wine_type'), data.get('country'), wine_id))
        duplicate = c.fetchone()

        if duplicate:
            conn.close()
            return {"error": "Duplicate wine combination exists"}, 400

        c.execute(f"""
            UPDATE {Table_name} SET name=?, year=?, wine_type=?, country=?, cost_price=?, sell_price=?, quantity=?, barcode=?, note=?
            WHERE id=?
        """, (
            data.get('name'),
            data.get('year'),
            data.get('wine_type'),
            data.get('country'),
            data.get('cost_price'),
            data.get('sell_price'),
            data.get('quantity'),
            new_qty,
            data.get('barcode'),
            data.get('note'),
            wine_id
        ))
        conn.commit()
        conn.close()
        return {"status": "Wine updated successfully","new_quantity": new_qty},200

    def delete(self, wine_id):
        if session.get("warehouse") == "888":
          Table_name = "wines_888"  
        else:
          Table_name = "wines_999"
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute(f"DELETE FROM {Table_name} WHERE id=?", (wine_id,))
        conn.commit()
        conn.close()
        return {"status": "Wine deleted successfully"}

# CSV Import/Export
@app.route('/import_csv', methods=['POST'])
def import_csv():
    if session.get("warehouse") == "888":
        Table_name = "wines_888"  
    else:
        Table_name = "wines_999"  
    if 'file' not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files['file']
   
    if file.filename == '':
        return jsonify({"error": "Empty filename"}), 400
    
    UPLOAD_FOLDER = os.path.join(os.getcwd(), "uploads")
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    filepath = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save (filepath)
    with sqlite3.connect(DB_PATH ,timeout =10) as conn:
       c = conn.cursor()

    with open(filepath, newline='', encoding='utf-8') as csvfile:
       csv_input = csv.DictReader(csvfile)

       for row in csv_input:
            name = (row.get('name') or '').strip()
            year = (row.get('year') or '').strip()
            wine_type = (row.get('wine_type') or '').strip()
            country = (row.get('country') or '').strip()
            cost_price = float(row.get('cost_price') or 0)
            sell_price = float(row.get('sell_price') or 0)
            quantity = int(row.get('quantity') or 0)
            note = (row.get('note') or '').strip()
                   
            c.execute(f"""
                SELECT id, quantity FROM {Table_name} 
                WHERE LOWER(TRIM(name)) = LOWER(?) 
                  AND TRIM(year) = ?
                  AND TRIM(wine_type) = ?
                  AND TRIM(country) = ?
            """, (name, year, wine_type, country))
            existing = c.fetchone()

            if existing:
                wine_id, old_qty = existing
                new_qty = old_qty + quantity 
                c.execute(f"""
                    UPDATE {Table_name}
                    SET cost_price=?, sell_price=?, quantity=?, note=? 
                    WHERE id=?
                """, (cost_price, sell_price, new_qty, note, wine_id))
            else:
                c.execute(f"""
                    INSERT INTO {Table_name} (name, year, wine_type, country, cost_price, sell_price, quantity, note)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (name, year, wine_type, country, cost_price, sell_price, quantity, note))

    conn.commit()
    conn.close()
    return jsonify({"status": "CSV imported and merged successfully"})

@app.route('/export_csv', methods=['GET'])
def export_csv():
    if session.get("warehouse") == "888":
        Table_name = "wines_888"    
    else:
        Table_name = "wines_999"
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = dict_factory
    wines = conn.execute(f"SELECT * FROM {Table_name}").fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=wines[0].keys() if wines else [
        "id", "name", "year", "wine_type", "country", "cost_price", "sell_price", "quantity", "note"
    ])
    writer.writeheader()
    writer.writerows(wines)

    output.seek(0)
    return send_file(
        io.BytesIO(output.getvalue().encode("utf-8")),
        mimetype="text/csv",
        as_attachment=True,
        download_name="wines_export.csv"
    )

# Web route
@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        # สมมติ login แบบง่าย (ยังไม่เชื่อมฐานข้อมูล)
        if username == "admin" and password == "1234":
            session["logged_in"] = True
            return redirect(url_for("select_warehouse"))
        else:
            return render_template("login.html", error="ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง")
    session.clear()
    return render_template("login.html")

@app.route("/select_warehouse", methods=["GET", "POST"])
def select_warehouse():
    if not session.get("logged_in"):
        return redirect(url_for("login"))

    if request.method == "POST":
       selected = request.form.get("warehouse")
       if selected in ["888", "999"]:
            session["warehouse"] = selected
            return redirect(url_for("dashboard"))
       else:
            return render_template("select_warehouse.html", error="กรุณาเลือกคลังสินค้าที่ถูกต้อง")
    return render_template("select_warehouse.html")

@app.route("/dashboard")
def dashboard():
    if not session.get("logged_in"):
        return redirect(url_for("login"))
    if "warehouse" not in session:
        return redirect(url_for("select_warehouse"))

    warehouse = session["warehouse"]
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if warehouse == "888":
        cursor.execute("SELECT * FROM wines_888")
        wines_888 = cursor.fetchall()
        return render_template("dashboard.html",wines=wines_888,warehouse=warehouse)
    else:
        cursor.execute("SELECT * FROM wines_999")
        wines_999 = cursor.fetchall()
        return render_template("dashboard.html",wines=wines_999,warehouse=warehouse)
    
@app.route('/api/wines/sell_by_barcode', methods=['POST'])
def sell_by_barcode():
    data = request.get_json()
    barcode = data.get("barcode")
    quantity_sold = int(data.get("quantity", 1))  # จำนวนที่ขายออก (default = 1)

    if not barcode:
        return jsonify({"error": "No barcode provided"}), 400

    if session.get("warehouse") == "888":
        table_name = "wines_888"
    else:
        table_name = "wines_999"

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(f"SELECT id, quantity FROM {table_name} WHERE barcode=?", (barcode,))
    row = c.fetchone()

    if not row:
        conn.close()
        return jsonify({"error": "Barcode not found"}), 404

    wine_id, current_qty = row
    new_qty = max(current_qty - quantity_sold, 0)  # ป้องกันติดลบ

    c.execute(f"UPDATE {table_name} SET quantity=? WHERE id=?", (new_qty, wine_id))
    conn.commit()
    conn.close()

    return jsonify({"status": "Stock updated", "wine_id": wine_id, "new_quantity": new_qty})
   
@app.route('/api/wines/add_by_barcode', methods=['POST'])
def add_by_barcode():
    data = request.get_json()
    barcode = data.get("barcode")
    quantity_add = int(data.get("quantity", 1))  # จำนวนรับเข้า (default = 1)

    if not barcode:
        return jsonify({"error": "No barcode provided"}), 400

    if session.get("warehouse") == "888":
        table_name = "wines_888"
    else:
        table_name = "wines_999"

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(f"SELECT id, quantity FROM {table_name} WHERE barcode=?", (barcode,))
    row = c.fetchone()

    if not row:
        conn.close()
        return jsonify({"error": "Barcode not found"}), 404

    wine_id, current_qty = row
    new_qty = current_qty + quantity_add

    c.execute(f"UPDATE {table_name} SET quantity=? WHERE id=?", (new_qty, wine_id))
    conn.commit()
    conn.close()

    return jsonify({"status": "Stock increased", "wine_id": wine_id, "new_quantity": new_qty})

@app.route("/api/scan_barcode_image", methods=["POST"])
def scan_barcode_image():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    image = Image.open(io.BytesIO(file.read()))

    # ถอดรหัสบาร์โค้ดจากรูป
    barcodes = decode(image)
    if not barcodes:
        return jsonify({"error": "ไม่พบบาร์โค้ดในภาพ"}), 404

    barcode_value = barcodes[0].data.decode("utf-8")
    mode = request.form.get("mode") or request.args.get("mode", "sell")
    mode = mode.lower()

    
    if mode == "add":
        api_url = "http://127.0.0.1:5000/api/wines/add_by_barcode"
    else:
        api_url = "http://127.0.0.1:5000/api/wines/sell_by_barcode"

    # ส่งข้อมูลบาร์โค้ดไป API
    try:
        response = requests.post(api_url, json={"barcode": barcode_value})
        response.raise_for_status()
        result = response.json()
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
    return jsonify({
        "barcode": barcode_value,
        "result": result
    })
    
@app.route("/scan")
def scan():
    if not session.get("logged_in"):
        return redirect(url_for("login"))
    return render_template("scan.html")

@app.route('/service-worker.js')
def service_worker():
    return send_from_directory('static', 'service-worker.js')

@app.route('/manifest.json')
def manifest():
    return send_from_directory('static', 'manifest.json')

@app.route('/offline')
def offline():
    return render_template("offline.html")

  
# Register API endpoints
api.add_resource(WineList, "/api/wines")
api.add_resource(Wine, "/api/wines/<int:wine_id>")


# Run
if __name__ == '__main__':
    app.run(debug=True)

