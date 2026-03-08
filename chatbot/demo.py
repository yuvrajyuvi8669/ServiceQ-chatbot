import uuid
from langchain_core.messages import HumanMessage
from app.core.agent import get_graph

graph = get_graph()

session_id = str(uuid.uuid4())

print("ServiceQ Chatbot started. Type 'exit' to quit.\n")

while True:

    user = input("You: ")

    if user.lower() in ["exit", "quit"]:
        print("Bot: Session ended. Goodbye!")
        break

    state = {
        "session_id": session_id,
        "messages": [HumanMessage(content=user)]
    }

    result = graph.invoke(
        state,
        config={"configurable": {"thread_id": session_id}}
    )

    print("Bot:", result.get("response", ""))