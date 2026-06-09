from datetime import datetime
from sqlalchemy import String, Float, Integer, DateTime, Text, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import text
from app.config import settings


class Base(DeclarativeBase):
    pass


class SimulationORM(Base):
    __tablename__ = "simulations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_text: Mapped[str] = mapped_column(Text)
    event_start: Mapped[str] = mapped_column(String(20))
    event_end: Mapped[str] = mapped_column(String(20), nullable=True)
    phase: Mapped[str] = mapped_column(String(20), default="acute")
    phase_multiplier: Mapped[float] = mapped_column(Float, default=1.4)
    duration_days: Mapped[int] = mapped_column(Integer, default=30)
    scenario: Mapped[str] = mapped_column(String(40), nullable=True)
    kg_nodes: Mapped[dict] = mapped_column(JSON, nullable=True)
    kg_links: Mapped[dict] = mapped_column(JSON, nullable=True)
    demand_adj: Mapped[dict] = mapped_column(JSON, nullable=True)
    bom_impact: Mapped[dict] = mapped_column(JSON, nullable=True)
    eco_cascade: Mapped[dict] = mapped_column(JSON, nullable=True)
    entities: Mapped[dict] = mapped_column(JSON, nullable=True)
    agents: Mapped[list] = mapped_column(JSON, nullable=True)
    forecast: Mapped[dict] = mapped_column(JSON, nullable=True)
    impact_summary: Mapped[dict] = mapped_column(JSON, nullable=True)
    pva_rows: Mapped[list] = mapped_column(JSON, nullable=True)
    module4_payload: Mapped[dict] = mapped_column(JSON, nullable=True)
    module5_payload: Mapped[dict] = mapped_column(JSON, nullable=True)
    module6_payload: Mapped[dict] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class PredictionORM(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    simulation_id: Mapped[int] = mapped_column(Integer)
    event_label: Mapped[str] = mapped_column(String(120))
    metric: Mapped[str] = mapped_column(String(80))
    predicted: Mapped[float] = mapped_column(Float)
    actual: Mapped[float] = mapped_column(Float, nullable=True)
    deviation_pct: Mapped[float] = mapped_column(Float, nullable=True)
    direction: Mapped[str] = mapped_column(String(20), nullable=True)
    model_used: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AgentWeightORM(Base):
    __tablename__ = "agent_weights"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_name: Mapped[str] = mapped_column(String(80), unique=True)
    weight: Mapped[float] = mapped_column(Float, default=1.0)
    correction_count: Mapped[int] = mapped_column(Integer, default=0)
    last_updated: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


_engine = None
_session_factory = None


def get_engine():
    global _engine
    if _engine is None:
        db_url = f"sqlite+aiosqlite:///{settings.db_path}"
        _engine = create_async_engine(db_url, echo=False)
    return _engine


def get_session_factory():
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(get_engine(), expire_on_commit=False)
    return _session_factory


async def init_db():
    async with get_engine().begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Backward-compatible schema upgrades for existing sqlite DBs.
        cols = (await conn.execute(text("PRAGMA table_info(simulations)"))).fetchall()
        existing = {c[1] for c in cols}
        additions = {
            "entities": "ALTER TABLE simulations ADD COLUMN entities JSON",
            "agents": "ALTER TABLE simulations ADD COLUMN agents JSON",
            "forecast": "ALTER TABLE simulations ADD COLUMN forecast JSON",
            "impact_summary": "ALTER TABLE simulations ADD COLUMN impact_summary JSON",
            "pva_rows": "ALTER TABLE simulations ADD COLUMN pva_rows JSON",
            "module4_payload": "ALTER TABLE simulations ADD COLUMN module4_payload JSON",
            "module5_payload": "ALTER TABLE simulations ADD COLUMN module5_payload JSON",
            "module6_payload": "ALTER TABLE simulations ADD COLUMN module6_payload JSON",
        }
        for name, ddl in additions.items():
            if name not in existing:
                await conn.execute(text(ddl))


async def get_session() -> AsyncSession:
    factory = get_session_factory()
    async with factory() as session:
        yield session
