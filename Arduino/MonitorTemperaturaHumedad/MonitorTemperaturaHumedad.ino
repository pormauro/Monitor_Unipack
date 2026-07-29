/*
  Monitor de temperatura y humedad para Syncro Sniffer.

  Sensor: modulo DHT11 azul de 3 pines
    DHT11 S / DATA -> Arduino Uno D2
    DHT11 + / VCC  -> Arduino Uno 5V
    DHT11 - / GND  -> Arduino Uno GND

  No requiere instalar bibliotecas. Envia cada 2 segundos:
    TEMP:23.0,HUM:55.0
*/

const byte DHT_PIN = 2;

bool readDht11(byte &temperature, byte &humidity) {
  byte data[5] = {0, 0, 0, 0, 0};

  pinMode(DHT_PIN, OUTPUT);
  digitalWrite(DHT_PIN, LOW);
  delay(20);
  digitalWrite(DHT_PIN, HIGH);
  delayMicroseconds(30);
  pinMode(DHT_PIN, INPUT_PULLUP);

  noInterrupts();
  if (pulseIn(DHT_PIN, LOW, 100) == 0 || pulseIn(DHT_PIN, HIGH, 100) == 0) {
    interrupts();
    return false;
  }

  for (byte bit = 0; bit < 40; bit++) {
    if (pulseIn(DHT_PIN, LOW, 100) == 0) {
      interrupts();
      return false;
    }
    unsigned long highTime = pulseIn(DHT_PIN, HIGH, 100);
    if (highTime == 0) {
      interrupts();
      return false;
    }
    data[bit / 8] <<= 1;
    if (highTime > 40) {
      data[bit / 8] |= 1;
    }
  }
  interrupts();

  if (byte(data[0] + data[1] + data[2] + data[3]) != data[4]) {
    return false;
  }

  humidity = data[0];
  temperature = data[2];
  return true;
}

void setup() {
  Serial.begin(9600);
  pinMode(DHT_PIN, INPUT_PULLUP);
  delay(2000);
}

void loop() {
  byte temperature;
  byte humidity;

  if (readDht11(temperature, humidity)) {
    Serial.print("TEMP:");
    Serial.print(temperature);
    Serial.print(".0,HUM:");
    Serial.print(humidity);
    Serial.println(".0");
  }

  delay(2000);
}
