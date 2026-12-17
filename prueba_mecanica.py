"""PRUEBA MECÁNICA: mueve y apila los 6 cubos SIN mirar el color (no usa el Arduino).

Orden: primero el cubo de abajo en las 3 columnas y después los 3 de arriba,
para revisar las posiciones de la base antes de apilar.

Debe estar en la MISMA carpeta que clasificador_dobot.py, porque usa sus
posiciones, alturas y movimientos. Lo que ajusten allá cambia también aquí.
Para detener el brazo: Ctrl + C.
"""
import time

import clasificador_dobot as robot

# Cada par es (columna, nivel). Aquí el color solo sirve de nombre de la columna:
# ROJO = 25 grados, VERDE = 55 grados, AZUL = 85 grados.  Nivel 0 = abajo, 1 = arriba.
ORDEN = [
    ("ROJO", 0), ("VERDE", 0), ("AZUL", 0),
    ("ROJO", 1), ("VERDE", 1), ("AZUL", 1),
]


def main():
    robot.api = robot.dType.load()            # carga la librería del Dobot
    input("Quiten los cubos, despejen el área y presionen Enter...")
    robot.conectar()

    try:
        robot.iniciar()                       # ventosa, velocidad y Home

        for numero, (columna, nivel) in enumerate(ORDEN, start=1):
            respuesta = input(f"\nCubo {numero} de 6: pónganlo en PICK y presionen Enter (o FIN): ")
            if respuesta.strip().upper() == "FIN":
                break
            time.sleep(1)
            robot.mover_cubo(columna, nivel)  # recoge, lleva, suelta y vuelve a Home

        print("Prueba terminada.")

    except KeyboardInterrupt:                 # Ctrl + C detiene el brazo
        robot.dType.SetQueuedCmdForceStopExec(robot.api)

    finally:                                  # al salir: ventosa apagada y puerto libre
        robot.dType.SetEndEffectorSuctionCup(robot.api, 0, 0, 0)
        robot.dType.DisconnectDobot(robot.api)


if __name__ == "__main__":
    main()
