from typing import Annotated

from pydantic import BaseModel, ConfigDict, FiniteFloat, StringConstraints

Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


class IntakeTicket(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: Code
    batch: Code
    expected_l: FiniteFloat
    actual_l: FiniteFloat
    cloud_ntu: FiniteFloat


class AutoPost(BaseModel):
    model_config = ConfigDict(extra="forbid")
    batch: Code


class ClaimTicket(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ticket: Code
    bay: Code
