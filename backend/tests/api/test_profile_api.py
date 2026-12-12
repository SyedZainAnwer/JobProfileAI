import io

from app.extensions import db
from app.models import CvDocument
from tests.conftest import profile_data
from tests.services.test_cv_service import make_pdf


def test_profile_is_null_until_created(auth_client):
    response = auth_client.get("/api/v1/profile")
    assert response.status_code == 200
    assert response.json["data"] is None


def test_put_and_get_profile(auth_client):
    response = auth_client.put("/api/v1/profile", json=profile_data())
    assert response.status_code == 200, response.json
    data = auth_client.get("/api/v1/profile").json["data"]
    assert data["headline"] == "Full-stack developer (React, TypeScript, Python)"
    assert data["languages"] == [{"language": "English", "level": "fluent"}, {"language": "German", "level": "a2"}]
    assert data["experiences"][0]["start_date"] == "2024-05-01"


def test_profile_validation_error_does_not_echo_input(auth_client):
    data = profile_data()
    data["languages"] = [{"language": "German", "level": "superb"}]
    response = auth_client.put("/api/v1/profile", json=data)
    assert response.status_code == 422
    assert "superb" not in response.get_data(as_text=True)


def test_profile_requires_login(client):
    assert client.get("/api/v1/profile").status_code == 401


def upload(client, content: bytes, name: str = "cv.pdf"):
    return client.post(
        "/api/v1/profile/cv",
        data={"file": (io.BytesIO(content), name)},
        content_type="multipart/form-data",
    )


def test_cv_upload_requires_profile(auth_client):
    response = upload(auth_client, make_pdf())
    assert response.status_code == 404
    assert response.json["error"]["code"] == "no_profile"


def test_cv_upload_list_download_delete(auth_client):
    auth_client.put("/api/v1/profile", json=profile_data())
    response = upload(auth_client, make_pdf(), "Lebenslauf.pdf")
    assert response.status_code == 201, response.json
    body = response.json["data"]
    assert body["suggestions"]["skills"] == ["Kubernetes", "GraphQL"]
    document_id = body["document"]["id"]

    listing = auth_client.get("/api/v1/profile/cv").json["data"]
    assert [d["original_filename"] for d in listing] == ["Lebenslauf.pdf"]
    assert "extracted_text" not in listing[0]

    download = auth_client.get(f"/api/v1/profile/cv/{document_id}/file")
    assert download.status_code == 200
    assert download.data.startswith(b"%PDF-")
    assert "attachment" in download.headers["Content-Disposition"]

    assert auth_client.delete(f"/api/v1/profile/cv/{document_id}").status_code == 200
    assert db.session.execute(db.select(CvDocument)).first() is None


def test_cv_upload_rejects_non_pdf(auth_client):
    auth_client.put("/api/v1/profile", json=profile_data())
    response = upload(auth_client, b"<html>not a pdf</html>", "cv.pdf")
    assert response.status_code == 422
    assert response.json["error"]["code"] == "unsupported_type"


def test_cv_upload_larger_than_json_limit_is_allowed(auth_client):
    auth_client.put("/api/v1/profile", json=profile_data())
    padded = make_pdf() + b"\n%" + b"x" * (1_200_000)  # > the 1 MB JSON limit, < the CV limit
    assert upload(auth_client, padded).status_code == 201


def test_cv_upload_needs_csrf(auth_client):
    auth_client.put("/api/v1/profile", json=profile_data())
    del auth_client.environ_base["HTTP_X_CSRF_TOKEN"]
    assert upload(auth_client, make_pdf()).status_code == 403
