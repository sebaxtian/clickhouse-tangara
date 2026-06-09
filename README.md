# ClickHouse Tangara - Validación de Conectividad

Este repositorio centraliza las herramientas de diagnóstico necesarias para garantizar una comunicación segura y eficiente con la instancia de ClickHouse del ecosistema **Tangara**, un proyecto enfocado en la **red de sensores de calidad del aire en Cali**.

El sistema gestiona más de **62 millones de registros** de series de tiempo de alta frecuencia, migrados desde InfluxDB. El objetivo principal de estas herramientas es facilitar a ingenieros y analistas de datos la validación de sus credenciales y rutas de red, asegurando que el flujo de datos bajo la **arquitectura Medallón** (Bronze, Silver, Gold) sea accesible a través de la capa de seguridad de Cloudflare.

### Características principales:
- **Validación Dual:** Pruebas vía interfaz HTTP (REST) y cliente nativo de alto rendimiento.
- **Seguridad:** Implementación de TLS/SSL obligatoria para entornos productivos.
- **Configuración Aislada:** Gestión de secretos mediante variables de entorno.

## Contexto del Ecosistema Tangara

El proyecto Tangara se centra en la recolección y análisis de datos de sensores de calidad del aire en Cali. La infraestructura de datos está diseñada para manejar volúmenes masivos de telemetría, garantizando la trazabilidad, integridad científica y un rendimiento excepcional en consultas complejas.

## Arquitectura de Datos

El ecosistema **Tangara** utiliza un pipeline automatizado para el procesamiento de series de tiempo de alta frecuencia:

```mermaid
graph TD
    subgraph "Origen de Datos (Cali)"
        A[Red de Sensores] --> B[(InfluxDB)]
    end

    subgraph "Capa de Ingesta (Transporte)"
        B --> C{Túnel SSH Seguro}
        C --> D[Script Bash ETL]
        D --> |CSV + Transformación| E
    end

    subgraph "ClickHouse - Pipeline Medallón"
        E[(Capa Bronze)] -- "Materialized View (mv_bronce_a_plata)" --> F
        F[(Capa Silver)] -- "Agregaciones de Negocio" --> G
        G[(Capa Gold)]
    end

    subgraph "Seguridad y Acceso"
        F & G --> H[Cloudflare WAF / SSL]
        H --> I[Analistas de Datos]
    end

    style E fill:#cd7f32,stroke:#333,color:#fff
    style F fill:#c0c0c0,stroke:#333,color:#000
    style G fill:#ffd700,stroke:#333,color:#000
```

### Capas del Modelo

*   **Bronze (Raw):** Datos en su estado original, capturados directamente de las fuentes.
*   **Silver (Cleansed/Enriched):** Datos validados, normalizados y deduplicados mediante `ReplacingMergeTree`. Aquí reside la base de datos `tangara_plata`, el foco de estas validaciones.
*   **Gold (Curated):** Datos agregados y listos para consumo de negocio y BI.

Para más información en detalle sobre el pipeline, esquemas SQL y decisiones de ingeniería, consulte el archivo [ARCHITECTURE.md](ARCHITECTURE.md)

## Requisitos

Para ejecutar estos scripts, necesitas Python 3.x instalado. Se recomienda el uso de un entorno virtual para gestionar las dependencias de forma aislada:

1. **Crear el entorno virtual (`.venv`):**
   ```bash
   python3 -m venv .venv
   ```

2. **Activar el entorno virtual:**
   - En **Linux/macOS**:
     ```bash
     source .venv/bin/activate
     ```
   - En **Windows**:
     ```bash
     .venv\Scripts\activate
     ```

3. **Instalar las librerías necesarias:**
   ```bash
   pip install -r requirements.txt
   ```

## Contenido del Proyecto

El repositorio está estructurado para facilitar tanto la validación técnica como el entendimiento conceptual del ecosistema:

### Herramientas de Diagnóstico
- **`validar_clickhouse_http.py`**: Prueba rápida de conectividad usando la API REST (puerto 443).
- **`validar_clickhouse_client.py`**: Validación de introspección de esquemas usando el driver nativo.

### Configuración y Documentación
- **[ARCHITECTURE.md](ARCHITECTURE.md)**: Guía detallada sobre el pipeline de datos, esquemas SQL y decisiones de diseño.
- **`requirements.txt`**: Lista de dependencias necesarias para el entorno Python.
- **`example.env`**: Plantilla con las variables de entorno requeridas para la conexión.
- **`.gitignore`**: Archivo de exclusión para proteger credenciales (`.env`) y archivos del entorno virtual (`.venv`).

## Configuración

El proyecto utiliza variables de entorno para gestionar las credenciales de forma segura.

1. Copia el archivo de ejemplo para crear tu configuración local:
   ```bash
   cp example.env .env
   ```
2. Edita el archivo `.env` configurando las siguientes variables:
   - `CLICKHOUSE_HOST`: Host del servidor (ej. `clickhouse.sebaxtian.dev`).
   - `CLICKHOUSE_PORT`: Puerto de conexión (usualmente `443`).
   - `CLICKHOUSE_USER`: Tu nombre de usuario analista.
   - `CLICKHOUSE_PASSWORD`: Tu contraseña.
   - `CLICKHOUSE_DATABASE`: Base de datos por defecto (ej. `tangara_plata`).
   - `CLICKHOUSE_SECURE`: `True` para habilitar la conexión segura TLS/SSL.

## Ejecución

Para validar la conexión vía HTTP:
```bash
python validar_clickhouse_http.py
```

Para validar la conexión vía cliente nativo:
```bash
python validar_clickhouse_client.py
```

## Licencia

Este proyecto está bajo la Licencia **MIT**. Consulte el archivo [LICENSE](LICENSE) para más detalles.
