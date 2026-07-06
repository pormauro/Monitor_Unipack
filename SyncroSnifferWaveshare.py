import json
import os
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

try:
    import serial
    from serial.tools import list_ports
except Exception as exc:
    raise SystemExit(
        "Faltan dependencias. Instala con:\n\n"
        "pip install pyserial\n\n"
        f"Detalle: {exc}"
    )


CONFIG_FILE = "syncro_sniffer_config.json"


def modbus_crc(data: bytes) -> int:
    crc = 0xFFFF

    for byte in data:
        crc ^= byte

        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1

    return crc & 0xFFFF


def valid_crc(frame: bytes) -> bool:
    if len(frame) < 4:
        return False

    received = frame[-2] | (frame[-1] << 8)
    calculated = modbus_crc(frame[:-2])

    return received == calculated


def to_signed_16(value: int) -> int:
    return value - 65536 if value >= 32768 else value


def parse_optional_int(text: str):
    text = str(text).strip()

    if text == "":
        return None

    return int(text)


class VelocidadSnifferApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Syncro Sniffer")
        self.configure(bg="#05080C")
        self.attributes("-fullscreen", True)

        self.fullscreen = True
        self.ser = None
        self.running = False
        self.thread = None
        self.rx_buffer = bytearray()
        self.logo_image = None

        self.hidden_clicks = 0
        self.hidden_click_timer = None
        self.config_window_open = False
        self.last_valid_frame_time = 0.0

        self.last_frame_var = tk.StringVar(value="-")
        self.last_detail_var = tk.StringVar(value="-")

        self.config_data = self.load_config()

        self.port_var = tk.StringVar(value=str(self.config_data["port"]))
        self.baud_var = tk.StringVar(value=str(self.config_data["baud"]))
        self.slave_var = tk.StringVar(value=str(self.config_data["slave_filter"]))
        self.reg_var = tk.StringVar(value=str(self.config_data["register_filter"]))
        self.scale_var = tk.StringVar(value=str(self.config_data["scale"]))

        self.speed_var = tk.StringVar(value="--.-")
        self.unit_var = tk.StringVar(value="m/min")
        self.date_var = tk.StringVar(value="")
        self.time_var = tk.StringVar(value="")
        self.status_var = tk.StringVar(value="INICIANDO")

        self.bind("<Escape>", self.exit_fullscreen)
        self.bind("<F11>", self.toggle_fullscreen)

        self.bind_all("<Control-Shift-C>", lambda event: self.open_config_window())
        self.bind_all("<Control-Shift-c>", lambda event: self.open_config_window())
        self.bind_all("<Control-Alt-C>", lambda event: self.open_config_window())
        self.bind_all("<Control-Alt-c>", lambda event: self.open_config_window())

        # Configuracion escondida:
        # 5 clicks rapidos en la esquina superior izquierda.
        self.bind_all("<Button-1>", self.detect_hidden_corner_click, add="+")

        self._build_main_screen()
        self.update_clock()
        self.update_watchdog()

        # Arranca solo.
        self.after(800, self.auto_start)

    def get_base_path(self):
        if getattr(sys, "frozen", False):
            return os.path.dirname(sys.executable)

        return os.path.dirname(os.path.abspath(__file__))

    def get_config_path(self):
        return os.path.join(self.get_base_path(), CONFIG_FILE)

    def load_config(self):
        default_config = {
            "port": "",
            "baud": 9600,

            # Vacio = acepta cualquier ID.
            # Para escuchar solo el Waveshare, poner el ID del modulo.
            # Si el PLC escribe broadcast, poner 0.
            "slave_filter": "",

            # Vacio = toma el primer registro escrito en el frame.
            # Si queres uno concreto, poner el numero real que aparece en el frame Modbus.
            # Ejemplo: si el PLC manda K220, poner 220.
            "register_filter": "",

            # Si el PLC manda velocidad x10, poner 10.
            # Si manda valor directo, poner 1.
            "scale": 10,

            "logo_file": "logo.png"
        }

        path = self.get_config_path()

        if not os.path.exists(path):
            return default_config

        try:
            with open(path, "r", encoding="utf-8") as file:
                saved = json.load(file)

            # Compatibilidad con versiones anteriores.
            if "register" in saved and "register_filter" not in saved:
                saved["register_filter"] = saved.get("register", "")

            default_config.update(saved)
            return default_config

        except Exception:
            return default_config

    def save_config(self):
        self.config_data["port"] = self.port_var.get().strip()
        self.config_data["baud"] = int(self.baud_var.get())
        self.config_data["slave_filter"] = self.slave_var.get().strip()
        self.config_data["register_filter"] = self.reg_var.get().strip()
        self.config_data["scale"] = float(self.scale_var.get().replace(",", "."))

        with open(self.get_config_path(), "w", encoding="utf-8") as file:
            json.dump(self.config_data, file, indent=4)

    def _build_main_screen(self):
        root = tk.Frame(self, bg="#05080C")
        root.pack(fill="both", expand=True)

        header = tk.Frame(root, bg="#05080C", height=150)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        logo_box = tk.Frame(header, bg="#05080C", width=360, height=140)
        logo_box.pack(side="left", padx=34, pady=10)
        logo_box.pack_propagate(False)

        self._load_logo(logo_box)

        clock_box = tk.Frame(header, bg="#05080C")
        clock_box.pack(side="right", padx=40, pady=20)

        tk.Label(
            clock_box,
            textvariable=self.time_var,
            bg="#05080C",
            fg="#F8FAFC",
            font=("Segoe UI", 34, "bold")
        ).pack(anchor="e")

        tk.Label(
            clock_box,
            textvariable=self.date_var,
            bg="#05080C",
            fg="#38BDF8",
            font=("Segoe UI", 15, "bold")
        ).pack(anchor="e")

        center = tk.Frame(root, bg="#05080C")
        center.pack(fill="both", expand=True)

        speed_container = tk.Frame(center, bg="#05080C")
        speed_container.place(relx=0.5, rely=0.52, anchor="center")

        tk.Label(
            speed_container,
            textvariable=self.speed_var,
            bg="#05080C",
            fg="#FFFFFF",
            font=("Segoe UI", 470, "bold")
        ).pack()

        tk.Label(
            speed_container,
            textvariable=self.unit_var,
            bg="#05080C",
            fg="#38BDF8",
            font=("Segoe UI", 48, "bold")
        ).pack(pady=(0, 10))

        footer = tk.Frame(root, bg="#05080C", height=70)
        footer.pack(fill="x", side="bottom")
        footer.pack_propagate(False)

        tk.Label(
            footer,
            textvariable=self.status_var,
            bg="#05080C",
            fg="#1E293B",
            font=("Segoe UI", 11, "bold")
        ).pack(side="right", padx=32, pady=20)

    def _load_logo(self, parent):
        logo_file = self.config_data.get("logo_file", "logo.png")
        logo_path = os.path.join(self.get_base_path(), logo_file)

        if os.path.exists(logo_path):
            try:
                img = tk.PhotoImage(file=logo_path)

                max_w = 320
                max_h = 110
                factor = 1

                while img.width() // factor > max_w or img.height() // factor > max_h:
                    factor += 1

                if factor > 1:
                    img = img.subsample(factor, factor)

                self.logo_image = img

                tk.Label(
                    parent,
                    image=self.logo_image,
                    bg="#05080C"
                ).pack(expand=True)

                return

            except Exception:
                pass

        tk.Label(
            parent,
            text="SYNCRO",
            bg="#05080C",
            fg="#38BDF8",
            font=("Segoe UI", 42, "bold")
        ).pack(expand=True)

    def detect_hidden_corner_click(self, event=None):
        if self.config_window_open:
            return

        try:
            root_x = self.winfo_rootx()
            root_y = self.winfo_rooty()

            click_x = event.x_root - root_x
            click_y = event.y_root - root_y

            if 0 <= click_x <= 220 and 0 <= click_y <= 220:
                self.hidden_config_click()
            else:
                self.reset_hidden_clicks()

        except Exception:
            pass

    def hidden_config_click(self):
        self.hidden_clicks += 1

        if self.hidden_click_timer:
            self.after_cancel(self.hidden_click_timer)

        self.hidden_click_timer = self.after(2200, self.reset_hidden_clicks)

        if self.hidden_clicks >= 5:
            self.reset_hidden_clicks()
            self.open_config_window()

    def reset_hidden_clicks(self):
        self.hidden_clicks = 0
        self.hidden_click_timer = None

    def open_config_window(self):
        if self.config_window_open:
            return

        self.config_window_open = True
        self.stop_reading()

        win = tk.Toplevel(self)
        win.title("Configuracion Syncro Sniffer")
        win.geometry("720x640")
        win.configure(bg="#0F172A")
        win.attributes("-topmost", True)
        win.transient(self)
        win.grab_set()
        win.focus_force()

        def on_close():
            self.config_window_open = False
            win.destroy()
            self.auto_start()

        win.protocol("WM_DELETE_WINDOW", on_close)

        frame = tk.Frame(win, bg="#0F172A")
        frame.pack(fill="both", expand=True, padx=26, pady=22)

        tk.Label(
            frame,
            text="CONFIGURACION SNIFFER PASIVO",
            bg="#0F172A",
            fg="#38BDF8",
            font=("Segoe UI", 22, "bold")
        ).pack(anchor="w", pady=(0, 14))

        tk.Label(
            frame,
            text="Lee lo que el PLC ya le esta mandando al Waveshare. No pregunta, no escribe, no interviene.",
            bg="#0F172A",
            fg="#94A3B8",
            font=("Segoe UI", 10, "bold")
        ).pack(anchor="w", pady=(0, 18))

        form = tk.Frame(frame, bg="#0F172A")
        form.pack(fill="x")

        ports = [p.device for p in list_ports.comports()]

        if ports and not self.port_var.get():
            self.port_var.set(ports[0])

        self._config_label(form, "Puerto COM del sniffer", 0)

        port_combo = ttk.Combobox(
            form,
            textvariable=self.port_var,
            values=ports,
            width=34,
            state="readonly"
        )
        port_combo.grid(row=0, column=1, sticky="ew", padx=10, pady=8)

        tk.Button(
            form,
            text="Actualizar",
            command=lambda: self.refresh_config_ports(port_combo),
            bg="#334155",
            fg="#FFFFFF",
            relief="flat",
            font=("Segoe UI", 10, "bold")
        ).grid(row=0, column=2, padx=8, pady=8)

        self._config_label(form, "Baudios", 1)

        ttk.Combobox(
            form,
            textvariable=self.baud_var,
            values=["9600", "19200", "38400", "57600", "115200"],
            width=34
        ).grid(row=1, column=1, sticky="ew", padx=10, pady=8)

        self._config_label(form, "ID Waveshare / destino", 2)

        tk.Entry(
            form,
            textvariable=self.slave_var,
            bg="#E2E8F0",
            fg="#020617",
            relief="flat",
            font=("Segoe UI", 12)
        ).grid(row=2, column=1, sticky="ew", padx=10, pady=8)

        self._config_label(form, "Registro a tomar", 3)

        tk.Entry(
            form,
            textvariable=self.reg_var,
            bg="#E2E8F0",
            fg="#020617",
            relief="flat",
            font=("Segoe UI", 12)
        ).grid(row=3, column=1, sticky="ew", padx=10, pady=8)

        self._config_label(form, "Escala", 4)

        tk.Entry(
            form,
            textvariable=self.scale_var,
            bg="#E2E8F0",
            fg="#020617",
            relief="flat",
            font=("Segoe UI", 12)
        ).grid(row=4, column=1, sticky="ew", padx=10, pady=8)

        form.columnconfigure(1, weight=1)

        tk.Label(
            frame,
            text=(
                "ID vacio = acepta cualquier modulo | ID 0 = broadcast\n"
                "Registro vacio = toma el primer registro escrito del frame\n"
                "Escala 10 = velocidad x10 | Escala 1 = valor directo"
            ),
            bg="#0F172A",
            fg="#94A3B8",
            font=("Segoe UI", 10, "bold"),
            justify="left"
        ).pack(anchor="w", pady=(14, 12))

        debug = tk.LabelFrame(
            frame,
            text="Ultimo paquete valido detectado",
            bg="#0F172A",
            fg="#38BDF8",
            font=("Segoe UI", 10, "bold")
        )
        debug.pack(fill="x", pady=(4, 10))

        tk.Label(
            debug,
            textvariable=self.last_detail_var,
            bg="#0F172A",
            fg="#E2E8F0",
            font=("Segoe UI", 10, "bold"),
            justify="left",
            wraplength=640
        ).pack(anchor="w", padx=12, pady=(10, 4))

        tk.Label(
            debug,
            textvariable=self.last_frame_var,
            bg="#0F172A",
            fg="#94A3B8",
            font=("Consolas", 9),
            justify="left",
            wraplength=640
        ).pack(anchor="w", padx=12, pady=(0, 10))

        tk.Label(
            frame,
            text="Atajos: 5 clicks arriba a la izquierda | CTRL + SHIFT + C | CTRL + ALT + C",
            bg="#0F172A",
            fg="#64748B",
            font=("Segoe UI", 9, "bold")
        ).pack(anchor="w", pady=(0, 8))

        buttons = tk.Frame(frame, bg="#0F172A")
        buttons.pack(fill="x", pady=(12, 0))

        tk.Button(
            buttons,
            text="GUARDAR Y ARRANCAR",
            command=lambda: self.save_config_and_restart(win),
            bg="#14B8A6",
            fg="#020617",
            activebackground="#2DD4BF",
            activeforeground="#020617",
            relief="flat",
            font=("Segoe UI", 12, "bold"),
            height=2
        ).pack(fill="x", pady=(0, 10))

        tk.Button(
            buttons,
            text="CANCELAR",
            command=on_close,
            bg="#334155",
            fg="#FFFFFF",
            activebackground="#475569",
            activeforeground="#FFFFFF",
            relief="flat",
            font=("Segoe UI", 12, "bold"),
            height=2
        ).pack(fill="x")

    def _config_label(self, parent, text, row):
        tk.Label(
            parent,
            text=text,
            bg="#0F172A",
            fg="#E2E8F0",
            font=("Segoe UI", 11, "bold")
        ).grid(row=row, column=0, sticky="w", pady=8)

    def refresh_config_ports(self, combo):
        ports = [p.device for p in list_ports.comports()]
        combo["values"] = ports

        current = self.port_var.get().strip()

        if current in ports:
            self.port_var.set(current)
        elif ports:
            self.port_var.set(ports[0])
        else:
            self.port_var.set("")

    def save_config_and_restart(self, win):
        try:
            port = self.port_var.get().strip()
            baud = int(self.baud_var.get())
            scale = float(self.scale_var.get().replace(",", "."))

            if not port:
                raise ValueError("Selecciona un puerto COM")

            if scale == 0:
                raise ValueError("La escala no puede ser cero")

            slave_filter = parse_optional_int(self.slave_var.get())
            register_filter = parse_optional_int(self.reg_var.get())

            if slave_filter is not None and not (0 <= slave_filter <= 247):
                raise ValueError("El ID debe estar entre 0 y 247")

            if register_filter is not None and not (0 <= register_filter <= 65535):
                raise ValueError("El registro debe estar entre 0 y 65535")

            self.port_var.set(port)
            self.baud_var.set(str(baud))
            self.scale_var.set(str(scale))

            if slave_filter is None:
                self.slave_var.set("")
            else:
                self.slave_var.set(str(slave_filter))

            if register_filter is None:
                self.reg_var.set("")
            else:
                self.reg_var.set(str(register_filter))

            self.save_config()

        except Exception as exc:
            messagebox.showerror("Error", f"Configuracion invalida:\n{exc}")
            return

        self.config_window_open = False
        win.destroy()
        self.auto_start()

    def update_clock(self):
        now = datetime.now()

        dias = [
            "Lunes", "Martes", "Miercoles", "Jueves",
            "Viernes", "Sabado", "Domingo"
        ]

        meses = [
            "enero", "febrero", "marzo", "abril", "mayo", "junio",
            "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"
        ]

        self.time_var.set(now.strftime("%H:%M"))
        self.date_var.set(f"{dias[now.weekday()]} {now.day} de {meses[now.month - 1]}")

        self.after(1000, self.update_clock)

    def update_watchdog(self):
        if self.running and self.last_valid_frame_time > 0:
            seconds_without_data = time.time() - self.last_valid_frame_time

            if seconds_without_data > 6:
                self.status_var.set("SIN DATOS")

        self.after(1000, self.update_watchdog)

    def auto_start(self):
        if self.running or self.config_window_open:
            return

        ports = [p.device for p in list_ports.comports()]

        if not self.port_var.get().strip():
            if ports:
                self.port_var.set(ports[0])
            else:
                self.status_var.set("SIN PUERTO")
                self.after(3000, self.auto_start)
                return

        self.start_reading(show_errors=False)

    def start_reading(self, show_errors=True):
        if self.running:
            return

        port = self.port_var.get().strip()

        if not port:
            self.status_var.set("SIN PUERTO")
            return

        try:
            baud = int(self.baud_var.get())
            scale = float(self.scale_var.get().replace(",", "."))

            if scale == 0:
                raise ValueError("La escala no puede ser cero")

            slave_filter = parse_optional_int(self.slave_var.get())
            register_filter = parse_optional_int(self.reg_var.get())

            if slave_filter is not None and not (0 <= slave_filter <= 247):
                raise ValueError("El ID debe estar entre 0 y 247")

            if register_filter is not None and not (0 <= register_filter <= 65535):
                raise ValueError("El registro debe estar entre 0 y 65535")

        except Exception as exc:
            self.status_var.set("CONFIG ERROR")

            if show_errors:
                messagebox.showerror("Error", f"Parametros invalidos:\n{exc}")

            return

        try:
            self.ser = serial.Serial(
                port=port,
                baudrate=baud,
                bytesize=8,
                parity="N",
                stopbits=1,
                timeout=0.05,
                xonxoff=False,
                rtscts=False,
                dsrdtr=False
            )

            # Baja lineas de control. En algunos conversores baratos RTS/DTR pueden habilitar transmision.
            try:
                self.ser.setRTS(False)
                self.ser.setDTR(False)
            except Exception:
                pass

            try:
                self.ser.reset_input_buffer()
            except Exception:
                pass

        except Exception as exc:
            self.status_var.set("SIN CONEXION")

            if show_errors:
                messagebox.showerror("Error", f"No pude abrir {port}:\n{exc}")
            else:
                self.after(3000, self.auto_start)

            return

        self.rx_buffer.clear()
        self.running = True
        self.last_valid_frame_time = 0.0
        self.status_var.set("ESCUCHANDO")

        self.thread = threading.Thread(
            target=self._read_loop,
            args=(slave_filter, register_filter, scale),
            daemon=True
        )
        self.thread.start()

    def stop_reading(self):
        self.running = False

        if self.ser:
            try:
                self.ser.close()
            except Exception:
                pass

        self.ser = None
        self.status_var.set("DETENIDO")

    def _read_loop(self, slave_filter, register_filter, scale):
        while self.running:
            try:
                data = self.ser.read(256)

                if data:
                    self.rx_buffer.extend(data)
                    self._parse_buffer(slave_filter, register_filter, scale)

                time.sleep(0.005)

            except Exception:
                self._serial_error()
                return

    def _serial_error(self):
        self.running = False

        try:
            if self.ser:
                self.ser.close()
        except Exception:
            pass

        self.ser = None
        self._set_status("SIN CONEXION")
        self.after(3000, self.auto_start)

    def _parse_buffer(self, slave_filter, register_filter, scale):
        while len(self.rx_buffer) >= 8:
            function = self.rx_buffer[1]

            # FC06 - Write Single Register
            # Request y response tienen la misma forma, ambos sirven para mostrar el mismo valor.
            if function == 0x06:
                candidate_len = 8

                if len(self.rx_buffer) < candidate_len:
                    return

                candidate = bytes(self.rx_buffer[:candidate_len])

                if valid_crc(candidate):
                    del self.rx_buffer[:candidate_len]
                    self._handle_fc06(candidate, slave_filter, register_filter, scale)
                    continue

            # FC16 - Write Multiple Registers
            elif function == 0x10:
                # Primero descartamos response FC16: ID 10 START QTY CRC, sin datos de valor.
                if len(self.rx_buffer) >= 8:
                    response_candidate = bytes(self.rx_buffer[:8])

                    if valid_crc(response_candidate):
                        del self.rx_buffer[:8]
                        self._set_last_frame(response_candidate, "FC16 response sin datos")
                        continue

                # Request FC16: ID 10 START QTY BYTECOUNT DATA CRC
                if len(self.rx_buffer) < 9:
                    return

                byte_count = self.rx_buffer[6]
                candidate_len = 9 + byte_count

                if candidate_len < 11:
                    del self.rx_buffer[0]
                    continue

                if len(self.rx_buffer) < candidate_len:
                    return

                candidate = bytes(self.rx_buffer[:candidate_len])

                if valid_crc(candidate):
                    del self.rx_buffer[:candidate_len]
                    self._handle_fc16(candidate, slave_filter, register_filter, scale)
                    continue

            # Si no encontro frame valido, descarta un byte y sigue buscando.
            del self.rx_buffer[0]

            if len(self.rx_buffer) > 1024:
                self.rx_buffer.clear()
                self._set_status("RUIDO")
                return

    def _handle_fc06(self, frame, slave_filter, register_filter, scale):
        slave_id = frame[0]
        register = (frame[2] << 8) | frame[3]
        value = (frame[4] << 8) | frame[5]
        value_signed = to_signed_16(value)

        self.last_valid_frame_time = time.time()
        self._set_last_frame(frame, f"ID {slave_id} | FC06 | Registro {register} | Valor {value_signed}")

        if slave_filter is not None and slave_id != slave_filter:
            return

        if register_filter is not None and register != register_filter:
            return

        speed = value_signed / scale
        self._set_speed(speed)

    def _handle_fc16(self, frame, slave_filter, register_filter, scale):
        slave_id = frame[0]
        start_register = (frame[2] << 8) | frame[3]
        quantity = (frame[4] << 8) | frame[5]
        byte_count = frame[6]
        data = frame[7:7 + byte_count]

        self.last_valid_frame_time = time.time()
        self._set_last_frame(
            frame,
            f"ID {slave_id} | FC16 | Registros {start_register} a {start_register + quantity - 1}"
        )

        if slave_filter is not None and slave_id != slave_filter:
            return

        if quantity <= 0:
            return

        if byte_count != quantity * 2:
            return

        if register_filter is None:
            wanted_register = start_register
        else:
            wanted_register = register_filter

        if not (start_register <= wanted_register < start_register + quantity):
            return

        index = wanted_register - start_register
        pos = index * 2

        value = (data[pos] << 8) | data[pos + 1]
        value_signed = to_signed_16(value)

        speed = value_signed / scale
        self._set_speed(speed)

    def _set_speed(self, speed):
        self.after(0, lambda: self.speed_var.set(f"{speed:.1f}"))
        self.after(0, lambda: self.status_var.set(""))

    def _set_status(self, text):
        self.after(0, lambda: self.status_var.set(text))

    def _set_last_frame(self, frame, detail):
        hex_text = " ".join(f"{byte:02X}" for byte in frame)
        self.after(0, lambda: self.last_frame_var.set(hex_text))
        self.after(0, lambda: self.last_detail_var.set(detail))

    def exit_fullscreen(self, event=None):
        self.fullscreen = False
        self.attributes("-fullscreen", False)
        self.geometry("1200x750")

    def toggle_fullscreen(self, event=None):
        self.fullscreen = not self.fullscreen
        self.attributes("-fullscreen", self.fullscreen)

        if not self.fullscreen:
            self.geometry("1200x750")

    def destroy(self):
        self.stop_reading()
        super().destroy()


if __name__ == "__main__":
    app = VelocidadSnifferApp()
    app.mainloop()
