# Orquestador concurrente de modelos

Ejercicio opcional de la unidad de asyncio · Coderhouse.

Simula un backend que consulta varios modelos de IA a la vez usando `asyncio`:
`gather` para lanzar las llamadas en simultáneo, `timeout` para cortar las que tardan
demasiado y `Semaphore` para limitar cuántas corren al mismo tiempo.

No usa APIs reales: la latencia de red se simula con `await asyncio.sleep()`.

## Cómo correrlo

Requiere **Python 3.12 o superior**. No necesita instalar paquetes, ni API keys, ni `.env`:
solo usa la librería estándar.

```powershell
python orquestador.py
```

## Qué hace

**Parte 1: tres modelos a la vez con `asyncio.gather`**

| Corrutina | Latencia simulada | Resultado |
|---|---|---|
| `gpt_4_call` | 0.8 s | Responde |
| `claude_3_call` | 1.4 s | Responde |
| `local_llama_call` | 3.0 s | Se corta a los 2 s con `TimeoutError` |

Las tres arrancan en el segundo 0.00 y todo termina en ~2 s. En secuencia hubieran
sido 4.2 s.

**Parte 2: 10 llamadas, solo 2 a la vez con `asyncio.Semaphore(2)`**

Las 10 se lanzan juntas en el segundo 2.02 (se ve en los logs), pero el semáforo deja
pasar de a 2: cada vez que una termina, entra la siguiente. Una de ellas (`llamada_04`,
2.5 s) supera el timeout y se corta sin afectar al resto. El programa imprime el máximo
de llamadas simultáneas que hubo, para comprobar que nunca pasó de 2.

## Criterios de aceptación

| Criterio | Cómo se cumple |
|---|---|
| No usar `time.sleep` | Toda la espera es con `await asyncio.sleep()`, que no bloquea el event loop |
| Las tareas inician casi al mismo tiempo | Cada línea del log tiene los segundos transcurridos: en la parte 1 las tres empiezan en `0.00s`, y en la parte 2 las diez se lanzan en el mismo instante |
| Manejar `TimeoutError` | `con_timeout()` usa `asyncio.timeout(2)` y captura el `TimeoutError`: devuelve un mensaje de error y el programa sigue |

## Decisiones de diseño

- **El timeout de 2 s se aplica a cada llamada**, igual que en el ejemplo resuelto de la
  unidad. Si se aplicara a todo el lote junto, un modelo lento cancelaría también las
  respuestas que ya habían llegado. En la parte 1 el resultado es el mismo: como las tres
  corren en paralelo, la ejecución total tampoco pasa de 2 s.
- **En la parte 2 el timeout va dentro del semáforo**, así solo cuenta el tiempo de la
  llamada y no el que pasó esperando su turno. Si no, las últimas de la fila fallarían por
  timeout sin haber empezado.
- **`return_exceptions=True` en `gather`**: si una tarea falla con un error inesperado,
  las demás siguen y el error queda en la lista de resultados.

## Salida de ejemplo

```
=== Parte 1: tres modelos a la vez con asyncio.gather ===
[ 0.00s] → gpt_4: empieza (va a tardar 0.8 s)
[ 0.00s] → claude_3: empieza (va a tardar 1.4 s)
[ 0.00s] → local_llama: empieza (va a tardar 3.0 s)
[ 0.81s] ← gpt_4: respondió
[ 1.41s] ← claude_3: respondió
[ 2.02s] ✗ local_llama: TimeoutError, tardó más de 2.0 s

Resultados:
  - gpt_4 respondió en 0.8 s
  - claude_3 respondió en 1.4 s
  - local_llama falló: timeout de 2.0 s
Tiempo total: 2.01 s (en secuencia hubieran sido 0.8 + 1.4 + 2.0 = 4.2 s)

=== Parte 2: 10 llamadas, máximo 2 a la vez con Semaphore ===
[ 2.02s]   llamada_01: lanzada, esperando lugar en el semáforo
[ 2.02s] → llamada_01: empieza (va a tardar 0.5 s)
[ 2.02s]   llamada_02: lanzada, esperando lugar en el semáforo
[ 2.02s] → llamada_02: empieza (va a tardar 1.0 s)
[ 2.02s]   llamada_03: lanzada, esperando lugar en el semáforo
...
[ 2.53s] ← llamada_01: respondió
[ 2.53s] → llamada_03: empieza (va a tardar 0.7 s)
...
[ 5.04s] ✗ llamada_04: TimeoutError, tardó más de 2.0 s
...

OK: 9/10 · fallidas: 1
  - llamada_04 falló: timeout de 2.0 s
Máximo de llamadas simultáneas: 2 (límite: 2)
Tiempo total: 4.26 s
```

## Autor

Matías de la Cerda · Coderhouse
