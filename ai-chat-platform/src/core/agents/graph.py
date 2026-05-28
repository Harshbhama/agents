from langgraph.graph import StateGraph, START
from langgraph.graph import MessagesState as State
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.memory import MemorySaver
from langchain_openai import ChatOpenAI
from langchain.agents import Tool
from langchain_community.utilities import GoogleSerperAPIWrapper

class AgentGraph:
    def __init__(self):
        self.graph_builder = StateGraph(State)
        self.tools = self.initialize_tools()
        self.llm = self.initialize_llm()
        self.memory = MemorySaver()
        self.build_graph()

    def initialize_tools(self):
        serper = GoogleSerperAPIWrapper()
        tool_search = Tool(
            name="search",
            func=serper.run,
            description="Useful for when you need more information from an online search"
        )

        def push(text: str):
            requests.post(pushover_url, data={"token": pushover_token, "user": pushover_user, "message": text})

        tool_push = Tool(
            name="send_push_notification",
            func=push,
            description="useful for when you want to send a push notification"
        )

        return [tool_search, tool_push]

    def initialize_llm(self):
        llm = ChatOpenAI(model="gpt-4o-mini")
        return llm.bind_tools(self.tools)

    def chatbot(self, state: State):
        return {"messages": [self.llm.invoke(state["messages"])]}

    def build_graph(self):
        self.graph_builder.add_node("chatbot", self.chatbot)
        self.graph_builder.add_node("tools", ToolNode(tools=self.tools))
        self.graph_builder.add_conditional_edges("chatbot", tools_condition, "tools")
        self.graph_builder.add_edge("tools", "chatbot")
        self.graph_builder.add_edge(START, "chatbot")
        self.graph = self.graph_builder.compile(checkpointer=self.memory)

    def invoke(self, user_input: str):
        return self.graph.invoke({"messages": [{"role": "user", "content": user_input}]})["messages"][-1].content