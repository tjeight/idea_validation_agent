from IPython.display import Image, display
from langgraph.graph import START, StateGraph
from langgraph.types import Command

from helpers import helper_function
from prompts import (
    AI_RESEARCH_AGENT_PROMPT,
    INTENT_CLASSIFIER_AGENT_PROMPT,
    QUESTION_GENERATION_AGENT_PROMPT,
    REPORT_GENERATION_AGENT,
    SAFETY_AGENT_PROMPT,
)
from state import (
    AIResearchOutput,
    GraphGlobalState,
    IntentClassifierOutput,
    QuestionGenerationOutput,
    ReportGenerationOutput,
    SafetyAgentOutput,
)


# define the safety agent
async def safety_agent(state: GraphGlobalState):
    # get the latest user message
    latest_user_message = state.chat_history["user"][-1]

    # construct the messages for the safety agent
    messages = [
        {"role": "system", "content": SAFETY_AGENT_PROMPT},
        {"role": "user", "content": latest_user_message},
    ]

    # call the helper function to get the response

    response = await helper_function(
        messages,
        output_model=SafetyAgentOutput,
    )

    # set the response as invalid
    if response.is_valid:
        state.is_valid = True
        return state  # no changes to the state
    else:
        state.is_valid = False
        # append the safety message to the chat history
        state.chat_history["assistant"].append(response.message)
        return state


# intent classifier agent
async def intent_classifier_agent(state: GraphGlobalState):
    # get the latest user message
    latest_user_message = state.chat_history["user"][-1]

    # construct the messages for the intent classifier agent
    messages = [
        {
            "role": "system",
            "content": INTENT_CLASSIFIER_AGENT_PROMPT,
        },
        {
            "role": "user",
            "content": f"Chat History: {state.chat_history}\nLatest User Message: {latest_user_message}",
        },
    ]

    # call the helper function to get the response
    response = await helper_function(
        messages,
        output_model=IntentClassifierOutput,
    )
    # set the flags based on the response
    state.new_idea = response.NEW_IDEA
    state.answer = response.ANSWER
    state.clarification = response.CLARIFICATION
    state.off_topic = response.OFF_TOPIC

    return state


async def question_generation_agent(state: GraphGlobalState):
    # construct the messages for the question generation agent
    messages = [
        {
            "role": "system",
            "content": QUESTION_GENERATION_AGENT_PROMPT,
        },
        {
            "role": "user",
            "content": f"Idea: {state.chat_history}",
        },
    ]

    # call the helper function to get the response
    response = await helper_function(
        messages,
        output_model=QuestionGenerationOutput,
    )

    # update the questions in the state
    state.questions.extend(response.questions)

    return state


async def ai_research_agent(state: GraphGlobalState):
    # construct the messages for the AI research agent
    messages = [
        {
            "role": "system",
            "content": AI_RESEARCH_AGENT_PROMPT,
        },
        {
            "role": "user",
            "content": f"Idea: {state.chat_history}",
        },
    ]

    # call the helper functiona to get the response
    response = await helper_function(
        messages,
        allow_search=True,
        allow_web_search=True,
        output_model=AIResearchOutput,
    )

    # update the researched data in the state
    state.tam = response.tam
    state.sam = response.sam
    state.som = response.som
    state.scalability = response.scalability
    state.competitors = response.competitors
    state.timing = response.timing
    state.longevity = response.longevity
    state.idea_space = response.idea_space

    return state


async def handle_off_topic(state: GraphGlobalState):
    """Handle off-topic messages with a helpful redirect"""
    off_topic_response = (
        "I noticed your message seems unrelated to validating your business idea. "
        "I'm here to help you research and validate your concept. "
        "Could you please share details about your idea or answer the questions I've asked?"
    )

    state.chat_history["assistant"].append(off_topic_response)
    state.message_for_user = off_topic_response

    return state


async def report_generation_agent(state: GraphGlobalState):
    # construct the messages for the report generation agent
    messages = [
        {
            "role": "system",
            "content": REPORT_GENERATION_AGENT,
        },
        {
            "role": "user",
            "content": f"Idea: {state.chat_history}\nResearched Data: {state.tam, state.sam, state.som, state.scalability, state.competitors, state.timing, state.longevity, state.idea_space}\nChat Inputs: {state.chat_history}",
        },
    ]

    # call the helper function to get the response
    response = await helper_function(messages, output_model=ReportGenerationOutput)

    # update the report in the state
    state.report_generated = response.report
    # update the latest assistant message
    state.chat_history["assistant"].append("Report Generated.")
    return state


async def ask_question_agent(state: GraphGlobalState):
    # get the next question to ask
    next_question_index = state.last_question_number + 1
    if next_question_index < len(state.questions):
        next_question = state.questions[next_question_index]
        # append the question to the chat history
        state.chat_history["assistant"].append(next_question)
        # update the last question number
        state.last_question_number = next_question_index
        state.message_for_user = next_question

    return state


async def route_after_ask_question(state: GraphGlobalState):
    return Command(goto="END")


async def route_after_intent(state: GraphGlobalState):
    # Check off-topic FIRST - highest priority
    if state.off_topic:
        return Command(goto="off_topic_agent")

    # Then check for new idea
    if state.new_idea:
        return Command(goto="question_generation_agent")

    # Check if user is answering/clarifying
    if state.answer or state.clarification:
        # If there are more questions, ask them
        if state.last_question_number < len(state.questions) - 1:
            return Command(goto="ask_question_agent")
        # If all questions answered, do research
        elif state.last_question_number == len(state.questions) - 1:
            return Command(goto="ai_research_agent")

    # If no questions have been asked yet, shouldn't reach here
    # but as fallback, go to question generation
    if len(state.questions) == 0:
        return Command(goto="question_generation_agent")

    # Default: generate report (shouldn't normally reach this)
    return Command(goto="report_generation_agent")


async def route_after_off_topic(state: GraphGlobalState):
    return Command(goto="END")


async def route_after_research(state: GraphGlobalState):
    return Command(goto="report_generation_agent")


async def route_after_question_generation(state: GraphGlobalState):
    return Command(goto="ask_question_agent")


async def route_after_safety(state: GraphGlobalState):
    if state.is_valid:
        return Command(goto="intent_classifier_agent")
    else:
        return Command(goto="END")


async def route_after_report(state: GraphGlobalState):
    return Command(goto="END")


# initialize the state graph
state_graph = StateGraph(GraphGlobalState)

# add the nodes to the state graph
state_graph.add_node("safety_agent", safety_agent)
state_graph.add_node("intent_classifier_agent", intent_classifier_agent)
state_graph.add_node("question_generation_agent", question_generation_agent)
state_graph.add_node("ai_research_agent", ai_research_agent)
state_graph.add_node("report_generation_agent", report_generation_agent)
state_graph.add_node("ask_question_agent", ask_question_agent)
state_graph.add_node("off_topic_agent", handle_off_topic)

# define the edges between the nodes
state_graph.add_edge(START, "safety_agent")
state_graph.add_conditional_edges("intent_classifier_agent", route_after_intent)
state_graph.add_conditional_edges(
    "question_generation_agent", route_after_question_generation
)
state_graph.add_conditional_edges("safety_agent", route_after_safety)
state_graph.add_conditional_edges("ask_question_agent", route_after_ask_question)
state_graph.add_conditional_edges("ai_research_agent", route_after_research)
state_graph.add_conditional_edges("report_generation_agent", route_after_report)
state_graph.add_conditional_edges("off_topic_agent", route_after_off_topic)

# build the graph
graph = state_graph.compile()


# Show the agent

display(Image(graph.get_graph(xray=True).draw_mermaid_png()))
