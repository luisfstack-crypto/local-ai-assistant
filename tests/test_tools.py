import pytest
from app.tools.tramite_tools import crear_tramite, listar_tramites, cambiar_estado_tramite
from app.tools.validation_tools import validar_datos_tramite, procesar_tramite_simulado
from app.tools.report_tools import (
    obtener_tramites_pendientes, obtener_tramites_fallidos,
    generar_resumen_del_dia, buscar_conocimiento_sistema
)
from app.services.tramite_service import TramiteService


@pytest.fixture
def crear_tramite_ejemplo():
    result = crear_tramite(nombre="Juan Pérez", tipo_tramite="acta_nacimiento")
    return result["procedure_id"]


class TestCrearTramite:

    def test_crear_tramite_basico(self):
        result = crear_tramite(nombre="Ana García", tipo_tramite="licencia")
        assert result["success"] is True
        assert isinstance(result["procedure_id"], int)
        assert result["procedure_id"] > 0

    def test_crear_tramite_con_curp_rfc_nss(self):
        result = crear_tramite(
            nombre="Carlos Ruiz",
            tipo_tramite="pasaporte",
            curp="CURP123456",
            rfc="RFC123456",
            nss="NSS123456"
        )
        assert result["success"] is True
        record = TramiteService.fetch_by_id(result["procedure_id"])
        assert record["curp"] == "CURP123456"
        assert record["rfc"] == "RFC123456"
        assert record["nss"] == "NSS123456"

    def test_crear_tramite_sin_nombre(self):
        result = crear_tramite(nombre="", tipo_tramite="general")
        assert result["success"] is True
        record = TramiteService.fetch_by_id(result["procedure_id"])
        assert record["applicant_name"] == "Desconocido"


class TestListarTramites:

    def test_listar_tramites_vacio(self):
        result = listar_tramites()
        assert result["success"] is True
        assert result["count"] == 0

    def test_listar_tramites_con_datos(self, crear_tramite_ejemplo):
        result = listar_tramites()
        assert result["success"] is True
        assert result["count"] >= 1

    def test_listar_tramites_por_estado(self, crear_tramite_ejemplo):
        result = listar_tramites(estado="pending")
        assert result["success"] is True
        assert all(t["status"] == "pending" for t in result["data"])


class TestCambiarEstado:

    def test_cambiar_a_completed(self, crear_tramite_ejemplo):
        tid = crear_tramite_ejemplo
        result = cambiar_estado_tramite(tramite_id=tid, estado="completed")
        assert result["success"] is True
        assert result["new_status"] == "completed"

    def test_cambiar_estado_invalido(self, crear_tramite_ejemplo):
        result = cambiar_estado_tramite(tramite_id=crear_tramite_ejemplo, estado="estado_invalido")
        assert result["success"] is False
        assert "inválido" in result["error"]

    def test_cambiar_estado_id_inexistente(self):
        result = cambiar_estado_tramite(tramite_id=99999, estado="completed")
        assert result["success"] is False

    def test_cambiar_estado_id_invalido(self):
        result = cambiar_estado_tramite(tramite_id="no_numerico", estado="completed")
        assert result["success"] is False


class TestValidarDatos:

    def test_validar_tramite_sin_datos(self, crear_tramite_ejemplo):
        result = validar_datos_tramite(crear_tramite_ejemplo)
        assert result["is_valid"] is False
        assert "curp" in result["missing_attributes"]

    def test_validar_tramite_completo(self):
        tid = crear_tramite(
            nombre="Test", tipo_tramite="test",
            curp="CURP", rfc="RFC", nss="NSS"
        )["procedure_id"]
        result = validar_datos_tramite(tid)
        assert result["is_valid"] is True

    def test_validar_tramite_inexistente(self):
        result = validar_datos_tramite(99999)
        assert "error" in result


class TestProcesarTramite:

    def test_procesar_sin_datos_va_a_manual(self, crear_tramite_ejemplo):
        result = procesar_tramite_simulado(crear_tramite_ejemplo)
        assert result["success"] is True
        assert result["assigned_route"] == "manual_review"

    def test_procesar_completo_va_a_completed(self):
        tid = crear_tramite(
            nombre="Test", tipo_tramite="test",
            curp="CURP", rfc="RFC", nss="NSS"
        )["procedure_id"]
        result = procesar_tramite_simulado(tid)
        assert result["success"] is True
        assert result["assigned_route"] == "completed"

    def test_procesar_inexistente(self):
        result = procesar_tramite_simulado(99999)
        assert result["success"] is False


class TestReportes:

    def test_obtener_pendientes_vacio(self):
        result = obtener_tramites_pendientes()
        assert result["success"] is True
        assert len(result["pending_queue"]) == 0

    def test_obtener_fallidos_vacio(self):
        result = obtener_tramites_fallidos()
        assert result["success"] is True
        assert len(result["failed_queue"]) == 0

    def test_resumen_del_dia_vacio(self):
        result = generar_resumen_del_dia()
        assert result["success"] is True
        assert result["realtime_metrics"]["total_records"] == 0

    def test_resumen_del_dia_con_datos(self, crear_tramite_ejemplo):
        result = generar_resumen_del_dia()
        assert result["realtime_metrics"]["total_records"] >= 1


class TestRAG:

    def test_buscar_conocimiento(self, monkeypatch, tmp_path):
        from app.rag import ingest, retriever

        # Exercise the actual persistent index with deterministic local vectors.
        monkeypatch.setattr(ingest, "CHROMA_PATH", tmp_path / "chroma")
        monkeypatch.setattr(retriever, "CHROMA_PATH", tmp_path / "chroma")
        monkeypatch.setattr(
            ingest.OllamaEmbeddingBridge, "__call__",
            lambda self, input: [[1.0, 0.5] for _ in input],
        )
        ingest.ingest_static_knowledge()
        result = buscar_conocimiento_sistema("¿cómo funciona la máquina de estados?")
        assert result["success"] is True
        assert result["injected_context"]
        assert result["telemetry_metrics"]["retrieved_nodes"] == 2


def test_reporte_respeta_limite(monkeypatch, tmp_path):
    from app.services import report_service
    from app.tools.report_tools import generar_reporte_cierre

    monkeypatch.setattr(report_service, "REPORTS_DIR", tmp_path)
    crear_tramite("Ana", "licencia")
    crear_tramite("Luis", "pasaporte")
    result = generar_reporte_cierre(limite=1)
    from pathlib import Path
    report = Path(result["exported_file_path"]).read_text(encoding="utf-8")
    assert "Total de trámites registrados: 1" in report
