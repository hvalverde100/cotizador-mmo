from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file, Response
from datetime import datetime
import sqlite3
import os
import csv
import io
import traceback
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, template_folder=os.path.join(BASE_DIR, "templates"), static_folder=os.path.join(BASE_DIR, "static"))
app.secret_key = os.environ.get("MMO_SECRET_KEY", "CAMBIAR_ESTA_CLAVE_SECRETA_MMO_HOSTGATOR")

DB_NAME = os.path.join(BASE_DIR, "cotizador_mmo.db")

ESTADOS = ["pendiente", "revisada", "aprobada", "preparando", "en ruta", "entregada", "cancelada"]

def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS centros (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL UNIQUE,
        contacto TEXT,
        telefono TEXT,
        email TEXT,
        activo INTEGER DEFAULT 1
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS usuarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL,
        usuario TEXT UNIQUE NOT NULL,
        clave TEXT NOT NULL,
        rol TEXT NOT NULL DEFAULT 'cliente',
        centro_id INTEGER,
        activo INTEGER DEFAULT 1,
        FOREIGN KEY(centro_id) REFERENCES centros(id)
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS productos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        codigo TEXT,
        nombre TEXT NOT NULL,
        unidad TEXT NOT NULL,
        precio REAL NOT NULL,
        categoria TEXT,
        activo INTEGER NOT NULL DEFAULT 1
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS cotizaciones (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario_id INTEGER,
        centro_id INTEGER,
        centro TEXT,
        fecha TEXT,
        total REAL,
        estado TEXT DEFAULT 'pendiente',
        observaciones TEXT,
        FOREIGN KEY(usuario_id) REFERENCES usuarios(id),
        FOREIGN KEY(centro_id) REFERENCES centros(id)
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS cotizacion_detalle (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cotizacion_id INTEGER,
        producto_id INTEGER,
        producto TEXT,
        unidad TEXT,
        cantidad REAL,
        precio REAL,
        subtotal REAL,
        FOREIGN KEY(cotizacion_id) REFERENCES cotizaciones(id),
        FOREIGN KEY(producto_id) REFERENCES productos(id)
    )
    """)

    cur.execute("SELECT COUNT(*) FROM centros")
    if cur.fetchone()[0] == 0:
        pass

    roblealto_id = None

    cur.execute("SELECT COUNT(*) FROM usuarios")
    if cur.fetchone()[0] == 0:
        cur.execute("INSERT INTO usuarios (nombre, usuario, clave, rol, centro_id) VALUES (?, ?, ?, ?, ?)",
                    ("Administrador General", "admin", "admin123", "admin", None))

    cur.execute("SELECT COUNT(*) FROM productos")
    if cur.fetchone()[0] == 0:
        pass

    conn.commit()
    conn.close()

@app.before_request
def before_request():
    if not os.path.exists(DB_NAME):
        init_db()

def login_required():
    return "usuario_id" in session

def admin_required():
    return session.get("rol") == "admin"


def normalizar_texto(valor):
    if valor is None:
        return ""
    return " ".join(str(valor).strip().lower().split())



@app.route("/health")
def health():
    return "OK - Cotizador MMO HostGator Ready", 200

@app.route("/")
def index():
    if login_required():
        if admin_required():
            return redirect(url_for("admin"))
        return redirect(url_for("cotizador"))
    return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        usuario = request.form.get("usuario", "").strip()
        clave = request.form.get("clave", "").strip()

        conn = get_db()
        user = conn.execute("""
            SELECT u.*, c.nombre AS centro_nombre
            FROM usuarios u
            LEFT JOIN centros c ON c.id = u.centro_id
            WHERE u.usuario=? AND u.clave=? AND u.activo=1
        """, (usuario, clave)).fetchone()
        conn.close()

        if user:
            session["usuario_id"] = user["id"]
            session["nombre"] = user["nombre"]
            session["rol"] = user["rol"]
            session["centro_id"] = user["centro_id"]
            session["centro"] = user["centro_nombre"] or "Mercado Mayoreo"
            session["carrito"] = []

            if user["rol"] == "admin":
                return redirect(url_for("admin"))
            return redirect(url_for("cotizador"))

        flash("Usuario o clave incorrectos")

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/admin")
def admin():
    if not admin_required():
        return redirect(url_for("login"))

    conn = get_db()
    cotizaciones = conn.execute("SELECT * FROM cotizaciones ORDER BY id DESC LIMIT 50").fetchall()
    total_pendientes = conn.execute("SELECT COUNT(*) AS c FROM cotizaciones WHERE estado='pendiente'").fetchone()["c"]
    total_hoy = conn.execute("SELECT COALESCE(SUM(total),0) AS t FROM cotizaciones WHERE substr(fecha,1,10)=?", (datetime.now().strftime("%Y-%m-%d"),)).fetchone()["t"]
    total_mes = conn.execute("SELECT COALESCE(SUM(total),0) AS t FROM cotizaciones WHERE substr(fecha,1,7)=?", (datetime.now().strftime("%Y-%m"),)).fetchone()["t"]
    productos_count = conn.execute("SELECT COUNT(*) AS c FROM productos WHERE activo=1").fetchone()["c"]
    conn.close()

    return render_template("admin.html", cotizaciones=cotizaciones, total_pendientes=total_pendientes, total_hoy=total_hoy, total_mes=total_mes, productos_count=productos_count)

@app.route("/cotizador")
def cotizador():
    if not login_required():
        return redirect(url_for("login"))

    conn = get_db()
    productos = conn.execute("SELECT * FROM productos WHERE activo=1 ORDER BY nombre").fetchall()

    frecuentes = conn.execute("""
        SELECT d.producto, d.unidad, d.precio, d.producto_id, COUNT(*) AS veces
        FROM cotizacion_detalle d
        JOIN cotizaciones c ON c.id = d.cotizacion_id
        WHERE c.centro_id = ?
        GROUP BY d.producto_id, d.producto
        ORDER BY veces DESC
        LIMIT 8
    """, (session.get("centro_id"),)).fetchall()

    ultima = conn.execute("""
        SELECT id, fecha, total FROM cotizaciones
        WHERE centro_id = ?
        ORDER BY id DESC LIMIT 1
    """, (session.get("centro_id"),)).fetchone()

    conn.close()

    carrito = session.get("carrito", [])
    return render_template("cotizador.html", productos=productos, carrito=carrito, frecuentes=frecuentes, ultima=ultima)

@app.route("/agregar", methods=["POST"])
def agregar():
    if not login_required():
        return redirect(url_for("login"))

    producto_id = request.form.get("producto_id")
    cantidad = float(request.form.get("cantidad", 0))

    conn = get_db()
    producto = conn.execute("SELECT * FROM productos WHERE id=? AND activo=1", (producto_id,)).fetchone()
    conn.close()

    if producto and cantidad > 0:
        carrito = session.get("carrito", [])
        subtotal = round(cantidad * producto["precio"], 2)

        existente = None
        for item in carrito:
            if int(item["producto_id"]) == int(producto_id):
                existente = item
                break

        if existente:
            existente["cantidad"] = float(existente["cantidad"]) + cantidad
            existente["subtotal"] = round(existente["cantidad"] * existente["precio"], 2)
        else:
            carrito.append({
                "producto_id": producto["id"],
                "producto": producto["nombre"],
                "unidad": producto["unidad"],
                "cantidad": cantidad,
                "precio": producto["precio"],
                "subtotal": subtotal
            })

        session["carrito"] = carrito
        flash("Producto agregado")

    return redirect(url_for("cotizador"))

@app.route("/quitar/<int:index>")
def quitar(index):
    carrito = session.get("carrito", [])
    if 0 <= index < len(carrito):
        carrito.pop(index)
        session["carrito"] = carrito
    return redirect(url_for("cotizador"))

@app.route("/limpiar")
def limpiar():
    session["carrito"] = []
    return redirect(url_for("cotizador"))

@app.route("/repetir/<int:cotizacion_id>")
def repetir(cotizacion_id):
    if not login_required():
        return redirect(url_for("login"))

    conn = get_db()
    detalles = conn.execute("SELECT * FROM cotizacion_detalle WHERE cotizacion_id=?", (cotizacion_id,)).fetchall()
    conn.close()

    carrito = []
    for d in detalles:
        carrito.append({
            "producto_id": d["producto_id"],
            "producto": d["producto"],
            "unidad": d["unidad"],
            "cantidad": d["cantidad"],
            "precio": d["precio"],
            "subtotal": d["subtotal"]
        })

    session["carrito"] = carrito
    flash("Última cotización cargada")
    return redirect(url_for("cotizador"))

@app.route("/enviar", methods=["POST"])
def enviar():
    if not login_required():
        return redirect(url_for("login"))

    carrito = session.get("carrito", [])
    if not carrito:
        flash("No hay productos en la cotización")
        return redirect(url_for("cotizador"))

    observaciones = request.form.get("observaciones", "")
    total = sum(float(item["subtotal"]) for item in carrito)

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO cotizaciones (usuario_id, centro_id, centro, fecha, total, observaciones)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (session["usuario_id"], session.get("centro_id"), session["centro"], datetime.now().strftime("%Y-%m-%d %H:%M"), total, observaciones))
    cotizacion_id = cur.lastrowid

    for item in carrito:
        cur.execute("""
            INSERT INTO cotizacion_detalle (cotizacion_id, producto_id, producto, unidad, cantidad, precio, subtotal)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (cotizacion_id, item.get("producto_id"), item["producto"], item["unidad"], item["cantidad"], item["precio"], item["subtotal"]))

    conn.commit()
    conn.close()

    session["carrito"] = []
    flash(f"Cotización #{cotizacion_id} enviada correctamente. Puede descargar el PDF como respaldo.")
    return redirect(url_for("ver_cotizacion", cotizacion_id=cotizacion_id))


@app.route("/mis-cotizaciones")
def mis_cotizaciones():
    if not login_required():
        return redirect(url_for("login"))

    conn = get_db()
    cotizaciones = conn.execute("""
        SELECT * FROM cotizaciones
        WHERE centro_id = ?
        ORDER BY id DESC
    """, (session.get("centro_id"),)).fetchall()
    conn.close()

    return render_template("mis_cotizaciones.html", cotizaciones=cotizaciones)

@app.route("/cotizacion/<int:cotizacion_id>")
def ver_cotizacion(cotizacion_id):
    if not login_required():
        return redirect(url_for("login"))

    conn = get_db()
    cotizacion = conn.execute("SELECT * FROM cotizaciones WHERE id=?", (cotizacion_id,)).fetchone()
    detalles = conn.execute("SELECT * FROM cotizacion_detalle WHERE cotizacion_id=?", (cotizacion_id,)).fetchall()
    conn.close()

    if not cotizacion:
        flash("Cotización no encontrada")
        return redirect(url_for("admin"))

    if not admin_required() and cotizacion["centro_id"] != session.get("centro_id"):
        return redirect(url_for("login"))

    return render_template("detalle.html", cotizacion=cotizacion, detalles=detalles, estados=ESTADOS)

@app.route("/cotizacion/<int:cotizacion_id>/estado", methods=["POST"])
def cambiar_estado(cotizacion_id):
    if not admin_required():
        return redirect(url_for("login"))
    estado = request.form.get("estado")
    if estado not in ESTADOS:
        flash("Estado inválido")
        return redirect(url_for("ver_cotizacion", cotizacion_id=cotizacion_id))
    conn = get_db()
    conn.execute("UPDATE cotizaciones SET estado=? WHERE id=?", (estado, cotizacion_id))
    conn.commit()
    conn.close()
    flash("Estado actualizado")
    return redirect(url_for("ver_cotizacion", cotizacion_id=cotizacion_id))

@app.route("/cotizacion/<int:cotizacion_id>/pdf")
def cotizacion_pdf(cotizacion_id):
    if not login_required():
        return redirect(url_for("login"))

    conn = get_db()
    cotizacion = conn.execute("SELECT * FROM cotizaciones WHERE id=?", (cotizacion_id,)).fetchone()
    detalles = conn.execute("SELECT * FROM cotizacion_detalle WHERE cotizacion_id=?", (cotizacion_id,)).fetchall()
    conn.close()

    if not cotizacion:
        return "Cotización no encontrada", 404

    if not admin_required() and cotizacion["centro_id"] != session.get("centro_id"):
        return redirect(url_for("login"))

    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter

    logo_file = os.path.join(BASE_DIR, "static", "logo_pdf.png")
    if os.path.exists(logo_file):
        c.drawImage(logo_file, 0.7 * inch, height - 1.25 * inch, width=1.05*inch, height=1.05*inch, preserveAspectRatio=True, mask='auto')

    y = height - 0.9 * inch
    c.setFont("Helvetica-Bold", 18)
    c.drawString(1.95 * inch, y, "Mercado Mayoreo Online")
    c.setFont("Helvetica", 11)
    y -= 18
    c.drawString(0.75 * inch, y, "Cotización institucional de frutas y verduras frescas")

    y -= 35
    c.setFont("Helvetica-Bold", 13)
    c.drawString(0.75 * inch, y, f"Cotización #{cotizacion['id']}")
    y -= 18
    c.setFont("Helvetica", 10)
    c.drawString(0.75 * inch, y, f"Centro: {cotizacion['centro']}")
    y -= 15
    c.drawString(0.75 * inch, y, f"Fecha: {cotizacion['fecha']}")
    y -= 15
    c.drawString(0.75 * inch, y, f"Estado: {cotizacion['estado']}")

    y -= 30
    c.setFont("Helvetica-Bold", 10)
    c.drawString(0.75 * inch, y, "Producto")
    c.drawString(3.2 * inch, y, "Unidad")
    c.drawRightString(4.5 * inch, y, "Cant.")
    c.drawRightString(5.7 * inch, y, "Precio")
    c.drawRightString(7.2 * inch, y, "Subtotal")
    y -= 8
    c.line(0.75 * inch, y, 7.2 * inch, y)
    y -= 15

    c.setFont("Helvetica", 9)
    for d in detalles:
        if y < 1.2 * inch:
            c.showPage()
            y = height - 0.8 * inch
        c.drawString(0.75 * inch, y, str(d["producto"])[:34])
        c.drawString(3.2 * inch, y, str(d["unidad"]))
        c.drawRightString(4.5 * inch, y, f"{d['cantidad']:,.2f}")
        c.drawRightString(5.7 * inch, y, f"CRC {d['precio']:,.2f}")
        c.drawRightString(7.2 * inch, y, f"CRC {d['subtotal']:,.2f}")
        y -= 15

    y -= 10
    c.line(4.8 * inch, y, 7.2 * inch, y)
    y -= 20
    c.setFont("Helvetica-Bold", 13)
    c.drawRightString(7.2 * inch, y, f"Total estimado: CRC {cotizacion['total']:,.2f}")

    y -= 35
    c.setFont("Helvetica", 9)
    c.drawString(0.75 * inch, y, "Nota: Cotización sujeta a revisión por disponibilidad, calidad y variación diaria de precios.")
    y -= 14
    c.drawString(0.75 * inch, y, "Mercado Mayoreo Online | www.mercadomayoreo.com")
    y -= 14
    c.drawString(0.75 * inch, y, "Desarrollado por Hubert Valverde para Mercado Mayoreo Online")

    c.save()
    buffer.seek(0)

    return send_file(buffer, as_attachment=True, download_name=f"cotizacion_{cotizacion_id}.pdf", mimetype="application/pdf")

@app.route("/productos")
def productos():
    if not admin_required():
        return redirect(url_for("login"))

    conn = get_db()
    productos = conn.execute("SELECT * FROM productos ORDER BY nombre").fetchall()
    conn.close()
    return render_template("productos.html", productos=productos)

@app.route("/producto/nuevo", methods=["POST"])
def producto_nuevo():
    if not admin_required():
        return redirect(url_for("login"))

    nombre = request.form.get("nombre", "").strip()
    unidad = request.form.get("unidad", "").strip()
    precio = float(request.form.get("precio", 0))
    categoria = request.form.get("categoria", "").strip()
    codigo = request.form.get("codigo", "").strip()

    if nombre and unidad and precio >= 0:
        conn = get_db()
        conn.execute("INSERT INTO productos (codigo, nombre, unidad, precio, categoria) VALUES (?, ?, ?, ?, ?)", (codigo, nombre, unidad, precio, categoria))
        conn.commit()
        conn.close()
        flash("Producto agregado")
    return redirect(url_for("productos"))

@app.route("/producto/<int:producto_id>/editar", methods=["POST"])
def producto_editar(producto_id):
    if not admin_required():
        return redirect(url_for("login"))

    nombre = request.form.get("nombre", "").strip()
    unidad = request.form.get("unidad", "").strip()
    precio = float(request.form.get("precio", 0))
    categoria = request.form.get("categoria", "").strip()
    codigo = request.form.get("codigo", "").strip()
    activo = 1 if request.form.get("activo") == "on" else 0

    conn = get_db()
    conn.execute("""
        UPDATE productos SET codigo=?, nombre=?, unidad=?, precio=?, categoria=?, activo=?
        WHERE id=?
    """, (codigo, nombre, unidad, precio, categoria, activo, producto_id))
    conn.commit()
    conn.close()
    flash("Producto actualizado")
    return redirect(url_for("productos"))

@app.route("/productos/importar", methods=["POST"])
def importar_productos():
    if not admin_required():
        return redirect(url_for("login"))

    archivo = request.files.get("archivo")
    if not archivo:
        flash("Seleccione un archivo CSV")
        return redirect(url_for("productos"))

    contenido = archivo.stream.read().decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(contenido))

    conn = get_db()
    existentes = conn.execute("SELECT id, nombre, unidad FROM productos").fetchall()
    claves_existentes = set(
        (normalizar_texto(p["nombre"]), normalizar_texto(p["unidad"]))
        for p in existentes
    )

    count = 0
    duplicados = 0

    for row in reader:
        nombre = row.get("nombre", "").strip()
        unidad = row.get("unidad", "Unidad").strip()
        precio = float(row.get("precio", 0) or 0)
        categoria = row.get("categoria", "").strip()
        codigo = row.get("codigo", "").strip()

        if nombre:
            clave = (normalizar_texto(nombre), normalizar_texto(unidad))
            if clave in claves_existentes:
                duplicados += 1
                continue

            conn.execute(
                "INSERT INTO productos (codigo, nombre, unidad, precio, categoria) VALUES (?, ?, ?, ?, ?)",
                (codigo, nombre, unidad, precio, categoria)
            )
            claves_existentes.add(clave)
            count += 1

    conn.commit()
    conn.close()

    flash(f"Productos importados: {count}. Duplicados ignorados: {duplicados}")
    return redirect(url_for("productos"))



@app.route("/productos/limpiar-duplicados", methods=["POST"])
def limpiar_duplicados_productos():
    if not admin_required():
        return redirect(url_for("login"))

    accion = request.form.get("accion", "desactivar")

    conn = get_db()
    productos = conn.execute("""
        SELECT * FROM productos
        ORDER BY nombre COLLATE NOCASE ASC, unidad COLLATE NOCASE ASC, id ASC
    """).fetchall()

    vistos = {}
    duplicados_ids = []

    for p in productos:
        clave = (normalizar_texto(p["nombre"]), normalizar_texto(p["unidad"]))
        if clave in vistos:
            duplicados_ids.append(p["id"])
        else:
            vistos[clave] = p["id"]

    if duplicados_ids:
        placeholders = ",".join(["?"] * len(duplicados_ids))

        if accion == "eliminar":
            conn.execute(f"DELETE FROM productos WHERE id IN ({placeholders})", duplicados_ids)
            mensaje = f"Duplicados eliminados definitivamente: {len(duplicados_ids)}"
        else:
            conn.execute(f"UPDATE productos SET activo=0 WHERE id IN ({placeholders})", duplicados_ids)
            mensaje = f"Duplicados desactivados: {len(duplicados_ids)}"

        conn.commit()
    else:
        mensaje = "No se encontraron productos duplicados."

    conn.close()
    flash(mensaje)
    return redirect(url_for("productos"))


@app.route("/productos/eliminar-todos", methods=["POST"])
def eliminar_todos_productos():
    if not admin_required():
        return redirect(url_for("login"))

    confirmar = request.form.get("confirmar", "").strip().upper()

    if confirmar != "ELIMINAR":
        flash("Para eliminar todos los productos debe escribir ELIMINAR.")
        return redirect(url_for("productos"))

    conn = get_db()
    conn.execute("DELETE FROM productos")
    conn.commit()
    conn.close()

    flash("Todos los productos fueron eliminados. Ahora puede importar una lista limpia.")
    return redirect(url_for("productos"))


@app.route("/productos/desactivar-todos", methods=["POST"])
def desactivar_todos_productos():
    if not admin_required():
        return redirect(url_for("login"))

    confirmar = request.form.get("confirmar", "").strip().upper()

    if confirmar != "DESACTIVAR":
        flash("Para desactivar todos los productos debe escribir DESACTIVAR.")
        return redirect(url_for("productos"))

    conn = get_db()
    conn.execute("UPDATE productos SET activo=0")
    conn.commit()
    conn.close()

    flash("Todos los productos fueron desactivados.")
    return redirect(url_for("productos"))


@app.route("/productos/exportar")
def exportar_productos():
    if not admin_required():
        return redirect(url_for("login"))

    conn = get_db()
    productos = conn.execute("SELECT codigo,nombre,unidad,precio,categoria,activo FROM productos ORDER BY nombre").fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["codigo", "nombre", "unidad", "precio", "categoria", "activo"])
    for p in productos:
        writer.writerow([p["codigo"], p["nombre"], p["unidad"], p["precio"], p["categoria"], p["activo"]])

    return Response(output.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment;filename=productos_mmo.csv"})

@app.route("/centros")
def centros():
    if not admin_required():
        return redirect(url_for("login"))

    conn = get_db()
    centros = conn.execute("SELECT * FROM centros ORDER BY nombre").fetchall()
    conn.close()
    return render_template("centros.html", centros=centros)

@app.route("/centro/nuevo", methods=["POST"])
def centro_nuevo():
    if not admin_required():
        return redirect(url_for("login"))

    conn = get_db()
    conn.execute("INSERT OR IGNORE INTO centros (nombre, contacto, telefono, email, activo) VALUES (?, ?, ?, ?, 1)",
                 (request.form.get("nombre"), request.form.get("contacto"), request.form.get("telefono"), request.form.get("email")))
    conn.commit()
    conn.close()
    flash("Centro agregado")
    return redirect(url_for("centros"))

@app.route("/centro/<int:centro_id>/editar", methods=["POST"])
def centro_editar(centro_id):
    if not admin_required():
        return redirect(url_for("login"))

    activo = 1 if request.form.get("activo") == "on" else 0

    conn = get_db()
    conn.execute("""
        UPDATE centros
        SET nombre=?, contacto=?, telefono=?, email=?, activo=?
        WHERE id=?
    """, (
        request.form.get("nombre", "").strip(),
        request.form.get("contacto", "").strip(),
        request.form.get("telefono", "").strip(),
        request.form.get("email", "").strip(),
        activo,
        centro_id
    ))
    conn.commit()
    conn.close()

    flash("Centro actualizado")
    return redirect(url_for("centros"))

@app.route("/usuarios")
def usuarios():
    if not admin_required():
        return redirect(url_for("login"))

    conn = get_db()
    usuarios = conn.execute("""
        SELECT u.*, c.nombre AS centro_nombre
        FROM usuarios u LEFT JOIN centros c ON c.id = u.centro_id
        ORDER BY u.nombre
    """).fetchall()
    centros = conn.execute("SELECT * FROM centros WHERE activo=1 ORDER BY nombre").fetchall()
    conn.close()
    return render_template("usuarios.html", usuarios=usuarios, centros=centros)

@app.route("/usuario/nuevo", methods=["POST"])
def usuario_nuevo():
    if not admin_required():
        return redirect(url_for("login"))

    centro_id = request.form.get("centro_id") or None
    conn = get_db()
    try:
        conn.execute("INSERT INTO usuarios (nombre, usuario, clave, rol, centro_id, activo) VALUES (?, ?, ?, ?, ?, 1)",
                     (request.form.get("nombre"), request.form.get("usuario"), request.form.get("clave"), request.form.get("rol"), centro_id))
        conn.commit()
        flash("Usuario agregado")
    except sqlite3.IntegrityError:
        flash("Ese usuario ya existe")
    finally:
        conn.close()
    return redirect(url_for("usuarios"))

@app.route("/usuario/<int:usuario_id>/editar", methods=["POST"])
def usuario_editar(usuario_id):
    if not admin_required():
        return redirect(url_for("login"))

    centro_id = request.form.get("centro_id") or None
    activo = 1 if request.form.get("activo") == "on" else 0

    conn = get_db()

    usuario_actual = conn.execute("SELECT usuario FROM usuarios WHERE id=?", (usuario_id,)).fetchone()
    if usuario_actual and usuario_actual["usuario"] == "admin" and activo == 0:
        flash("No se puede desactivar el usuario admin principal")
        conn.close()
        return redirect(url_for("usuarios"))

    try:
        conn.execute("""
            UPDATE usuarios
            SET nombre=?, usuario=?, clave=?, rol=?, centro_id=?, activo=?
            WHERE id=?
        """, (
            request.form.get("nombre", "").strip(),
            request.form.get("usuario", "").strip(),
            request.form.get("clave", "").strip(),
            request.form.get("rol", "cliente"),
            centro_id,
            activo,
            usuario_id
        ))
        conn.commit()
        flash("Usuario actualizado")
    except sqlite3.IntegrityError:
        flash("Ese nombre de usuario ya existe")
    finally:
        conn.close()

    return redirect(url_for("usuarios"))


@app.errorhandler(Exception)
def handle_exception(e):
    log_path = os.path.join(BASE_DIR, "app_error.log")
    with open(log_path, "a", encoding="utf-8") as log:
        log.write("\n--- ERROR ---\n")
        log.write(datetime.now().strftime("%Y-%m-%d %H:%M:%S") + "\n")
        log.write(traceback.format_exc())
        log.write("\n")
    return "Error interno del sistema. Revise app_error.log en el servidor.", 500


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)