"""
Tests de integración para la API demográfica Ecuador.
Ejecutar con: pytest tests/test_api.py -v

Estos tests corren contra la API en memoria (sin contenedor),
ideal para verificar antes de hacer docker build.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Parchar DATA_DIR para tests locales
os.environ["DATA_DIR"] = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


class TestHealthCheck:
    def test_health_ok(self):
        r = client.get("/")
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "ok"
        assert data["provincias_disponibles"] == 24
        assert 2023 in data["años_pronostico"]
        assert 2035 in data["años_pronostico"]


class TestProvincias:
    def test_lista_provincias(self):
        r = client.get("/provincias")
        assert r.status_code == 200
        data = r.json()
        assert data["total"] == 24
        assert "Pichincha" in data["provincias"]
        assert "Guayas" in data["provincias"]
        assert "Galápagos" in data["provincias"]

    def test_provincias_ordenadas(self):
        r = client.get("/provincias")
        provs = r.json()["provincias"]
        assert provs == sorted(provs)


class TestPronosticoProvincia:
    def test_pronostico_guayas(self):
        r = client.get("/pronostico/Guayas")
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 13  # 2023-2035
        assert data[0]["provincia"] == "Guayas"
        assert data[0]["year"] == 2023
        assert data[0]["pob_ml_mean"] > 0
        assert data[0]["pob_ml_p10"] <= data[0]["pob_ml_mean"] <= data[0]["pob_ml_p90"]

    def test_pronostico_case_insensitive(self):
        r1 = client.get("/pronostico/Pichincha")
        r2 = client.get("/pronostico/pichincha")
        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r1.json()[0]["pob_ml_mean"] == r2.json()[0]["pob_ml_mean"]

    def test_pronostico_provincia_invalida(self):
        r = client.get("/pronostico/Narnia")
        assert r.status_code == 404
        assert "no encontrada" in r.json()["detail"]

    def test_pronostico_rango_años(self):
        r = client.get("/pronostico/Azuay?year_desde=2025&year_hasta=2030")
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 6
        years = [d["year"] for d in data]
        assert years == list(range(2025, 2031))

    def test_blend_pesos_suman_1(self):
        r = client.get("/pronostico/Manabí")
        data = r.json()
        for row in data:
            total = round(row["peso_inec"] + row["peso_ml"], 4)
            assert total == 1.0, f"Pesos no suman 1: {row['peso_inec']} + {row['peso_ml']}"

    def test_blend_dinamico_decrece(self):
        """El peso INEC debe decrecer de 2023 a 2035."""
        r = client.get("/pronostico/Loja")
        data = r.json()
        peso_2023 = data[0]["peso_inec"]
        peso_2035 = data[-1]["peso_inec"]
        assert peso_2023 > peso_2035, "El peso INEC debe decrecer con el tiempo"


class TestPronosticoFiltrado:
    def test_todas_provincias_2030(self):
        r = client.get("/pronostico?year=2030")
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 24
        years = {d["year"] for d in data}
        assert years == {2030}

    def test_filtro_provincia_y_año(self):
        r = client.get("/pronostico?provincia=Orellana&year=2028")
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 1
        assert data[0]["provincia"] == "Orellana"
        assert data[0]["year"] == 2028

    def test_sin_filtros_312_registros(self):
        r = client.get("/pronostico")
        assert r.status_code == 200
        assert len(r.json()) == 312  # 24 provincias × 13 años


class TestTasasIntercensales:
    def test_retorna_24_provincias(self):
        r = client.get("/tasas-intercensales")
        assert r.status_code == 200
        assert len(r.json()) == 24

    def test_ordenado_descendente_por_default(self):
        r = client.get("/tasas-intercensales")
        data = r.json()
        tasas = [d["r_2022_2035_ml"] for d in data]
        assert tasas == sorted(tasas, reverse=True)

    def test_filtro_provincia(self):
        r = client.get("/tasas-intercensales?provincia=Pastaza")
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 1
        assert data[0]["provincia"] == "Pastaza"
        # Pastaza tiene alta tasa — debe ser >1%
        assert data[0]["r_2022_2035_ml"] > 1.0

    def test_campos_ic_consistentes(self):
        r = client.get("/tasas-intercensales")
        for row in r.json():
            assert row["pob_2035_ml_p10"] <= row["pob_2035_ml"] <= row["pob_2035_ml_p90"]
            assert row["r_2022_2035_ml_p10"] <= row["r_2022_2035_ml"] <= row["r_2022_2035_ml_p90"]


class TestPerfilCPV:
    def test_perfil_pichincha(self):
        r = client.get("/perfil/Pichincha")
        assert r.status_code == 200
        data = r.json()
        assert data["provincia"] == "Pichincha"
        assert 0 < data["cpv_edad_media"] < 100
        assert 0 <= data["cpv_pct_nbi"] <= 100
        assert 0 <= data["cpv_pct_urbano"] <= 100

    def test_perfil_18_campos(self):
        r = client.get("/perfil/Guayas")
        data = r.json()
        # 18 features + 1 campo provincia = 19 campos
        assert len(data) == 19

    def test_perfil_provincia_invalida(self):
        r = client.get("/perfil/Mordor")
        assert r.status_code == 404


class TestRanking:
    def test_ranking_completo(self):
        r = client.get("/ranking")
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 24
        assert data[0]["posicion"] == 1
        assert data[-1]["posicion"] == 24

    def test_ranking_top5(self):
        r = client.get("/ranking?top=5")
        data = r.json()
        assert len(data) == 5
        tasas = [d["tasa_ml_2022_2035"] for d in data]
        assert tasas == sorted(tasas, reverse=True)

    def test_morona_top3(self):
        """Morona Santiago históricamente lidera crecimiento amazónico."""
        r = client.get("/ranking?top=3")
        provincias_top3 = [d["provincia"] for d in r.json()]
        assert "Morona Santiago" in provincias_top3 or "Orellana" in provincias_top3


class TestNacional:
    def test_nacional_13_años(self):
        r = client.get("/nacional")
        assert r.status_code == 200
        assert len(r.json()) == 13

    def test_poblacion_crece_en_el_tiempo(self):
        r = client.get("/nacional")
        data = r.json()
        pobs = [d["pob_total_ml"] for d in data]
        # La población total debe crecer (aunque sea levemente)
        assert pobs[-1] > pobs[0]

    def test_banda_ic_consistente(self):
        r = client.get("/nacional")
        for row in r.json():
            assert row["pob_total_p10"] <= row["pob_total_ml"] <= row["pob_total_p90"]

    def test_rango_años(self):
        r = client.get("/nacional?year_desde=2025&year_hasta=2028")
        data = r.json()
        assert len(data) == 4
        years = [d["year"] for d in data]
        assert years == [2025, 2026, 2027, 2028]
