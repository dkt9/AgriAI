
from fastapi import APIRouter, HTTPException, UploadFile, File

from app.core.config import settings
from app.core.security import read_upload_bounded
from app.db.postgres import check_postgres
from app.db.qdrant import check_qdrant
from app.services.document_parser import parse_document

router = APIRouter()


@router.get("/health")
def health():
    return {
        "status": "online",
        "application": settings.APP_NAME,
    }


@router.get("/health/databases")
def database_health():
    try:
        check_postgres()
        check_qdrant()

        return {
            "status": "healthy",
            "postgresql": "connected",
            "qdrant": "connected"
        }

    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "unhealthy",
                "error": str(error)
            }
        )


@router.post("/documents/parse")
async def parse_uploaded_document(
    file: UploadFile = File(...)
):
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is required."
        )

    try:
        content = await read_upload_bounded(file)

        if not content:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is empty."
            )

        result = parse_document(
            filename=file.filename,
            content=content
        )

        return {
            "status": "success",
            "message": "Document parsed successfully.",
            "document": result
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Could not read the uploaded document."
        )

    finally:
        await file.close()
