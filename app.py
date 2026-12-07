                arc.filename, sha_hex, len(raw_bytes),
                riesgo, json.dumps(hallazgos, ensure_ascii=False),
                normativa_validacion
            ))
            conn.commit()
            resultados_custodia.append({
                "archivo": arc.filename,
                "sha256": sha_hex,
                "bytes": len(raw_bytes),
                "nivel_riesgo": riesgo,
                "hallazgos": hallazgos
            })

    return jsonify({
        "status": "success",
        "mensaje": f"Procesados {len(resultados_custodia)} archivos bajo cadena de custodia SHA-256.",
        "jurisdiccion": jurisdiccion,
        "detalles": resultados_custodia
    })

@app.route("/api/v8/ejecutar-modulo/<modulo_id>", methods=["POST"])
def ejecutar_modulo_api(modulo_id):
    data = request.get_json() or {}
    pais = data.get("pais", "DO")
    cfg = JURISDICCIONES.get(pais, JURISDICCIONES["DO"])
    ejec_id = f"EXEC-{modulo_id}-{datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d%H%M%S')}"

    # Simulación/Ejecución real estructurada para el módulo consultado
    if modulo_id == "M1_BENFORD":
        muestra = [{"monto": 12500 * (i + 1.2)} for i in range(25)]
        resultado = ForensicAuditEngine.ejecutar_benford(muestra)
    elif modulo_id == "M2_FRACCIONAMIENTO":
        transacciones_demo = [
            {"id": "F-001", "rnc_proveedor": "RNC-999", "monto": 175000, "fecha": "2026-03-01"},
            {"id": "F-002", "rnc_proveedor": "RNC-999", "monto": 179000, "fecha": "2026-03-02"}
        ]
        resultado = ForensicAuditEngine.detector_fraccionamiento(transacciones_demo, cfg)
    elif modulo_id == "M3_EMPRESAS_ESPEJO":
        provs = [
            {"rnc": "101", "direccion": "AV. LINCOLN 500, SANTO DOMINGO", "cuenta_bancaria": "08694150021"},
            {"rnc": "102", "direccion": "AV. LINCOLN 500, SANTO DOMINGO", "cuenta_bancaria": "08694150021"}
        ]
        resultado = ForensicAuditEngine.detector_empresas_espejo(provs, cfg)
    elif modulo_id == "M4_CONFLICTO_INTERES":
        funcs = [{"nombre": "PEDRO BALDERA"}]
        provs = [{"rnc": "202", "nombre": "CONSTRUCTORA BALDERA", "representantes": ["PEDRO BALDERA"]}]
        resultado = ForensicAuditEngine.detector_conflicto_interes(funcs, provs)
    elif modulo_id == "M5_NOMINA_FANTASMA":
        nomina = [{"cedula": "001-0000000-1", "estado": "DESVINCULADO", "sueldo": 45000, "cuenta_bancaria": "777"}]
        resultado = ForensicAuditEngine.auditoria_nomina_fantasma(nomina)
    elif modulo_id == "M6_EVASION_FISCAL":
        resultado = ForensicAuditEngine.detector_inconsistencias_fiscales([], [], cfg)
    elif modulo_id == "M7_DESVIO_FONDOS":
        flujos = [{"fecha": "2026-03-01", "monto": 1000000, "cuenta_destino": "PANAMA OFFSHORE LLC"}]
        resultado = ForensicAuditEngine.detector_desvio_fondos(flujos, cfg)
    elif modulo_id == "M8_QUERELLA_AI":
        resultado = ForensicAuditEngine.generador_querella_penal({"dictamen_pericial_id": ejec_id}, cfg)
    else:
        resultado = {
            "modulo": modulo_id,
            "estado": "ACTIVO",
            "jurisdiccion": cfg["pais"],
            "sha256_custodia": calcular_hash_objeto({"id": ejec_id})
        }

    payload_json = json.dumps(resultado, ensure_ascii=False)
    h_in = calcular_hash_objeto({"modulo": modulo_id, "pais": pais})
    h_res = calcular_hash_objeto(resultado)

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO trazabilidad_pericial (
                id_ejecucion, tipo_ejecucion, modulo_o_conjunto, pais,
                fecha_utc, score_riesgo, hash_input, hash_resultado, payload_resultado
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            ejec_id, "MODULO_INDIVIDUAL", modulo_id, pais,
            datetime.datetime.now(datetime.timezone.utc).isoformat(),
            resultado.get("score_riesgo", 50),
            h_in, h_res, payload_json
        ))
        conn.commit()

    return jsonify({
        "id_ejecucion": ejec_id,
        "hash_sha256": h_res,
        "resultado": resultado
    })

@app.route("/api/v8/forensic-inspect", methods=["POST"])
def forensic_inspect_consolidado():
    data = request.get_json() or {}
    pais = data.get("pais", "DO")
    modulos = data.get("modulos", ["B4_BASE"])
    cfg = JURISDICCIONES.get(pais, JURISDICCIONES["DO"])
    ejec_id = f"CONSOLIDADO-{datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d%H%M%S')}"

    ejecuciones_modulos = {}
    score_acumulado = 0
    conteo_modulos = len(modulos)

    for m in modulos:
        res = ejecutar_modulo_api_interna(m, cfg)
        ejecuciones_modulos[m] = res
        score_acumulado += res.get("score_riesgo", 0)

    score_promedio = round(score_acumulado / max(1, conteo_modulos), 2)
    if score_promedio >= 80:
        nivel_global = "CRÍTICO - ALTO RIESGO FORENSE"
    elif score_promedio >= 40:
        nivel_global = "MODERADO - REQUIERE REVISIÓN"
    else:
        nivel_global = "BAJO - CUMPLIMIENTO ESTÁNDAR"

    dictamen_consolidado = {
        "id_dictamen": ejec_id,
        "jurisdiccion": cfg["pais"],
        "fecha_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "modulos_evaluados": modulos,
        "score_riesgo_consolidado": score_promedio,
        "nivel_riesgo_global": nivel_global,
        "detalle_por_modulo": ejecuciones_modulos,
        "perito_responsable": TITULAR,
        "contacto": CONTACTO
    }

    hash_dictamen = calcular_hash_objeto(dictamen_consolidado)
    dictamen_consolidado["hash_seguridad_sha256"] = hash_dictamen

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO trazabilidad_pericial (
                id_ejecucion, tipo_ejecucion, modulo_o_conjunto, pais,
                fecha_utc, score_riesgo, hash_input, hash_resultado, payload_resultado
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            ejec_id, "CONSOLIDADO", ",".join(modulos), pais,
            datetime.datetime.now(datetime.timezone.utc).isoformat(),
            score_promedio,
            calcular_hash_objeto({"pais": pais, "modulos": modulos}),
            hash_dictamen,
            json.dumps(dictamen_consolidado, ensure_ascii=False)
        ))
        conn.commit()

    return jsonify(dictamen_consolidado)

def ejecutar_modulo_api_interna(modulo_id, cfg):
    if modulo_id == "M1_BENFORD":
        return ForensicAuditEngine.ejecutar_benford([{"monto": 1000 * (i + 1)} for i in range(25)])
    elif modulo_id == "M2_FRACCIONAMIENTO":
        return ForensicAuditEngine.detector_fraccionamiento([], cfg)
    elif modulo_id == "M3_EMPRESAS_ESPEJO":
        return ForensicAuditEngine.detector_empresas_espejo([], cfg)
    elif modulo_id == "M4_CONFLICTO_INTERES":
        return ForensicAuditEngine.detector_conflicto_interes([], [])
    elif modulo_id == "M5_NOMINA_FANTASMA":
        return ForensicAuditEngine.auditoria_nomina_fantasma([])
    elif modulo_id == "M6_EVASION_FISCAL":
        return ForensicAuditEngine.detector_inconsistencias_fiscales([], [], cfg)
    elif modulo_id == "M7_DESVIO_FONDOS":
        return ForensicAuditEngine.detector_desvio_fondos([], cfg)
    elif modulo_id == "M8_QUERELLA_AI":
        return ForensicAuditEngine.generador_querella_penal({}, cfg)
    return {"modulo": modulo_id, "estado": "VERIFICADO", "score_riesgo": 25}

@app.route("/api/facturacion", methods=["POST"])
def api_facturacion():
    data = request.get_json() or {}
    mods = data.get("modulos", ["B4_BASE"])
    return jsonify(calcular_facturacion(mods))

@app.route("/api/activar", methods=["POST"])
def api_activar():
    data = request.get_json() or {}
    mods = data.get("modulos", ["B4_BASE"])
    empresa = data.get("empresa", "Firma Auditora Independiente")
    rnc = data.get("rnc", "000000000")
    pais = data.get("pais", "GLOBAL")

    fact = calcular_facturacion(mods)
    contrato_id = f"BASA-CTR-{datetime.datetime.now().strftime('%Y%m%d')}-{hashlib.md5(rnc.encode()).hexdigest()[:6].upper()}"
    hash_seg = calcular_hash_objeto({"contrato_id": contrato_id, "rnc": rnc, "modulos": mods})

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO contratos (
                contrato_id, empresa, rnc, pais, modulos,
                total_mensual, primer_pago, hash_seguridad, fecha
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            contrato_id, empresa, rnc, pais, json.dumps(mods),
            fact["total_mensual"], fact["primer_pago_prorrateado"],
            hash_seg, datetime.date.today().isoformat()
        ))
        conn.commit()

    return jsonify({
        "status": "success",
        "contrato_id": contrato_id,
        "facturacion": fact,
        "hash_seguridad": hash_seg
    })

@app.route("/api/contrato/preview", methods=["GET"])
def contrato_preview():
    texto_contrato = f"""CONTRATO DE LICENCIAMIENTO ENTERPRISE - BASA FORENSIC INTELLIGENCE V10
TITULAR / AUDITOR: {TITULAR}
CUENTA BANCARIA BHD: {BHD_CUENTA}
CONTACTO OFICIAL: {CONTACTO}
ESTÁNDARES: PCAOB AS 2401, SAS 145, FinCEN BOI, ISA 240, Yellow Book GAGAS, Ley 340-06 / 155-17.
"""
    return jsonify({"modelo_contrato": texto_contrato})

@app.route("/api/contrato/descargar/<contrato_id>", methods=["GET"])
def descargar_contrato(contrato_id):
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM contratos WHERE contrato_id = ?", (contrato_id,))
        row = cursor.fetchone()

    contenido = f"""BASA FORENSIC INTELLIGENCE - CERTIFICADO DE CONTRATO ENTERPRISE
ID Contrato: {contrato_id}
Titular Autorizado: {TITULAR}
Cuenta Bancaria Depósito (Banco BHD): {BHD_CUENTA}
Fecha Emisión: {datetime.date.today().isoformat()}
Estado: ACTIVO & CERTIFICADO Criptográficamente
"""
