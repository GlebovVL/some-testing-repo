from fastapi import APIRouter, HTTPException, status

from src.api.models import (
    FinalResult,
    GenerateRequest,
    GenerateResponse,
    TaskStatus,
)
from src.core.config import settings
from src.services.cache.redis import redis_client
from src.services.queue.rabbit import rabbitmq_client

router = APIRouter()


@router.post(
    "/submit",
    response_model=GenerateResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def submit_task(request: GenerateRequest) -> GenerateResponse:
    """
    Submit a generation task that goes through multiple stages:

    Args:
        request: Matching request data

    Returns:
        Task response with task_id
    """
    task_response = GenerateResponse.create()

    await redis_client.set_task_status(
        task_response.job_id,
        TaskStatus.PENDING.value,
        result=None,
        error=None,
    )

    await rabbitmq_client.publish_task(
        task_response.job_id,
        settings.rabbitmq.GENERATION_QUEUE,
        ("request", request),
    )

    return task_response


@router.get("/results/{job_id}", response_model=FinalResult)
async def get_task_result(job_id: str) -> FinalResult:
    """
    Get task result by task_id. Now includes pipeline stage information.

    Args:
        task_id: Unique task identifier

    Returns:
        Task result with current pipeline stage and status
    """
    task_data = await redis_client.get_task_data(job_id)

    if not task_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task with ID {job_id} not found",
        )

    return FinalResult(
        status=task_data["status"],
        result=task_data.get("result"),
        error=task_data.get("error"),
    )
