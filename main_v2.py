import asyncio
from langgraph.graph import START, END, StateGraph
from langgraph.types import Command


# =========================
# FLOW TRACING (ADDED)
# =========================


def trace(state: GraphGlobalState, step: str):
    print(f"\n[FLOW] ➜ {step}")
    state.current_agent = step


# -------------------------
# Router using Command
# -------------------------


def route_after_safety(state: GraphGlobalState):
    trace(state, "ROUTER: after safety_agent")
    if not state.is_valid:
        trace(state, "END (idea invalid)")
        return Command(goto=END)
    return Command(goto="intent_classifier_agent")


def route_after_intent(state: GraphGlobalState):
    trace(state, "ROUTER: after intent_classifier_agent")

    if state.off_topic:
        trace(state, "END (off topic)")
        return Command(goto=END)

    if state.new_idea:
        return Command(goto="question_generation_agent")

    if state.answer or state.clarification:
        return Command(goto="question_generation_agent")

    return Command(goto="question_generation_agent")


def route_after_questions(state: GraphGlobalState):
    trace(state, "ROUTER: after question_generation_agent")
    return Command(goto="ai_research_agent")


def route_after_research(state: GraphGlobalState):
    trace(state, "ROUTER: after ai_research_agent")
    return Command(goto="report_generation_agent")


def route_after_report(state: GraphGlobalState):
    trace(state, "ROUTER: after report_generation_agent")
    return Command(goto=END)


# -------------------------
# Build Graph
# -------------------------


def build_graph():
    graph = StateGraph(GraphGlobalState)

    # Wrap agents to trace execution
    async def safety_agent_traced(state):
        trace(state, "AGENT: safety_agent")
        return await safety_agent(state)

    async def intent_agent_traced(state):
        trace(state, "AGENT: intent_classifier_agent")
        return await intent_classifier_agent(state)

    async def question_agent_traced(state):
        trace(state, "AGENT: question_generation_agent")
        return await question_generation_agent(state)

    async def research_agent_traced(state):
        trace(state, "AGENT: ai_research_agent")
        return await ai_research_agent(state)

    async def report_agent_traced(state):
        trace(state, "AGENT: report_generation_agent")
        return await report_generation_agent(state)

    graph.add_node("safety_agent", safety_agent_traced)
    graph.add_node("intent_classifier_agent", intent_agent_traced)
    graph.add_node("question_generation_agent", question_agent_traced)
    graph.add_node("ai_research_agent", research_agent_traced)
    graph.add_node("report_generation_agent", report_agent_traced)

    graph.add_edge(START, "safety_agent")

    graph.add_conditional_edges("safety_agent", route_after_safety)
    graph.add_conditional_edges("intent_classifier_agent", route_after_intent)
    graph.add_conditional_edges("question_generation_agent", route_after_questions)
    graph.add_conditional_edges("ai_research_agent", route_after_research)
    graph.add_conditional_edges("report_generation_agent", route_after_report)

    return graph.compile()


# -------------------------
# Terminal Loop
# -------------------------


async def main():
    print("\n=== IDEA VALIDATION AGENT (v1) ===")
    print("Type your idea. Type 'exit' to quit.\n")

    # Show the agent graph (Mermaid)
    from IPython.display import Image, display

    graph = build_graph()  # your compiled graph
    display(Image(graph.get_graph(xray=True).draw_mermaid_png()))

    state = GraphGlobalState(
        chat_history={"user": [], "assistant": []},
        idea="",
        questions=[],
        last_question_number=0,
        answers={},
        report_generated={},
        is_valid=True,
        new_idea=False,
        answer=False,
        clarification=False,
        off_topic=False,
        tam="",
        sam="",
        som="",
        scalability="",
        competitors="",
        timing="",
        longevity="",
        idea_space="",
        current_agent="START",
    )

    while True:
        user_input = input("\nUSER > ").strip()
        if user_input.lower() == "exit":
            print("\nBye.\n")
            break

        state.chat_history["user"].append(user_input)

        state = await graph.ainvoke(state)

        if state.chat_history["assistant"]:
            print(f"\nASSISTANT > {state.chat_history['assistant'][-1]}")

        if state.questions:
            print(f"\nASSISTANT (Question) > {state.questions[-1]}")

        if state.report_generated:
            print("\n========== FINAL REPORT ==========")
            print(state.report_generated)
            print("=================================\n")

            # reset for next idea
            state.chat_history = {"user": [], "assistant": []}
            state.questions = []
            state.report_generated = {}
            state.new_idea = False
            state.answer = False
            state.clarification = False
            state.off_topic = False
            state.current_agent = "START"

            print("Enter a new idea.\n")


if __name__ == "__main__":
    asyncio.run(main())
