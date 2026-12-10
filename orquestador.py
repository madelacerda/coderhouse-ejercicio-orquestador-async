"""Orquestador concurrente de modelos (ejercicio opcional · unidad asyncio).

Simula un backend que consulta varios modelos de IA a la vez:
  Parte 1: gpt_4_call, claude_3_call y local_llama_call en simultáneo con asyncio.gather,
           cada una con un timeout de 2 s (local_llama tarda más y se corta).
  Parte 2: 10 llamadas disparadas juntas, pero un asyncio.Semaphore deja correr solo 2
           a la vez.

No usa time.sleep (bloquearía el event loop): toda la espera es con await asyncio.sleep().
Correr:  python orquestador.py
"""

import asyncio
import sys
import time

# En Windows la consola puede no ser UTF-8 y romperse al imprimir → ← ✗
sys.stdout.reconfigure(encoding="utf-8")

TIMEOUT = 2.0  # segundos máximos por llamada
MAX_CONCURRENTES = 2  # llamadas simultáneas permitidas en la parte 2

inicio = time.perf_counter()


def log(mensaje: str) -> None:
    """Imprime el mensaje con los segundos transcurridos desde que arrancó el programa."""
    print(f"[{time.perf_counter() - inicio:5.2f}s] {mensaje}")


# --- Simulación de llamadas a modelos (tareas I/O-bound) ---------------------------

async def llamar_modelo(nombre: str, latencia: float) -> str:
    log(f"→ {nombre}: empieza (va a tardar {latencia} s)")
    await asyncio.sleep(latencia)  # simula la espera de red SIN bloquear el loop
    log(f"← {nombre}: respondió")
    return f"{nombre} respondió en {latencia} s"


async def gpt_4_call() -> str:
    return await llamar_modelo("gpt_4", 0.8)


async def claude_3_call() -> str:
    return await llamar_modelo("claude_3", 1.4)


async def local_llama_call() -> str:
    return await llamar_modelo("local_llama", 3.0)  # más que el timeout: se va a cortar


# --- Resiliencia: timeout por llamada ----------------------------------------------

async def con_timeout(nombre: str, llamada) -> str:
    """Corta la llamada si tarda más de TIMEOUT y devuelve un mensaje en vez de explotar."""
    try:
        async with asyncio.timeout(TIMEOUT):
            return await llamada
    except TimeoutError:
        log(f"✗ {nombre}: TimeoutError, tardó más de {TIMEOUT} s")
        return f"{nombre} falló: timeout de {TIMEOUT} s"


# --- Parte 1: tres modelos en simultáneo con gather --------------------------------

async def parte_1_gather() -> None:
    print("\n=== Parte 1: tres modelos a la vez con asyncio.gather ===")
    t0 = time.perf_counter()

    resultados = await asyncio.gather(
        con_timeout("gpt_4", gpt_4_call()),
        con_timeout("claude_3", claude_3_call()),
        con_timeout("local_llama", local_llama_call()),
        return_exceptions=True,  # si algo inesperado falla, no tumba a las demás
    )

    print("\nResultados:")
    for r in resultados:
        print(f"  - {r}")
    print(
        f"Tiempo total: {time.perf_counter() - t0:.2f} s "
        f"(en secuencia hubieran sido 0.8 + 1.4 + {TIMEOUT} = {0.8 + 1.4 + TIMEOUT} s)"
    )


# --- Parte 2: 10 llamadas, solo 2 a la vez con Semaphore ---------------------------

LATENCIAS = [0.5, 1.0, 0.7, 2.5, 0.4, 0.9, 0.6, 1.2, 0.3, 0.8]  # la #4 se pasa del timeout
activas = 0  # cuántas llamadas están corriendo en este momento
max_activas = 0  # el máximo que se alcanzó (tiene que ser 2)


async def llamada_limitada(numero: int, latencia: float, sem: asyncio.Semaphore) -> str:
    global activas, max_activas
    nombre = f"llamada_{numero:02d}"
    log(f"  {nombre}: lanzada, esperando lugar en el semáforo")

    async with sem:  # si ya hay 2 corriendo, espera acá sin bloquear el loop
        activas += 1
        max_activas = max(max_activas, activas)
        try:
            # El timeout va adentro del semáforo: cuenta solo el tiempo de la llamada,
            # no el tiempo que estuvo esperando su turno.
            return await con_timeout(nombre, llamar_modelo(nombre, latencia))
        finally:
            activas -= 1


async def parte_2_semaforo() -> None:
    print(f"\n=== Parte 2: 10 llamadas, máximo {MAX_CONCURRENTES} a la vez con Semaphore ===")
    sem = asyncio.Semaphore(MAX_CONCURRENTES)
    t0 = time.perf_counter()

    resultados = await asyncio.gather(
        *(llamada_limitada(i, lat, sem) for i, lat in enumerate(LATENCIAS, start=1)),
        return_exceptions=True,
    )

    ok = [r for r in resultados if isinstance(r, str) and "falló" not in r]
    fallidas = [r for r in resultados if r not in ok]
    print(f"\nOK: {len(ok)}/{len(resultados)} · fallidas: {len(fallidas)}")
    for f in fallidas:
        print(f"  - {f}")
    print(f"Máximo de llamadas simultáneas: {max_activas} (límite: {MAX_CONCURRENTES})")
    print(f"Tiempo total: {time.perf_counter() - t0:.2f} s")


async def main() -> None:
    log("Iniciando orquestador...")
    await parte_1_gather()
    await parte_2_semaforo()
    print("\nEl programa terminó sin cortarse, aunque hubo timeouts.")


if __name__ == "__main__":
    asyncio.run(main())
