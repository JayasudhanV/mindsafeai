/*
 * =====================================================================
 * SAMADHANX ESP32 – GPS + HC-SR04 → FastAPI HTTP
 * =====================================================================
 *
 * WHAT CHANGED FROM THE ORIGINAL UDP VERSION:
 *   - Sends GPS fix via HTTP POST to /sensor/location/update
 *   - Sends HC-SR04 distance via HTTP POST to /sensor/distance/update
 *   - UDP V2V broadcast kept exactly as before (no removal)
 *   - All original logic (GPS priority, laptop fallback, flash
 *     persistence, serial LOCATION, V2V calc) is UNCHANGED.
 *
 * WIRING (unchanged from original):
 *   GPS RX → GPIO 16
 *   GPS TX → GPIO 17
 *   TRIG   → GPIO 26
 *   ECHO   → GPIO 27
 *
 * =====================================================================
 */

#include <WiFi.h>
#include <WiFiUdp.h>
#include <HTTPClient.h>
#include <TinyGPSPlus.h>
#include <HardwareSerial.h>
#include <Preferences.h>
#include <math.h>

// =====================================================
// WIFI CONFIGURATION
// =====================================================

const char* WIFI_SSID     = "HACKATHON";
const char* WIFI_PASSWORD = "REC@#hack";

// FastAPI server IP (your laptop running main.py)
const char* SERVER_IP   = "172.16.102.218";
const int   SERVER_PORT = 8000;

// UDP V2V (kept from original)
const int UDP_PORT = 5000;


// =====================================================
// FASTAPI ENDPOINT URLS
// =====================================================

String urlLocationUpdate() {
    return String("http://") + SERVER_IP + ":" + SERVER_PORT
           + "/sensor/location/update";
}

String urlDistanceUpdate() {
    return String("http://") + SERVER_IP + ":" + SERVER_PORT
           + "/sensor/distance/update";
}


// =====================================================
// GPS CONFIGURATION
// =====================================================

TinyGPSPlus gps;
HardwareSerial GPS_SERIAL(2);

#define GPS_RX 16
#define GPS_TX 17


// =====================================================
// ULTRASONIC CONFIGURATION
// =====================================================

#define TRIG_PIN 26
#define ECHO_PIN 27


// =====================================================
// UDP (V2V – unchanged)
// =====================================================

WiFiUDP udp;


// =====================================================
// PERMANENT MEMORY
// =====================================================

Preferences preferences;


// =====================================================
// LOCATION VARIABLES (unchanged)
// =====================================================

double myLatitude  = 0.0;
double myLongitude = 0.0;

double laptopLatitude  = 0.0;
double laptopLongitude = 0.0;

double otherLatitude  = 0.0;
double otherLongitude = 0.0;


// =====================================================
// STATUS FLAGS (unchanged)
// =====================================================

bool laptopLocationAvailable  = false;
bool gpsLocationAvailable     = false;
bool currentLocationAvailable = false;
bool otherGPSAvailable        = false;
bool ultrasonicAvailable      = false;


// =====================================================
// ULTRASONIC
// =====================================================

float objectDistance = 0.0;


// =====================================================
// TIMERS
// =====================================================

unsigned long lastSend        = 0;
unsigned long lastDistance    = 0;
unsigned long lastUltrasonic  = 0;
unsigned long lastHttpSend    = 0;   // NEW: HTTP to FastAPI


// =====================================================
// HAVERSINE DISTANCE (unchanged)
// =====================================================

double calculateDistance(
    double lat1, double lon1,
    double lat2, double lon2
) {
    const double EARTH_RADIUS = 6371000.0;
    double dLat = radians(lat2 - lat1);
    double dLon = radians(lon2 - lon1);
    double a =
        sin(dLat / 2) * sin(dLat / 2) +
        cos(radians(lat1)) * cos(radians(lat2)) *
        sin(dLon / 2) * sin(dLon / 2);
    double c = 2 * atan2(sqrt(a), sqrt(1 - a));
    return EARTH_RADIUS * c;
}


// =====================================================
// SAVE / LOAD LAPTOP LOCATION (unchanged)
// =====================================================

void saveLaptopLocation() {
    preferences.begin("location", false);
    preferences.putDouble("latitude",  laptopLatitude);
    preferences.putDouble("longitude", laptopLongitude);
    preferences.end();
}

void loadLaptopLocation() {
    preferences.begin("location", true);
    bool exists =
        preferences.isKey("latitude") &&
        preferences.isKey("longitude");
    if (exists) {
        laptopLatitude  = preferences.getDouble("latitude",  0.0);
        laptopLongitude = preferences.getDouble("longitude", 0.0);
        if (laptopLatitude != 0.0 && laptopLongitude != 0.0) {
            laptopLocationAvailable = true;
            Serial.println("Previous location loaded.");
        }
    }
    preferences.end();
}


// =====================================================
// UPDATE CURRENT LOCATION (unchanged)
// =====================================================

void updateCurrentLocation() {
    if (gps.location.isValid()) {
        myLatitude  = gps.location.lat();
        myLongitude = gps.location.lng();
        gpsLocationAvailable    = true;
        currentLocationAvailable = true;
        return;
    }
    if (laptopLocationAvailable) {
        myLatitude  = laptopLatitude;
        myLongitude = laptopLongitude;
        gpsLocationAvailable    = false;
        currentLocationAvailable = true;
        return;
    }
    currentLocationAvailable = false;
}


// =====================================================
// ULTRASONIC DISTANCE (unchanged)
// =====================================================

float readUltrasonicDistance() {
    digitalWrite(TRIG_PIN, LOW);
    delayMicroseconds(2);
    digitalWrite(TRIG_PIN, HIGH);
    delayMicroseconds(10);
    digitalWrite(TRIG_PIN, LOW);

    long duration = pulseIn(ECHO_PIN, HIGH, 30000);
    if (duration == 0) { ultrasonicAvailable = false; return 0.0; }

    float distance = duration * 0.0343 / 2.0;
    if (distance < 2 || distance > 400) {
        ultrasonicAvailable = false;
        return 0.0;
    }
    ultrasonicAvailable = true;
    return distance;
}

void displayUltrasonic() {
    Serial.println();
    Serial.println("----- OBJECT DISTANCE -----");
    if (ultrasonicAvailable) {
        Serial.print("Distance: ");
        Serial.print(objectDistance, 2);
        Serial.println(" cm");
    } else {
        Serial.println("No object detected");
    }
    Serial.println("---------------------------");
}


// =====================================================
// SEND V2V UDP DATA (unchanged)
// =====================================================

void sendGPSData() {
    updateCurrentLocation();
    if (!currentLocationAvailable) {
        Serial.println("Location not available.");
        return;
    }
    String message = "ESP32,";
    message += String(myLatitude,  6) + ",";
    message += String(myLongitude, 6);
    message += (gps.location.isValid() && gps.speed.isValid())
               ? ("," + String(gps.speed.kmph(), 2))
               : ",0";
    message += ",";
    message += ultrasonicAvailable ? String(objectDistance, 2) : "0";

    udp.beginPacket(SERVER_IP, UDP_PORT);
    udp.print(message);
    udp.endPacket();

    Serial.println("\n----- V2V SEND -----");
    Serial.println(message);
    Serial.println(gpsLocationAvailable
                   ? "Location source: NEO-6M GPS"
                   : "Location source: Windows");
    Serial.println("--------------------");
}


// =====================================================
// NEW: POST GPS LOCATION TO FASTAPI
// =====================================================

void postLocationToFastAPI() {
    if (WiFi.status() != WL_CONNECTED) return;

    updateCurrentLocation();

    HTTPClient http;
    http.begin(urlLocationUpdate());
    http.addHeader("Content-Type", "application/json");

    String body;

    if (gpsLocationAvailable && gps.location.isValid()) {
        // Real GPS fix available
        float altitude = gps.altitude.isValid() ? gps.altitude.meters() : 0.0;
        float speed    = gps.speed.isValid()    ? gps.speed.kmph()      : 0.0;

        body  = "{";
        body += "\"latitude\":"  + String(myLatitude,  6) + ",";
        body += "\"longitude\":" + String(myLongitude, 6) + ",";
        body += "\"altitude\":"  + String(altitude, 2)    + ",";
        body += "\"speed\":"     + String(speed, 2)       + ",";
        body += "\"gps_fix\":true";
        body += "}";
    } else if (laptopLocationAvailable) {
        // Fallback: laptop coordinates (no real GPS fix)
        body  = "{";
        body += "\"latitude\":"  + String(laptopLatitude,  6) + ",";
        body += "\"longitude\":" + String(laptopLongitude, 6) + ",";
        body += "\"altitude\":null,";
        body += "\"speed\":null,";
        body += "\"gps_fix\":false";
        body += "}";
    } else {
        // No location at all
        body = "{\"latitude\":null,\"longitude\":null,"
               "\"altitude\":null,\"speed\":null,\"gps_fix\":false}";
    }

    int code = http.POST(body);

    Serial.println("\n----- HTTP POST /sensor/location/update -----");
    Serial.print("Body: "); Serial.println(body);
    Serial.print("HTTP code: "); Serial.println(code);
    if (code > 0) {
        Serial.println(http.getString());
    }
    Serial.println("---------------------------------------------");

    http.end();
}


// =====================================================
// NEW: POST DISTANCE TO FASTAPI
// =====================================================

void postDistanceToFastAPI() {
    if (WiFi.status() != WL_CONNECTED) return;
    if (!ultrasonicAvailable) return;

    HTTPClient http;
    http.begin(urlDistanceUpdate());
    http.addHeader("Content-Type", "application/json");

    String body = "{\"distance_cm\":" + String(objectDistance, 2) + "}";

    int code = http.POST(body);

    Serial.println("\n----- HTTP POST /sensor/distance/update -----");
    Serial.print("Body: "); Serial.println(body);
    Serial.print("HTTP code: "); Serial.println(code);
    if (code > 0) {
        Serial.println(http.getString());
    }
    Serial.println("---------------------------------------------");

    http.end();
}


// =====================================================
// RECEIVE V2V UDP DATA (unchanged)
// =====================================================

void receiveLaptopData() {
    int packetSize = udp.parsePacket();
    if (packetSize <= 0) return;

    char buffer[256];
    int len = udp.read(buffer, sizeof(buffer) - 1);
    if (len <= 0) return;
    buffer[len] = '\0';

    String message = String(buffer);
    Serial.println("\n----- V2V RECEIVE -----");
    Serial.println(message);

    if (message.startsWith("LAPTOP")) {
        int fc = message.indexOf(',');
        int sc = message.indexOf(',', fc + 1);
        int tc = message.indexOf(',', sc + 1);
        if (fc > 0 && sc > fc) {
            String latStr = message.substring(fc + 1, sc);
            String lonStr = (tc > sc)
                            ? message.substring(sc + 1, tc)
                            : message.substring(sc + 1);
            otherLatitude  = latStr.toDouble();
            otherLongitude = lonStr.toDouble();
            if (otherLatitude != 0.0 && otherLongitude != 0.0) {
                otherGPSAvailable = true;
                Serial.print("Other Lat: "); Serial.println(otherLatitude, 6);
                Serial.print("Other Lon: "); Serial.println(otherLongitude, 6);
            }
        }
    }
}


// =====================================================
// RECEIVE LOCATION FROM PYTHON SERIAL (unchanged)
// =====================================================

void receiveUSBLocation() {
    if (!Serial.available()) return;
    String message = Serial.readStringUntil('\n');
    message.trim();

    if (message.startsWith("LOCATION,")) {
        int fc = message.indexOf(',');
        int sc = message.indexOf(',', fc + 1);
        if (fc > 0 && sc > fc) {
            laptopLatitude  = message.substring(fc + 1, sc).toDouble();
            laptopLongitude = message.substring(sc + 1).toDouble();
            if (laptopLatitude != 0.0 && laptopLongitude != 0.0) {
                laptopLocationAvailable = true;
                saveLaptopLocation();
                updateCurrentLocation();
                Serial.println("\n----- LOCATION RECEIVED -----");
                Serial.print("Latitude: ");  Serial.println(laptopLatitude,  6);
                Serial.print("Longitude: "); Serial.println(laptopLongitude, 6);
                Serial.println("Location saved.");
                Serial.println("-----------------------------");
            }
        }
    }
}


// =====================================================
// CALCULATE V2V DISTANCE (unchanged)
// =====================================================

void calculateAndDisplayDistance() {
    if (!currentLocationAvailable || !otherGPSAvailable) return;

    double distance = calculateDistance(
        myLatitude, myLongitude,
        otherLatitude, otherLongitude
    );

    Serial.println("\n========== V2V STATUS ==========");
    Serial.print("My Lat: ");    Serial.println(myLatitude,    6);
    Serial.print("My Lon: ");    Serial.println(myLongitude,   6);
    Serial.print("Other Lat: "); Serial.println(otherLatitude, 6);
    Serial.print("Other Lon: "); Serial.println(otherLongitude,6);
    Serial.print("Distance: ");
    if (distance >= 1000) {
        Serial.print(distance / 1000.0, 2);
        Serial.println(" km");
    } else {
        Serial.print(distance, 2);
        Serial.println(" meters");
    }
    Serial.println("================================");
}


// =====================================================
// SETUP
// =====================================================

void setup() {
    Serial.begin(115200);

    GPS_SERIAL.begin(9600, SERIAL_8N1, GPS_RX, GPS_TX);

    pinMode(TRIG_PIN, OUTPUT);
    pinMode(ECHO_PIN, INPUT);
    digitalWrite(TRIG_PIN, LOW);

    delay(1000);

    Serial.println("\n==============================================");
    Serial.println("      SAMADHANX INTEGRATED SYSTEM");
    Serial.println("==============================================");

    loadLaptopLocation();

    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    Serial.print("Connecting to Wi-Fi");
    int attempts = 0;
    while (WiFi.status() != WL_CONNECTED && attempts < 30) {
        delay(500); Serial.print("."); attempts++;
    }
    Serial.println();

    if (WiFi.status() == WL_CONNECTED) {
        Serial.println("Wi-Fi connected");
        Serial.print("ESP32 IP: "); Serial.println(WiFi.localIP());
        udp.begin(UDP_PORT);
        Serial.println("V2V + HTTP communication started");
        Serial.print("FastAPI server: http://");
        Serial.print(SERVER_IP); Serial.print(":"); Serial.println(SERVER_PORT);
    } else {
        Serial.println("Wi-Fi connection failed");
    }

    updateCurrentLocation();
}


// =====================================================
// LOOP
// =====================================================

void loop() {
    // Read GPS
    while (GPS_SERIAL.available()) {
        gps.encode(GPS_SERIAL.read());
    }

    // Receive laptop serial location
    receiveUSBLocation();

    // Ultrasonic every 500 ms
    if (millis() - lastUltrasonic >= 500) {
        lastUltrasonic = millis();
        objectDistance = readUltrasonicDistance();
        displayUltrasonic();
    }

    // V2V UDP every 1 s (original behaviour)
    if (millis() - lastSend >= 1000) {
        lastSend = millis();
        sendGPSData();
    }

    // HTTP POST to FastAPI every 2 s
    if (millis() - lastHttpSend >= 2000) {
        lastHttpSend = millis();
        postLocationToFastAPI();
        postDistanceToFastAPI();
    }

    // Receive V2V UDP
    receiveLaptopData();

    // V2V distance display every 1 s
    if (millis() - lastDistance >= 1000) {
        lastDistance = millis();
        calculateAndDisplayDistance();
    }

    delay(20);
}
