from pydantic import BaseModel


from pydantic import BaseModel, Field
from typing import Dict, List, Optional


class GraphGlobalState(BaseModel):
    # ---- meta / debug ----
    current_agent: Optional[str] = None  # <-- FIX for your crash

    # ---- conversation ----
    chat_history: Dict[str, List[str]] = Field(
        default_factory=lambda: {"user": [], "assistant": []}
    )

    idea: str = ""

    # ---- question handling ----
    questions: List[str] = Field(default_factory=list)
    last_question_number: int = -1  # -1 = no question asked yet
    answers: Dict[int, str] = Field(default_factory=dict)

    # ---- intent flags (set per turn) ----
    new_idea: bool = False
    answer: bool = False
    clarification: bool = False
    off_topic: bool = False

    # ---- safety ----
    is_valid: bool = True

    # ---- research outputs ----
    tam: Optional[str] = None
    sam: Optional[str] = None
    som: Optional[str] = None
    scalability: Optional[str] = None
    competitors: Optional[str] = None
    timing: Optional[str] = None
    longevity: Optional[str] = None
    idea_space: Optional[str] = None

    # ---- final output ----
    report_generated: Optional[dict] = None


#  output model for the safety agent
class SafetyAgentOutput(BaseModel):
    is_valid: bool
    message: str


# output model for the intent classifier agent
class IntentClassifierOutput(BaseModel):
    NEW_IDEA: bool
    ANSWER: bool
    CLARIFICATION: bool
    OFF_TOPIC: bool


# output model for the question generation agent
class QuestionGenerationOutput(BaseModel):
    questions: list[str]


# output model for the AI research agent
class AIResearchOutput(BaseModel):
    tam: str
    sam: str
    som: str
    scalability: str
    competitors: str
    timing: str
    longevity: str
    idea_space: str


# output model for the report generation agent
class ReportGenerationOutput(BaseModel):
    report: dict
