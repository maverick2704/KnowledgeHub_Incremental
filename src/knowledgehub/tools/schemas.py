from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


RepairDamage = Literal[
    "front_bumper", "rear_bumper", "windscreen", "rear_door", "side_mirror",
    "front_fender", "engine_failure", "theft", "fire_damage",
]
CoverageDamage = RepairDamage | Literal["wear_and_tear", "mechanical_breakdown"]


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ClaimInput(ToolInput):
    claim_id: str = Field(pattern=r"^CLM-[0-9]+$")


class CoverageInput(ToolInput):
    policy_number: str = Field(pattern=r"^POLICY-[0-9]+$")
    incident_date: date
    damage_type: CoverageDamage


class EstimateInput(ToolInput):
    damage_type: RepairDamage
    vehicle_type: Literal["hatchback", "sedan", "SUV"]
    severity: Literal["minor", "moderate", "major"]
