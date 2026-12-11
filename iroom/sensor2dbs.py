import json
import time

import mysql.connector
import urllib3

db = mysql.connector.connect(
    host="localhost",
    user="adroom",
    passwd="adminroom",
    db="iroom"
)

TYPE_SENSOR = ['temperature', 'humidity', 'light', 'sound', 'motion']
last_value = [0, 0, 0, 0, 0, 0, 0, 0]

SERVER = 'http://127.0.0.1:8000/'
http = urllib3.PoolManager()


def update_sensor(code):
    sensor = TYPE_SENSOR[code]
    value = last_value[code]
    try:
        response = http.request('GET', SERVER + sensor)
        data = json.loads(response.data.decode('utf-8'))
        value = data[sensor]
    except Exception as e:
        print('Error al leer dato de sensor', sensor, e)
        return

    if value != last_value[code]:
        try:
            cursor.execute(
                """INSERT INTO sensors(nombre, valor) VALUES(%s, %s)""",
                (sensor, value)
            )
            db.commit()
            last_value[code] = value
            print(f"Guardado en BBDD -> {sensor}: {value}")
        except Exception as e:
            print('Error al insertar en base de datos:', e)


def control_light_color():
    db.commit()
    colors = [('red', 5), ('green', 6), ('blue', 7)]
    for color_name, idx in colors:
        try:
            cursor.execute(
                """SELECT valor FROM sensors WHERE nombre=%s ORDER BY time DESC LIMIT 1""",
                (color_name,)
            )
            row = cursor.fetchone()
            if row is not None:
                val = int(row[0])
                if val != last_value[idx]:
                    last_value[idx] = val
                    print(f"{color_name}: {val}")
                    http.request('PUT', SERVER + color_name + '/' + str(val))
        except Exception as e:
            print(f'Error al procesar color {color_name}:', e)


if __name__ == "__main__":
    cursor = db.cursor(buffered=True)
    try:
        cursor.execute("""DROP TABLE IF EXISTS sensors""")
        cursor.execute(
            """CREATE TABLE sensors(time TIMESTAMP DEFAULT CURRENT_TIMESTAMP, nombre VARCHAR(15), valor INTEGER)"""
        )
        cursor.execute("""INSERT INTO sensors(nombre, valor) VALUES(%s, %s)""", ('temperature', 20))
        cursor.execute("""INSERT INTO sensors(nombre, valor) VALUES(%s, %s)""", ('humidity', 40))
        cursor.execute("""INSERT INTO sensors(nombre, valor) VALUES(%s, %s)""", ('light', 30))
        cursor.execute("""INSERT INTO sensors(nombre, valor) VALUES(%s, %s)""", ('sound', 10))
        cursor.execute("""INSERT INTO sensors(nombre, valor) VALUES(%s, %s)""", ('motion', 0))
        cursor.execute("""INSERT INTO sensors(nombre, valor) VALUES(%s, %s)""", ('red', 20))
        cursor.execute("""INSERT INTO sensors(nombre, valor) VALUES(%s, %s)""", ('blue', 20))
        cursor.execute("""INSERT INTO sensors(nombre, valor) VALUES(%s, %s)""", ('green', 20))
        db.commit()
        print('Base de datos creada, comienza la consulta de sensores')
        while True:
            for code in range(0, 5):
                update_sensor(code)
                time.sleep(1)
            control_light_color()
    except KeyboardInterrupt:
        print('\nDeteniendo sensor2dbs.py...')
    finally:
        cursor.close()
        db.close()