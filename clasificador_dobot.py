"""CLASIFICADOR DE CUBOS POR COLOR CON DOBOT MAGICIAN

QUÉ HACE
  Conecta con el robot, hace Home, espera que el Arduino (o ustedes, con el
  teclado) diga de qué color es el cubo, lo recoge en PICK y lo apila en la
  columna de su color: tres columnas de dos cubos.

CÓMO ESTÁ ORGANIZADO
  1. Librerías
  2. Ajustes (lo único que normalmente van a cambiar)
  3. Cálculo de posiciones
  4. Órdenes básicas al robot (mover, ventosa, Home)
  5. Ciclo de un cubo
  6. Lectura del color
  7. Programa principal

ANTES DE EJECUTAR
  - Cerrar DobotStudio (solo un programa puede usar el puerto del Dobot).
  - Copiar en esta misma carpeta DobotDllType.py y las DLL del paquete DobotDemo.
  - Si van a usar el Arduino:  pip install pyserial
  - Para detener el brazo mientras corre: Ctrl + C.

COORDENADAS (en milímetros, vistas desde atrás del robot)
  X = adelante / atrás     Y = izquierda (+) / derecha (-)
  Z = arriba / abajo       R = giro de la ventosa, en grados
"""

# =====================================================================
# 1. LIBRERÍAS
# =====================================================================
import math     # seno, coseno y radianes
import os       # manejo de carpetas
import time     # pausas

# Le indica a Windows que busque las DLL del Dobot en la carpeta de este archivo
AQUI = os.path.dirname(os.path.abspath(__file__))
if hasattr(os, "add_dll_directory"):          # Windows con Python 3.8 o más nuevo
    os.add_dll_directory(AQUI)
os.environ["PATH"] = AQUI + os.pathsep + os.environ["PATH"]
os.chdir(AQUI)

import DobotDllType as dType                  # librería oficial del Dobot


# =====================================================================
# 2. AJUSTES
# =====================================================================
PUERTO_DOBOT = "COM5"
PUERTO_ARDUINO = None      # None = escribir el color con el teclado; luego "COM4", etc.
VELOCIDAD = 20             # en %. Suban solo cuando todo funcione

# Cada punto es (X, Y, Z, R)
HOME = (215.0, 0.0, 127.0, 0.0)     # reposo: ahí empieza y termina cada ciclo

# Punto donde ustedes colocan el cubo (el CENTRO del cubo queda en X, Y)
PICK_X, PICK_Y, PICK_R = 250.0, 0.0, 0.0

# --- Alturas ---
ALTURA_CUBO = 39.8         # mm. Si cambian de cubos, cambien solo este número

# Referencia medida: con un cubo de 55 mm, la ventosa lo tocaba en Z = -17.2
Z_MEDIDA = -17.2
ALTURA_MEDIDA = 55.0
Z_MESA = Z_MEDIDA - ALTURA_MEDIDA          # Z de la mesa = -72.2

# A partir de la mesa se calculan las demás alturas
PICK_Z = Z_MESA + ALTURA_CUBO              # parte de arriba del cubo = -32.4
PLACE_Z = PICK_Z                           # cubo de abajo; cambien si PICK está sobre un soporte
# Altura para viajar: 2 cubos apilados + 1 que va colgando + 17 mm de margen = 64.2
Z_SEGURO = Z_MESA + 3 * ALTURA_CUBO + 17

# --- Columnas en forma de media luna ---
RADIO = 250.0              # distancia de cada columna al centro del robot
ANGULOS = {                # grados desde HOME, hacia la izquierda
    "ROJO": 25,
    "VERDE": 55,
    "AZUL": 85,
}

# Tipos de movimiento del Dobot
MOVJ = 1                   # por articulaciones: rápido, en curva. Para viajar
MOVL = 2                   # en línea recta. Para bajar y subir en vertical

api = None                 # aquí se guarda la conexión con el robot


# =====================================================================
# 3. CÁLCULO DE POSICIONES
# =====================================================================
def posicion_place(color, nivel):
    """Devuelve X, Y, Z de dónde dejar el cubo.

    nivel 0 = primer cubo (abajo), nivel 1 = segundo cubo (encima).
    """
    # Ángulo de HOME respecto al frente (con Y = 0 es cero)
    angulo_home = math.degrees(math.atan2(HOME[1], HOME[0]))
    # math.cos y math.sin trabajan en radianes, por eso se convierte
    angulo = math.radians(angulo_home + ANGULOS[color])
    x = RADIO * math.cos(angulo)
    y = RADIO * math.sin(angulo)
    # El segundo cubo va una altura más arriba, con 0.5 mm de holgura
    z = PLACE_Z + nivel * (ALTURA_CUBO + 0.5)
    return x, y, z


# =====================================================================
# 4. ÓRDENES BÁSICAS AL ROBOT
# =====================================================================
# El Dobot guarda las órdenes en una fila y les da un número (índice).
# El "1" al final de cada orden significa "ponla en la fila".

def esperar(indice):
    """Detiene el programa hasta que el robot termine la orden con ese número."""
    while dType.GetQueuedCmdCurrentIndex(api)[0] < indice[0]:
        time.sleep(0.1)


def mover(modo, x, y, z, r=PICK_R):
    """Mueve el brazo a un punto y espera a que llegue."""
    # Se usa el mismo R del pick: así los cubos no quedan rotados
    esperar(dType.SetPTPCmd(api, modo, x, y, z, r, 1))


def ventosa(encender):
    """True = agarrar el cubo.  False = soltarlo."""
    # Los parámetros son: (conexión, habilitar, succionar, en fila)
    esperar(dType.SetEndEffectorSuctionCup(api, 1, int(encender), 1))
    time.sleep(1)                             # tiempo para agarrar o soltar
    if not encender:
        esperar(dType.SetEndEffectorSuctionCup(api, 0, 0, 1))   # apaga la bomba


def conectar():
    """Reemplaza el botón Connect (el resultado 0 significa que sí conectó)."""
    if dType.ConnectDobot(api, PUERTO_DOBOT, 115200)[0] != 0:
        raise SystemExit("No se pudo conectar. Revisen puerto, encendido y que DobotStudio esté cerrado.")


def iniciar():
    """Reemplaza los pasos manuales: elegir ventosa y Home."""
    dType.ClearAllAlarmsState(api)            # borra alarmas anteriores
    dType.SetQueuedCmdClear(api)              # vacía la fila de órdenes
    dType.SetQueuedCmdStartExec(api)          # empieza a ejecutar la fila

    # Herramienta: la ventosa está 59.7 mm delante del extremo del brazo
    dType.SetEndEffectorParams(api, 59.7, 0, 0, 1)
    # Velocidad y aceleración
    dType.SetPTPCommonParams(api, VELOCIDAD, VELOCIDAD, 1)

    # Home: primero se le dice dónde queda y luego se ejecuta
    dType.SetHOMEParams(api, *HOME, 1)        # *HOME entrega X, Y, Z, R
    print("Haciendo Home...")
    esperar(dType.SetHOMECmd(api, 0, 1))


# =====================================================================
# 5. CICLO COMPLETO DE UN CUBO
# =====================================================================
def mover_cubo(color, nivel):
    x, y, z = posicion_place(color, nivel)
    print(f"{color} nivel {nivel + 1}: X={x:.1f} Y={y:.1f} Z={z:.1f}")

    # Recoger
    mover(MOVJ, PICK_X, PICK_Y, Z_SEGURO)     # 1. sobre pick
    mover(MOVL, PICK_X, PICK_Y, PICK_Z)       # 2. baja en vertical
    ventosa(True)                             # 3. agarra
    mover(MOVL, PICK_X, PICK_Y, Z_SEGURO)     # 4. sube en vertical

    # Dejar
    mover(MOVJ, x, y, Z_SEGURO)               # 5. viaja sobre la columna
    mover(MOVL, x, y, z)                      # 6. baja
    ventosa(False)                            # 7. suelta
    mover(MOVL, x, y, Z_SEGURO)               # 8. sube sin tocar la pila

    mover(MOVJ, *HOME)                        # 9. regresa a Home


# =====================================================================
# 6. LECTURA DEL COLOR
# =====================================================================
# El Arduino debe enviar una palabra por línea:
# ROJO, VERDE, AZUL o DESCONOCIDO

def linea(arduino):
    """Lee una línea del Arduino y la deja en mayúsculas, sin espacios."""
    texto = arduino.readline().decode(errors="ignore").strip().upper()
    if not texto:
        print("Esperando datos del Arduino...")
    return texto


def leer_color(arduino):
    """Devuelve el color del cubo que está en PICK."""
    if arduino is None:                       # modo de prueba con teclado
        return input("Color (ROJO / VERDE / AZUL, o FIN): ").strip().upper()

    arduino.reset_input_buffer()              # descarta lecturas viejas
    anterior, iguales = None, 0
    while iguales < 5:                        # exige 5 lecturas iguales seguidas
        texto = linea(arduino)
        if texto in ANGULOS:
            iguales = iguales + 1 if texto == anterior else 1
        else:
            iguales = 0                       # DESCONOCIDO: no se mueve
        anterior = texto
    return anterior


def esperar_sensor_vacio(arduino):
    """Espera a que no haya cubo, para no contar dos veces el mismo."""
    if arduino is not None:
        arduino.reset_input_buffer()
        while linea(arduino) != "DESCONOCIDO":
            pass


# =====================================================================
# 7. PROGRAMA PRINCIPAL
# =====================================================================
def main():
    global api

    # Conectar el Arduino, si hay puerto configurado
    arduino = None
    if PUERTO_ARDUINO:
        import serial
        arduino = serial.Serial(PUERTO_ARDUINO, 9600, timeout=1)
        time.sleep(2)                         # el Arduino se reinicia al conectar

    api = dType.load()                        # carga la librería del Dobot
    input("Quiten los cubos, despejen el área y presionen Enter...")

    conectar()                                # fuera del try: si falla, termina aquí

    try:
        iniciar()

        cuenta = {color: 0 for color in ANGULOS}      # cubos puestos por color

        while sum(cuenta.values()) < 2 * len(ANGULOS):        # hasta llegar a 6
            print("Coloquen un cubo en PICK.")
            color = leer_color(arduino)

            if color == "FIN":
                break
            if color not in ANGULOS:
                print("Color desconocido: el robot no se mueve.")
                continue
            if cuenta[color] >= 2:
                print(f"La columna {color} ya está llena. Retiren el cubo.")
                esperar_sensor_vacio(arduino)
                continue

            time.sleep(2)                     # tiempo para quitar la mano
            mover_cubo(color, cuenta[color])  # 0 cubos puestos = nivel de abajo
            cuenta[color] += 1
            esperar_sensor_vacio(arduino)

        print("Terminado.")

    except KeyboardInterrupt:                 # Ctrl + C detiene el brazo
        dType.SetQueuedCmdForceStopExec(api)

    finally:                                  # pase lo que pase, al salir:
        dType.SetEndEffectorSuctionCup(api, 0, 0, 0)   # apaga la ventosa
        dType.DisconnectDobot(api)                     # libera el puerto


if __name__ == "__main__":
    main()
