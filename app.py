import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
import time

DB_PATH = "colegio_local.db"


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS computadoras (
            ip TEXT PRIMARY KEY,
            nombre TEXT,
            ultimo_visto TEXT
        )
        """
    )
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS actividad (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip TEXT,
            fecha TEXT,
            aplicacion TEXT,
            pagina TEXT,
            notas TEXT
        )
        """
    )
    conn.commit()
    conn.close()


def obtener_ips_local():
    """Intenta descubrir IPs en la red local pingando 192.168.1.x"""
    ips = []
    for i in range(1, 255):
        ip = f"192.168.1.{i}"
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(0.1)
            s.connect((ip, 80))
            s.close()
            ips.append(ip)
        except Exception:
            pass
    return ips


class AppColegio:
    def __init__(self, root):
        self.root = root
        self.root.title("Control de Laboratorio - Modo Local")
        self.root.geometry("900x600")

        # --- Frame superior: búsqueda y botones ---
        top_frame = tk.Frame(root, pady=10)
        top_frame.pack(fill="x")

        tk.Label(top_frame, text="IP de la computadora:").pack(side="left")
        self.entry_ip = tk.Entry(top_frame, width=20)
        self.entry_ip.pack(side="left", padx=5)

        btn_agregar = tk.Button(top_frame, text="Agregar computadora", command=self.agregar_computadora)
        btn_agregar.pack(side="left", padx=5)

        btn_refrescar = tk.Button(top_frame, text="Descubrir en red", command=self.descover_network)
        btn_refrescar.pack(side="left", padx=5)

        # --- Canvas con scroll para las carpetitas ---
        self.canvas = tk.Canvas(root, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(root, orient="vertical", command=self.canvas.yview)
        self.frame_cartas = tk.Frame(self.canvas)

        self.frame_cartas.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        self.canvas.create_window((0, 0), window=self.frame_cartas, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        # --- Inicializar ---
        init_db()
        self.cargar_computadoras()

    def cargar_computadoras(self):
        # Limpiar frame
        for widget in self.frame_cartas.winfo_children():
            widget.destroy()

        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT ip, nombre, ultimo_visto FROM computadoras ORDER BY nombre")
        filas = c.fetchall()
        conn.close()

        if not filas:
            lbl = tk.Label(self.frame_cartas, text="No hay computadoras registradas.\nUsa 'Agregar computadora' o 'Descubrir en red'.", font=("Arial", 12))
            lbl.pack(pady=20)
            return

        for ip, nombre, visto in filas:
            self.crear_carta(ip, nombre, visto)

    def crear_carta(self, ip, nombre, visto):
        carta = tk.Frame(self.frame_cartas, bd=2, relief="raised", bg="#e0e0e0")
        carta.pack(fill="x", padx=10, pady=6)

        # Color distinto por IP para simular "carpeta"
        icono = tk.Label(carta, text="💻", font=("Arial", 20), bg="#e0e0e0")
        icono.pack(side="left", padx=10, pady=8)

        info = tk.Frame(carta, bg="#e0e0e0")
        info.pack(side="left", fill="x", expand=True, padx=10)

        tk.Label(info, text=f"{nombre}", font=("Arial", 13, "bold"), bg="#e0e0e0").pack(anchor="w")
        tk.Label(info, text=f"IP: {ip}", font=("Arial", 10), bg="#e0e0e0", fg="#333").pack(anchor="w")
        tk.Label(info, text=f"Último visto: {visto or 'nunca'", font=("Arial", 9), bg="#e0e0e0", fg="#555").pack(anchor="w")

        btn_ver = tk.Button(carta, text="Ver actividad", width=14,
                            command=lambda: self.ver_actividad(ip, nombre))
        btn_ver.pack(side="right", padx=10, pady=8)

        btn_registrar = tk.Button(carta, text="Registrar actividad", width=15,
                                  command=lambda: self.registrar_actividad(ip, nombre))
        btn_registrar.pack(side="right", padx=5, pady=8)

    def agregar_computadora(self):
        ip = self.entry_ip.get().strip()
        if not ip:
            messagebox.showwarning("Advertencia", "Ingresa una IP.")
            return
        # Validación básica
        partes = ip.split(".")
        if len(partes) != 4:
            messagebox.showerror("Error", "IP inválida.")
            return
        nombre = simpledialog.askstring("Nombre", "Nombre para esta computadora (ej: PC-Alumno-1):")
        if not nombre:
            return
        try:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute("INSERT OR REPLACE INTO computadoras (ip, nombre, ultimo_visto) VALUES (?, ?, ?)",
                      (ip, nombre, time.strftime("%Y-%m-%d %H:%M:%S")))
            conn.commit()
            conn.close()
            messagebox.showinfo("Éxito", f"Computadora '{nombre}' agregada.")
            self.entry_ip.delete(0, tk.END)
            self.cargar_computadoras()
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo guardar:\n{e}")

    def descover_network(self):
        ips = obtener_ips_local()
        if not ips:
            messagebox.showinfo("Descubrimiento", "No se encontraron dispositivos en la red 192.168.1.x")
            return
        # Preguntar al usuario qué hacer con las IPs encontradas
        ips_str = "\n".join(ips)
        resp = messagebox.askyesno("Dispositivos encontrados", f"Se detectaron {len(ips)} dispositivos.\n¿Deseas agregar la IP seleccionada manualmente?\n(La descubrimiento automático de nombre requiere permisos admin)")
        if resp:
            # Simple: tomar la primera IP y pedir nombre
            ip = ips[0]
            nombre = simpledialog.askstring("Nombre", f"IP {ip}\nIngrese nombre para esta computadora:")
            if nombre:
                try:
                    conn = sqlite3.connect(DB_PATH)
                    c = conn.cursor()
                    c.execute("INSERT OR REPLACE INTO computadoras (ip, nombre, ultimo_visto) VALUES (?, ?, ?)",
                              (ip, nombre, time.strftime("%Y-%m-%d %H:%M:%S")))
                    conn.commit()
                    conn.close()
                    messagebox.showinfo("Éxito", f"Computadora '{nombre}' agregada del descubrimiento.")
                    self.cargar_computadoras()
                except Exception as e:
                    messagebox.showerror("Error", f"No se pudo guardar:\n{e}")

    def ver_actividad(self, ip, nombre):
        ventana = tk.Toplevel(self.root)
        ventana.title(f"Actividad - {nombre}")
        ventana.geometry("700x500")

        tk.Label(ventana, text=f"Historial de: {nombre} ({ip})", font=("Arial", 14, "bold")).pack(pady=5)

        columnas = ("fecha", "aplicacion", "pagina", "notas")
        tree = ttk.Treeview(ventana, columns=columnas, show="headings")
        tree.heading("fecha", text="Fecha y hora")
        tree.heading("aplicacion", text="Aplicación")
        tree.heading("pagina", text="Página web")
        tree.heading("notas", text="Notas")
        tree.column("fecha", width=150)
        tree.column("aplicacion", width=180)
        tree.column("pagina", width=200)
        tree.column("notas", width=250)
        tree.pack(fill="both", expand=True, padx=10, pady=10)

        # Cargar desde BD
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT fecha, aplicacion, pagina, notas FROM actividad WHERE ip=? ORDER BY fecha DESC", (ip,))
        filas = c.fetchall()
        conn.close()

        for f in filas:
            tree.insert("", "end", values=(f[0], f[1], f[2], f[3]))

        btn_frame = tk.Frame(ventana)
        btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="Cerrar", command=ventana.destroy).pack(side="left", padx=10)

    def registrar_actividad(self, ip, nombre):
        app = simpledialog.askstring("Registro", "¿Qué aplicación abrió el niño? (ej: Chrome, Minecraft):")
        if not app:
            return
        pagina = simpledialog.askstring("Registro", "¿Qué página web visitó? (ej: youtube.com):")
        if not pagina:
            return
        notas = simpledialog.askstring("Registro", "Notas adicionales (opcional):") or ""

        try:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            fecha = time.strftime("%Y-%m-%d %H:%M:%S")
            c.execute("INSERT INTO actividad (ip, fecha, aplicacion, pagina, notas) VALUES (?, ?, ?, ?, ?)",
                      (ip, fecha, app, pagina, notas))
            conn.commit()
            conn.close()
            messagebox.showinfo("Éxito", "Actividad registrada.")
            # Refrescar la ventana de actividad si está abierta (simple: recargar tree)
            # Podríamos guardar referencia, pero por simplicidad solo mostramos mensaje
            # Opcional: actualizar 'ultimo_visto' en computadora
            conn2 = sqlite3.connect(DB_PATH)
            c2 = conn2.cursor()
            c2.execute("UPDATE computadoras SET ultimo_visto=? WHERE ip=?", (time.strftime("%Y-%m-%d %H:%M:%S"), ip))
            conn2.commit()
            conn2.close()
            self.cargar_computadoras()
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo guardar:\n{e}")


if __name__ == "__main__":
    root = tk.Tk()
    app = AppColegio(root)
    root.mainloop()