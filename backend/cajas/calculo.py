"""
Cálculos de la caja: tamaño de la lámina desplegada, área, peso, resistencia y costo.

Todo en milímetros para medidas internas de la caja. Las holguras por flauta son valores de partida:
ajústalas con las de tus máquinas.
"""
import math

# flauta -> calibre aproximado en mm
CALIBRES = {"E": 1.6, "B": 3.0, "C": 4.0, "A": 5.0, "EB": 4.5, "BC": 7.0}
CEJA_MM = 35          # pestaña de pegado o grapado
REFILE_MM = 10        # orilla que se pierde por lado al cortar

ESTILOS = {
    "0201": "Caja regular (RSC)",
    "0200": "Media caja regular (sin tapa)",
    "0203": "Traslape total (FOL)",
    "0427": "Troquelada (plegadiza)",
    "otro": "Otro / especial",
}
ESTILOS_RANURADOS = ("0200", "0201", "0203")


def lamina_desplegada(estilo: str, largo: float, ancho: float, alto: float, flauta: str) -> tuple:
    """(largo_mm, ancho_mm) de la lámina para los estilos ranurados. None si el estilo lleva medida capturada."""
    if estilo not in ESTILOS_RANURADOS:
        return None
    k = CALIBRES.get(flauta, 4.0)
    l = 2 * (largo + ancho) + 4 * k + CEJA_MM
    if estilo == "0200":
        a = alto + ancho / 2 + k
    elif estilo == "0203":
        a = alto + 2 * ancho + 2 * k
    else:
        a = alto + ancho + 2 * k
    return round(l, 1), round(a, 1)


def area_m2(lamina_largo: float, lamina_ancho: float, refile: float = REFILE_MM) -> float:
    return (lamina_largo + 2 * refile) * (lamina_ancho + 2 * refile) / 1_000_000


def peso_kg(area: float, gramaje_g_m2: float) -> float:
    return area * (gramaje_g_m2 or 0) / 1000


def bct_mckee_kgf(ect_kn_m: float, largo: float, ancho: float, flauta: str) -> float:
    """Resistencia a la compresión estimada (McKee simplificada). Solo aplica a cajas regulares."""
    if not ect_kn_m:
        return 0.0
    perimetro_m = 2 * (largo + ancho) / 1000
    calibre_m = CALIBRES.get(flauta, 4.0) / 1000
    bct_kn = 5.87 * ect_kn_m * math.sqrt(perimetro_m * calibre_m)
    return round(bct_kn * 1000 / 9.80665, 1)


def costear(cantidad: int, area: float, costo_m2: float, tintas: int = 0, *, merma_pct: float = 6,
            costo_tinta_m2: float = 0.35, costo_union: float = 0.25, conversion_pza: float = 0.90,
            preparacion: float = 600, herramental: float = 0, indirectos_pct: float = 18,
            margen_pct: float = 25) -> dict:
    """Costo y precio de un tiraje. El margen es sobre el precio de venta."""
    if cantidad <= 0:
        raise ValueError("La cantidad debe ser mayor que cero")
    if margen_pct >= 100:
        raise ValueError("El margen debe ser menor que 100 %")
    material = cantidad * area * costo_m2 * (1 + merma_pct / 100)
    tinta = cantidad * area * costo_tinta_m2 * tintas
    conversion = cantidad * (conversion_pza + costo_union)
    directo = material + tinta + conversion + preparacion + herramental
    costo = directo * (1 + indirectos_pct / 100)
    total = costo / (1 - margen_pct / 100)
    return {
        "material": round(material, 2), "tinta": round(tinta, 2), "conversion": round(conversion, 2),
        "preparacion": round(preparacion, 2), "herramental": round(herramental, 2),
        "indirectos": round(costo - directo, 2), "costo_total": round(costo, 2),
        "precio_unitario": round(total / cantidad, 4), "precio_total": round(total, 2),
    }


def requerimiento_material(unidad: str, cantidad: int, area: float, gramaje: float,
                           piezas_por_hoja: int, merma_pct: float) -> float:
    """Cuánto material principal pide una orden, en la unidad del material."""
    con_merma = cantidad * (1 + merma_pct / 100)
    if unidad == "m2":
        return round(con_merma * area, 3)
    if unidad == "kg":
        return round(con_merma * peso_kg(area, gramaje), 3)
    if unidad == "hoja":
        return float(math.ceil(round(con_merma / max(piezas_por_hoja or 1, 1), 6)))
    return float(math.ceil(round(con_merma, 6)))


def ruta_sugerida(estilo: str, tintas: int, union: str, corrugado_propio: bool) -> list:
    ruta = ["corrugado"] if corrugado_propio else []
    if tintas:
        ruta.append("impresion")
    ruta.append("ranurado" if estilo in ESTILOS_RANURADOS else "suaje")
    if union in ("pegado", "grapado"):
        ruta.append(union)
    ruta.append("amarrado")
    return ruta


PROCESOS = {
    "corrugado": "Corrugado", "impresion": "Impresión flexográfica", "ranurado": "Rayado y ranurado",
    "suaje": "Suajado / troquelado", "pegado": "Pegado", "grapado": "Grapado",
    "amarrado": "Amarrado y entarimado", "retrabajo": "Retrabajo",
}
