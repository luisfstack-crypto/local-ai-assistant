import json
import pytest
from app.llm.tool_router import FunctionalToolRouter


class TestCleanAndParseJson:

    def test_json_limpio(self):
        router = FunctionalToolRouter()
        raw = '{"tool_name": "crear_tramite", "arguments": {"nombre": "Juan"}}'
        result = router.clean_and_parse_json(raw)
        assert result["tool_name"] == "crear_tramite"
        assert result["arguments"]["nombre"] == "Juan"

    def test_json_con_bloque_markdown(self):
        router = FunctionalToolRouter()
        raw = '```json\n{"tool_name": "listar_tramites", "arguments": {"limite": 5}}\n```'
        result = router.clean_and_parse_json(raw)
        assert result["tool_name"] == "listar_tramites"
        assert result["arguments"]["limite"] == 5

    def test_json_con_bloque_sin_lenguaje(self):
        router = FunctionalToolRouter()
        raw = '```\n{"tool_name": "crear_tramite", "arguments": {}}\n```'
        result = router.clean_and_parse_json(raw)
        assert result["tool_name"] == "crear_tramite"

    def test_json_con_texto_antes(self):
        router = FunctionalToolRouter()
        raw = 'Aquí está el JSON:\n{"tool_name": "generar_resumen_del_dia", "arguments": {}}'
        result = router.clean_and_parse_json(raw)
        assert result["tool_name"] == "generar_resumen_del_dia"

    def test_json_con_texto_despues(self):
        router = FunctionalToolRouter()
        raw = '{"tool_name": "obtener_tramites_pendientes", "arguments": {}}\nEspero que esto ayude.'
        result = router.clean_and_parse_json(raw)
        assert result["tool_name"] == "obtener_tramites_pendientes"

    def test_respuesta_vacia(self):
        router = FunctionalToolRouter()
        with pytest.raises(ValueError, match="vacía"):
            router.clean_and_parse_json("")

    def test_respuesta_sin_json(self):
        router = FunctionalToolRouter()
        with pytest.raises(ValueError, match="No se encontró"):
            router.clean_and_parse_json("Solo texto sin JSON")

    def test_respuesta_sin_tool_name(self):
        router = FunctionalToolRouter()
        raw = '{"accion": "crear"}'
        with pytest.raises(ValueError, match="tool_name"):
            router.clean_and_parse_json(raw)

    def test_arguments_no_es_dict(self):
        router = FunctionalToolRouter()
        raw = '{"tool_name": "test", "arguments": "string_invalido"}'
        result = router.clean_and_parse_json(raw)
        assert result["arguments"] == {}

    def test_json_invalido(self):
        router = FunctionalToolRouter()
        raw = '{"tool_name": "test" invalid json}'
        with pytest.raises(json.JSONDecodeError):
            router.clean_and_parse_json(raw)


class TestRouteAndExecute:

    def test_ask_user_fallback(self, router):
        raw = '{"tool_name": "ask_user", "arguments": {"missing": ["nombre"], "message": "Falta nombre"}}'
        result, metrics = router.route_and_execute(raw)
        assert metrics["missing_parameters_flag"] is True
        assert metrics["execution_success"] is True
        assert result["is_fallback"] is True

    def test_herramienta_inexistente(self, router):
        raw = '{"tool_name": "funcion_que_no_existe", "arguments": {}}'
        result, metrics = router.route_and_execute(raw)
        assert metrics["execution_success"] is False
        assert "no está registrada" in metrics["error_captured"]

    def test_argumentos_faltantes_detectados(self, router):
        raw = '{"tool_name": "crear_tramite", "arguments": {}}'
        result, metrics = router.route_and_execute(raw)
        assert "missing_required_args" in metrics
        assert len(metrics["missing_required_args"]) > 0

    def test_argumentos_extra_ignorados(self, router):
        raw = '{"tool_name": "generar_resumen_del_dia", "arguments": {"parametro_extra": "valor"}}'
        result, metrics = router.route_and_execute(raw)
        assert "arguments_discarded" in metrics
        assert "parametro_extra" in metrics["arguments_discarded"]

    def test_crear_tramite_exitoso(self, router):
        raw = '{"tool_name": "crear_tramite", "arguments": {"nombre": "María López", "tipo_tramite": "licencia"}}'
        result, metrics = router.route_and_execute(raw)
        assert metrics["execution_success"] is True
        assert result["payload"]["success"] is True
        assert "procedure_id" in result["payload"]

    def test_listar_tramites(self, router):
        raw = '{"tool_name": "listar_tramites", "arguments": {}}'
        result, metrics = router.route_and_execute(raw)
        assert metrics["execution_success"] is True
        assert "data" in result["payload"]

    def test_cambiar_estado_tramite_inexistente(self, router):
        raw = '{"tool_name": "cambiar_estado_tramite", "arguments": {"tramite_id": 9999, "estado": "completed"}}'
        result, metrics = router.route_and_execute(raw)
        assert "error" in result["payload"]
        assert metrics["execution_success"] is False

    def test_json_con_error_de_parseo(self, router):
        raw = 'esto no es json'
        result, metrics = router.route_and_execute(raw)
        assert metrics["execution_success"] is False
        assert "error_state" in result

    def test_tool_name_vacio(self, router):
        raw = '{"tool_name": "", "arguments": {}}'
        result, metrics = router.route_and_execute(raw)
        assert metrics["execution_success"] is False
