"""
Script: validar_clickhouse_http.py
Descripción: Validación de conectividad a ClickHouse mediante la interfaz HTTP (REST API).
Autor: Sebastian Rios Sabogal - sebaxtianrioss@gmail.com
Fecha Creación: 2024-05-21
Última Actualización: 2024-05-21
Versión: 1.0.0
Ejecución: python validar_clickhouse_http.py
"""

import os

import requests
from dotenv import load_dotenv

# Cargar variables desde el archivo .env
load_dotenv()

# Configuración del entorno Tangara
HOST = os.getenv("CLICKHOUSE_HOST")
PORT = os.getenv("CLICKHOUSE_PORT")
USER = os.getenv("CLICKHOUSE_USER")
PASSWORD = os.getenv("CLICKHOUSE_PASSWORD")
URL = f"https://{HOST}:{PORT}/"

# Consulta de metadatos para verificar acceso seguro
query = "SELECT version(), timezone(), current_database()"

headers = {"X-ClickHouse-User": USER, "X-ClickHouse-Key": PASSWORD}

try:
    print(f"🔗 Conectando a la API HTTP en {URL}...")
    response = requests.post(URL, data=query, headers=headers, timeout=10)

    if response.status_code == 200:
        print("✅ ¡Conexión exitosa a la API de ClickHouse!")
        print("📊 Resultado (Versión, Timezone, DB Actual):")
        print(response.text.strip())
    else:
        print(f"❌ Error del servidor (Código {response.status_code}):")
        print(response.text)

except requests.exceptions.RequestException as e:
    print(f"🚨 Error de red o bloqueo de Cloudflare: {e}")
except Exception as e:
    print(f"🚨 Ocurrió un error inesperado: {e}")
