from pydantic import BaseModel, Field
from typing import Optional


# Q&A pair model for better tracking
class QAPair(BaseModel):
    """Represents a question-answer pair with metadata"""

    question: str
    answer: Optional[str] = None
    question_index: int  # Index in the questions list
    answer_message_index: Optional[int] = (
        None  # Index in chat_history["user"] where answer was found
    )
    is_answered: bool = False


# Global state for the graph agent
class GraphGlobalState(BaseModel):
    chat_history: dict = Field(default_factory=lambda: {"user": [], "assistant": []})

    # Idea tracking
    idea: Optional[str] = None
    idea_message_index: Optional[int] = (
        None  # Track which user message contains the current idea
    )

    # Report and validation
    answers: dict = Field(default_factory=dict)
    report_generated: dict = Field(default_factory=dict)

    # Flow control flags
    is_valid: bool = False
    new_idea: bool = False
    answer: bool = False
    clarification: bool = False
    off_topic: bool = False

    # Question tracking with better structure
    questions: list[str] = Field(default_factory=list)
    qa_pairs: list[QAPair] = Field(
        default_factory=list
    )  # NEW: Track Q&A pairs properly
    last_question_number: int = -1  # -1 means no question asked yet
    next_question: str = ""

    # Research data
    tam: str = ""
    sam: str = ""
    som: str = ""
    scalability: str = ""
    competitors: str = ""
    timing: str = ""
    longevity: str = ""
    idea_space: str = ""

    # User messaging
    message_for_user: str = ""

    # Session metadata
    total_user_messages: int = 0  # Track total user messages for indexing


# Output model for the safety agent
class SafetyAgentOutput(BaseModel):
    is_valid: bool
    message: str


# Output model for the intent classifier agent
class IntentClassifierOutput(BaseModel):
    NEW_IDEA: bool
    ANSWER: bool
    CLARIFICATION: bool
    OFF_TOPIC: bool


# Output model for the question generation agent
class QuestionGenerationOutput(BaseModel):
    questions: list[str]


# Output model for the AI research agent
class AIResearchOutput(BaseModel):
    tam: str
    sam: str
    som: str
    scalability: str
    competitors: str
    timing: str
    longevity: str
    idea_space: str


# Output model for the report generation agent
class ReportGenerationOutput(BaseModel):
    report: dict
