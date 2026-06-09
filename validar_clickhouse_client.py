"""
Script: validar_clickhouse_client.py
Descripción: Validación de conectividad a ClickHouse mediante el cliente nativo clickhouse-connect.
Autor: Sebastian Rios Sabogal - sebaxtianrioss@gmail.com
Fecha Creación: 2024-05-21
Última Actualización: 2024-05-21
Versión: 1.0.0
Ejecución: python validar_clickhouse_client.py
"""

import os

import clickhouse_connect
from dotenv import load_dotenv

# Cargar variables desde el archivo .env
load_dotenv()

try:
    print("🔗 Inicializando cliente ClickHouse vía HTTPS...")
    client = clickhouse_connect.get_client(
        host=os.getenv("CLICKHOUSE_HOST"),
        port=int(os.getenv("CLICKHOUSE_PORT", 443)),
        username=os.getenv("CLICKHOUSE_USER"),
        password=os.getenv("CLICKHOUSE_PASSWORD"),
        secure=os.getenv("CLICKHOUSE_SECURE", "True").lower() == "true",
        database=os.getenv("CLICKHOUSE_DATABASE"),
    )

    print("✅ Cliente conectado. Ejecutando introspección...")

    # Validar lectura de tablas disponibles
    result = client.query("SHOW TABLES")

    print("\n📋 Tablas disponibles en 'tangara_plata':")
    for row in result.result_rows:
        print(f"  • {row[0]}")

except Exception as e:
    print(f"🚨 Error en la validación: {e}")
