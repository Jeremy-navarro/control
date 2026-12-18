# Control de Laboratorio Escolar

> 📖 **Guía completa paso a paso: [`instrucciones.md`](instrucciones.md)**

Software de escritorio (Python + Tkinter) que **registra automáticamente** qué
abren los alumnos en las PCs del colegio, usando sus direcciones IP.

## Cómo funciona

```
┌─────────────────────┐         ┌──────────────────────────┐
│  PC del ALUMNO      │  HTTP   │  PC del PROFESOR         │
│  AgenteColegio.exe  │ ──────► │  ControlColegio.exe      │
│  (detecta ventana)  │  :5050  │  (interfaz + servidor)  │
└─────────────────────┘         │  datos.json (guarda todo)│
                                └──────────────────────────┘
```

1. El **agente** corre en la PC del alumno, detecta la ventana activa
   (Chrome, Minecraft, etc.) cada 10 segundos.
2. Calcula **cuánto tiempo** estuvo en cada ventana (en segundos) y lo envía
   a la PC del profesor junto con `IP + título`.
   - Manda un avance **cada 45 s** aunque no cambie de ventana.
   - Si el profesor no responde, lo guarda en una **cola oculta** y lo
     reenvía solo en cuanto vuelva a haber conexión.
3. El **servidor** (arranca solo con la app) lo guarda en `datos.json`.
4. En la app aparece la PC y en **"Ver actividad"** se ve todo lo que abrió,
   con fecha, aplicación, página y **tiempo legible** (`1 min 30 s`), más un
   resumen con el tiempo total y el promedio.

## Archivos

| Archivo              | Se instala en        | Función                                 |
|----------------------|----------------------|-----------------------------------------|
| `main.py`            | PC del profesor      | Interfaz (menú, carpetas, informes, PDF)|
| `servidor.py`        | PC del profesor      | Recibe los reportes (va dentro de main) |
| `agente.py`          | Cada PC del alumno   | Detecta y envía lo que se abre          |
| `agente_colegio.lock.json` | Cada PC del alumno | Bloqueo de doble arranque (va **junto al agente** y tiene `"activo": true/false` + el PID) |
| *(config oculta)* | Cada PC del alumno | IP del profesor (AppData oculto, sin JSON visible) |
| *(cola oculta)*  | Cada PC del alumno | Registros pendientes si no llega al profesor |
| `database.py`        | PC del profesor      | Guarda todo en `datos.json`             |
| `datos.json`         | PC del profesor      | Base de datos (se crea sola, **junto al `.exe`**, nunca en Temp) |

## Instalación

### PC del profesor
```bash
pip install reportlab        # solo para generar PDF
py main.py
```
> Windows pedirá permiso de red la primera vez → **Permitir**.

### PC del alumno
1. Copia `AgenteColegio.exe` a la PC del alumno (no necesita Python).
2. Ejecútalo: **no abre ventana** — aparece un ícono en la **bandeja**
   (junto al reloj).
3. **Clic izquierdo** en el ícono de la bandeja → pide la **contraseña**
   (`water oposum`) → se abre la interfaz. (Clic derecho → menú *Abrir /
   Ocultar / Detener*.)
4. En **"IP del profesor"** escribe la IP en los 4 cuadritos + puerto `5050`
   → **Guardar IP** (el botón "Probar" confirma la conexión).
5. Listo: queda en segundo plano. La **X** de la ventana solo la oculta
   (sigue capturando); para **detenerlo** obliga a poner la contraseña.

> Clic derecho en el ícono de la bandeja → menú:
> **Abrir / Ocultar / Detener agente**.
> Si al encender la PC aparece un cuadro de **contraseña** al arrancar, es el
> agente pidiendo permiso porque hay otro agente activo o Windows daba
> *acceso denegado* en `agente_colegio.lock.json` → escribe `water oposum`.
> La IP guardada queda **oculta** en `AppData\Local\Microsoft\Windows\ShellCache\cfg.dat`
> (atributos OCULTO + SISTEMA y contenido en base64). No hay ningún `.json` a la vista.
> Se registra solo en el inicio de Windows (arranca oculto en la bandeja).
> El botón **Borrar IP** limpia la configuración.

## Uso diario (profesor)

Todo ocurre en **una sola ventana**, con una fila de **pestañas** arriba
( PCs · Monitor · Mis IPs · Informes · Actividad · Pantalla ): ya no se
abren ventanitas nuevas por cada función.

- **🖥 PCs** (pestaña inicial): las carpetitas de cada PC agrupadas por
  grupo/fila. Botón de cada tarjeta: **Ver actividad** · **Registrar act.** ·
  **Editar** · **⋯**; clic derecho → menú completo.
- **📡 Monitor en vivo**: tabla que se refresca cada 2 s con 🟢/🔴 por PC y
  **qué tiene abierto cada alumno ahora mismo**.
  - **Control remoto**: seleccionar una PC → **ver su pantalla** (cada 2 s,
    en su propia pestaña), **bloquearla**, **apagarla** o **reiniciarla**
    (pide la contraseña del agente y confirma antes). El agente escucha en
    el puerto **5051**. No hay "Desbloquear": Windows no lo permite.
- **📋 Mis IPs**: muestra las IPs de la PC del profesor para copiarlas y
  dárselas a los alumnos (incluida la IP `100.x` de Tailscale si hay VPN:
  funciona **desde cualquier red**, ver `instrucciones.md` §2.3).
- **➕ Agregar PC** (botón de la cabecera): 4 cuadritos de IP + Nombre +
  Grupo.
  - Si el alumno nunca fue agregado, la PC aparece sola en "Auto-detectadas".
- **📜 Actividad**: historial completo (fecha, app, página, tiempo, notas)
  con resumen de tiempo total y promedio + **Exportar a PDF / TXT**.
- **📄 Informes**: combo *General / por PC* → **Ver · Copiar · TXT · PDF**.
- **🔄 Refrescar**: vuelve a leer lo que manda el agente en vivo.

## Probar sin PCs de red

```bash
py main.py            # deja abierta la app (escucha en :5050)
py test_agente.py     # simula 3 cambios de ventana y termina
```

Luego mira **Ver actividad** → debería aparecer lo capturado.

## Generar los .exe

```bash
py -m pip install pyinstaller reportlab
py -m PyInstaller --onefile --noconsole --name AgenteColegio agente.py
py -m PyInstaller --onefile --noconsole --name ControlColegio main.py
```

Quedan en `dist/`.

## Requisitos

- Python 3.8+ (incluye `tkinter`, `ctypes`, `json`).
- `reportlab` solo para PDF (`pip install reportlab`).
- Sin bases de datos, sin servidores externos: todo es local y en JSON.
- Las PCs del alumno y del profesor deben estar en la **misma red local**.
  Si hay **varios routers con redes distintas**, ver `instrucciones.md` §2.1
  (o §2.3 para que funcione **desde cualquier red vía internet** con
  Tailscale).
