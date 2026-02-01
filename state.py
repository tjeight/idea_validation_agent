from pydantic import BaseModel


# global state for the graph agent
class GraphGlobalState(BaseModel):
    chat_history: dict
    idea: str | None = None
    answers: dict
    report_generated: dict
    is_valid: bool = False
    new_idea: bool = False
    answer: bool = False
    clarification: bool = False
    off_topic: bool = False
    questions: list = []
    last_question_number: int = -1  # -1 means no question asked yet
    next_question: str = ""
    tam: str = ""
    sam: str = ""
    som: str = ""
    scalability: str = ""
    competitors: str = ""
    timing: str = ""
    longevity: str = ""
    idea_space: str = ""
    message_for_user: str = ""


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
