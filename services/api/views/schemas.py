from pydantic import BaseModel, Field


class ImportIndex(BaseModel):
    index: str
    name: str = Field(min_length=1, max_length=80)


class RenameView(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class AddStock(BaseModel):
    instrument_key: str


class Reorder(BaseModel):
    instrument_keys: list[str]
