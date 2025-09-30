from pydantic import BaseModel


class Characteristic(BaseModel):
    name: str
    value: str
