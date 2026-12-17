# 📖 INSTRUCCIONES — Control de Laboratorio Escolar

Software que **registra automáticamente** qué abren los alumnos en las PCs del
colegio y genera informes. Todo funciona en **local**, sin internet ni servidor
externo.

---

## 1. Qué es cada cosa

| Archivo / .exe | Dónde va | Para qué sirve |
|---|---|---|
| **`ControlColegio.exe`** | PC del **profesor** | Ver las carpetas de cada PC, el historial y exportar PDF |
| **`AgenteColegio.exe`** | Cada PC del **alumno** | Detecta solo qué abre el alumno y lo manda al profesor |
| `datos.json` | PC del profesor | Base de datos (se crea sola) |
| *(config oculta)* | Cada PC del alumno | Guarda la IP del profesor — **no es un archivo visible** |

```
  PC DEL ALUMNO                        PC DEL PROFESOR
┌──────────────────────┐   puerto 5050  ┌──────────────────────────┐
│ AgenteColegio.exe    │ ─────────────► │ ControlColegio.exe       │
│ (en la bandeja,      │   cada vez que │ (interfaz + servidor +   │
│  en segundo plano)   │   cambia de    │  informes PDF)           │
└──────────────────────┘   ventana      │  → datos.json            │
                                        └──────────────────────────┘
```

---

## 2. Requisitos

- Windows 10 / 11.
- Los dos PCs en **la misma red** del colegio (ver apartado **2.1** si hay
  varios routers).
- El `.exe` **no necesita instalar Python** en ninguna PC.
- **No necesita internet**: todo va por la red local.

### 2.1 ¿Hay varios routers? Comprueba que estén en la misma red

El agente habla con el profesor por IP (`http://IP:5050`). Si las PCs están en
redes **distintas** (por ejemplo `192.168.0.x` y `192.168.1.x`), **no se ven**.

**Comprobación (1 minuto)** — en cada PC: `Win+R` → `cmd` → `ipconfig`:

```
IPv4. . . . . . . . . . . . . . . : 192.168.0.15
Máscara de subred . . . . . . . . : 255.255.255.0
```

- Si **todas** las PCs tienen la misma máscara y los **mismos 3 primeros
  números** (`192.168.0.__`) → ✅ están en la misma red, no hay que hacer nada.
- Si alguna empieza distinto (`192.168.1.__`) → ❌ hay que unificar.

**Cómo unir la red (elige una):**

| Opción | Cómo |
|---|---|
| **A. Un solo router** (la mejor) | Conectar todas las PCs del laboratorio al mismo router/switch. |
| **B. Router en modo AP** | Poner los routers secundarios en modo *AP / puente / repetidor* para que repartan IPs de la misma red (y apagar su DHCP). |
| **C. Cable entre routers** | Cable **LAN del router B → LAN del router A**, con el DHCP del B apagado y las PCs con IP fija en el mismo rango. |
| **D. IP fija a todas** | Dar a todas las PCs una IP fija del mismo rango (ej. `192.168.0.100` a `.150`, máscara `255.255.255.0`) y conectarlas al mismo switch. |

> 💡 **Si no se puede unir la red**, el agente no pierde nada: guarda todo en
> una **cola oculta** y lo manda en cuanto haya conexión (ver apartado 6).

### 2.2 Si no puedes tocar la red: PC del profesor con cable + WiFi

Si el colegio **no deja** reconfigurar los routers, la PC del profesor se
conecta a **las dos redes a la vez**:

| Conexión | A qué se une | IP que queda |
|---|---|---|
| **Cable** (Ethernet) | Router de la red A | ej. `192.168.0.104` |
| **WiFi** | Router de la red B | ej. `192.168.1.50` |

Así el profesor tiene **2 direcciones** y alcanza a los dos grupos.

**Cómo configurarlo:**

1. Conecta el **cable** al router A y el **WiFi** al router B (los dos a la vez).
2. Comprueba las dos IPs: `Win+R` → `cmd` → `ipconfig`. Deben aparecer
   **dos** direcciones IPv4 (una por adaptador).
3. Permite el firewall en **las dos redes**: al abrir `ControlColegio.exe`
   Windows preguntará → marca **"Redes privadas"** → *Permitir acceso*.
   (Si solo preguntó una vez, ve a *Firewall de Windows → Permitir otra
   aplicación* y marca las dos redes.)
4. **Importante — cada alumno pone la IP que le corresponde:**

   | Alumnos en... | Ponen en el agente |
   |---|---|
   | Red A (`192.168.0.x`) | `192.168.0.104` |
   | Red B (`192.168.1.x`) | `192.168.1.50` |

5. Pulsa **Probar** en cada PC: debe decir *"Conectado"*.

> ⚠️ La PC del profesor debe quedarse **encendida y con las dos conexiones**
> para poder recibir de los dos grupos.

### 2.3 Sin importar la red: VPN por internet (Tailscale)

Si quieres que **funcione desde cualquier red** (redes distintas del colegio,
incluso PCs de casa o datos móviles), se usa **Tailscale**: crea una red
privada cifrada por internet entre las PCs. **El software no cambia** — el
alumno solo pone una IP distinta (una `100.x.x.x`).

**Paso 1 — En la PC del profesor (una sola vez):**

1. Descarga Tailscale: `https://tailscale.com/download/windows`
2. Instala y entra con una cuenta (Google / GitHub / Microsoft).
3. Abre `ControlColegio.exe` → menú **Ver → Mis IPs (para los alumnos)...**
4. Verás una IP que empieza por **`100.`** (etiquetada *"VPN (Tailscale) —
   sirve desde cualquier red"*). **Cópiala** (botón 📋).

**Paso 2 — En cada PC del alumno:**

1. Instala Tailscale igualmente y entra **con la misma cuenta**.
2. Espera a que diga *Connected* (icono de Tailscale en la bandeja).
3. En `AgenteColegio.exe` → clic en la bandeja → contraseña → pone la **IP `100.x.x.x`
   del profesor** en los 4 cuadritos → **Guardar** → **Probar** →
   *"Conectado con el profesor."*

**Notas:**

- Necesita **internet** en ambas partes (el plan gratis cubre hasta
  100 PCs, sin coste).
- El puerto 5050 viaja **cifrado** por la VPN: nadie de fuera puede leerlo.
- **Firewall**: si Windows pregunta al abrir `ControlColegio.exe`, marca
  *"Redes privadas"* → Permitir. Si no preguntó, ve a *Firewall de Windows →
  Permitir otra aplicación* y añade `ControlColegio.exe` (o regla de entrada
  para el **puerto 5050 TCP**).
- Si Tailscale se cae o no hay internet, el agente **no pierde nada**:
  guarda en la cola oculta y reenvía solo (apartado 6).
- Las IPs `192.168.x.x` siguen funcionando igual: si el alumno está en la
  misma red que el profesor, puede usar cualquiera de las dos.

---

## 3. PC DEL PROFESOR (1 sola vez)

1. Copia `ControlColegio.exe` a una carpeta (ej: `C:\Colegio\`).
2. Ábrelo.
3. **Windows preguntará permiso de red** → marca *"Redes privadas"* → **Permitir acceso**.
   (Si no lo permite, los alumnos no podrán mandar datos.)
4. Ya está: la ventana queda abierta escuchando en el puerto `5050`.

> ⚠️ Debe estar **abierta** para recibir los datos de los alumnos.
> Puedes minimizarla, pero no cerrarla.

### Agregar las PCs de los alumnos
Pulsa el botón **➕ Agregar PC** (arriba a la derecha, en la barra azul):

1. Escribe la IP en los **4 cuadritos** (saltan solos, sin poner puntos):
   `192` `168` `0` `15`
2. **Nombre:** `Fila1-PC3`
3. **Grupo:** escribe uno nuevo (`fila_izquierda`) o elige uno de la lista
4. Pulsa **Agregar**

> 💡 Si un alumno **nunca** fue agregado, su PC aparece sola en el grupo
> **"Auto-detectadas"** en cuanto el agente empiece a mandar datos.

---

## 4. PC DEL ALUMNO (una por máquina)

1. Copia **`AgenteColegio.exe`** a la PC del alumno (basta con ese archivo).
2. Ábrelo. **No se abre ninguna ventana**: aparece un ícono 🖥️ en la
   **bandeja** (junto al reloj).
3. **Clic izquierdo** en ese ícono → pide contraseña → escribe:

   ```
   water oposum
   ```

4. Se abre la interfaz. En **IP del profesor** escribe la IP de la PC del
   profesor en los 4 cuadritos + puerto `5050`.
5. Pulsa **Guardar IP** (el botón **Probar** confirma que responde).
6. Listo. Ya puedes cerrar la ventana con la **X**: se va a la bandeja y
   **sigue capturando en segundo plano**.

### Botones de la interfaz del alumno

| Botón | Qué hace |
|---|---|
| **Guardar IP** | Guarda la IP del profesor |
| **Probar** | Comprueba que el profesor responde |
| **Borrar IP** | Borra la IP (el agente deja de enviar) |
| **Activar / Desactivar arranque con Windows** | Elige si el agente arranca **solo al prender la PC** o hay que abrirlo a mano |
| **Ocultar a la bandeja** | Cierra la ventana pero sigue capturando |
| **Detener (pide contraseña)** | Para el agente (necesita `water oposum`) |

### Cómo usar la bandeja

| Acción | Resultado |
|---|---|
| **Clic izquierdo** | Pide contraseña → abre la interfaz |
| **Clic derecho** | Menú: *Abrir / Ocultar / Detener agente* |
| **X de la ventana** | Solo se oculta (NO se detiene) |

> 💡 Solo se abre **un** cuadro de contraseña a la vez: si ya está pidiendo
> la contraseña, los clics extra no abren otro cuadro encima.

---

## 5. Cómo se ve en el profesor

> 🪟 **Todo en una sola ventana**: arriba hay una fila de **pestañas** y cada
> función se abre **dentro** de la ventana (ya no se abren ventanitas
> encima una de otra).
>
> | Pestaña | Qué contiene |
> |---|---|
> | **🖥 PCs** | Las carpetitas de cada PC agrupadas por grupo (la pantalla de siempre) |
> | **📡 Monitor en vivo** | Tabla cada 2 s + control remoto |
> | **📋 Mis IPs** | Las IPs de esta PC para dárselas a los alumnos |
> | **📄 Informes** | Ver / copiar / TXT / PDF (general o por PC) |
> | **📜 Actividad** | Historial de una PC (se abre al pulsar *Ver actividad*) |
> | **🖥 (nombre de la PC)** | La pantalla del alumno en vivo |
>
> También siguen existiendo los botones de la cabecera (**Monitor en vivo**,
> **Mis IPs**, **Informes**) y el menú **Ver**: abren la misma pestaña.

### 📡 Monitor en vivo (pestaña **📡 Monitor en vivo**)

Tabla que se **actualiza sola cada 2 segundos** con lo que está pasando
ahora mismo en el laboratorio:

```
Computadora     IP             Grupo      Estado          Qué tiene abierto AHORA   Lleva        Última señal
PC-Fila1-PC3    192.168.0.15   fila1      🟢 En línea    YouTube                   hace 12 min  hace 3 s
PC-Fila1-PC4    192.168.0.16   fila1      🔴 Sin conexión —                         —            hace 25 min
```

- 🟢 **En línea** = el agente mandó señal hace menos de 2 minutos.
- **Qué tiene abierto AHORA** = la ventana que el alumno tiene en primer
  plano **en este momento** (el agente avisa a los 10 segundos de abrir algo
  y luego cada 45 segundos).
- **Lleva** = cuánto tiempo lleva en esa misma ventana.
- Las filas **en línea** salen primero y con fondo verde.

### 🎮 Control remoto (barra debajo de la tabla)

Selecciona una PC de la lista y usa los botones:

| Botón | Qué hace |
|---|---|
| **🖥 Ver pantalla** | Abre la pestaña con **lo que se ve en la PC del alumno**, actualizada cada 2 segundos |
| **🔒 Bloquear** | Bloquea la PC del alumno (igual que `Win+L`): se queda en la pantalla de contraseña de Windows |
| **⏻ Apagar** | Apaga la PC del alumno en **15 segundos** |
| **🔄 Reiniciar** | Reinicia la PC del alumno en **15 segundos** |

- Todas las órdenes piden la **contraseña del agente** (`water oposum`);
  se pide una vez por sesión.
- Apagar / Reiniciar / Bloquear piden **confirmación** antes de ejecutarse.
- Para "Ver pantalla" el alumno debe estar **en línea** (si no, sale un error).
- ⚠️ **Ojo**: `Apagar` y `Reiniciar` apagan de verdad la PC del alumno —
  úsalos con cuidado (pruébalos siempre en una PC de prueba, nunca en la
  tuya ni en la del profesor).
- **No hay botón de "Desbloquear"**: Windows no permite desbloquear una PC
  desde fuera. Quien la bloqueó (o el alumno con su contraseña de Windows)
  es el único que puede abrirla.

**Firewall en la PC del alumno**: el agente escucha en el **puerto 5051**
para recibir órdenes. Si Windows pregunta la primera vez que arranca el
agente → marca *"Redes privadas"* → **Permitir**. Si no preguntó:
*Firewall de Windows → Permitir otra aplicación* → añadir `AgenteColegio.exe`,
o regla de entrada **TCP 5051**. Sin eso, "Ver pantalla" dará error de
conexión (el resto del programa funciona igual).

### Historial y informes

- Cada PC aparece como una **carpeta**, agrupada por **grupo/fila**.
- Botones de cada tarjeta: **Ver actividad** · **Registrar act.** ·
  **Editar** · **⋯ (clic derecho)** · **⋯ (menú de la tarjeta)**.
- **Ver actividad** → pestaña **📜** con:
  - **Barra de resumen**: `36 registros · Tiempo total: 21 min 50 s ·
    Promedio por sesión: 36 s`
  - Tabla con: fecha, aplicación, página, **tiempo** y notas.
  - El tiempo se muestra **legible**: `45 s`, `1 min 30 s`, `2 h 05 min`
    (nunca sale `0.2` ni `0.0`).
  - `⏳` delante = la sesión **sigue abierta** (el alumno sigue ahí).
  - Botones: **🔄 Refrescar** · **Registrar nueva actividad** ·
    **Eliminar selección** · **Generar informe (texto)** ·
    **Exportar a PDF** · **Volver a PCs**.
- **Pestaña 📄 Informes** (menú *Ver → Informe General / Informe por PC*):
  - Combo para elegir **General** o **una PC concreta**.
  - **🔄 Ver** · **📋 Copiar** · **💾 TXT** · **📑 PDF** — todo desde ahí
    mismo, sin ventanas nuevas.

### Cómo se mide el tiempo

| Situación | Qué hace el agente |
|---|---|
| El alumno **cambia de ventana** | Cierra la anterior y envía el tiempo total |
| Se queda **mucho rato** sin cambiar | Manda un avance **cada 45 segundos** (no se pierde si apagan la PC) |
| **Cierran o detienen** el agente | Envía el último tramo pendiente |
| Cambios de **menos de 1 segundo** | Se ignoran (ruido, no es actividad real) |
| La PC queda **bloqueada** | No acumula tiempo de más |

---

## 6. Dudas frecuentes

**¿Puedo ver qué hace el alumno solo con poner su IP?**
No. La IP solo dice que la PC *existe* en la red; Windows no deja ver desde
afuera qué programa está abierto. Por eso cada PC lleva el `AgenteColegio.exe`
que es quien reporta.

**El alumno cerró la ventana del agente.**
No pasa nada: se va a la bandeja y sigue capturando. Solo se detiene con la
contraseña.

**El alumno abrió el Administrador de tareas y lo mató.**
El **vigilante** lo vuelve a lanzar en 3 segundos.

**¿Se puede quitar el arranque automático?**
Sí, en la interfaz del alumno: botón **Desactivar arranque con Windows**
(pide la contraseña). Queda desactivado de forma permanente hasta que lo
actives de nuevo.

**No me llegan datos de los alumnos.**
1. Revisa que `ControlColegio.exe` esté **abierto**.
2. Revisa que el Firewall permita Python/ControlColegio en **red privada**.
3. En la interfaz del alumno: **Probar** → debe decir *"Conectado"*.
4. Comprueba que la IP del profesor sea la correcta.
5. Comprueba que estén en la **misma red** (apartado **2.1**).

**Se perdió algo porque el profesor tenía la app cerrada.**
No. El agente tiene una **cola offline**: todo lo que no puede enviar lo guarda
oculto en su PC (`AppData\...\ShellCache\syscache.dat`, en base64) y lo manda
**solo** en cuanto el profesor vuelve a responder (reintenta cada 30 segundos).

- En la interfaz del alumno verás: *"Sin conexion: 5 registro(s) guardado(s)
  para enviar despues"*.
- Cuando se conecte: *"Cola enviada al profesor"*.
- La cola guarda hasta **5000 registros** (si se llena, descarta los más viejos).

**¿Y si están en redes distintas y no se pueden unir?**
Hay tres salidas (elige una):
1. **VPN por internet (la mejor)** → apartado **2.3**: con Tailscale el
   profesor recibe desde **cualquier red**, sin tocar los routers.
2. **Cable + WiFi en el profesor** → apartado 2.2: el profesor queda en las
   dos redes a la vez.
3. **Unir la red** → apartado 2.1.

Sin ninguna de ellas, el agente seguirá guardando todo en la cola, pero
**nunca podrá entregarlo** mientras no haya ruta. También se puede
sincronizar a mano por USB (botón de exportar/importar la cola).

**¿Y si el alumno cambia la IP de su PC?**
El agente manda **su propia IP**, así que en el profesor aparecerá como una
PC nueva en *Auto-detectadas*.

---

## 7. Contraseñas

| Uso | Contraseña |
|---|---|
| Ver la interfaz del alumno | `water oposum` |
| Detener el agente | `water oposum` |

> Para cambiarla: edita `agente.py` → línea `CONTRASENA = "..."` y vuelve a
> generar el `.exe` (ver apartado 8).

---

## 8. Volver a generar los `.exe`

```bash
py crear_icono.py                                   # crea icono_colegio.ico
py -m pip install pyinstaller reportlab pystray pillow

py -m PyInstaller --onefile --noconsole --name AgenteColegio ^
     --icon icono_colegio.ico --add-data "icono_colegio.ico;." ^
     --hidden-import pystray --hidden-import pystray._win32 --hidden-import PIL ^
     agente.py

py -m PyInstaller --onefile --noconsole --name ControlColegio ^
     --icon icono_colegio.ico --add-data "icono_colegio.ico;." ^
     main.py
```

Los archivos quedan en `dist\`.

---

## 9. Probar sin colegio

```bash
py main.py            # deja abierta la app del profesor
py test_agente.py     # simula 3 cambios de ventana y termina
py test_tiempo.py     # formateo del tiempo y sesiones (no duplica)
py test_sesiones.py   # sesión larga: se actualiza, no se llena de basura
py test_cola.py       # cola offline: profesor caído -> guarda -> reconecta
py test_interfaz.py   # comprueba la tabla y el resumen del profesor
py test_monitor.py    # monitor en vivo (datos + pestaña)
py test_control_ui.py # pestaña del monitor + "Ver pantalla" (no bloquea)
py test_primer_aviso.py  # aviso a los 10 s para que el monitor no tarde
py test_comandos.py   # control remoto (prueba + pantalla; NO bloquea/apaga)
py test_pdf_bandeja.py   # exportar PDF/TXT + clic en la bandeja del agente
```

Luego, en el profesor: **Ver actividad** → debe aparecer lo capturado.

---

## 10. Archivos ocultos en la PC del alumno

El alumno **no** debe encontrar nada. Todo va en
`C:\Users\<usuario>\AppData\Local\Microsoft\Windows\ShellCache\`:

| Archivo | Qué guarda | Protección |
|---|---|---|
| `cfg.dat` | IP del profesor, puerto, arranque | OCULTO + SISTEMA + base64 |
| `syscache.dat` | Cola de registros pendientes | OCULTO + SISTEMA + base64 |

- No tienen extensión `.json`.
- Si alguien los abre, ven texto ilegible (`eyJpcF9wcm9mZXNvci...`).
- Para verlos hay que desactivar **dos** opciones en el Explorador:
  *Mostrar archivos ocultos* **y** *Proteger archivos del sistema*.
- No queda **ningún** `.json` junto al `.exe`.
