# -*- coding: utf-8 -*-
"""
================================================================================
BASA FORENSIC INTELLIGENCE - ULTIMATE AUDIT INTELLIGENCE SUITE
Versión: 10.0 USA-GLOBAL ENTERPRISE (Traceable, Independent & Consolidated)
Estándares: PCAOB AS 2401, AICPA SAS 143/145, Yellow Book GAGAS, FinCEN BOI,
            US False Claims Act, ISA 240, INTOSAI ISSAI 5270, Ley RD 340-06 / 155-17
Autor: Lic. Pedro Baldera
================================================================================
"""

import calendar
import collections
import datetime
import hashlib
import io
import json
import logging
import os
import re
import sqlite3
import zipfile
from flask import Flask, jsonify, render_template_string, request, send_file
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("BASA_AUDIT_USA")

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "basa_sec_audit_usa_2026_enterprise_vault")
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
CORS(app, resources={r"/api/*": {"origins": "*"}})


@app.after_request
def security_headers(response):
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    return response


# ==============================================================================
# CONFIGURACIÓN BANCARIA Y PARÁMETROS
# ==============================================================================
BHD_CUENTA = os.environ.get("BHD_CUENTA", "08694150021")
TITULAR = os.environ.get("TITULAR_CUENTA", "Lic. Pedro Baldera")
CONTACTO = os.environ.get("CONTACTO_OFICIAL", "licpedrobaldera@gmail.com / +1 829 771 7390")
DB_PATH = os.environ.get("BASA_DB_PATH", "basa_audit_traceability.db")

# ==============================================================================
# JURISDICCIONES Y NORMAS USA / INTERNACIONAL
# ==============================================================================
JURISDICCIONES = {
    "US": {
        "pais": "Estados Unidos (USA Standards)",
        "moneda": "USD",
        "ley_compras": "FAR (Federal Acquisition Regulation Part 13) & False Claims Act (31 U.S.C. § 3729)",
        "ley_antilavado": "Bank Secrecy Act (BSA), FinCEN BOI (Beneficial Ownership) & USA PATRIOT Act",
        "codigo_tributario": "Internal Revenue Code (IRC), Foreign Corrupt Practices Act (FCPA) & SOX Sec. 404/802",
        "auditoria_estandar": "PCAOB AS 2401, AICPA SAS 143/145 & Yellow Book (GAGAS 2024-2026)",
        "umbral_compras_menores": 10000.0,
        "autoridades": ["DOJ (Department of Justice)", "SEC", "FinCEN", "GAO / Inspector General"],
    },
    "DO": {
        "pais": "República Dominicana",
        "moneda": "DOP",
        "ley_compras": "Ley 340-06 sobre Compras y Contrataciones Públicas y Decreto 543-12",
        "ley_antilavado": "Ley 155-17 contra el Lavado de Activos y Financiamiento del Terrorismo",
        "codigo_tributario": "Código Tributario Ley 11-92 (Formatos 606/607 y Comprobantes Fiscales NCF / e-CF)",
        "auditoria_estandar": "ISA 240, INTOSAI ISSAI 5270 y Normas de la Cámara de Cuentas",
        "umbral_compras_menores": 180000.0,
        "autoridades": ["Cámara de Cuentas", "PEPCA / Procuraduría General", "DGCP", "DIGEIG", "UAF-RD"],
    },
    "ES": {
        "pais": "España & Unión Europea",
        "moneda": "EUR",
        "ley_compras": "Ley 9/2017 de Contratos del Sector Público (LCSP) - Directivas UE 2014/24",
        "ley_antilavado": "Ley 10/2010 de Prevención de Blanqueo de Capitales y Directiva 6AMLD",
        "codigo_tributario": "Ley General Tributaria 58/2003 y Código Penal Art. 31 bis",
        "auditoria_estandar": "Normas Técnicas de Auditoría NIA-ES 240 y Tribunal de Cuentas Europeo",
        "umbral_compras_menores": 15000.0,
        "autoridades": ["Tribunal de Cuentas", "Fiscalía Anticorrupción", "SEPBLAC", "AEAT"],
    },
    "MX": {
        "pais": "México",
        "moneda": "MXN",
        "ley_compras": "Ley de Adquisiciones, Arrendamientos y Servicios del Sector Público (LAASSP)",
        "ley_antilavado": "Ley Federal de Prevención de Operaciones con Recursos Ilícitos (LFPIORPI)",
        "codigo_tributario": "Código Fiscal de la Federación (Art. 69-B EFOS/EDOS) y SAT CFDI 4.0",
        "auditoria_estandar": "Normas Internacionales de Auditoría IMCP y Marco ASF",
        "umbral_compras_menores": 350000.0,
        "autoridades": ["Auditoría Superior de la Federación (ASF)", "SFP", "UIF", "SAT"],
    },
    "CO": {
        "pais": "Colombia",
        "moneda": "COP",
        "ley_compras": "Estatuto General de Contratación (Ley 80 de 1993 y Ley 1150 de 2007)",
        "ley_antilavado": "Estatuto Anticorrupción Ley 1474 de 2011 y Circular Básica Jurídica SARLAFT",
        "codigo_tributario": "Estatuto Tributario Nacional y Facturación Electrónica DIAN",
        "auditoria_estandar": "Normas de Aseguramiento de la Información (NAI) y Contraloría General",
        "umbral_compras_menores": 50000000.0,
        "autoridades": ["Contraloría General", "Procuraduría General", "Fiscalía General", "DIAN"],
    },
    "GLOBAL": {
        "pais": "Marco Internacional ISA / INTOSAI",
        "moneda": "USD",
        "ley_compras": "INTOSAI ISSAI 5270 (Guideline for Audit of Corruption and Fraud in Procurement)",
        "ley_antilavado": "FATF / GAFI 40 Recommendations on Anti-Money Laundering",
        "codigo_tributario": "Normas Internacionales de Auditoría ISA 240 (Fraude en Estados Financieros)",
        "auditoria_estandar": "International Standards on Auditing (ISA) & Yellow Book",
        "umbral_compras_menores": 10000.0,
        "autoridades": ["UNCAC (Naciones Unidas)", "Interpol Financial Crimes", "INTOSAI"],
    },
}

# ==============================================================================
# CATÁLOGO CONSOLIDADO DE MÓDULOS DE ALTA PRECISIÓN FORENSE
# ==============================================================================
MODULOS_ENTERPRISE = {
    "B4_BASE": {
        "codigo": "B4_BASE",
        "nombre": "B4 Core - Cadena de Custodia Criptográfica, SAS 145 & Matriz ISA 240",
        "precio": 12500,
        "incluido": True,
        "desc": "Bóveda central de trazabilidad, sellado digital SHA-256 e integridad pericial probatoria.",
    },
    "M1_BENFORD": {
        "codigo": "M1_BENFORD",
        "nombre": "M1 - Espectro Benford Chi-Cuadrado de 1er y 2do Dígito (Audit AI USA)",
        "precio": 5500,
        "incluido": False,
        "desc": "Detección matemática de cifras sintéticas e invención de montos bajo PCAOB AS 2401.",
    },
    "M2_FRACCIONAMIENTO": {
        "codigo": "M2_FRACCIONAMIENTO",
        "nombre": "M2 - Algoritmo Anti-Fraccionamiento & Smurfing (FAR Part 13 / Ley 340-06)",
        "precio": 6000,
        "incluido": False,
        "desc": "Clustering temporal de pagos estructurados para evadir licitaciones públicas obligatorias.",
    },
    "M3_EMPRESAS_ESPEJO": {
        "codigo": "M3_EMPRESAS_ESPEJO",
        "nombre": "M3 - Detector FinCEN BOI de Empresas Pantalla, Colusión y Bid-Rigging",
        "precio": 7000,
        "incluido": False,
        "desc": "Grafo pericial de oferentes con coincidencias en cuentas bancarias, teléfonos o domicilios fiscales.",
    },
    "M4_CONFLICTO_INTERES": {
        "codigo": "M4_CONFLICTO_INTERES",
        "nombre": "M4 - Matriz de Consanguinidad, Afinidad con Compradores Públicos y PEPs",
        "precio": 6500,
        "incluido": False,
        "desc": "Cruce automatizado de funcionarios con beneficiarios reales bajo 18 U.S.C. § 208.",
    },
    "M5_NOMINA_FANTASMA": {
        "codigo": "M5_NOMINA_FANTASMA",
        "nombre": "M5 - Auditoría Forense de Nómina: Zombis, TSS Descuadrada y Cuentas Puente",
        "precio": 5000,
        "incluido": False,
        "desc": "Inspección de pagos a personal desvinculado y dispersión múltiple hacia cuentas bancarias idénticas.",
    },
    "M6_EVASION_FISCAL": {
        "codigo": "M6_EVASION_FISCAL",
        "nombre": "M6 - Inconsistencias Fiscales, Comprobantes Apócrifos y Cruce 606/607 / CFDI",
        "precio": 8000,
        "incluido": False,
        "desc": "Validación cruzada de ventas vs compras declaradas, detección de operaciones simuladas y montos redondos.",
    },
    "M7_DESVIO_FONDOS": {
        "codigo": "M7_DESVIO_FONDOS",
        "nombre": "M7 - Triangulación a Paraísos Fiscales y Pagos Circulares (BSA / Ley 155-17)",
        "precio": 9000,
        "incluido": False,
        "desc": "Detección de dispersiones rápidas hacia cuentas offshore y tipologías de blanqueo.",
    },
    "M8_QUERELLA_AI": {
        "codigo": "M8_QUERELLA_AI",
        "nombre": "M8 - Generador Automático de Denuncias Penales y Querellas Judiciales",
        "precio": 8500,
        "incluido": False,
        "desc": "Redacción procesal pericial con citas de leyes aplicables y petitorio de medidas cautelares.",
    },
    "M8_FORENSE_INDEPENDIENTE": {
        "codigo": "M8_FORENSE_INDEPENDIENTE",
        "nombre": "M8 - Auditoría Forense Independiente, Evidencia Digital y Trazabilidad",
        "precio": 8000,
        "incluido": True,
        "desc": "Módulo especializado de inspección forense, extracción web y validación bajo Guía de la Cámara de Cuentas.",
    },
    "M14_DGII_ITBIS": {
        "codigo": "M14_DGII_ITBIS",
        "nombre": "M14 - Suite Fiscal DGII 606/607/608, Facturador e-CF PKCS#12 & Padrón RNC/NCF",
        "precio": 6500,
        "incluido": False,
        "url_externa": "https://streamlit.app",
        "desc": "Generación y auditoría automática de Formatos DGII (606, 607, 608), validación RNC/NCF Series A/B/E, e-CF firmado y Estados NIIF.",
    },
}

# ==============================================================================
# INICIALIZACIÓN DE DIRECTORIOS Y BASE DE DATOS UNIFICADA (SQLITE)
# ==============================================================================
CARPETAS_SISTEMA = ["uploads", "exports", "evidence", "data"]
for carpeta in CARPETAS_SISTEMA:
    os.makedirs(carpeta, exist_ok=True)


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS expedientes_custodia (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha_registro TEXT NOT NULL,
                jurisdiccion TEXT NOT NULL,
                categoria TEXT NOT NULL,
                nombre_archivo TEXT NOT NULL,
                hash_sha256 TEXT NOT NULL,
                tamano_bytes INTEGER NOT NULL,
                nivel_riesgo TEXT NOT NULL,
                hallazgos_json TEXT NOT NULL,
                normativa_aplicada TEXT NOT NULL
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS configuracion_notificaciones (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                whatsapp_principal TEXT NOT NULL,
                whatsapp_secundario_usa TEXT,
                activo INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        cursor.execute(
            """
            INSERT OR IGNORE INTO configuracion_notificaciones (id, whatsapp_principal, whatsapp_secundario_usa, activo)
            VALUES (1, '18297717390', '', 1)
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS trazabilidad_pericial (
                id_ejecucion TEXT PRIMARY KEY,
                tipo_ejecucion TEXT,
                modulo_o_conjunto TEXT,
                pais TEXT,
                fecha_utc TEXT,
                score_riesgo REAL,
                hash_input TEXT,
                hash_resultado TEXT,
                payload_resultado TEXT
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS contratos (
                contrato_id TEXT PRIMARY KEY,
                empresa TEXT,
                rnc TEXT,
                pais TEXT,
                modulos TEXT,
                total_mensual REAL,
                primer_pago REAL,
                hash_seguridad TEXT,
                fecha TEXT
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS dgii_cloud_ledger (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                empresa_rnc TEXT,
                razon_social TEXT,
                total_registros INTEGER,
                payload_json TEXT,
                sha256_hash TEXT,
                fecha_sync TEXT
            )
            """
        )
        conn.commit()


init_db()


def safe_float(valor, default=0.0):
    if valor is None:
        return default
    if isinstance(valor, (int, float)):
        return float(valor)
    try:
        limpio = re.sub(r"[^\d.-]", "", str(valor).replace(",", "").strip())
        return float(limpio) if limpio else default
    except (ValueError, TypeError):
        return default


def calcular_hash_objeto(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode("utf-8")).hexdigest()


# ==============================================================================
# MOTOR ANALÍTICO FORENSE (GUÍA CÁMARA DE CUENTAS & PCAOB AS 2401)
# ==============================================================================
def analizar_contenido_forense(contenido_bytes, nombre_archivo, jurisdiccion_cod):
    jurisdiccion_info = JURISDICCIONES.get(jurisdiccion_cod, JURISDICCIONES["DO"])
    umbral = jurisdiccion_info["umbral_compras_menores"]
    texto = contenido_bytes.decode("utf-8", errors="ignore")

    montos_encontrados = []
    for match in re.findall(r"\b\d{1,3}(?:,\d{3})*(?:\.\d{2})?\b|\b\d+(?:\.\d{2})?\b", texto):
        try:
            val = float(match.replace(",", ""))
            if val > 10.0:
                montos_encontrados.append(val)
        except ValueError:
            continue

    hallazgos = []
    nivel_riesgo = "Bajo"

    if len(contenido_bytes) < 50:
        nivel_riesgo = "Alto"
        hallazgos.append(
            {
                "criterio": "Guía de la Cámara de Cuentas - Suficiencia y Competencia de Evidencia",
                "condicion": f"El documento '{nombre_archivo}' presenta contenido insuficiente ({len(contenido_bytes)} bytes).",
                "causa": "Posible truncamiento de archivo o carga de soporte incompleto.",
                "efecto": "Limitación en la trazabilidad y sustento documental del expediente.",
                "recomendacion": "Requerir soporte íntegro certificado y validar contra registros originales.",
            }
        )

    pagos_cercanos_umbral = [m for m in montos_encontrados if (umbral * 0.80) <= m < umbral]
    if len(pagos_cercanos_umbral) >= 2:
        nivel_riesgo = "Alto"
        hallazgos.append(
            {
                "criterio": f"Guía de la Cámara de Cuentas & {jurisdiccion_info['ley_compras']}",
                "condicion": (
                    f"Se detectaron {len(pagos_cercanos_umbral)} montos estructurados entre el 80% y 99% "
                    f"del umbral ({umbral:,.2f} {jurisdiccion_info['moneda']})."
                ),
                "causa": "Posible fraccionamiento intencional de compras para evadir procesos competitivos.",
                "efecto": "Incumplimiento normativo y riesgo de sobrevaluación en adjudicaciones.",
                "recomendacion": "Consolidar expedientes por proveedor/objeto y verificar expedientes en el portal transaccional.",
            }
        )

    if len(montos_encontrados) >= 15:
        primeros_digitos = [int(str(abs(m)).lstrip("0.")[0]) for m in montos_encontrados if str(abs(m)).lstrip("0.")]
        conteo = collections.Counter(primeros_digitos)
        total_d = len(primeros_digitos)
        esperado_1 = 0.301
        observado_1 = conteo.get(1, 0) / total_d
        if abs(observado_1 - esperado_1) > 0.15:
            if nivel_riesgo != "Alto":
                nivel_riesgo = "Medio"
            hallazgos.append(
                {
                    "criterio": f"PCAOB AS 2401 & {jurisdiccion_info['auditoria_estandar']}",
                    "condicion": (
                        f"Desviación significativa en distribución de Benford para dígito '1' "
                        f"(Observado: {observado_1:.1%} vs Esperado: 30.1%)."
                    ),
                    "causa": "Manipulación manual de cifras o patrones repetitivos no naturales.",
                    "efecto": "Indicador de riesgo de fraude financiero o registros ficticios.",
                    "recomendacion": "Ejecutar muestreo sustantivo dirigido sobre los registros con anomalía numérica.",
                }
            )

    if not hallazgos:
        hallazgos.append(
            {
                "criterio": "Guía de la Cámara de Cuentas - Control de Calidad",
                "condicion": "Estructura documental verificada sin alertas matemáticas inmediatas.",
                "causa": "Cumplimiento estándar en la validación preliminar.",
                "efecto": "Evidencia apta para incorporación al papel de trabajo.",
                "recomendacion": "Conservar bajo custodia SHA-256.",
            }
        )

    return nivel_riesgo, hallazgos


def generar_enlace_whatsapp(mensaje_alerta):
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT whatsapp_principal, whatsapp_secundario_usa, activo FROM configuracion_notificaciones WHERE id = 1"
        )
        fila = cursor.fetchone()
    if not fila or not fila[2]:
        return None
    numero_destino = fila[0]
    texto_codificado = re.sub(r"[^a-zA-Z0-9áéíóúÁÉÍÓÚñÑ.,:\-\s/()]", "", mensaje_alerta).replace(" ", "%20")
    return f"https://wa.me/{numero_destino}?text={texto_codificado}"


# ==============================================================================
# MOTOR FORENSE CUANTITATIVO: IMPLEMENTACIÓN INDEPENDIENTE Y TRAZABLE
# ==============================================================================
class ForensicAuditEngine:
    BENFORD_PROBABILITIES = {
        1: 0.30103,
        2: 0.17609,
        3: 0.12494,
        4: 0.09691,
        5: 0.07918,
        6: 0.06695,
        7: 0.05799,
        8: 0.05115,
        9: 0.04576,
    }

    @staticmethod
    def ejecutar_benford(transacciones):
        digitos = []
        for t in transacciones:
            monto = abs(safe_float(t.get("monto", 0)))
            if monto >= 1.0:
                monto_str = re.sub(r"[^0-9]", "", f"{monto:.4f}").lstrip("0")
                if monto_str:
                    primer_digito = int(monto_str[0])
                    if 1 <= primer_digito <= 9:
                        digitos.append(primer_digito)

        n = len(digitos)
        if n < 20:
            return {
                "modulo": "M1_BENFORD",
                "valido": False,
                "motivo": f"Muestra insuficiente ({n}/20 registros mínimos según PCAOB AS 2401 e ISA 240)",
                "score_anomalia": 0,
                "alteracion_sintetica_detectada": False,
            }

        conteo = collections.Counter(digitos)
        chi_square = 0.0
        distribucion = {}

        for d in range(1, 10):
            esperado = n * ForensicAuditEngine.BENFORD_PROBABILITIES[d]
            observado = conteo.get(d, 0)
            chi_square += ((observado - esperado) ** 2) / esperado
            distribucion[d] = {
                "observado": observado,
                "pct_observado": round((observado / n) * 100, 2),
                "pct_esperado": round(ForensicAuditEngine.BENFORD_PROBABILITIES[d] * 100, 2),
            }

        alteracion = chi_square > 20.09
        score = min(100.0, round((chi_square / 40.0) * 100, 2))

        return {
            "modulo": "M1_BENFORD",
            "valido": True,
            "estandar_aplicado": "PCAOB AS 2401 / AICPA SAS 145 / ISA 240",
            "total_transacciones": n,
            "chi_cuadrado": round(chi_square, 4),
            "valor_critico_99": 20.09,
            "alteracion_sintetica_detectada": alteracion,
            "score_anomalia": score,
            "distribucion": distribucion,
            "conclusion": (
                "Cifras con desviación probabilística anormal; presunta fabricación manual."
                if alteracion
                else "Distribución conforme a la Ley de Benford."
            ),
        }

    @staticmethod
    def detector_fraccionamiento(transacciones, config_pais, ventana_dias=15):
        hallazgos = []
        proveedores = collections.defaultdict(list)
        umbral_limite = config_pais["umbral_compras_menores"]
        moneda = config_pais["moneda"]

        for t in transacciones:
            rnc = str(t.get("rnc_proveedor") or t.get("beneficiario") or "DESCONOCIDO").strip()
            proveedores[rnc].append(t)

        for rnc, items in proveedores.items():
            if len(items) < 2 or rnc == "DESCONOCIDO":
                continue

            def parse_fecha(item):
                f_str = item.get("fecha")
                if not f_str:
                    return datetime.datetime.min
                for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
                    try:
                        return datetime.datetime.strptime(str(f_str).strip(), fmt)
                    except ValueError:
                        pass
                return datetime.datetime.min

            items_ordenados = sorted(items, key=parse_fecha)
            clusters_detectados = []

            for i in range(len(items_ordenados)):
                f_base = parse_fecha(items_ordenados[i])
                if f_base == datetime.datetime.min:
                    continue

                cluster = [items_ordenados[i]]
                for j in range(i + 1, len(items_ordenados)):
                    f_comp = parse_fecha(items_ordenados[j])
                    if f_comp == datetime.datetime.min:
                        continue
                    if 0 <= (f_comp - f_base).days <= ventana_dias:
                        cluster.append(items_ordenados[j])

                if len(cluster) >= 2:
                    suma = sum(safe_float(x.get("monto", 0)) for x in cluster)
                    individuales_bajo = all(safe_float(x.get("monto", 0)) < umbral_limite for x in cluster)

                    if individuales_bajo and suma >= umbral_limite:
                        ids = sorted([str(x.get("id") or x.get("ncf")) for x in cluster])
                        if ids not in clusters_detectados:
                            clusters_detectados.append(ids)
                            hallazgos.append(
                                {
                                    "proveedor": rnc,
                                    "total_fraccionado": round(suma, 2),
                                    "formato_moneda": f"{moneda} {suma:,.2f}",
                                    "umbral_evadido": f"{moneda} {umbral_limite:,.2f}",
                                    "facturas_detectadas": len(cluster),
                                    "evidencias": ids,
                                    "normativa_violada": config_pais["ley_compras"],
                                    "calificacion_pericial": "Fraccionamiento Ilegal / Smurfing para eludir Licitación Pública",
                                }
                            )

        return {
            "modulo": "M2_FRACCIONAMIENTO",
            "total_hallazgos": len(hallazgos),
            "score_riesgo": 100 if hallazgos else 0,
            "detalles": hallazgos,
            "conclusion": (
                f"Se han detectado {len(hallazgos)} patrones de fraccionamiento estructurado."
                if hallazgos
                else "No se observan fraccionamientos bajo los umbrales configurados."
            ),
        }

    @staticmethod
    def detector_empresas_espejo(proveedores, config_pais):
        anomalias = []
        direcciones = collections.defaultdict(set)
        cuentas = collections.defaultdict(set)

        for p in proveedores:
            rnc = str(p.get("rnc") or p.get("id") or "").strip()
            if not rnc:
                continue
            dir_val = str(p.get("direccion") or "").strip().lower()
            cta_val = str(p.get("cuenta_bancaria") or "").strip()

            if len(dir_val) > 6:
                direcciones[dir_val].add(rnc)
            if len(cta_val) > 4:
                cuentas[cta_val].add(rnc)

        for d, r_list in direcciones.items():
            if len(r_list) > 1:
                anomalias.append(
                    {
                        "patron": "Domicilio fiscal común en oferentes supuestamente competidores",
                        "coincidencia": d,
                        "proveedores_involucrados": sorted(list(r_list)),
                        "violacion": f"Colusión y Licitación Simulada (Bid-Rigging) / {config_pais['ley_compras']}",
                    }
                )

        for c, r_list in cuentas.items():
            if len(r_list) > 1:
                anomalias.append(
                    {
                        "patron": "Misma cuenta bancaria de cobro receptora para múltiples RNC/EIN",
                        "coincidencia": c,
                        "proveedores_involucrados": sorted(list(r_list)),
                        "violacion": f"Empresas Pantalla y Concentración Ilícita FinCEN BOI / {config_pais['ley_antilavado']}",
                    }
                )

        return {
            "modulo": "M3_EMPRESAS_ESPEJO",
            "total_anomalias": len(anomalias),
            "score_riesgo": 90 if anomalias else 0,
            "detalles": anomalias,
            "conclusion": (
                f"Se evidencian {len(anomalias)} nexos de cartelización empresarial."
                if anomalias
                else "Sin indicios de domicilios o cuentas compartidas."
            ),
        }

    @staticmethod
    def detector_conflicto_interes(funcionarios, proveedores):
        hallazgos = []
        nombres_funcionarios = set()
        apellidos_funcionarios = set()

        for f in funcionarios:
            nombre = str(f.get("nombre", "")).strip().upper()
            if nombre:
                nombres_funcionarios.add(nombre)
                partes = nombre.split()
                if len(partes) > 1:
                    apellidos_funcionarios.add(partes[-1])

        for p in proveedores:
            directivos = p.get("socios") or p.get("representantes") or []
            if isinstance(directivos, str):
                directivos = [directivos]

            for d in directivos:
                d_upper = str(d).strip().upper()
                if d_upper in nombres_funcionarios:
                    hallazgos.append(
                        {
                            "proveedor": p.get("nombre") or p.get("rnc"),
                            "persona_vinculada": d_upper,
                            "tipo_conflicto": "Identidad Plena Funcionario-Proveedor",
                            "norma": "Incompatibilidad Expresa / Conflicto de Interés Estatal (18 U.S.C. § 208)",
                            "nivel_riesgo": "CRÍTICO",
                        }
                    )
                else:
                    for ap in apellidos_funcionarios:
                        if len(ap) > 3 and ap in d_upper:
                            hallazgos.append(
                                {
                                    "proveedor": p.get("nombre") or p.get("rnc"),
                                    "persona_vinculada": d_upper,
                                    "tipo_conflicto": f"Vínculo de Consanguinidad/Afinidad detectado (Apellido: {ap})",
                                    "norma": "Violación al Régimen de Incompatibilidades y PEPs",
                                    "nivel_riesgo": "ALTO",
                                }
                            )
                            break

        return {
            "modulo": "M4_CONFLICTO_INTERES",
            "total_conflictos": len(hallazgos),
            "score_riesgo": 85 if hallazgos else 0,
            "detalles": hallazgos,
            "conclusion": (
                f"Se han identificado {len(hallazgos)} vínculos entre compradores estatales y proveedores."
                if hallazgos
                else "No se observan conflictos de interés directos."
            ),
        }

    @staticmethod
    def auditoria_nomina_fantasma(empleados_nomina):
        anomalias = []
        cuentas_bancarias = collections.defaultdict(list)

        for emp in empleados_nomina:
            emp_id = emp.get("id") or emp.get("cedula") or emp.get("nombre")
            cta = str(emp.get("cuenta_bancaria", "")).strip()
            estado = str(emp.get("estado", "ACTIVO")).strip().upper()
            monto_sueldo = safe_float(emp.get("sueldo", 0))

            if estado in ["INACTIVO", "SUSPENDIDO", "CANCELADO", "DESVINCULADO"] and monto_sueldo > 0:
                anomalias.append(
                    {
                        "empleado": emp_id,
                        "sueldo": monto_sueldo,
                        "tipo": "Empleado Zombi / Cobro en nómina estando legalmente inactivo",
                        "calificacion": "Malversación de caudales públicos y sueldo fantasma",
                    }
                )

            if len(cta) > 4:
                cuentas_bancarias[cta].append(emp_id)

        for cta, emps in cuentas_bancarias.items():
            if len(emps) > 1:
                anomalias.append(
                    {
                        "cuenta_bancaria": cta,
                        "empleados_asociados": emps,
                        "tipo": "Misma cuenta bancaria receptora de múltiples sueldos",
                        "calificacion": "Desvío sistemático de fondos públicos a cuenta puente",
                    }
                )

        return {
            "modulo": "M5_NOMINA_FANTASMA",
            "total_anomalias": len(anomalias),
            "score_riesgo": 80 if anomalias else 0,
            "detalles": anomalias,
            "conclusion": (
                f"Detectadas {len(anomalias)} anomalías en desembolsos de nómina."
                if anomalias
                else "Nómina auditada sin inconsistencias de dispersión."
            ),
        }

    @staticmethod
    def detector_inconsistencias_fiscales(facturas_compras, facturas_ventas, config_pais):
        inconsistencias = []
        ventas_dict = {str(f.get("ncf") or f.get("folio") or f.get("id")).strip(): f for f in facturas_ventas}
        moneda = config_pais["moneda"]

        for f in facturas_compras:
            ncf = str(f.get("ncf") or f.get("folio") or f.get("id") or "").strip()
            monto = safe_float(f.get("monto_facturado", f.get("monto", 0)))

            if ncf and ventas_dict and ncf not in ventas_dict:
                inconsistencias.append(
                    {
                        "comprobante_id": ncf,
                        "monto": f"{moneda} {monto:,.2f}",
                        "tipo": f"Comprobante de compra no declarado por la contraparte ({config_pais['codigo_tributario']})",
                        "calificacion": "Operación simulada / Deducción de gasto ficticio apócrifo",
                    }
                )

            if monto >= (config_pais["umbral_compras_menores"] * 0.5) and int(monto) % 10000 == 0:
                inconsistencias.append(
                    {
                        "comprobante_id": ncf or "SIN_ID",
                        "monto": f"{moneda} {monto:,.2f}",
                        "tipo": "Facturación con monto cerrado atípico sin partidas detalladas",
                        "calificacion": "Riesgo de pago de soborno encubierto (FCPA / ISA 240)",
                    }
                )

        return {
            "modulo": "M6_EVASION_FISCAL",
            "total_inconsistencias": len(inconsistencias),
            "score_riesgo": 75 if inconsistencias else 0,
            "detalles": inconsistencias,
            "conclusion": (
                f"Identificadas {len(inconsistencias)} irregularidades tributarias graves."
                if inconsistencias
                else "Comprobantes fiscales cruzados conformes."
            ),
        }

    @staticmethod
    def detector_desvio_fondos(transacciones_flujo, config_pais):
        alertas = []
        transacciones_ordenadas = sorted(
            transacciones_flujo,
            key=lambda x: str(x.get("fecha", "1970-01-01")),
        )

        for i in range(len(transacciones_ordenadas) - 1):
            t_ingreso = transacciones_ordenadas[i]
            t_egreso = transacciones_ordenadas[i + 1]

            monto_in = safe_float(t_ingreso.get("monto", 0))
            monto_out = safe_float(t_egreso.get("monto", 0))
            destino = str(t_egreso.get("cuenta_destino") or t_egreso.get("beneficiario", "")).upper()

            if monto_in > 0 and monto_out >= (monto_in * 0.90):
                if any(x in destino for x in ["PANAMA", "CAYMAN", "OFFSHORE", "SWIFT", "INTERNACIONAL", "LLC"]):
                    alertas.append(
                        {
                            "monto_triangulado": f"{config_pais['moneda']} {monto_out:,.2f}",
                            "cuenta_puente": t_egreso.get("cuenta_origen"),
                            "destino_final": destino,
                            "patron": "Extracción inmediata hacia paraíso fiscal extraterritorial",
                            "norma": f"Violación a normativas de prevención de lavado ({config_pais['ley_antilavado']})",
                        }
                    )

        return {
            "modulo": "M7_DESVIO_FONDOS",
            "total_alertas": len(alertas),
            "score_riesgo": 95 if alertas else 0,
            "detalles": alertas,
            "conclusion": (
                f"Detectadas {len(alertas)} transacciones con perfil de lavado o extracción patrimonial."
                if alertas
                else "Flujos de fondos dentro de parámetros operativos normales."
            ),
        }

    @staticmethod
    def generador_querella_penal(datos_auditoria, config_pais):
        dictamen_id = datos_auditoria.get("dictamen_pericial_id", "DICTAMEN-GEN")
        autoridades = ", ".join(config_pais["autoridades"])
        fecha_hoy = datetime.datetime.now().strftime("%d de %B de %Y")

        texto_querella = f"""================================================================================
DICTAMEN PERICIAL FORENSE Y DENUNCIA JUDICIAL VINCULANTE
EXPEDIENTE DE AUDITORÍA: {dictamen_id}
FECHA: {fecha_hoy}
JURISDICCIÓN: {config_pais['pais']}
AUTORIDADES COMPETENTES DESIGNADAS: {autoridades}
================================================================================

I. CALIDAD PROCESAL DEL PERITO EMISOR:
El presente dictamen ha sido emitido bajo los estándares internacionales ISA 240,
INTOSAI ISSAI 5270 y Yellow Book GAGAS (Audit Intelligence USA).
Perito Forense Oficial: {TITULAR} | Bóveda BASA Forensic Intelligence.

II. TIPIFICACIÓN JURÍDICA PRELIMINAR:
Conforme a las evidencias cuantitativas inmutables obtenidas, se observan violaciones a:
1. Procedimientos Licitatorios y Fraccionamiento ({config_pais['ley_compras']}).
2. Colusión, Empresas Pantalla y Cartelización ({config_pais['ley_antilavado']}).
3. Defraudación a la Hacienda Pública ({config_pais['codigo_tributario']}).
4. Responsabilidades y Corrupción Pública ({config_pais['auditoria_estandar']}).

III. PETITORIO FORMAL:
PRIMERO: Incorporar al expediente la cadena de custodia digital sellada con SHA-256.
SEGUNDO: Disponer la inmovilización preventiva de activos y cuentas bancarias implicadas.
TERCERO: Formular formal acusación penal contra los administradores y beneficiarios finales.

DOCUMENTO CERTIFICADO BAJO LA CADENA DE CUSTODIA DIGITAL BASA.
"""
        return {
            "modulo": "M8_QUERELLA_AI",
            "dictamen_id": dictamen_id,
            "documento_legal_generado": texto_querella,
            "score_riesgo": 50,
        }


# ==============================================================================
# MOTOR DE CONTRATACIÓN Y FACTURACIÓN
# ==============================================================================
def calcular_facturacion(modulos_activos):
    hoy = datetime.date.today()
    _, dias_mes = calendar.monthrange(hoy.year, hoy.month)
    dias_restantes = max(1, dias_mes - hoy.day + 1)

    mods_set = set(modulos_activos or [])
    mods_set.add("B4_BASE")
    mods_finales = sorted(list(mods_set))

    total_mensual = sum(MODULOS_ENTERPRISE[m]["precio"] for m in mods_finales if m in MODULOS_ENTERPRISE)
    primer_pago = round((total_mensual / dias_mes) * dias_restantes, 2)
    proximo_pago = (hoy + datetime.timedelta(days=dias_restantes)).strftime("%d/%m/%Y")
    ahorro_anual = round(total_mensual * 12 * 0.20, 2)

    return {
        "modulos": mods_finales,
        "total_mensual": total_mensual,
        "primer_pago_prorrateado": primer_pago,
        "dias_restantes_mes": dias_restantes,
        "proximo_pago": proximo_pago,
        "ahorro_anual": ahorro_anual,
    }


# ==============================================================================
# PLANTILLA HTML PRINCIPAL (CONSOLA MODULAR V8 / V10)
# ==============================================================================
def render_consola_html(modo_ruta="V10"):
    paises_options = "".join(
        [f"<option value='{k}'>{v['pais']} ({v['moneda']})</option>" for k, v in JURISDICCIONES.items()]
    )

    modulos_cards = ""
    for k, m in MODULOS_ENTERPRISE.items():
        is_base = k == "B4_BASE"
        checked = "checked"
        disabled = "disabled" if is_base else ""
        badge = "NÚCLEO OBLIGATORIO" if is_base else "ACTIVO"

        modulos_cards += f"""
        <div class="modulo-card" id="card-{k}">
            <div style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:8px;">
                <b style="color:#00f090; font-size:14px;">{m['nombre']}</b>
                <span class="badge-status">{badge}</span>
            </div>
            <p style="font-size:12px; color:#8ca2bf; margin-bottom:12px; min-height:36px;">{m['desc']}</p>
            <div style="display:flex; justify-content:space-between; align-items:center; border-top:1px solid #1f2f4e; padding-top:10px;">
                <label style="font-size:12px; cursor:pointer;">
                    <input type="checkbox" class="chk-active-mod" value="{k}" {checked} {disabled} style="vertical-align:middle; cursor:pointer;">
                    <span style="color:#f0f4f8; margin-left:4px;">Incluir en Consolidado</span>
                </label>
                <button class="btn-solo" onclick="ejecutarModuloIndividual('{k}')">▶ Ejecutar Solo</button>
            </div>
        </div>
        """

    return render_template_string(
        f"""
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>BASA {modo_ruta} - Audit Intelligence Suite (USA & Global Standards)</title>
    <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;700&family=Inter:wght@300;400;600;800&display=swap" rel="stylesheet">
    <style>
        :root {{
            --bg-primary: #050811;
            --bg-secondary: #0b1120;
            --card-bg: #111a2e;
            --accent-green: #00f090;
            --accent-cyan: #00d8f6;
            --accent-gold: #ffb800;
            --text-main: #f0f4f8;
            --text-muted: #8ca2bf;
            --border: #1f2f4e;
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            background: var(--bg-primary);
            color: var(--text-main);
            font-family: 'Inter', sans-serif;
            padding: 24px;
        }}
        .header {{
            max-width: 1400px;
            margin: 0 auto 20px auto;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            border-bottom: 1px solid var(--border);
            padding-bottom: 16px;
        }}
        .logo {{ font-family: 'JetBrains Mono', monospace; font-size: 22px; font-weight: 800; color: var(--accent-green); }}
        .container {{ max-width: 1400px; margin: auto; display: grid; grid-template-columns: 2.1fr 1fr; gap: 20px; }}
        @media (max-width: 980px) {{ .container {{ grid-template-columns: 1fr; }} }}
        .card {{ background: var(--card-bg); border: 1px solid var(--border); border-radius: 12px; padding: 22px; margin-bottom: 20px; }}
        .btn {{
            background: var(--accent-green);
            color: #04120a;
            font-weight: 700;
            padding: 12px 18px;
            border-radius: 8px;
            border: none;
            cursor: pointer;
            font-family: 'JetBrains Mono', monospace;
            font-size: 13px;
            text-decoration: none;
            display: inline-block;
        }}
        .btn:hover {{ background: #26ffa4; transform: translateY(-1px); }}
        .btn-solo {{
            background: #142442;
            color: var(--accent-cyan);
            border: 1px solid #2a416d;
            padding: 6px 12px;
            border-radius: 6px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px;
            font-weight: 600;
            cursor: pointer;
        }}
        .btn-solo:hover {{ background: var(--accent-cyan); color: #050811; }}
        .grid-modulos {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin: 15px 0; }}
        @media (max-width: 720px) {{ .grid-modulos {{ grid-template-columns: 1fr; }} }}
        .modulo-card {{
            background: #080d19;
            border: 1px solid #1a273f;
            border-radius: 8px;
            padding: 14px;
            transition: all 0.2s ease;
        }}
        .modulo-card:hover {{ border-color: var(--accent-green); }}
        .badge-status {{
            background: rgba(0, 240, 144, 0.1);
            color: var(--accent-green);
            border: 1px solid var(--accent-green);
            font-family: 'JetBrains Mono', monospace;
            font-size: 10px;
            padding: 2px 6px;
            border-radius: 10px;
        }}
        .code-box {{
            background: #04070e;
            border: 1px solid #1c2b48;
            border-radius: 8px;
            padding: 14px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 12px;
            color: #b9d2f2;
            overflow-x: auto;
            max-height: 420px;
            white-space: pre-wrap;
        }}
        .select-jurisdiccion {{
            width: 100%;
            background: #060b17;
            border: 1px solid var(--accent-cyan);
            color: var(--accent-cyan);
            font-family: 'JetBrains Mono', monospace;
            font-size: 14px;
            font-weight: 600;
            padding: 10px;
            border-radius: 8px;
            margin: 8px 0 14px 0;
            cursor: pointer;
        }}
        .tag {{
            display: inline-block;
            background: #142442;
            color: #79aaff;
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px;
            padding: 3px 6px;
            border-radius: 4px;
            margin: 2px;
        }}
    </style>
</head>
<body>
    <div class="header">
        <div>
            <div class="logo">⚡ BASA {modo_ruta} // AUDIT INTELLIGENCE USA & GLOBAL</div>
            <div style="font-size: 12px; color: var(--text-muted); margin-top: 4px;">
                Trazabilidad Criptográfica SHA-256 | Informes Independientes y Dictamen Consolidado
            </div>
        </div>
        <div>
            <span class="tag">PCAOB AS 2401</span>
            <span class="tag">SAS 145</span>
            <span class="tag">FinCEN BOI</span>
            <span class="tag">ISA 240</span>
        </div>
    </div>

    <div class="container">
        <div>
            <div class="card">
                <h2>🎛️ Consola Forense de Auditoría Modular ({modo_ruta})</h2>
                <p style="color: var(--text-muted); font-size: 13px; margin-top: 4px;">
                    Ejecute cada módulo con autonomía probatoria o ensamble un dictamen pericial consolidado según los módulos reales seleccionados:
                </p>

                <div style="margin-top: 12px;">
                    <label style="font-size: 12px; color: var(--text-muted); text-transform: uppercase;">Jurisdicción & Marco Procesal:</label>
                    <select id="jurisdiccion" class="select-jurisdiccion" onchange="actualizarInfoPais()">
                        {paises_options}
                    </select>
                </div>

                <div id="pais-info" style="background:#091020; border:1px solid #1d2d4c; padding:12px; border-radius:8px; margin-bottom:14px; font-size:12px;">
                    Cargando normativa...
                </div>

                <div class="grid-modulos">
                    {modulos_cards}
                </div>

                <div style="background-color:#0f172a; border:1px solid #334155; border-left:4px solid #2cb34a; border-radius:8px; padding:16px; margin-bottom:16px; color:#f8fafc;">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                        <strong style="color:#38bdf8; font-size:16px;">
                            M14 - Suite Fiscal DGII 606/607/608, Facturador e-CF PKCS#12, Padrón RNC/NCF & NIIF
                        </strong>
                        <span style="background-color:#16a34a; color:#ffffff; padding:3px 10px; border-radius:12px; font-size:12px; font-weight:bold;">
                            ACTIVO • EN LÍNEA
                        </span>
                    </div>
                    <p style="color:#cbd5e1; font-size:14px; margin:8px 0 12px 0;">
                        Generación y auditoría automática de Formatos DGII (606, 607, 608), validación masiva de RNC/Cédula y NCF (Series A, B y E), emisión de e-CF con firma digital PKCS#12, conciliación bancaria RD y Estados Financieros NIIF.
                    </p>
                    <div style="display:flex; gap:10px; flex-wrap:wrap;">
                        <a href="https://streamlit.app"
                           target="_blank"
                           rel="noopener noreferrer"
                           style="background-color:#2cb34a; color:#ffffff; padding:8px 16px; border-radius:6px; text-decoration:none; font-weight:bold; font-size:13px;">
                           ▶ Ejecutar Módulo DGII / ITBIS en Línea
                        </a>
                    </div>
                </div>

                <div style="display:flex; gap:10px; flex-wrap:wrap; margin-top:14px;">
                    <button class="btn" onclick="ejecutarAuditoriaConsolidada()">⚡ EJECUTAR DICTAMEN CONSOLIDADO (MÓDULOS ACTIVOS)</button>
                    <a href="/activar-modulos" class="btn" style="background:var(--accent-cyan); color:#02151c;">⚙️ LICENCIAMIENTO</a>
                    <a href="/b4/descargar/todo" class="btn" style="background:#1f3358; color:white;">📦 EXPEDIENTE COMPLETO (ZIP)</a>
                </div>
            </div>

            <div class="card">
                <h3>🔍 Monitor Pericial de Trazabilidad en Tiempo Real</h3>
                <div id="status-bar" style="font-size:13px; color:var(--accent-gold); margin:8px 0;">Listo para procesar evidencias.</div>
                <div class="code-box" id="terminal-out">[SISTEMA EN LÍNEA] Seleccione un módulo para informe individual o ejecute la auditoría consolidada...</div>
            </div>
        </div>

        <div>
            <div class="card">
                <h3>🏛️ Estándares USA & Globales</h3>
                <div style="margin: 10px 0;">
                    <span class="tag">PCAOB AS 2401</span>
                    <span class="tag">AICPA SAS 143/145</span>
                    <span class="tag">Yellow Book GAGAS</span>
                    <span class="tag">FinCEN BOI 2026</span>
                    <span class="tag">US False Claims Act</span>
                    <span class="tag">ISA 240 (Fraude)</span>
                    <span class="tag">INTOSAI ISSAI 5270</span>
                    <span class="tag">Ley RD 340-06 / 155-17</span>
                </div>
                <p style="font-size: 12px; color: var(--text-muted); line-height: 1.5;">
                    Cada prueba genera un registro inmutable en el Audit Trail Ledger de SQLite con hash de entrada y salida, asegurando su admisibilidad en cortes penales y tribunales de cuentas.
                </p>
            </div>

            <div class="card">
                <h3>💳 Bóveda y Cuenta Corporativa</h3>
                <div style="background: #080d19; border: 1px solid #203152; padding: 14px; border-radius: 8px; margin: 12px 0;">
                    <div style="font-size: 11px; color: var(--text-muted);">BANCO BHD REPÚBLICA DOMINICANA</div>
                    <div style="font-family: 'JetBrains Mono', monospace; font-size: 18px; color: var(--accent-green); font-weight: bold;">
                        {BHD_CUENTA}
                    </div>
                    <div style="font-size: 12px; color: var(--text-muted); margin-top: 4px;">Titular: {TITULAR}</div>
                    <div style="font-size: 11px; color: var(--accent-cyan); margin-top: 2px;">{CONTACTO}</div>
                </div>
                <a href="/api/contrato/preview" class="btn" style="width:100%; text-align:center; background:#182947; color:white;">VER MODELO DE CONTRATO B4</a>
            </div>
        </div>
    </div>

    <script>
        const infoPaises = {json.dumps(JURISDICCIONES)};

        function actualizarInfoPais() {{
            const p = document.getElementById("jurisdiccion").value;
            const data = infoPaises[p];
            document.getElementById("pais-info").innerHTML = `
                <b>Marco Procesal Compras:</b> <span style="color:#00d8f6;">${{data.ley_compras}}</span><br>
                <b>Régimen Antilavado / AML:</b> <span style="color:#00f090;">${{data.ley_antilavado}}</span><br>
                <b>Estándar de Auditoría:</b> <span style="color:#ffb800;">${{data.auditoria_estandar}}</span><br>
                <b>Umbral Compras Menores:</b> <b>${{data.moneda}} ${{data.umbral_compras_menores.toLocaleString()}}</b> |
                <b>Autoridades:</b> ${{data.autoridades.join(', ')}}
            `;
        }}

        function ejecutarModuloIndividual(moduloId) {{
            const pais = document.getElementById("jurisdiccion").value;
            const term = document.getElementById("terminal-out");
            const st = document.getElementById("status-bar");
            st.innerHTML = "⏳ Ejecutando análisis individual para [" + moduloId + "] bajo normativa de " + infoPaises[pais].pais + "...";
            term.innerHTML = "[INICIANDO MÓDULO INDEPENDIENTE CON REGISTRO EN AUDIT TRAIL]...\\n";

            fetch('/api/v8/ejecutar-modulo/' + moduloId, {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{ pais: pais }})
            }})
            .then(res => res.json())
            .then(data => {{
                st.innerHTML = "✅ Módulo " + moduloId + " completado con trazabilidad criptográfica.";
                term.innerHTML = JSON.stringify(data, null, 2);
            }})
            .catch(err => {{
                st.innerHTML = "❌ Error en análisis";
                term.innerHTML = "Error: " + err;
            }});
        }}

        function ejecutarAuditoriaConsolidada() {{
            const pais = document.getElementById("jurisdiccion").value;
            const term = document.getElementById("terminal-out");
            const st = document.getElementById("status-bar");

            const modulosActivos = [];
            document.querySelectorAll('.chk-active-mod:checked').forEach(c => modulosActivos.push(c.value));

            st.innerHTML = "⏳ Ensamblando Dictamen Consolidado con " + modulosActivos.length + " módulos reales...";
            term.innerHTML = "[EJECUTANDO ORQUESTADOR FORENSE BAJO AUDIT INTELLIGENCE USA]...\\n";

            fetch('/api/v8/forensic-inspect', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{ pais: pais, modulos: modulosActivos }})
            }})
            .then(res => res.json())
            .then(data => {{
                st.innerHTML = "✅ Dictamen Consolidado Finalizado. Riesgo Compuesto: " + data.score_riesgo_consolidado + "/100 (" + data.nivel_riesgo_global + ")";
                term.innerHTML = JSON.stringify(data, null, 2);
            }})
            .catch(err => {{
                st.innerHTML = "❌ Error en consolidación";
                term.innerHTML = "Error: " + err;
            }});
        }}

        actualizarInfoPais();
    </script>
</body>
</html>
"""
    )


# ==============================================================================
# RUTAS DE INTERFAZ Y MONITOREO (/ , /v8 , /m8 , /healthz + FALLBACK 404)
# ==============================================================================
def _resolver_vista_consola(etiqueta="V10"):
    if etiqueta == "V10" and os.path.exists("index.html"):
        with open("index.html", "r", encoding="utf-8") as f:
            return render_template_string(f.read())
    return render_consola_html(etiqueta)


@app.route("/", methods=["GET"])
def home():
    return _resolver_vista_consola("V10")


@app.route("/v8", methods=["GET"])
@app.route("/v8/", methods=["GET"])
@app.route("/m8", methods=["GET"])
def vista_v8_m8():
    return _resolver_vista_consola("V8 / M8")


@app.errorhandler(404)
def manejar_404_produccion(error):
    ruta = (request.path or "").lstrip("/")
    prefijos_tecnicos = (
        "api/",
        "healthz",
        "upload",
        "activar-modulos",
        "b4/",
        "static/",
        "uploads/",
        "exports/",
        "evidence/",
    )
    tiene_extension = "." in os.path.basename(ruta)

    if request.method == "GET" and not tiene_extension and not ruta.startswith(prefijos_tecnicos):
        etiqueta = "V8 / M8" if ruta.startswith(("v8", "m8")) else "V10"
        return _resolver_vista_consola(etiqueta), 200

    if ruta.startswith("api/") or ruta == "healthz":
        return jsonify({"error": "Endpoint no encontrado", "ruta": request.path}), 404

    return render_template_string(
        """
        <!DOCTYPE html>
        <html lang="es">
        <head>
            <meta charset="UTF-8">
            <title>Ruta no encontrada - BASA Forensic Intelligence</title>
            <style>
                body { background: #f4f6f9; color: #111827; font-family: sans-serif; padding: 40px; }
                .box { max-width: 640px; margin: auto; background: #ffffff; border: 1px solid #d1d5db; border-radius: 10px; padding: 28px; }
                a { display: inline-block; margin-top: 14px; margin-right: 10px; padding: 10px 16px; background: #111827; color: #ffffff; text-decoration: none; border-radius: 6px; font-weight: 600; }
            </style>
        </head>
        <body>
            <div class="box">
                <h2>Recurso no encontrado (404)</h2>
                <p>La ruta solicitada (<code>{{ ruta }}</code>) no existe en el servidor.</p>
                <a href="/">Ir a Consola Principal (/)</a>
                <a href="/v8">Ir a Consola /v8</a>
            </div>
        </body>
        </html>
        """,
        ruta=request.path,
    ), 404


@app.route("/healthz", methods=["GET"])
def healthz():
    return jsonify(
        {
            "status": "OPERATIONAL",
            "service": "BASA_V7_CORE",
            "engine": "BASA V10 USA & GLOBAL AUDIT INTELLIGENCE",
            "rutas_activas": ["/", "/v8", "/v8/", "/m8", "/activar-modulos", "/upload", "/healthz"],
            "modulos_activos": len(MODULOS_ENTERPRISE),
            "jurisdicciones": list(JURISDICCIONES.keys()),
            "bhd_cuenta": BHD_CUENTA,
            "titular": TITULAR,
            "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
    ), 200


@app.route("/api/jurisdicciones", methods=["GET"])
def get_jurisdicciones():
    return jsonify(JURISDICCIONES), 200


@app.route("/api/modulos", methods=["GET"])
def get_modulos():
    return jsonify(MODULOS_ENTERPRISE), 200


@app.route("/api/config/whatsapp", methods=["GET", "POST"])
def config_whatsapp():
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        if request.method == "POST":
            datos = request.get_json(silent=True) or {}
            num_rd = str(datos.get("whatsapp_principal", "18297717390")).strip()
            num_usa = str(datos.get("whatsapp_secundario_usa", "")).strip()
            activo = 1 if datos.get("activo", True) else 0
            cursor.execute(
                """
                UPDATE configuracion_notificaciones
                SET whatsapp_principal = ?, whatsapp_secundario_usa = ?, activo = ?
                WHERE id = 1
                """,
                (num_rd, num_usa, activo),
            )
            conn.commit()
        cursor.execute(
            "SELECT whatsapp_principal, whatsapp_secundario_usa, activo FROM configuracion_notificaciones WHERE id = 1"
        )
        row = cursor.fetchone()

    return jsonify(
        {
            "whatsapp_principal": row[0],
            "whatsapp_secundario_usa": row[1],
            "activo": bool(row[2]),
        }
    ), 200


# ==============================================================================
# ENDPOINT DE CARGA MÚLTIPLE, ANÁLISIS FORENSE Y SELLADO SHA-256
# ==============================================================================
@app.route("/upload", methods=["POST"])
def upload_files():
    if "file" not in request.files:
        return jsonify({"error": "No se detectó el campo 'file' en la solicitud."}), 400

    archivos = request.files.getlist("file")
    categoria = str(request.form.get("tipo_documento", "Evidencia_General")).strip()
    jurisdiccion = str(request.form.get("jurisdiccion", "DO")).upper().strip()

    if not archivos or all(not a.filename for a in archivos):
        return jsonify({"error": "Debe seleccionar al menos un archivo válido."}), 400

    resultados_custodia = []
    normativa_validacion = (
        f"Guía de la Cámara de Cuentas | {JURISDICCIONES.get(jurisdiccion, JURISDICCIONES['DO'])['auditoria_estandar']}"
    )
    fecha_registro = datetime.datetime.now(datetime.timezone.utc).isoformat()

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        for archivo in archivos:
            if not archivo or not archivo.filename:
                continue
            nombre_seguro = os.path.basename(archivo.filename)
            contenido_bytes = archivo.read()
            hash_sha256 = hashlib.sha256(contenido_bytes).hexdigest()

            ruta_guardado = os.path.join("uploads", f"{hash_sha256[:12]}_{nombre_seguro}")
            with open(ruta_guardado, "wb") as f_out:
                f_out.write(contenido_bytes)

            nivel_riesgo, hallazgos = analizar_contenido_forense(contenido_bytes, nombre_seguro, jurisdiccion)

            cursor.execute(
                """
                INSERT INTO expedientes_custodia
                (fecha_registro, jurisdiccion, categoria, nombre_archivo, hash_sha256, tamano_bytes, nivel_riesgo, hallazgos_json, normativa_aplicada)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    fecha_registro,
                    jurisdiccion,
                    categoria,
                    nombre_seguro,
                    hash_sha256,
                    len(contenido_bytes),
                    nivel_riesgo,
                    json.dumps(hallazgos, ensure_ascii=False),
                    normativa_validacion,
                ),
            )

            resultados_custodia.append(
                {
                    "nombre_archivo": nombre_seguro,
                    "categoria": categoria,
                    "jurisdiccion": jurisdiccion,
                    "tamano_bytes": len(contenido_bytes),
                    "hash_sha256": hash_sha256,
                    "nivel_riesgo": nivel_riesgo,
                    "hallazgos": hallazgos,
                    "normativa_aplicada": normativa_validacion,
                    "enlace_whatsapp": generar_enlace_whatsapp(
                        f"Alerta BASA V10 [{jurisdiccion}] Archivo {nombre_seguro} Riesgo {nivel_riesgo} SHA256 {hash_sha256[:12]}"
                    ),
                }
            )
        conn.commit()

    return jsonify(
        {
            "estado": "ok",
            "total_archivos": len(resultados_custodia),
            "expedientes": resultados_custodia,
        }
    ), 200


@app.route("/activar-modulos")
def activar_modulos():
    mods_html = ""
    for key, m in MODULOS_ENTERPRISE.items():
        checked = "checked" if m.get("incluido") else ""
        disabled = "disabled" if m.get("incluido") else ""
        mods_html += f"""
        <div style='background:#101a2d; border:1px solid #223455; border-radius:8px; padding:12px; margin-bottom:10px; display:flex; justify-content:space-between; align-items:center;'>
            <div>
                <b style='color:#00f090; font-size:14px;'>{m['nombre']}</b><br>
                <span style='color:#8a99ad; font-size:12px;'>{m.get('desc')}</span><br>
                <span style='font-family:monospace; color:#00d8f6; font-size:13px;'>RD$ {m['precio']:,} / mes</span>
            </div>
            <div>
                <input type='checkbox' {checked} {disabled} value='{key}' onchange='recalcular()' class='chk-mod' style='width:22px; height:22px; cursor:pointer;'>
            </div>
        </div>
        """

    return render_template_string(
        f"""
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <title>Suscripción de Módulos Forenses - BASA V10</title>
    <style>
        body {{ background: #050811; color: #f0f4f8; font-family: sans-serif; padding: 25px; }}
        .card {{ background: #0b1120; border: 1px solid #1f2f4e; max-width: 920px; margin: auto; padding: 25px; border-radius: 12px; }}
        .btn {{ padding: 12px 20px; border-radius: 8px; border: none; font-weight: bold; cursor: pointer; text-decoration: none; }}
        .btn-green {{ background: #00f090; color: #04120a; width: 100%; font-size: 15px; margin-top: 15px; }}
        .input-box {{ width: 100%; padding: 10px; background: #060b17; border: 1px solid #1f2f4e; border-radius: 6px; color: white; margin: 6px 0 12px 0; }}
    </style>
</head>
<body>
    <div class="card">
        <h2 style="color:#00f090; margin-bottom: 10px;">⚙️ Activación Modular y Licenciamiento Audit Intelligence</h2>
        <p style="color:#8ca2bf; margin-bottom: 20px; font-size: 14px;">Configure el alcance de las capacidades periciales que integrará su firma:</p>

        {mods_html}

        <div style="background:#111a2e; border:1px solid #203152; padding:18px; border-radius:8px; margin-top:15px;">
            <h3 style="color:#00d8f6; margin-bottom: 10px;">Datos de Facturación Corporativa</h3>
            <label style="font-size: 13px;">Firma Auditora o Institución:</label>
            <input type="text" id="empresa" class="input-box" placeholder="Ej: Baldera Santos y Asociados, SRL / Firma Forense">
            <label style="font-size: 13px;">RNC / EIN / Tax ID:</label>
            <input type="text" id="rnc" class="input-box" placeholder="Ej: 131-00000-0">
            <div id="fact-box" style="font-family: monospace; font-size: 13px; color: #d0e2ff; margin-top: 10px;">Calculando cotización...</div>
        </div>

        <button class="btn btn-green" onclick="activarLicencia()">✅ EMITIR ORDEN DE LICENCIA Y FIRMAR DIGITALMENTE</button>
        <div id="resultado" style="display:none; margin-top:15px; background:#072118; border:1px solid #00f090; padding:15px; border-radius:8px; font-family: monospace; font-size: 13px;"></div>
    </div>

    <script>
        let modulos = ['B4_BASE'];

        function recalcular() {{
            modulos = ['B4_BASE'];
            document.querySelectorAll('.chk-mod:checked').forEach(c => {{
                if(c.value !== 'B4_BASE') modulos.push(c.value);
            }});

            fetch('/api/facturacion', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{ modulos: modulos }})
            }})
            .then(r => r.json())
            .then(d => {{
                document.getElementById('fact-box').innerHTML = `
                    Módulos: ${{d.modulos.length}} | Mensualidad: RD$ ${{d.total_mensual.toLocaleString()}}<br>
                    <b>Primer Cobro Prorrateado (${{d.dias_restantes_mes}} días):</b> <span style="color:#00f090;">RD$ ${{d.primer_pago_prorrateado.toLocaleString()}}</span><br>
                    Cuenta Bancaria: BHD {BHD_CUENTA} ({TITULAR})
                `;
            }});
        }}

        function activarLicencia() {{
            const emp = document.getElementById('empresa').value || 'Firma Auditora Independiente';
            const rnc = document.getElementById('rnc').value || '000000000';

            fetch('/api/activar', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{ modulos: modulos, empresa: emp, rnc: rnc, pais: 'GLOBAL' }})
            }})
            .then(r => r.json())
            .then(d => {{
                const res = document.getElementById('resultado');
                res.style.display = 'block';
                res.innerHTML = `
                    <b>No. Contrato Digital:</b> ${{d.contrato_id}}<br>
                    <b>Monto de Liquidación Inicial:</b> RD$ ${{d.facturacion.primer_pago_prorrateado.toLocaleString()}}<br>
                    <b>Hash SHA-256 de Custodia:</b> ${{d.hash_seguridad}}<br><br>
                    <a href="/api/contrato/descargar/${{d.contrato_id}}" class="btn" style="background:#00d8f6; color:black; padding:8px 14px;">Descargar Dictamen Certificado</a>
                `;
            }});
        }}
        recalcular();
    </script>
</body>
</html>
"""
    )


# ==============================================================================
# ENDPOINT DE EJECUCIÓN INDEPENDIENTE (CON REGISTRO DE TRAZABILIDAD)
# ==============================================================================
@app.route("/api/v8/ejecutar-modulo/<modulo_id>", methods=["POST"])
def api_ejecutar_modulo_individual(modulo_id):
    data = request.get_json(silent=True) or {}
    cod_pais = str(data.get("pais", "US")).upper()
    config_pais = JURISDICCIONES.get(cod_pais, JURISDICCIONES["US"])
    u = config_pais["umbral_compras_menores"]

    hash_input = calcular_hash_objeto(data)
    id_ejecucion = f"EXEC-IND-{modulo_id}-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}"

    if modulo_id in ["B4_BASE", "M1_BENFORD"]:
        trx = data.get("transacciones") or [
            {"id": f"T-{i}", "monto": round(u * mult, 2), "fecha": "2026-03-01"}
            for i, mult in enumerate([1.1, 1.4, 1.8, 2.1, 2.8, 3.1, 4.2, 5.1, 6.8, 7.9, 8.9, 9.5] * 3)
        ]
        resultado = ForensicAuditEngine.ejecutar_benford(trx)

    elif modulo_id == "M2_FRACCIONAMIENTO":
        trx = data.get("transacciones") or [
            {"id": "TRX-01", "fecha": "2026-03-01", "monto": u * 0.95, "rnc_proveedor": "PROV-ALPHA", "ncf": "F-001"},
            {"id": "TRX-02", "fecha": "2026-03-03", "monto": u * 0.98, "rnc_proveedor": "PROV-ALPHA", "ncf": "F-002"},
            {"id": "TRX-03", "fecha": "2026-03-05", "monto": u * 0.90, "rnc_proveedor": "PROV-ALPHA", "ncf": "F-003"},
        ]
        resultado = ForensicAuditEngine.detector_fraccionamiento(trx, config_pais)

    elif modulo_id == "M3_EMPRESAS_ESPEJO":
        provs = data.get("proveedores") or [
            {
                "rnc": "PROV-ALPHA",
                "nombre": "Consorcio Infraestructura LLC",
                "direccion": "Suite 400 Wall St, NY",
                "cuenta_bancaria": "CTA-99011-B",
            },
            {
                "rnc": "PROV-GAMMA",
                "nombre": "Global Logistics Services",
                "direccion": "Suite 400 Wall St, NY",
                "cuenta_bancaria": "CTA-99011-B",
            },
        ]
        resultado = ForensicAuditEngine.detector_empresas_espejo(provs, config_pais)

    elif modulo_id == "M4_CONFLICTO_INTERES":
        funcionarios = data.get("funcionarios") or [
            {"nombre": "John Davis Smith", "cargo": "Chief Procurement Officer"},
            {"nombre": "Robert Taylor", "cargo": "Senior Evaluation Analyst"},
        ]
        provs = data.get("proveedores") or [
            {"nombre": "Davis Technologies LLC", "socios": ["John Davis Smith", "Mark Wilson"]},
            {"nombre": "Taylor Global Consulting", "socios": ["David Taylor"]},
        ]
        resultado = ForensicAuditEngine.detector_conflicto_interes(funcionarios, provs)

    elif modulo_id == "M5_NOMINA_FANTASMA":
        nomina = data.get("nomina") or [
            {"id": "EMP-01", "nombre": "Arthur Vance", "estado": "DESVINCULADO", "sueldo": 95000, "cuenta_bancaria": "ACH-1102"},
            {"id": "EMP-02", "nombre": "Edward Miller", "estado": "ACTIVO", "sueldo": 85000, "cuenta_bancaria": "ACH-9944"},
            {"id": "EMP-03", "nombre": "Sarah Miller", "estado": "ACTIVO", "sueldo": 85000, "cuenta_bancaria": "ACH-9944"},
        ]
        resultado = ForensicAuditEngine.auditoria_nomina_fantasma(nomina)

    elif modulo_id == "M6_EVASION_FISCAL":
        f_compras = data.get("facturas_compras") or [
            {"ncf": "INV-IRS-9988", "monto_facturado": u * 5.0},
            {"ncf": "INV-IRS-7711", "monto_facturado": 500000.0},
        ]
        f_ventas = data.get("facturas_ventas") or []
        resultado = ForensicAuditEngine.detector_inconsistencias_fiscales(f_compras, f_ventas, config_pais)

    elif modulo_id == "M7_DESVIO_FONDOS":
        flujo = data.get("transacciones_flujo") or [
            {"fecha": "2026-03-01", "monto": 2500000.0, "cuenta_origen": "TREASURY-DISBURSEMENT", "cuenta_destino": "INTERMEDIARY-ACC"},
            {"fecha": "2026-03-02", "monto": 2480000.0, "cuenta_origen": "INTERMEDIARY-ACC", "cuenta_destino": "PANAMA-OFFSHORE-HOLDING"},
        ]
        resultado = ForensicAuditEngine.detector_desvio_fondos(flujo, config_pais)

    elif modulo_id in ["M8_QUERELLA_AI", "M8_FORENSE_INDEPENDIENTE"]:
        resultado = ForensicAuditEngine.generador_querella_penal({"dictamen_pericial_id": id_ejecucion}, config_pais)

    elif modulo_id == "M14_DGII_ITBIS":
        resultado = {
            "modulo": "M14_DGII_ITBIS",
            "estado": "ACTIVO",
            "estandar_aplicado": "Código Tributario Ley 11-92 / Formatos 606-607-608 / e-CF",
            "score_riesgo": 25,
            "url_externa": MODULOS_ENTERPRISE["M14_DGII_ITBIS"].get("url_externa", "https://streamlit.app"),
            "conclusion": "Módulo DGII / ITBIS listo para sincronización en /api/sync_dgii.",
        }

    else:
        return jsonify({"error": f"Módulo [{modulo_id}] no válido"}), 400

    resultado["id_ejecucion"] = id_ejecucion
    resultado["jurisdiccion"] = config_pais["pais"]
    resultado["timestamp_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    hash_resultado = calcular_hash_objeto(resultado)
    resultado["hash_evidencia_sha256"] = hash_resultado

    score = safe_float(resultado.get("score_riesgo", resultado.get("score_anomalia", 0)))
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT OR REPLACE INTO trazabilidad_pericial
            (id_ejecucion, tipo_ejecucion, modulo_o_conjunto, pais, fecha_utc, score_riesgo, hash_input, hash_resultado, payload_resultado)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                id_ejecucion,
                "INDIVIDUAL",
                modulo_id,
                cod_pais,
                resultado["timestamp_utc"],
                score,
                hash_input,
                hash_resultado,
                json.dumps(resultado, ensure_ascii=False),
            ),
        )
        conn.commit()

    return jsonify(resultado)


# ==============================================================================
# ENDPOINT DE AUDITORÍA CONSOLIDADA Y DINÁMICA (SEGÚN MÓDULOS REALES)
# ==============================================================================
@app.route("/api/v8/forensic-inspect", methods=["POST"])
def api_forensic_inspect():
    data = request.get_json(silent=True) or {}
    cod_pais = str(data.get("pais", "US")).upper()
    config_pais = JURISDICCIONES.get(cod_pais, JURISDICCIONES["US"])

    modulos_solicitados = data.get("modulos")
    if not modulos_solicitados or not isinstance(modulos_solicitados, list):
        modulos_solicitados = list(MODULOS_ENTERPRISE.keys())

    u = config_pais["umbral_compras_menores"]
    id_consolidado = f"DICTAMEN-CONS-{cod_pais}-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}"
    hash_input = calcular_hash_objeto(data)

    transacciones = data.get("transacciones") or [
        {"id": "TRX-01", "fecha": "2026-03-01", "monto": u * 0.95, "rnc_proveedor": "PROV-ALPHA", "ncf": "F-001"},
        {"id": "TRX-02", "fecha": "2026-03-03", "monto": u * 0.98, "rnc_proveedor": "PROV-ALPHA", "ncf": "F-002"},
        {"id": "TRX-03", "fecha": "2026-03-05", "monto": u * 0.92, "rnc_proveedor": "PROV-ALPHA", "ncf": "F-003"},
        {"id": "TRX-04", "fecha": "2026-03-10", "monto": u * 12.0, "rnc_proveedor": "PROV-BETA", "ncf": "F-004"},
    ]
    for idx, mult in enumerate([1.1, 1.4, 1.8, 2.1, 2.8, 3.1, 4.2, 5.1, 6.8, 7.9, 8.9, 9.5] * 3):
        transacciones.append(
            {"id": f"TRX-SYNTH-{idx}", "fecha": "2026-03-15", "monto": round(u * mult, 2), "rnc_proveedor": "PROV-DELTA"}
        )

    proveedores = data.get("proveedores") or [
        {
            "rnc": "PROV-ALPHA",
            "nombre": "Consorcio Infraestructura LLC",
            "direccion": "Suite 400 Wall St, NY",
            "cuenta_bancaria": "CTA-99011-B",
            "socios": ["John Davis Smith"],
        },
        {
            "rnc": "PROV-GAMMA",
            "nombre": "Global Logistics Services",
            "direccion": "Suite 400 Wall St, NY",
            "cuenta_bancaria": "CTA-99011-B",
            "socios": ["Robert Davis Smith"],
        },
    ]

    funcionarios = data.get("funcionarios") or [{"nombre": "John Davis Smith", "cargo": "Chief Procurement Officer"}]

    nomina = data.get("nomina") or [
        {"id": "EMP-01", "nombre": "Arthur Vance", "estado": "DESVINCULADO", "sueldo": 95000, "cuenta_bancaria": "ACH-1102"},
        {"id": "EMP-02", "nombre": "Edward Miller", "estado": "ACTIVO", "sueldo": 85000, "cuenta_bancaria": "ACH-1102"},
    ]

    facturas_compras = data.get("facturas_compras") or [{"ncf": "INV-APOCRYPHAL-01", "monto_facturado": u * 8.0}]
    facturas_ventas = data.get("facturas_ventas") or []

    flujo_bancario = data.get("flujo_bancario") or [
        {"fecha": "2026-03-01", "monto": u * 10.0, "cuenta_origen": "TREASURY-DISBURSEMENT", "cuenta_destino": "INTERMEDIARY-ACC"},
        {"fecha": "2026-03-02", "monto": u * 9.8, "cuenta_origen": "INTERMEDIARY-ACC", "cuenta_destino": "PANAMA-OFFSHORE-HOLDING"},
    ]

    reportes_individuales = {}
    scores_modulos = []

    if "M1_BENFORD" in modulos_solicitados or "B4_BASE" in modulos_solicitados:
        r_m1 = ForensicAuditEngine.ejecutar_benford(transacciones)
        reportes_individuales["M1_BENFORD"] = r_m1
        scores_modulos.append(r_m1.get("score_anomalia", 0))

    if "M2_FRACCIONAMIENTO" in modulos_solicitados:
        r_m2 = ForensicAuditEngine.detector_fraccionamiento(transacciones, config_pais)
        reportes_individuales["M2_FRACCIONAMIENTO"] = r_m2
        scores_modulos.append(r_m2.get("score_riesgo", 0))

    if "M3_EMPRESAS_ESPEJO" in modulos_solicitados:
        r_m3 = ForensicAuditEngine.detector_empresas_espejo(proveedores, config_pais)
        reportes_individuales["M3_EMPRESAS_ESPEJO"] = r_m3
        scores_modulos.append(r_m3.get("score_riesgo", 0))

    if "M4_CONFLICTO_INTERES" in modulos_solicitados:
        r_m4 = ForensicAuditEngine.detector_conflicto_interes(funcionarios, proveedores)
        reportes_individuales["M4_CONFLICTO_INTERES"] = r_m4
        scores_modulos.append(r_m4.get("score_riesgo", 0))

    if "M5_NOMINA_FANTASMA" in modulos_solicitados:
        r_m5 = ForensicAuditEngine.auditoria_nomina_fantasma(nomina)
        reportes_individuales["M5_NOMINA_FANTASMA"] = r_m5
        scores_modulos.append(r_m5.get("score_riesgo", 0))

    if "M6_EVASION_FISCAL" in modulos_solicitados:
        r_m6 = ForensicAuditEngine.detector_inconsistencias_fiscales(facturas_compras, facturas_ventas, config_pais)
        reportes_individuales["M6_EVASION_FISCAL"] = r_m6
        scores_modulos.append(r_m6.get("score_riesgo", 0))

    if "M7_DESVIO_FONDOS" in modulos_solicitados:
        r_m7 = ForensicAuditEngine.detector_desvio_fondos(flujo_bancario, config_pais)
        reportes_individuales["M7_DESVIO_FONDOS"] = r_m7
        scores_modulos.append(r_m7.get("score_riesgo", 0))

    if "M8_QUERELLA_AI" in modulos_solicitados or "M8_FORENSE_INDEPENDIENTE" in modulos_solicitados:
        r_m8 = ForensicAuditEngine.generador_querella_penal({"dictamen_pericial_id": id_consolidado}, config_pais)
        reportes_individuales["M8_QUERELLA_AI"] = r_m8

    correlaciones = []
    tiene_fraccionamiento = reportes_individuales.get("M2_FRACCIONAMIENTO", {}).get("total_hallazgos", 0) > 0
    tiene_espejo = reportes_individuales.get("M3_EMPRESAS_ESPEJO", {}).get("total_anomalias", 0) > 0
    tiene_conflicto = reportes_individuales.get("M4_CONFLICTO_INTERES", {}).get("total_conflictos", 0) > 0
    tiene_desvio = reportes_individuales.get("M7_DESVIO_FONDOS", {}).get("total_alertas", 0) > 0

    if tiene_fraccionamiento and tiene_espejo:
        correlaciones.append(
            "CONSPIRACIÓN DE CONTRATACIÓN PÚBLICA: Coincidencia de fraccionamiento deliberado con empresas pantalla coludidas."
        )
    if tiene_espejo and tiene_conflicto:
        correlaciones.append(
            "BID-RIGGING CON BENEFICIARIO INTERNO: Empresas oferentes vinculadas entre sí y asociadas familiarmente a la unidad de compras."
        )
    if tiene_fraccionamiento and tiene_desvio:
        correlaciones.append(
            "LAVADO ESTRUCTURADO: Fondos obtenidos por fraccionamiento extraídos hacia cuentas extraterritoriales."
        )

    if scores_modulos:
        score_promedio = sum(scores_modulos) / len(scores_modulos)
        bonus_correlacion = len(correlaciones) * 10
        score_consolidado = min(100.0, round(score_promedio + bonus_correlacion, 1))
    else:
        score_consolidado = 0.0

    fecha_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()

    dictamen_consolidado = {
        "dictamen_pericial_id": id_consolidado,
        "tipo": "DICTAMEN_CONSOLIDADO_INTERLINKED",
        "jurisdiccion": config_pais["pais"],
        "codigo_pais": cod_pais,
        "fecha_utc": fecha_utc,
        "modulos_utilizados_reales": modulos_solicitados,
        "cantidad_modulos_activos": len(modulos_solicitados),
        "score_riesgo_consolidado": score_consolidado,
        "nivel_riesgo_global": (
            "CRÍTICO (INDICIOS PENALES ESTRUCTURADOS)"
            if score_consolidado >= 60
            else ("MODERADO" if score_consolidado >= 30 else "BAJO / CONFORME")
        ),
        "analisis_entrelazado_correlaciones": correlaciones,
        "reportes_individuales_por_modulo": reportes_individuales,
        "marco_legal_aplicable": {
            "estandar_auditoria": config_pais["auditoria_estandar"],
            "ley_compras": config_pais["ley_compras"],
            "prevencion_lavado": config_pais["ley_antilavado"],
            "autoridades_destinatarias": config_pais["autoridades"],
        },
        "recomendacion_procesal": (
            f"Remitir este dictamen certificado con la cadena de custodia SHA-256 a {', '.join(config_pais['autoridades'])} "
            f"por violaciones a {config_pais['ley_compras']} y {config_pais['ley_antilavado']}."
        ),
    }

    hash_resultado = calcular_hash_objeto(dictamen_consolidado)
    dictamen_consolidado["hash_cadena_custodia_sha256"] = hash_resultado

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT OR REPLACE INTO trazabilidad_pericial
            (id_ejecucion, tipo_ejecucion, modulo_o_conjunto, pais, fecha_utc, score_riesgo, hash_input, hash_resultado, payload_resultado)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                id_consolidado,
                "CONSOLIDADA",
                ",".join(modulos_solicitados),
                cod_pais,
                fecha_utc,
                score_consolidado,
                hash_input,
                hash_resultado,
                json.dumps(dictamen_consolidado, ensure_ascii=False),
            ),
        )
        conn.commit()

    return jsonify(dictamen_consolidado)


@app.route("/api/facturacion", methods=["POST"])
def api_facturacion():
    data = request.get_json(silent=True) or {}
    mods = data.get("modulos", ["B4_BASE"])
    res = calcular_facturacion(mods)
    res["bhd"] = BHD_CUENTA
    res["titular"] = TITULAR
    return jsonify(res)


@app.route("/api/activar", methods=["POST"])
def api_activar():
    data = request.get_json(silent=True) or {}
    pais = str(data.get("pais", "GLOBAL")).upper()
    contrato_id = f"CTR-B4-{pais}-{datetime.datetime.now().strftime('%Y%m%d-%H%M%S')}"
    modulos = data.get("modulos", ["B4_BASE"])
    fact = calcular_facturacion(modulos)

    empresa = str(data.get("empresa", "Firma Auditora")).strip()
    rnc = str(data.get("rnc", "000000000")).strip()

    contrato_payload = f"{contrato_id}|{empresa}|{rnc}|{fact['total_mensual']}"
    hash_seguridad = hashlib.sha256(contrato_payload.encode()).hexdigest()
    fecha_iso = datetime.datetime.now().isoformat()

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT OR REPLACE INTO contratos (contrato_id, empresa, rnc, pais, modulos, total_mensual, primer_pago, hash_seguridad, fecha)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                contrato_id,
                empresa,
                rnc,
                pais,
                ",".join(fact["modulos"]),
                fact["total_mensual"],
                fact["primer_pago_prorrateado"],
                hash_seguridad,
                fecha_iso,
            ),
        )
        conn.commit()

    return jsonify(
        {
            "contrato_id": contrato_id,
            "facturacion": fact,
            "hash_seguridad": hash_seguridad,
            "bhd": BHD_CUENTA,
            "titular": TITULAR,
        }
    )


@app.route("/api/contrato/preview")
def contrato_preview():
    doc = f"""================================================================================
CONTRATO INTERNACIONAL DE LICENCIA FORENSE BIG FOUR - BASA V10
================================================================================
FECHA DE EMISIÓN: {datetime.datetime.now().strftime('%d/%m/%Y %H:%M:%S')}
PROVEEDOR TECNOLÓGICO: BASA FORENSIC INTELLIGENCE (Titular: {TITULAR})
CUENTA RECEPTORA BHD: {BHD_CUENTA}
CONTACTO OFICIAL: {CONTACTO}

COBERTURA: PCAOB AS 2401, AICPA SAS 145, ISA 240, INTOSAI ISSAI 5270, LEY RD 340-06 / 155-17.
================================================================================
"""
    buf = io.BytesIO(doc.encode("utf-8"))
    return send_file(buf, mimetype="text/plain", as_attachment=True, download_name="CONTRATO_BASA_PREVIEW.txt")


@app.route("/api/contrato/descargar/<contrato_id>")
def contrato_descargar(contrato_id):
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT empresa, rnc, pais, modulos, total_mensual, primer_pago, hash_seguridad, fecha FROM contratos WHERE contrato_id = ?",
            (contrato_id,),
        )
        row = cursor.fetchone()

    if not row:
        return jsonify({"error": "Contrato no localizado en bóveda"}), 404

    empresa, rnc, pais, modulos, total_m, primer_pago, hash_s, fecha = row

    doc = f"""================================================================================
CERTIFICACIÓN PERICIAL DE LICENCIA DIGITAL - BASA GLOBAL V10
IDENTIFICADOR ÚNICO: {contrato_id}
HASH SHA-256: {hash_s}
FECHA REGISTRO: {fecha}
================================================================================
CLIENTE: {empresa} | TAX ID: {rnc}
MÓDULOS ACTIVOS: {modulos}
MENSUALIDAD: RD$ {total_m:,.2f} | PRIMER PAGO: RD$ {primer_pago:,.2f}
CUENTA BHD: {BHD_CUENTA} | TITULAR: {TITULAR}
"""
    buf = io.BytesIO(doc.encode("utf-8"))
    return send_file(buf, mimetype="text/plain", as_attachment=True, download_name=f"{contrato_id}_CERTIFICADO.txt")


@app.route("/b4/descargar/todo")
def b4_descargar_todo():
    memory_file = io.BytesIO()
    with zipfile.ZipFile(memory_file, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "01_DICTAMEN_GLOBAL_TRAZABLE.txt",
            f"INFORME PERICIAL Y CADENA DE CUSTODIA BASA V10\n"
            f"Titular Oficial: {TITULAR} (BHD: {BHD_CUENTA})\n"
            f"Fecha UTC: {datetime.datetime.now(datetime.timezone.utc).isoformat()}\n"
            f"Estándares: PCAOB AS 2401 / ISA 240 / INTOSAI ISSAI 5270 / Ley 340-06\n",
        )

        zf.writestr(
            "02_TRAZABILIDAD_AUDIT_TRAIL.csv",
            "ID_EJECUCION,TIPO,MODULOS,PAIS,FECHA_UTC,SCORE_RIESGO,HASH_SHA256\n"
            f"AUDIT-001,CONSOLIDADA,TODOS,US,{datetime.datetime.now(datetime.timezone.utc).isoformat()},85.5,{hashlib.sha256(b'AUDIT_TRAIL_PROOF').hexdigest()}\n",
        )

    memory_file.seek(0)
    return send_file(memory_file, mimetype="application/zip", as_attachment=True, download_name="EXPEDIENTE_FORENSE_V10.zip")


@app.route("/api/sync_dgii", methods=["POST"])
def api_sync_dgii():
    try:
        data = request.get_json(force=True) or {}
        rnc = str(data.get("empresa_rnc", "SIN_RNC"))
        razon = str(data.get("razon_social", "EMPRESA DGII"))
        registros = data.get("registros", [])
        raw_str = json.dumps(data, sort_keys=True, ensure_ascii=False)
        hash_sha = hashlib.sha256(raw_str.encode("utf-8")).hexdigest()

        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                """
                INSERT INTO dgii_cloud_ledger (empresa_rnc, razon_social, total_registros, payload_json, sha256_hash, fecha_sync)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (rnc, razon, len(registros), raw_str, hash_sha, datetime.datetime.now(datetime.timezone.utc).isoformat()),
            )
            conn.commit()

        logger.info(f"[M14 SYNC OK] RNC={rnc} | Registros={len(registros)} | SHA256={hash_sha[:16]}")
        return jsonify(
            {
                "status": "ok",
                "mensaje": f"Sincronizado en Bóveda Render ({len(registros)} operaciones DGII)",
                "sha256": hash_sha,
            }
        ), 200
    except Exception as e:
        logger.error(f"Error en /api/sync_dgii: {e}")
        return jsonify({"status": "error", "detalle": str(e)}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port, debug=False)
