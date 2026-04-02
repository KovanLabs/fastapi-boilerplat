from pydantic import BaseModel


class HealthStatus(BaseModel):
    component: str
    status: str
    details: str


class HealthResponse(BaseModel):
    overall_status: str
    checks: list[HealthStatus]
