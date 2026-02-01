from IPython.display import Image, display
from langgraph.graph import START, StateGraph
from langgraph.types import Command

from helpers import helper_function
from prompts_v4 import (
    AI_RESEARCH_AGENT_PROMPT,
    INTENT_CLASSIFIER_AGENT_PROMPT,
    QUESTION_GENERATION_AGENT_PROMPT,
    REPORT_GENERATION_AGENT,
    SAFETY_AGENT_PROMPT,
)
from state_v4 import (
    AIResearchOutput,
    GraphGlobalState,
    IntentClassifierOutput,
    QuestionGenerationOutput,
    ReportGenerationOutput,
    SafetyAgentOutput,
    QAPair,
)


# ============================================================================
# HELPER FUNCTIONS FOR CONTEXT MANAGEMENT
# ============================================================================


def reset_idea_state(state: GraphGlobalState) -> None:
    """
    Reset all idea-related state when a new idea is introduced.
    Preserves chat history but clears questions, answers, and research.
    """
    state.questions = []
    state.qa_pairs = []
    state.last_question_number = -1
    state.next_question = ""

    # Clear research data
    state.tam = ""
    state.sam = ""
    state.som = ""
    state.scalability = ""
    state.competitors = ""
    state.timing = ""
    state.longevity = ""
    state.idea_space = ""

    # Clear report
    state.report_generated = {}

    # Update idea to the latest user message
    state.idea = state.chat_history["user"][-1]
    state.idea_message_index = len(state.chat_history["user"]) - 1


def format_chat_history(state: GraphGlobalState, max_turns: int = 5) -> list:
    """
    Convert chat history to proper message format for LLM consumption.

    Args:
        state: Current graph state
        max_turns: Optional limit on number of conversation turns to include

    Returns:
        List of properly formatted message dictionaries
    """
    messages = []
    max_len = max(len(state.chat_history["user"]), len(state.chat_history["assistant"]))

    for i in range(max_len):
        if i < len(state.chat_history["user"]):
            messages.append({"role": "user", "content": state.chat_history["user"][i]})
        if i < len(state.chat_history["assistant"]):
            messages.append(
                {"role": "assistant", "content": state.chat_history["assistant"][i]}
            )

    # If max_turns specified, keep only recent turns
    if max_turns:
        # Each turn = 1 user + 1 assistant message = 2 messages
        messages = messages[-(max_turns * 2) :]

    return messages


def get_idea_summary(state: GraphGlobalState) -> str:
    """
    Extract the core business idea from the current idea in state.

    Args:
        state: Current graph state

    Returns:
        The business idea as a string
    """
    if state.idea:
        return state.idea
    elif state.chat_history["user"]:
        return state.chat_history["user"][0]
    return ""


def get_qa_pairs(state: GraphGlobalState) -> str:
    """
    Extract answered Q&A pairs using the tracked qa_pairs list.

    Args:
        state: Current graph state

    Returns:
        Formatted string of Q&A pairs
    """
    qa_strings = []

    for qa_pair in state.qa_pairs:
        if qa_pair.is_answered and qa_pair.answer:
            qa_strings.append(
                f"Q{qa_pair.question_index + 1}: {qa_pair.question}\n"
                f"A{qa_pair.question_index + 1}: {qa_pair.answer}"
            )

    return "\n\n".join(qa_strings) if qa_strings else "No Q&A pairs completed yet."


def get_current_idea_context(state: GraphGlobalState) -> str:
    """
    Get all context related to the current idea (since idea was introduced).

    Args:
        state: Current graph state

    Returns:
        Formatted string with idea and relevant conversation
    """
    if state.idea_message_index is None:
        return get_idea_summary(state)

    # Get all user messages since the idea was introduced
    relevant_messages = []
    start_index = state.idea_message_index

    for i in range(start_index, len(state.chat_history["user"])):
        relevant_messages.append(state.chat_history["user"][i])

    return "\n".join(relevant_messages)


def update_qa_tracking(state: GraphGlobalState) -> None:
    """
    Update Q&A tracking when user provides an answer.
    Marks the current question as answered and stores the answer.
    """
    if state.last_question_number >= 0 and state.last_question_number < len(
        state.qa_pairs
    ):
        current_qa = state.qa_pairs[state.last_question_number]

        if not current_qa.is_answered:
            # Get the latest user message as the answer
            latest_answer = state.chat_history["user"][-1]
            current_qa.answer = latest_answer
            current_qa.answer_message_index = len(state.chat_history["user"]) - 1
            current_qa.is_answered = True


# ============================================================================
# AGENT NODES
# ============================================================================


async def safety_agent(state: GraphGlobalState):
    """
    Validate user input for safety and appropriateness.
    Checks the latest user message against safety guidelines.
    """
    # Get the latest user message
    latest_user_message = state.chat_history["user"][-1]

    # Construct the messages for the safety agent
    messages = [
        {"role": "system", "content": SAFETY_AGENT_PROMPT},
        {"role": "user", "content": latest_user_message},
    ]

    try:
        # Call the helper function to get the response
        response = await helper_function(
            messages,
            output_model=SafetyAgentOutput,
        )

        # Set the validity flag
        if response.is_valid:
            state.is_valid = True
        else:
            state.is_valid = False
            # Append the safety message to the chat history
            state.chat_history["assistant"].append(response.message)
            state.message_for_user = response.message

    except Exception as e:
        # Handle errors gracefully
        print(f"Error in safety_agent: {e}")
        state.is_valid = False
        error_message = (
            "I encountered an error while processing your message. Please try again."
        )
        state.chat_history["assistant"].append(error_message)
        state.message_for_user = error_message

    return state


async def intent_classifier_agent(state: GraphGlobalState):
    """
    Classify the user's intent to determine next action.
    Uses recent conversation history for context.
    """
    # Build proper conversation history (limit to last 5 turns to save tokens)
    history_context = format_chat_history(state, max_turns=5)

    # Construct the messages for the intent classifier agent
    messages = [
        {"role": "system", "content": INTENT_CLASSIFIER_AGENT_PROMPT},
        *history_context,  # Unpack the formatted history
    ]

    try:
        # Call the helper function to get the response
        response = await helper_function(
            messages,
            output_model=IntentClassifierOutput,
        )

        # Set the flags based on the response
        state.new_idea = response.NEW_IDEA
        state.answer = response.ANSWER
        state.clarification = response.CLARIFICATION
        state.off_topic = response.OFF_TOPIC

        # If this is an answer, update Q&A tracking
        if state.answer:
            update_qa_tracking(state)

    except Exception as e:
        print(f"Error in intent_classifier_agent: {e}")
        # Default to treating as answer/clarification to continue flow
        state.answer = True
        update_qa_tracking(state)

    return state


async def question_generation_agent(state: GraphGlobalState):
    """
    Generate relevant questions to gather information about the business idea.
    Only sends the core idea to avoid context bloat.
    """
    idea_summary = get_idea_summary(state)

    # Construct the messages for the question generation agent
    messages = [
        {"role": "system", "content": QUESTION_GENERATION_AGENT_PROMPT},
        {"role": "user", "content": f"Business Idea: {idea_summary}"},
    ]

    try:
        # Call the helper function to get the response
        response = await helper_function(
            messages,
            output_model=QuestionGenerationOutput,
        )

        # Update the questions in the state
        state.questions.extend(response.questions)

        # Create QAPair objects for each question
        for i, question in enumerate(response.questions):
            qa_pair = QAPair(
                question=question,
                question_index=len(state.qa_pairs),  # Absolute index
                is_answered=False,
            )
            state.qa_pairs.append(qa_pair)

    except Exception as e:
        print(f"Error in question_generation_agent: {e}")
        # Add a default question if generation fails
        default_question = "Can you tell me more about your target audience?"
        state.questions.append(default_question)

        qa_pair = QAPair(question=default_question, question_index=0, is_answered=False)
        state.qa_pairs.append(qa_pair)

    return state


async def ai_research_agent(state: GraphGlobalState):
    """
    Conduct AI-powered research on the business idea.
    Uses the idea summary and all answered Q&A pairs for comprehensive context.
    """
    idea_summary = get_idea_summary(state)
    qa_context = get_qa_pairs(state)

    # Build a clean, structured context
    context = f"""Business Idea: {idea_summary}

Gathered Information from Founder:
{qa_context}
"""

    # Construct the messages for the AI research agent
    messages = [
        {"role": "system", "content": AI_RESEARCH_AGENT_PROMPT},
        {"role": "user", "content": context},
    ]

    try:
        # Call the helper function to get the response
        response = await helper_function(
            messages,
            allow_search=True,
            allow_web_search=True,
            output_model=AIResearchOutput,
        )

        # Update the researched data in the state
        state.tam = response.tam
        state.sam = response.sam
        state.som = response.som
        state.scalability = response.scalability
        state.competitors = response.competitors
        state.timing = response.timing
        state.longevity = response.longevity
        state.idea_space = response.idea_space

    except Exception as e:
        print(f"Error in ai_research_agent: {e}")
        # Set default values if research fails
        state.tam = "Unable to determine"
        state.sam = "Unable to determine"
        state.som = "Unable to determine"

    return state


async def handle_off_topic(state: GraphGlobalState):
    """
    Handle off-topic messages with a helpful redirect.
    Guides user back to the business validation task.
    """
    # Check if we have an active idea being discussed
    if state.idea or state.questions:
        off_topic_response = (
            "I noticed your message seems unrelated to validating your business idea. "
            "I'm here to help you research and validate your concept. "
            "Could you please share details about your idea or answer the questions I've asked?"
        )
    else:
        off_topic_response = (
            "I'm here to help you validate business ideas. "
            "Please share a startup idea you'd like me to evaluate, and I'll guide you through the validation process."
        )

    state.chat_history["assistant"].append(off_topic_response)
    state.message_for_user = off_topic_response

    return state


async def report_generation_agent(state: GraphGlobalState):
    """
    Generate a comprehensive validation report.
    Combines the idea, research data, and user inputs into a final report.
    """
    idea_summary = get_idea_summary(state)
    qa_context = get_qa_pairs(state)

    # Structure research data clearly
    research_summary = f"""TAM (Total Addressable Market): {state.tam}
SAM (Serviceable Addressable Market): {state.sam}
SOM (Serviceable Obtainable Market): {state.som}
Scalability Assessment: {state.scalability}
Competitive Landscape: {state.competitors}
Market Timing: {state.timing}
Longevity Potential: {state.longevity}
Idea Space Analysis: {state.idea_space}"""

    # Construct the messages for the report generation agent
    messages = [
        {"role": "system", "content": REPORT_GENERATION_AGENT},
        {
            "role": "user",
            "content": f"""Business Idea: {idea_summary}

User Responses to Discovery Questions:
{qa_context}

Research Findings:
{research_summary}

Please generate a comprehensive validation report.""",
        },
    ]

    try:
        # Call the helper function to get the response
        response = await helper_function(messages, output_model=ReportGenerationOutput)

        # Update the report in the state
        state.report_generated = response.report
        # Update the latest assistant message
        state.chat_history["assistant"].append("Report Generated.")
        state.message_for_user = "I've completed your business idea validation report!"

    except Exception as e:
        print(f"Error in report_generation_agent: {e}")
        error_message = (
            "I encountered an error generating the report. Please try again."
        )
        state.chat_history["assistant"].append(error_message)
        state.message_for_user = error_message

    return state


async def ask_question_agent(state: GraphGlobalState):
    """
    Ask the next question from the generated question list.
    Includes safety check for empty question list.
    """
    # Safety check: ensure questions exist
    if not state.questions:
        fallback_question = "Let me start by understanding your idea better. What's your business concept?"
        state.questions.append(fallback_question)

        qa_pair = QAPair(
            question=fallback_question, question_index=0, is_answered=False
        )
        state.qa_pairs.append(qa_pair)

        state.chat_history["assistant"].append(fallback_question)
        state.message_for_user = fallback_question
        state.last_question_number = 0
        return state

    # Get the next question to ask
    next_question_index = state.last_question_number + 1

    if next_question_index < len(state.questions):
        next_question = state.questions[next_question_index]
        # Append the question to the chat history
        state.chat_history["assistant"].append(next_question)
        # Update the last question number
        state.last_question_number = next_question_index
        state.message_for_user = next_question
    else:
        # All questions have been asked
        state.message_for_user = (
            "Thank you for answering all the questions. Let me research your idea now."
        )
        state.chat_history["assistant"].append(state.message_for_user)

    return state


# ============================================================================
# ROUTING FUNCTIONS
# ============================================================================


async def route_after_safety(state: GraphGlobalState):
    """Route based on safety validation result."""
    if state.is_valid:
        return Command(goto="intent_classifier_agent")
    else:
        return Command(goto="END")


async def route_after_intent(state: GraphGlobalState):
    """
    Route based on classified intent with proper priority:
    1. Off-topic (highest priority - needs immediate handling)
    2. New idea (restart the process with state reset)
    3. Answer/Clarification (continue Q&A flow)
    4. Fallbacks for edge cases
    """
    # Check off-topic FIRST - highest priority
    if state.off_topic:
        return Command(goto="off_topic_agent")

    # Then check for new idea (user wants to start over)
    if state.new_idea:
        # CRITICAL: Reset all idea-related state
        reset_idea_state(state)
        return Command(goto="question_generation_agent")

    # Check if user is answering/clarifying
    if state.answer or state.clarification:
        # If there are more questions, ask them
        if state.last_question_number < len(state.questions) - 1:
            return Command(goto="ask_question_agent")
        # If all questions answered, do research
        elif state.last_question_number == len(state.questions) - 1:
            return Command(goto="ai_research_agent")

    # Edge case: No questions generated yet
    if len(state.questions) == 0:
        return Command(goto="question_generation_agent")

    # Default fallback: generate report
    # This shouldn't normally be reached, but provides safety
    return Command(goto="report_generation_agent")


async def route_after_question_generation(state: GraphGlobalState):
    """Always proceed to ask the first question after generation."""
    return Command(goto="ask_question_agent")


async def route_after_ask_question(state: GraphGlobalState):
    """End after asking a question - wait for user response."""
    return Command(goto="END")


async def route_after_off_topic(state: GraphGlobalState):
    """End after handling off-topic message."""
    return Command(goto="END")


async def route_after_research(state: GraphGlobalState):
    """Always generate report after research completes."""
    return Command(goto="report_generation_agent")


async def route_after_report(state: GraphGlobalState):
    """End after report is generated."""
    return Command(goto="END")


# ============================================================================
# GRAPH CONSTRUCTION
# ============================================================================


# Initialize the state graph
state_graph = StateGraph(GraphGlobalState)

# Add all agent nodes to the graph
state_graph.add_node("safety_agent", safety_agent)
state_graph.add_node("intent_classifier_agent", intent_classifier_agent)
state_graph.add_node("question_generation_agent", question_generation_agent)
state_graph.add_node("ai_research_agent", ai_research_agent)
state_graph.add_node("report_generation_agent", report_generation_agent)
state_graph.add_node("ask_question_agent", ask_question_agent)
state_graph.add_node("off_topic_agent", handle_off_topic)

# Define the edges between nodes
state_graph.add_edge(START, "safety_agent")
state_graph.add_conditional_edges("safety_agent", route_after_safety)
state_graph.add_conditional_edges("intent_classifier_agent", route_after_intent)
state_graph.add_conditional_edges(
    "question_generation_agent", route_after_question_generation
)
state_graph.add_conditional_edges("ask_question_agent", route_after_ask_question)
state_graph.add_conditional_edges("ai_research_agent", route_after_research)
state_graph.add_conditional_edges("report_generation_agent", route_after_report)
state_graph.add_conditional_edges("off_topic_agent", route_after_off_topic)

# Compile the graph
graph = state_graph.compile()

# Visualize the agent graph
display(Image(graph.get_graph(xray=True).draw_mermaid_png()))
