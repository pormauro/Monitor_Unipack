SYNCRO SNIFFER WAVESHARE - VERSION FINAL

QUE HACE
Lee en modo pasivo la comunicacion Modbus RTU que ya existe entre el PLC y el modulo Waveshare.
No pregunta como master.
No escribe.
No manda ningun comando.
Solo escucha los bytes que pasan por el bus RS-485 y aprovecha los paquetes FC06 / FC16 para mostrar la velocidad.

CONEXION FISICA
Conectar el conversor USB-RS485 de la PC en paralelo al bus existente:

PLC RS485 A/+  -------- Waveshare A/+  -------- Conversor A/+
PLC RS485 B/-  -------- Waveshare B/-  -------- Conversor B/-
GND recomendado ------- GND conversor

IMPORTANTE
- No reemplaza al PLC ni al Waveshare.
- Se conecta en paralelo.
- El programa no transmite, pero el conversor igual esta electricamente conectado al bus.
- Si el conversor es muy malo o queda transmitiendo por hardware, puede ensuciar el bus.
- Preferible usar conversor USB-RS485 automatico de buena calidad.
- No conectes terminacion extra si el bus ya esta terminado.

ARCHIVOS
- SyncroSnifferWaveshare.py
- instalar_y_ejecutar.bat
- ejecutar.bat
- compilar_exe.bat
- instalar_inicio_windows.bat
- quitar_inicio_windows.bat
- reset_config.bat
- requirements.txt
- README.txt

USO RAPIDO
1) Descomprimir carpeta.
2) Ejecutar instalar_y_ejecutar.bat.
3) Abrir configuracion:
   - 5 clicks rapidos arriba a la izquierda
   - CTRL + SHIFT + C
   - CTRL + ALT + C
4) Configurar:
   - Puerto COM: el conversor USB-RS485 conectado en paralelo.
   - Baudios: igual que PLC/Waveshare.
   - ID Waveshare / destino:
       vacio = acepta cualquier ID
       0 = broadcast
       1,2,3... = filtra ese ID
   - Registro a tomar:
       vacio = toma el primer registro escrito del paquete
       numero = toma solo ese registro
   - Escala:
       10 = si el PLC manda velocidad x10
       1 = si el PLC manda valor directo
5) Guardar y arrancar.

REGISTRO
Usar el numero real que manda el PLC.
Ejemplo:
- Si en el PLC usas WR3A K1 K220 ..., poner 220.
- Si en el PLC usas WR3A K1 K0 ... para el Waveshare AO1, poner 0.
- Si no sabes, dejalo vacio y mira en la configuracion el "Ultimo paquete valido detectado".

PANTALLA
La pantalla principal queda limpia para altura:
- logo o texto SYNCRO
- hora
- fecha
- velocidad grande

LOGO
Poner logo.png al lado del programa.
Si no existe, muestra SYNCRO.

TECLAS
- F11 alterna pantalla completa.
- ESC sale de pantalla completa.
- CTRL + SHIFT + C abre configuracion.
- CTRL + ALT + C abre configuracion.

COMPILAR EXE
Ejecutar compilar_exe.bat.
El EXE queda en:
dist\SyncroSnifferWaveshare.exe

ARRANCAR CON WINDOWS
Ejecutar instalar_inicio_windows.bat.
Para quitarlo, ejecutar quitar_inicio_windows.bat.

TEMPERATURA Y HUMEDAD (ARDUINO UNO + DHT11 AZUL)
El monitor tambien puede leer un segundo puerto USB independiente y mostrar temperatura y humedad en pantalla completa.

1) Abrir Arduino/MonitorTemperaturaHumedad/MonitorTemperaturaHumedad.ino con Arduino IDE.
2) Seleccionar placa "Arduino Uno" y el puerto de la placa, y pulsar Subir. No requiere bibliotecas externas.
3) Conectar el modulo DHT11 azul de 3 pines:
   - S / DATA a D2
   - + / VCC a 5V
   - - / GND a GND
4) Cerrar el monitor serie del Arduino IDE para dejar libre el puerto.
5) Abrir la configuracion de Syncro Sniffer y elegir ese puerto en "Puerto COM Arduino / DHT11".
6) Dejar "Baudios Arduino" en 9600, guardar y arrancar.

El puerto del Arduino debe ser diferente del puerto del conversor USB-RS485. El programa vuelve a intentar automaticamente si se desconecta el cable. Un DHT11 se actualiza aproximadamente cada 2 segundos.
