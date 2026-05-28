import os
import re
import json
import time
import logging
import hashlib
import tempfile
import numpy as np
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, TypedDict, Annotated
from functools import wraps

import faiss
import requests
import tiktoken
import gradio as gr
from dotenv import load_dotenv
from langgraph.graph import StateGraph, START, END
from langgraph.graph import MessagesState
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.memory import MemorySaver
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain.agents import Tool
from langchain_community.utilities import GoogleSerperAPIWrapper
from langchain.schema import HumanMessage, AIMessage, SystemMessage
from langchain_text_splitters import RecursiveCharacterTextSplitter
import csv

# Load environment variables
load_dotenv(override=True)

# Module logger for diagnostics
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# CSV format expected by this script:
# - Plain CSV where each row contains a single question in the first column.
# - No header required. If a header exists, the first column should be the question text
# - Example rows:
#   What is the capital of France?
#   Explain the concept of polymorphism in OOP.
# - Each question will be sent to the LLM and answers/evaluations written to an output CSV.

def read_questions_from_csv(file_path: str) -> List[str]:
  """
  Reads questions from a CSV file. Assumes each row contains a question.
  Returns a list of questions.
  """
  questions = []
  with open(file_path, mode='r', encoding='utf-8') as csvfile:
    reader = csv.reader(csvfile)
    for row in reader:
      if row:  # skip empty rows
        questions.append(row[0])
  return questions

class AgentState(TypedDict):
  messages: List[Any]

# Node: Parse CSV and add questions to state
def parse_csv_node(state: AgentState) -> AgentState:
  # The graph may provide csv_path or an uploaded_file object; be defensive.
  csv_path = state.get("csv_path")
  uploaded = state.get("uploaded_file") or state.get("upload") or state.get("file")

  # If no csv_path provided, try to coerce from uploaded file objects
  if not csv_path and uploaded:
    try:
      if isinstance(uploaded, str) and uploaded:
        csv_path = uploaded
      elif hasattr(uploaded, "name") and getattr(uploaded, "name"):
        csv_path = getattr(uploaded, "name")
      elif isinstance(uploaded, dict):
        for k in ("name", "tmp_path", "path", "filename"):
          if k in uploaded and uploaded[k]:
            csv_path = uploaded[k]
            break
      elif hasattr(uploaded, "read"):
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".csv")
        content = uploaded.read()
        if isinstance(content, bytes):
          tmp.write(content)
        else:
          tmp.write(str(content).encode("utf-8"))
        tmp.flush(); tmp.close()
        csv_path = tmp.name
    except Exception as e:
      logger.error(f"Failed to coerce uploaded file to path: {e}")

  if not csv_path:
    logger.error("parse_csv_node: csv_path is missing in state")
    raise FileNotFoundError("csv_path is required in state for parse_csv_node but was None. Provide 'csv_path' or 'uploaded_file' in state.")

  questions = read_questions_from_csv(csv_path)
  state["questions"] = questions
  state["answers"] = []
  return state

# Node: Execute questions via LLM
def execute_questions_node(state: AgentState) -> AgentState:
  llm = ChatOpenAI(model="gpt-3.5-turbo")
  answers = []
  for question in state["questions"]:
    response = llm.invoke([HumanMessage(content=question)])
    # llm.invoke returns an AIMessage-like object; access .content
    answers.append(response.content)
  state["answers"] = answers
  return state

# Node: Evaluate answers via another LLM agent
def evaluate_answers_node(state: AgentState) -> AgentState:
  evaluator = ChatOpenAI(model="gpt-3.5-turbo")
  evaluations = []
  for question, answer in zip(state["questions"], state["answers"]):
    eval_prompt = (
      f"Question: {question}\n"
      f"Answer: {answer}\n"
      "Evaluate the correctness and completeness of the answer. Respond with a score from 1 to 10 and a short justification."
    )
    eval_response = evaluator.invoke([HumanMessage(content=eval_prompt)])
    evaluations.append(eval_response.content)
  state["evaluations"] = evaluations
  return state

# Node: Write results to CSV
def write_results_node(state: AgentState) -> AgentState:
  output_path = state.get("output_csv_path", "results.csv")
  with open(output_path, mode="w", encoding="utf-8", newline="") as csvfile:
    writer = csv.writer(csvfile)
    writer.writerow(["Question", "Answer", "Evaluation"])
    for q, a, e in zip(state["questions"], state["answers"], state["evaluations"]):
      writer.writerow([q, a, e])
  state["output_written"] = True
  return state

# Build the graph with new nodes
def build_graph() -> StateGraph:
  graph = StateGraph(AgentState)
  graph.add_node("parse_csv", parse_csv_node)
  graph.add_node("execute_questions", execute_questions_node)
  graph.add_node("evaluate_answers", evaluate_answers_node)
  graph.add_node("write_results", write_results_node)

  graph.add_edge(START, "parse_csv")
  graph.add_edge("parse_csv", "execute_questions")
  graph.add_edge("execute_questions", "evaluate_answers")
  graph.add_edge("evaluate_answers", "write_results")
  graph.add_edge("write_results", END)
  return graph


# ------------------ Simple Gradio UI for CSV upload ------------------
def run_pipeline_from_upload(uploaded_file) -> Tuple[str, Optional[str]]:
  """Run the LangGraph pipeline on the uploaded CSV and return (status_message, output_path).

  The uploaded_file is the object returned by Gradio's File component; it typically has a .name
  attribute pointing to a temporary file path. We pass that path into the graph's state as
  `csv_path` and ask the graph to write results to a timestamped CSV in the temp dir.
  """
  if not uploaded_file:
    return "⚠️ No file uploaded.", None

  csv_path = None

  # Common Gradio shapes: an object with .name (path), a dict with name/tmp_path, a path string,
  # or a file-like object with .read()
  try:
    # If it's already a string path
    if isinstance(uploaded_file, str) and uploaded_file:
      csv_path = uploaded_file
    # object with .name attribute (typical)
    elif hasattr(uploaded_file, "name") and getattr(uploaded_file, "name"):
      csv_path = getattr(uploaded_file, "name")
    # dict-like (gradio sometimes passes {'name': '/tmp/...', ...})
    elif isinstance(uploaded_file, dict):
      for k in ("name", "tmp_path", "path", "filename"):
        if k in uploaded_file and uploaded_file[k]:
          csv_path = uploaded_file[k]
          break
    # file-like object with read()
    elif hasattr(uploaded_file, "read"):
      # write to a temp file
      tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".csv")
      content = uploaded_file.read()
      if isinstance(content, bytes):
        tmp.write(content)
      else:
        tmp.write(str(content).encode("utf-8"))
      tmp.flush()
      tmp.close()
      csv_path = tmp.name
    # handle tuple/list where first element is file-like
    elif isinstance(uploaded_file, (list, tuple)) and uploaded_file:
      first = uploaded_file[0]
      if isinstance(first, str):
        csv_path = first
      elif hasattr(first, 'name') and getattr(first, 'name'):
        csv_path = getattr(first, 'name')
      elif hasattr(first, 'read'):
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".csv")
        content = first.read()
        if isinstance(content, bytes):
          tmp.write(content)
        else:
          tmp.write(str(content).encode('utf-8'))
        tmp.flush(); tmp.close()
        csv_path = tmp.name
    else:
      # Last resort: attempt to coerce bytes or str representation
      if isinstance(uploaded_file, (bytes, bytearray)):
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".csv")
        tmp.write(uploaded_file)
        tmp.flush(); tmp.close()
        csv_path = tmp.name
      else:
        # Log diagnostic info for unknown shapes
        try:
          logger.warning(f"Uploaded file unknown shape: type={type(uploaded_file)}, repr={repr(uploaded_file)[:500]}")
          if hasattr(uploaded_file, '__dict__'):
            logger.debug(f"uploaded_file.__dict__: {list(uploaded_file.__dict__.keys())}")
        except Exception:
          pass
  except Exception as e:
    return f"❌ Could not process uploaded file metadata: {e}", None

  if not csv_path:
    return "❌ Could not determine uploaded file path. Please try again.", None

  output_path = str(Path(tempfile.gettempdir()) / f"results_{int(time.time())}.csv")

  # Build and compile the graph then invoke with minimal state
  try:
    compiled = build_graph().compile()
    init_state = {"messages": [], "csv_path": csv_path, "output_csv_path": output_path}
    compiled.invoke(init_state)
    return f"✅ Processed. Results written to {output_path}", output_path
  except Exception as e:
    return f"❌ Processing error: {e}", None


def _make_gradio_ui():
  with gr.Blocks(title="CSV -> LLM QA Runner") as demo_csv:
    gr.Markdown("""
    ## Upload CSV of questions

    Upload a CSV where each row contains a single question in the first column (no header required).
    The pipeline will run each question through the LLM, evaluate the answer, and produce a results CSV.
    """)

    with gr.Row():
      upload = gr.File(label="Upload CSV", file_types=[".csv"])
      run_btn = gr.Button("Run pipeline")

    status = gr.Textbox(label="Status", lines=2, interactive=False)
    download = gr.File(label="Results CSV (download)")

    run_btn.click(fn=run_pipeline_from_upload, inputs=upload, outputs=[status, download])
  return demo_csv


if __name__ == "__main__":
  # Start the simple Gradio UI on a different port to avoid conflicts with other demos
  demo = _make_gradio_ui()
  print("Starting CSV -> LLM QA Runner (Gradio) on port 7861")
  demo.launch(share=False, server_port=7861)