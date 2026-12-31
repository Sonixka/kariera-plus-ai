from pydantic import BaseModel


class Job(BaseModel):
    id: int | None = None
    title: str
    company: str
    location: str
    created_at: str | None = None
    status: str = "Aktivní"

    salary: str | None = None
    url: str | None = None
    contact: str | None = None
    note: str | None = None
    is_favorite: bool = False


class JobStatus(BaseModel):
    status: str
    
    

class JobFavorite(BaseModel):
    is_favorite: bool