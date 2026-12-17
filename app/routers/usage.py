from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.service import tokens_usados_hoy
from app.config import settings
from app.database import get_db
from app.models import AIUsage, User
from app.schemas import UsageSummary
from app.security import get_current_user

router = APIRouter(prefix="/usage", tags=["uso de IA"])


@router.get("", response_model=UsageSummary)
def resumen_uso(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Monitoreo: llamadas, errores, tokens, costo y latencia del día."""
    inicio_dia = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    filtro = (AIUsage.user_id == user.id, AIUsage.created_at >= inicio_dia)

    llamadas, costo, latencia = db.execute(
        select(
            func.count(AIUsage.id),
            func.coalesce(func.sum(AIUsage.cost_usd), 0.0),
            func.coalesce(func.avg(AIUsage.latency_ms), 0.0),
        ).where(*filtro)
    ).one()
    errores = db.scalar(select(func.count(AIUsage.id)).where(*filtro, AIUsage.status == "error"))

    return UsageSummary(
        fecha=inicio_dia.date().isoformat(),
        llamadas=llamadas,
        errores=errores,
        tokens_usados_hoy=tokens_usados_hoy(db, user.id),
        limite_diario_tokens=settings.ai_daily_token_limit,
        costo_usd_hoy=round(float(costo), 6),
        latencia_promedio_ms=round(float(latencia), 1),
    )
