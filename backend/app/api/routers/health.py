from fastapi import APIRouter, Response, status

from app.core.config import settings
from app.core.security import ALLOWED_EXTENSIONS
from app.db.postgres import check_postgres
from app.db.qdrant import check_qdrant
from app.schemas.common import (
    DependencyStatus,
    HealthResponse,
    MetadataConfigResponse,
    ReadinessResponse,
)
from app.services.embedding_service import embedding_service
from app.services.llm_service import llm_service


router = APIRouter(tags=["health"])


SOURCE_TYPES = [
    {"value": "research_publication", "label_en": "Research Publication", "label_ar": "بحث علمي محكم"},
    {"value": "extension_guide", "label_en": "University / Extension Guide", "label_ar": "دليل إرشادي زراعي"},
    {"value": "government_report", "label_en": "Government Agricultural Publication", "label_ar": "نشرة حكومية زراعية"},
    {"value": "crop_manual", "label_en": "Crop Production Manual", "label_ar": "دليل إنتاج المحاصيل"},
    {"value": "plant_pathology", "label_en": "Plant Pathology Reference", "label_ar": "مرجع أمراض النبات"},
    {"value": "soil_irrigation", "label_en": "Soil & Irrigation Reference", "label_ar": "مرجع التربة والري"},
    {"value": "verified_dataset", "label_en": "Verified Agricultural Dataset", "label_ar": "بيانات زراعية موثقة"},
    {"value": "user_upload_unverified", "label_en": "User Upload (Unverified)", "label_ar": "ملف مرفوع (غير موثق)"},
]

AGRICULTURAL_CATEGORIES = [
    "crops",
    "plant_diseases",
    "pests",
    "symptoms",
    "soil",
    "irrigation",
    "fertilizers",
    "nutrient_deficiency",
    "climate_environment",
    "post_harvest",
]


@router.get("/health", response_model=HealthResponse)
def api_health() -> HealthResponse:
    return HealthResponse(
        status="online",
        application=settings.APP_NAME,
        service="AgriAI",
        version="1.0.0",
    )


@router.get("/health/ready", response_model=ReadinessResponse)
def api_health_ready(response: Response) -> ReadinessResponse:
    pg_ok = False
    pg_detail = None
    try:
        check_postgres()
        pg_ok = True
    except Exception as exc:
        pg_detail = str(exc)

    qdrant_ok = False
    qdrant_detail = None
    try:
        check_qdrant()
        qdrant_ok = True
    except Exception as exc:
        qdrant_detail = str(exc)

    emb_ok, emb_detail = embedding_service.check_readiness()
    llm_state, llm_detail = llm_service.check_readiness()

    if not pg_ok or not qdrant_ok:
        overall = "unhealthy"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    elif not emb_ok or llm_state == "unconfigured":
        overall = "degraded"
    else:
        overall = "healthy"

    return ReadinessResponse(
        status=overall,
        postgresql=DependencyStatus(
            status="connected" if pg_ok else "unavailable",
            detail=pg_detail,
        ),
        qdrant=DependencyStatus(
            status="connected" if qdrant_ok else "unavailable",
            detail=qdrant_detail,
        ),
        embeddings=DependencyStatus(
            status="ready" if emb_ok else "unavailable",
            detail=emb_detail,
        ),
        llm=DependencyStatus(
            status="ready" if llm_state == "configured" else llm_state,
            detail=llm_detail,
        ),
    )


@router.get("/config/metadata", response_model=MetadataConfigResponse)
def get_metadata_config() -> MetadataConfigResponse:
    return MetadataConfigResponse(
        app_name=settings.APP_NAME,
        supported_extensions=sorted(ALLOWED_EXTENSIONS),
        max_upload_size_mb=settings.MAX_UPLOAD_SIZE_MB,
        source_types=SOURCE_TYPES,
        categories=AGRICULTURAL_CATEGORIES,
        embedding_provider=embedding_service.provider,
        embedding_model=embedding_service.model,
        reranker_provider=settings.RERANKER_PROVIDER,
        llm_provider=llm_service.provider,
        llm_model=llm_service.model or None,
        admin_auth_required=bool((settings.ADMIN_API_KEY or "").strip()),
    )
