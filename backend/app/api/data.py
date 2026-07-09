from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from data.adapters.base import DataFetchError
from data.data_schema import dataframe_to_records, normalize_date_string, normalize_symbol
from data.data_service import cache_status, get_daily_bars
from database.models import DataFetchLog
from database.session import get_db


router = APIRouter(prefix="/data", tags=["data"])


@router.get("/daily")
def get_daily_data(
    symbol: str = Query(...),
    start_date: str = Query(...),
    end_date: str = Query(...),
    adjust: str = Query(default="qfq"),
    force_refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    try:
        normalized_symbol = normalize_symbol(symbol)
        normalized_start = normalize_date_string(start_date)
        normalized_end = normalize_date_string(end_date)
        result = get_daily_bars(
            symbol=normalized_symbol,
            start_date=normalized_start,
            end_date=normalized_end,
            adjust=adjust,
            force_refresh=force_refresh,
        )
        _write_data_fetch_log(
            db,
            symbol=result.symbol,
            start_date=result.start_date,
            end_date=result.end_date,
            adjust=result.adjust,
            source=result.source,
            cache_hit=result.cache_hit,
            status="success" if result.quality.valid else "failed",
            message="; ".join(result.quality.errors or result.quality.warnings),
        )
        return {
            "symbol": result.symbol,
            "start_date": result.start_date,
            "end_date": result.end_date,
            "adjust": result.adjust,
            "source": result.source,
            "cache_hit": result.cache_hit,
            "quality": result.quality.to_dict(),
            "data": dataframe_to_records(result.data),
        }
    except ValueError as exc:
        _write_data_fetch_log(
            db,
            symbol=str(symbol),
            start_date=str(start_date),
            end_date=str(end_date),
            adjust=adjust,
            source=None,
            cache_hit=False,
            status="failed",
            message=str(exc),
        )
        raise HTTPException(
            status_code=400,
            detail={"code": "INVALID_DATA_REQUEST", "message": str(exc)},
        ) from exc
    except DataFetchError as exc:
        _write_data_fetch_log(
            db,
            symbol=str(symbol),
            start_date=str(start_date),
            end_date=str(end_date),
            adjust=adjust,
            source=None,
            cache_hit=False,
            status="failed",
            message=str(exc),
        )
        raise HTTPException(
            status_code=502,
            detail={"code": "DATA_FETCH_FAILED", "message": str(exc)},
        ) from exc


@router.get("/cache/status")
def get_cache_status():
    return cache_status()


def _write_data_fetch_log(
    db: Session,
    symbol: str,
    start_date: str,
    end_date: str,
    adjust: str,
    source: str | None,
    cache_hit: bool,
    status: str,
    message: str | None,
) -> None:
    log = DataFetchLog(
        symbol=symbol[-6:] if len(symbol) >= 6 else symbol,
        start_date=start_date,
        end_date=end_date,
        adjust=adjust,
        source=source,
        cache_hit=cache_hit,
        status=status,
        message=message,
    )
    db.add(log)
    db.commit()

