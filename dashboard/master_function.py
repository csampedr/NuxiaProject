# master_function.py
import re

def funcion_maestra(texto):
    import re
    from datetime import date
    from difflib import SequenceMatcher

    resultado = {
        "lote": None,
        "fecha_fabricacion": None,
        "fecha_caducidad": None
    }

    # ------------------------------------------------------------------
    # Configuración: para otros idiomas o medicamentos, amplía estos conjuntos
    # (en mayúsculas, sin espacios ni símbolos, y con O en lugar de 0)
    # ------------------------------------------------------------------
    ETIQ_LOTE = ["LOT", "LOTE", "BATCH", "LOTNO", "LOTNR", "L", "LT"]
    ETIQ_FAB = ["MANUF", "MANUFACTURED", "MFG", "MFD", "MAN", "FAB", "FABRICACION",
                "PROD", "ELAB", "ELABORACION", "FABR"]
    ETIQ_CAD = ["EXP", "EXF", "EXPIRY", "EXPIRES", "CAD", "CADUCIDAD", "USEBY",
                "VTO", "VENC", "VENCIMIENTO", "BBE"]

    meses = {
        "ENE": 1, "ENERO": 1, "JAN": 1, "JANUARY": 1,
        "FEB": 2, "FEBRERO": 2, "FEBRUARY": 2,
        "MAR": 3, "MARZO": 3, "MARCH": 3,
        "ABR": 4, "ABRIL": 4, "APR": 4, "APRIL": 4,
        "MAY": 5, "MAYO": 5,
        "JUN": 6, "JUNIO": 6, "JUNE": 6,
        "JUL": 7, "JULIO": 7, "JULY": 7,
        "AGO": 8, "AGOSTO": 8, "AUG": 8, "AUGUST": 8,
        "SEP": 9, "SEPT": 9, "SET": 9, "SEPTIEMBRE": 9, "SEPTEMBER": 9,
        "OCT": 10, "OCTUBRE": 10, "OCTOBER": 10,
        "NOV": 11, "NOVIEMBRE": 11, "NOVEMBER": 11,
        "DIC": 12, "DICIEMBRE": 12, "DEC": 12, "DECEMBER": 12,
    }
    nombres_mes = "|".join(sorted(meses, key=len, reverse=True))  # los largos primero

    patron_valor = re.compile(r"[A-Z0-9][A-Z0-9./_-]*", re.IGNORECASE)
    patron_pegado = re.compile(r"^(?:LOTE|LOT|BATCH|LT|L)[.\-/]?([A-Z0-9][A-Z0-9./_-]*)$", re.IGNORECASE)

    patron_fecha = re.compile(
        # aaaa/mm/dd
        r"(?P<y5>20\d{2})[/.\-](?P<m5>\d{1,2})[/.\-](?P<d5>\d{1,2})(?!\d)"
        # dd/mm/aaaa (tolera texto o dígitos pegados antes y después)
        r"|(?P<d>\d{1,2})[/.\-](?P<m1>\d{1,2})[/.\-](?P<y1>20\d{2})"
        # dd/mm/aa
        r"|(?<![\d/.\-])(?P<dd>\d{1,2})[/.\-](?P<m1b>\d{1,2})[/.\-](?P<y1b>\d{2})(?!\d)"
        # aaaa-mm
        r"|(?<![\d/.\-])(?P<y2>20\d{2})[/.\-](?P<m2>\d{1,2})(?![\d/.\-])"
        # mm/aaaa
        r"|(?P<m3>\d{1,2})[/.\-](?P<y3>20\d{2})"
        # mm/aa (solo con "/" y sin letra delante, para no confundir C12-15)
        r"|(?<![A-Za-z\d/.\-])(?P<m6>\d{1,2})/(?P<y6>\d{2})(?![\d/.\-])"
        # mm aaaa
        r"|(?<!\d)(?P<m4>\d{1,2}) (?P<y4>20\d{2})"
        # mes en letras: DIC/24, DIC 2026, 20/DIC/26U44 (el día no hace falta)
        r"|(?<![A-Za-z])(?P<mn>" + nombres_mes + r")[/.\- ]?(?P<yn>20\d{2}|\d{2})(?!\d)",
        re.IGNORECASE
    )

    # ------------------------------------------------------------------
    # 1. LOTE
    # ------------------------------------------------------------------
    lineas = [l.strip() for l in texto.splitlines() if l.strip()]

    # (texto, es_etiqueta_lote, es_valor_lote, valor_pegado_a_etiqueta)
    info_lineas = []
    for linea in lineas:
        partes = re.split(r"[\s:：#=;,]+", linea)
        toks = [p.strip(" .°º") for p in partes if p.strip(" .°º")]

        info = []
        for t in toks:
            norm_t = re.sub(r"[^A-Z0-9]", "", t.upper()).replace("0", "O")
            sim_t = 0.0
            if norm_t:
                sim_t = max(SequenceMatcher(None, norm_t, e).ratio() for e in ETIQ_LOTE)
            es_etiqueta = sim_t >= 0.8

            m_pegado = patron_pegado.match(t)
            pegado = m_pegado.group(1) if m_pegado else None

            flags = []
            for c in (t, pegado):
                if c is None:
                    flags.append(False)
                    continue
                norm_c = re.sub(r"[^A-Z0-9]", "", c.upper()).replace("0", "O")
                sim_c = 0.0
                if norm_c:
                    sim_c = max(SequenceMatcher(None, norm_c, e).ratio() for e in ETIQ_LOTE)
                flags.append(
                    patron_valor.fullmatch(c) is not None
                    and len(c) >= 3
                    and any(ch.isdigit() for ch in c)
                    and patron_fecha.fullmatch(c) is None
                    and sim_c < 0.8
                )
            es_valor, pegado_valido = flags

            info.append((t, es_etiqueta, es_valor, pegado if pegado_valido else None))
        info_lineas.append(info)

    lote = None
    for i, info in enumerate(info_lineas):
        for k, (t, es_etiqueta, es_valor, pegado) in enumerate(info):
            if pegado:
                lote = pegado
                break

            if not es_etiqueta:
                continue

            candidatos = [x[0] for x in info[k + 1:] if x[2]]
            candidatos += [x[0] for x in info[:k][::-1] if x[2]]
            for j in range(i + 1, min(i + 4, len(info_lineas))):
                candidatos += [x[0] for x in info_lineas[j] if x[2]]
            for j in range(i - 1, max(i - 3, -1), -1):
                candidatos += [x[0] for x in info_lineas[j] if x[2]]

            if candidatos:
                lote = candidatos[0]
                break

        if lote:
            break

    # Plan B (1): no hay etiqueta, se busca un código que mezcle letras y números
    if lote is None:
        patron_unidad = re.compile(
            r"^\d+([.,]\d+)?(MG|ML|G|MCG|UG|UI|IU|KG|L|MM|CM)$", re.IGNORECASE
        )
        for info in info_lineas:
            for t, es_etiqueta, es_valor, pegado in info:
                if (
                    es_valor
                    and len(t) >= 4
                    and any(c.isalpha() for c in t)
                    and not patron_unidad.match(t)
                ):
                    lote = t
                    break
            if lote:
                break

    # Plan B (2): lote solo numérico y sin etiqueta (por ejemplo, un número suelto al final)
    if lote is None:
        numericos = []
        for info in info_lineas:
            for t, es_etiqueta, es_valor, pegado in info:
                if (
                    es_valor
                    and re.fullmatch(r"\d{6,10}", t)                       # 6-10 dígitos
                    and not re.fullmatch(r"(0[1-9]|1[0-2])20\d{2}", t)     # descarta mmaaaa (092026)
                    and t not in numericos
                ):
                    numericos.append(t)

        # Solo se acepta si hay un único candidato y no hay códigos de barras (11+ dígitos)
        if len(numericos) == 1 and not re.search(r"\d{11,}", texto):
            lote = numericos[0]

    resultado["lote"] = lote

    # ------------------------------------------------------------------
    # 2. FECHAS
    # ------------------------------------------------------------------
    fechas = []  # (año, mes, inicio, fin)
    for m in patron_fecha.finditer(texto):
        g = m.groupdict()
        if g["y5"]:
            mes, anio = int(g["m5"]), g["y5"]
        elif g["d"]:
            mes, anio = int(g["m1"]), g["y1"]
        elif g["dd"]:
            mes, anio = int(g["m1b"]), g["y1b"]
        elif g["y2"]:
            mes, anio = int(g["m2"]), g["y2"]
        elif g["m3"]:
            mes, anio = int(g["m3"]), g["y3"]
        elif g["m6"]:
            mes, anio = int(g["m6"]), g["y6"]
        elif g["m4"]:
            mes, anio = int(g["m4"]), g["y4"]
        else:
            mes, anio = meses[g["mn"].upper()], g["yn"]

        anio = int(anio) + (2000 if len(anio) == 2 else 0)
        if 1 <= mes <= 12 and 2000 <= anio <= 2100:
            fechas.append((anio, mes, m.start(), m.end()))

    unicas = sorted({(a, mes) for a, mes, _, _ in fechas})
    fab = cad = None

    if len(unicas) >= 2:
        fab, cad = unicas[0], unicas[-1]

    elif len(unicas) == 1:
        a, mes, ini, fin = fechas[0]
        tipo = None

        antes = re.findall(r"[A-Za-z0-9]+", texto[max(0, ini - 25):ini])[-2:]
        despues = re.findall(r"[A-Za-z0-9]+", texto[fin:fin + 25])[:2]
        for palabra in list(reversed(antes)) + despues:
            if palabra.isdigit():
                continue
            norm_p = re.sub(r"[^A-Z0-9]", "", palabra.upper()).replace("0", "O")
            if not norm_p:
                continue
            sc_cad = max(SequenceMatcher(None, norm_p, e).ratio() for e in ETIQ_CAD)
            sc_fab = max(SequenceMatcher(None, norm_p, e).ratio() for e in ETIQ_FAB)
            if max(sc_cad, sc_fab) >= 0.5:
                tipo = "cad" if sc_cad >= sc_fab else "fab"
                break

        if tipo is None:
            hoy = date.today()
            tipo = "cad" if (a, mes) >= (hoy.year, hoy.month) else "fab"

        if tipo == "cad":
            cad = (a, mes)
        else:
            fab = (a, mes)

    resultado["fecha_fabricacion"] = f"{fab[0]}-{fab[1]:02d}" if fab else None
    resultado["fecha_caducidad"] = f"{cad[0]}-{cad[1]:02d}" if cad else None

    return resultado
