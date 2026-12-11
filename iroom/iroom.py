import json
import os
import time

from dotenv import load_dotenv
from flask import (
    Flask, Response, abort, flash, jsonify,
    redirect, render_template, request, session, url_for
)
import mysql.connector

load_dotenv('/etc/iroom/secrets.env')

app = Flask(__name__)
app.config.from_object(__name__)
app.config.from_envvar('IROOM_SETTINGS', silent=True)
app.secret_key = os.environ['SECRET_KEY']

# Configuracion de seguridad de cookies
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    # SESSION_COOKIE_SECURE=True  # Activar en produccion con HTTPS
)

SENSOR_MAP = [
    ('temperature', 'temperatura'),
    ('humidity', 'humedad'),
    ('light', 'luz'),
    ('sound', 'sonido'),
    ('motion', 'movimiento')
]


def get_db():
    return mysql.connector.connect(
        host=app.config.get('MYSQL_DATABASE_HOST', 'localhost'),
        port=app.config.get('MYSQL_DATABASE_PORT', 3306),
        user=app.config.get('MYSQL_DATABASE_USER', 'adroom'),
        passwd=app.config.get('MYSQL_DATABASE_PASSWORD', 'adminroom'),
        db=app.config.get('MYSQL_DATABASE_DB', 'iroom')
    )


def event_sensor():
    last_value = [None, None, None, None, None]
    conn = get_db()
    cursor = conn.cursor()
    try:
        while True:
            conn.commit()
            for idx, (db_name, sse_name) in enumerate(SENSOR_MAP):
                cursor.execute(
                    "SELECT valor FROM sensors WHERE nombre=%s ORDER BY time DESC LIMIT 1",
                    (db_name,)
                )
                row = cursor.fetchone()
                if row is not None:
                    val = int(row[0])
                    if val != last_value[idx]:
                        sensor = {'tipo': sse_name, 'valor': val}
                        yield 'data: %s\n\n' % json.dumps(sensor)
                        last_value[idx] = val
            time.sleep(1)
    finally:
        cursor.close()
        conn.close()


@app.route('/update_sensor')
def sse_request():
    return Response(event_sensor(), mimetype='text/event-stream')


@app.route('/')
def main():
    return render_template('index.html')


@app.route('/sensors')
def sensors():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    return render_template('sensors.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        if request.form['username'] != app.config['USERNAME']:
            error = 'Invalid authentication'
        elif request.form['password'] != app.config['PASSWORD']:
            error = 'Invalid authentication'
        else:
            session.clear()
            session['logged_in'] = True
            flash('Has entrado en la sesion')
            return redirect(url_for('sensors'))
    return render_template('login.html', error=error)


@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    flash('Has salido de la sesion')
    return redirect(url_for('main'))


@app.route('/iluminacion')
def iluminacion():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    return render_template('iluminacion.html')


@app.route('/setcolor', methods=['GET'])
def setcolor():
    if not session.get('logged_in'):
        abort(401)
    color = request.args.get('color')
    if not color or len(color) != 7 or not color.startswith('#'):
        return jsonify(error='Color no valido'), 400

    red = int('0x' + color[1:3], 16)
    green = int('0x' + color[3:5], 16)
    blue = int('0x' + color[5:7], 16)

    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO sensors(nombre, valor) VALUES(%s, %s)", ('red', red))
        cursor.execute("INSERT INTO sensors(nombre, valor) VALUES(%s, %s)", ('green', green))
        cursor.execute("INSERT INTO sensors(nombre, valor) VALUES(%s, %s)", ('blue', blue))
        conn.commit()
    finally:
        cursor.close()
        conn.close()

    return jsonify(color=color, red=red, green=green, blue=blue)


@app.route('/URL/<codigo>')
def redirect_url(codigo):
    if not session.get('logged_in'):
        flash('Debes iniciar sesion para usar el recortador de URLs')
        return redirect(url_for('login'))

    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT url FROM urls WHERE codigo=%s", (codigo,))
        row = cursor.fetchone()
    finally:
        cursor.close()
        conn.close()

    if row:
        return redirect(row[0], code=302)
    return redirect(url_for('main'))


@app.errorhandler(404)
def page_not_found(error):
    return render_template('404.html'), 404


if __name__ == '__main__':
    app.debug = True
    app.run(host='0.0.0.0')