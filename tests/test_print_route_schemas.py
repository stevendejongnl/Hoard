import pytest

from app.main import app

PRINTER_FAILURE_ROUTES = [
    ("get", "/api/files"),
    ("get", "/api/files/metadata"),
    ("get", "/api/files/thumbnail"),
    ("get", "/api/files/thumbnail/from-gcode"),
    ("post", "/api/files/thumbnail/inject"),
    ("post", "/api/files/upload"),
    ("post", "/api/files/gcode"),
    ("post", "/api/files/chunks/upload"),
    ("get", "/api/predict"),
    ("post", "/api/projects/{project_id}/files/import"),
    ("patch", "/api/projects/{project_id}/prints/{job_id}/refresh"),
]

RESPONSE_MODEL_ROUTES = [
    ("get", "/api/prints/{job_id}"),
    ("patch", "/api/prints/{job_id}"),
    ("get", "/api/prints/{job_id}/photos"),
    ("post", "/api/prints/{job_id}/photos"),
    ("delete", "/api/prints/{job_id}/photos/{photo_id}"),
    ("get", "/api/predict"),
    ("post", "/api/files/upload"),
    ("post", "/api/files/thumbnail/inject"),
    ("post", "/api/files/chunks/upload"),
]


def read_operation(method: str, path: str) -> dict:
    return app.openapi()["paths"][path][method]


def read_schema_name(operation: dict, status_code: str) -> str:
    content = operation["responses"][status_code]["content"]["application/json"]["schema"]
    reference = content.get("$ref") or content.get("items", {}).get("$ref", "")
    return reference.rsplit("/", 1)[-1]


@pytest.mark.parametrize(("method", "path"), PRINTER_FAILURE_ROUTES)
def test_a_route_that_asks_the_printer_documents_its_502_as_an_error_body(method: str, path: str):
    assert read_schema_name(read_operation(method, path), "502") == "ErrorBody"


def test_the_error_body_has_one_text_called_detail():
    schema = app.openapi()["components"]["schemas"]["ErrorBody"]
    assert (list(schema["properties"]), schema["required"]) == (["detail"], ["detail"])


@pytest.mark.parametrize(("method", "path"), RESPONSE_MODEL_ROUTES)
def test_a_print_route_names_its_response_model(method: str, path: str):
    status_code = "201" if (method, path) in (("post", "/api/files/upload"),) else "200"
    assert read_schema_name(read_operation(method, path), status_code) != ""
