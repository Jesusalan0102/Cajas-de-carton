"""Cálculos de la caja y funciones puras."""
import pytest

from cajas import calculo
from cajas.reportes import celda, oee


def test_lamina_de_caja_regular():
    assert calculo.lamina_desplegada("0201", 400, 300, 250, "C") == (1451, 558)
    assert calculo.lamina_desplegada("0427", 400, 300, 250, "C") is None


def test_requerimiento_segun_unidad():
    assert calculo.requerimiento_material("m2", 1000, 0.5, 0, 1, 10) == 550
    assert calculo.requerimiento_material("hoja", 1000, 0.5, 0, 3, 0) == 334
    assert calculo.requerimiento_material("kg", 1000, 0.5, 600, 1, 0) == 300


def test_bct_crece_con_el_ect_y_sin_dato_es_cero():
    assert calculo.bct_mckee_kgf(0, 400, 300, "C") == 0
    assert 250 < calculo.bct_mckee_kgf(6, 400, 300, "C") < 350


def test_costeo_margen_sobre_venta():
    r = calculo.costear(1000, 0.8, 10, 1, margen_pct=25)
    assert r["precio_total"] == pytest.approx(r["costo_total"] / 0.75, abs=0.02)
    with pytest.raises(ValueError):
        calculo.costear(0, 0.8, 10)


def test_ruta_sugerida():
    assert calculo.ruta_sugerida("0201", 1, "pegado", False) == ["impresion", "ranurado", "pegado", "amarrado"]
    assert calculo.ruta_sugerida("0427", 0, "ninguno", True) == ["corrugado", "suaje", "amarrado"]


def test_oee():
    r = oee(corrida_min=120, paro_min=60, buenas=900, merma=100, velocidad_hora=2000)
    assert r == {"disponibilidad": 50.0, "rendimiento": 50.0, "calidad": 90.0, "oee": 22.5}


def test_excel_no_ejecuta_formulas_capturadas():
    assert celda("=1+1") == "'=1+1" and celda(5) == 5
