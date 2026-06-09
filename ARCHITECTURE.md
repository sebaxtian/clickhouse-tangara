# Documentación de Arquitectura: Pipeline InfluxDB → ClickHouse

## 1. Resumen Ejecutivo

Este documento detalla la arquitectura de datos diseñada para la red de sensores de calidad del aire **Tangara** en Cali. El sistema implementa un flujo de migración y sincronización continua que traslada más de **62 millones de registros** desde una base de datos InfluxDB hacia un almacén analítico en **ClickHouse**.

La solución adopta una **Arquitectura Medallón** (Bronce, Plata, Oro), optimizada para el procesamiento de series de tiempo de alta frecuencia. Esta estructura garantiza:
- **Trazabilidad absoluta** de los datos.
- **Integridad científica** mediante procesos de calibración.
- **Rendimiento excepcional** en consultas complejas sobre volúmenes masivos.

## 2. Diagrama de Arquitectura y Flujo de Datos

```mermaid
graph LR
    subgraph "Origen"
        A[(InfluxDB)]
    end

    subgraph "Transporte y Landing"
        B{Túnel SSH}
        C[Bash Scripts]
    end

    subgraph "ClickHouse (Medallón)"
        D[(tangara_bronce)] 
        E{Materialized View}
        F[(tangara_plata)]
        G[(tangara_gold)]
    end

    A --> B
    B --> C
    C -->|CSV / Transformación| D
    D --> E
    E -->|Cleanse / Normalization| F
    F --> G
```

1.  **Ingesta Externa (Capa de Transporte):** Extracción vía Túnel SSH seguro desde InfluxDB.
2.  **Ingesta Interna (Capa de Aterrizaje):** Scripts en Bash extraen bloques CSV, transforman Timestamps a ISO8601 e insertan en la Capa Bronce.
3.  **Refinamiento:** Vistas Materializadas automatizan el movimiento hacia Plata y Oro.

## 3. Capas de Datos (Diseño Físico)

### 🥉 Capa Bronce (Raw Data / Landing Zone)

Funciona como un registro inmutable de la verdad. Mantiene la fidelidad del dato original usando tipos `String` para evitar pérdidas por errores de parseo inicial.

**Base de Datos:** `tangara_bronce`  
**Tabla:** `bronce_tangara_sensores`

```sql
CREATE TABLE tangara_bronce.bronce_tangara_sensores ( 
    -- Datos Crudos (Laxos para máxima compatibilidad) 
    time String COMMENT 'Timestamp original del sensor en formato String', 
    name String COMMENT 'Identificador único del dispositivo (MAC o ID)', 
    geo  String COMMENT 'Geohash o identificador de ubicación geográfica', 
    tmp  String COMMENT 'Temperatura reportada (valor crudo)', 
    hum  String COMMENT 'Humedad reportada (valor crudo)', 
    pm25 String COMMENT 'Material particulado PM2.5 (valor crudo)', 
    co2  String COMMENT 'Nivel de CO2 (valor crudo)', 
     
    -- Metadatos de Auditoría 
    _ingested_at DateTime64(3, 'UTC') DEFAULT now64() 
        COMMENT 'Fecha y hora técnica de entrada al sistema' 
) 
 
ENGINE = MergeTree() 
 
/* ESTRATEGIA DE OPTIMIZACIÓN: 
- PARTITION BY: Agrupa físicamente los datos por Mes. 
   Se parsea 'time' al vuelo para asegurar que los históricos caigan en su carpeta correcta. 
- ORDER BY: Define el índice primario. 
   Ordenado por 'name' para búsquedas rápidas por sensor y 'time' para rangos temporales. 
*/ 
PARTITION BY toYYYYMM(parseDateTimeBestEffort(time)) 
ORDER BY (name, parseDateTimeBestEffort(time)) 
SETTINGS index_granularity = 8192
COMMENT 'Tabla de sensores con datos crudos inmutables.';
```

### 🥈 Capa Plata (Cleansed & Calibrated Data)

Representa la "Verdad Técnica". Los datos están normalizados, deduplicados y tipados correctamente para el consumo científico.

**Base de Datos:** `tangara_plata`  
**Tabla:** `plata_tangara_sensores`

```sql
CREATE TABLE tangara_plata.plata_tangara_sensores (
    -- Datos de Dimensión Temporal y Entidad
    time         DateTime64(3, 'UTC') COMMENT 'Timestamp de la lectura',
    name         String               COMMENT 'ID único del sensor',
    geo          String               COMMENT 'Ubicación en formato Geohash',

    -- Métricas (Tipadas y Nullables para manejar vacíos detectados en Bronce)
    tmp          Nullable(Float32)    COMMENT 'Temperatura en °C',
    hum          Nullable(Float32)    COMMENT 'Humedad relativa %',
    pm25         Nullable(Float32)    COMMENT 'Material Particulado 2.5',
    co2          Nullable(Float32)    COMMENT 'Dióxido de Carbono (ppm)',

    -- Auditoría Técnica
    _ingested_at DateTime64(3, 'UTC') COMMENT 'Fecha de carga en el sistema capa Bronce'
)

ENGINE = ReplacingMergeTree(_ingested_at)
PARTITION BY toYYYYMM(time)            -- Particionamiento mensual para optimizar TTL y borrados
ORDER BY (name, time)                  -- Clave de ordenamiento para búsquedas rápidas por sensor
COMMENT 'Tabla de sensores normalizada con deduplicación por sensor y tiempo';
```

### ⚙️ COMPONENTE: Vista Materializada (MV) - Pipeline ETL Automático

A diferencia de los procesos ETL tradicionales que corren por lotes (Batch), ClickHouse utiliza Vistas Materializadas que actúan como "triggers". En el momento en que un bloque de datos entra en Bronce, la MV lo procesa y lo inserta en Plata instantáneamente.

```sql
CREATE MATERIALIZED VIEW IF NOT EXISTS tangara_bronce.mv_bronce_a_plata
TO tangara_plata.plata_tangara_sensores
AS
SELECT
    -- 1. Transformación de Tiempo: String -> DateTime64 (Precisión milisegundos)
    parseDateTime64BestEffort(time, 3) AS time,

    -- 2. Dimensiones: Pasivo (String a String)
    name,
    geo,

    -- 3. Métricas: Transformación con manejo de errores (String -> Nullable Float32)
    -- Si el valor es vacío ('') o basura, accurateCastOrNull devuelve NULL.
    accurateCastOrNull(tmp, 'Float32')  AS tmp,
    accurateCastOrNull(hum, 'Float32')  AS hum,
    accurateCastOrNull(pm25, 'Float32') AS pm25,
    accurateCastOrNull(co2, 'Float32')  AS co2,

    -- 4. Auditoría Técnica: Se mantiene el timestamp de ingesta original capa Bronce
    _ingested_at
FROM tangara_bronce.bronce_tangara_sensores;
```

## 4. Procesos de Sincronización y Orquestación

### A. Carga Masiva Histórica (`migrate_batch.sh`)
Diseñado para segmentar la carga de más de **62 millones de registros** en "ráfagas" (hasta 1500) para evitar saturación de memoria y CPU. Incluye un **Back-off Táctico** de 2 segundos entre ráfagas para permitir procesos de mezcla (merges) en disco.

### B. Sincronización Incremental (`sync_influx_to_clickhouse.sh`)
El corazón de la ingesta continua.
1.  **Checkpointing:** Detecta el último registro en ClickHouse (`SELECT max(time) FROM plata`).
2.  **Transformación Stream:** Los datos se transforman mediante `awk`/`sed` en tuberías de Linux mientras viajan, evitando cargar millones de registros en RAM.

## 5. Análisis de Decisiones de Ingeniería

| Decisión | Justificación |
| :--- | :--- |
| **Arquitectura Medallón** | Separa el almacenamiento crudo del refinado, permitiendo re-procesar datos si las reglas de negocio cambian. |
| **ReplacingMergeTree** | Gestión nativa de duplicados, común en redes de sensores intermitentes. |
| **Tipos Nullable** | Permite distinguir entre una medición de "0" y un sensor desconectado (NULL) para estadísticas precisas. |
| **Vistas Materializadas** | Automatiza el ETL en tiempo real (push model) con latencia casi nula y bajo consumo de CPU. |
| **DateTime64(3, 'UTC')** | Precisión de milisegundos necesaria para series de tiempo de alta frecuencia y alineación temporal perfecta. |
| **Geohash (String)** | Estándar eficiente para agregaciones geoespaciales y filtrado de proximidad sin la carga de un GIS pesado. |

## 6. Próximos Pasos y Evolución Analítica

1.  **Capa Oro (BI):** Implementación de `tangara_gold` con agregaciones pre-calculadas (AQI Diario, Medias Horarias).
2.  **Calibración Dinámica:** Capa de "Plata Calibrada" para detección de anomalías y derivas (drifts) en el hardware.
3.  **Visualización Analítica:** Conexión a herramientas como Superset, Metabase o Grafana para niveles científicos y ejecutivos.
