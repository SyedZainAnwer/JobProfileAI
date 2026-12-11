from __future__ import annotations

from flask_openapi3 import APIBlueprint, Tag
from pydantic import ValidationError

from app.api.responses import ApiError, ok, validation_error_response
from app.collectors import COLLECTORS
from app.extensions import db
from app.models import JobSource
from app.schemas.sync import SourceOut, SourcePath, SourceUpdateBody
from app.services import settings_service
from app.services.settings_service import CollectionSettings

bp = APIBlueprint("settings", __name__, url_prefix="/api/v1", abp_tags=[Tag(name="settings")])


@bp.get("/settings/collection", responses={200: CollectionSettings})
def get_collection_settings():
    return ok(settings_service.get_collection_settings())


@bp.put("/settings/collection", responses={200: CollectionSettings})
def put_collection_settings(body: CollectionSettings):
    return ok(settings_service.save_collection_settings(body))


def _source_out(source: JobSource) -> SourceOut:
    out = SourceOut.model_validate(source, from_attributes=True)
    out.supported = source.key in COLLECTORS
    return out


@bp.get("/sources", responses={200: SourceOut})
def list_sources():
    sources = db.session.execute(db.select(JobSource).order_by(JobSource.id)).scalars()
    return ok([_source_out(s) for s in sources])


@bp.patch("/sources/<key>", responses={200: SourceOut})
def update_source(path: SourcePath, body: SourceUpdateBody):
    source = db.session.execute(db.select(JobSource).filter_by(key=path.key)).scalar_one_or_none()
    if source is None:
        raise ApiError(404, "not_found", "Source not found.")
    if body.config is not None:
        collector = COLLECTORS.get(source.key)
        if collector is None:
            raise ApiError(422, "unsupported_source", "This source has no collector yet.")
        try:
            source.config = collector.config_model.model_validate(body.config).model_dump(mode="json")
        except ValidationError as exc:
            return validation_error_response(exc)
    if body.enabled is not None:
        source.enabled = body.enabled
    db.session.commit()
    return ok(_source_out(source))
