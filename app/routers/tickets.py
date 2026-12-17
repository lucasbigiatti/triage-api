from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.service import analizar_ticket
from app.database import get_db
from app.models import Ticket, User
from app.schemas import TicketCreate, TicketOut
from app.security import get_current_user

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.post("", response_model=TicketOut, status_code=status.HTTP_201_CREATED)
def crear_ticket(
    data: TicketCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Crea un ticket y lo clasifica con IA."""
    analisis = analizar_ticket(db, user.id, data.texto)
    ticket = Ticket(user_id=user.id, texto=data.texto, **analisis.model_dump())
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


@router.get("", response_model=list[TicketOut])
def listar_tickets(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.scalars(select(Ticket).where(Ticket.user_id == user.id).order_by(Ticket.id.desc())).all()


@router.get("/{ticket_id}", response_model=TicketOut)
def obtener_ticket(ticket_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    ticket = db.get(Ticket, ticket_id)
    # Si el ticket es de otro usuario respondemos 404 (no revelamos que existe).
    if not ticket or ticket.user_id != user.id:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")
    return ticket
