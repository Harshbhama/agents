from dotenv import load_dotenv
from agents import Agent, GuardrailFunctionOutput, Runner, input_guardrail, trace, function_tool
from openai.types.responses import ResponseTextDeltaEvent
from typing import Dict
from pydantic import BaseModel
import sendgrid
import os
from sendgrid.helpers.mail import Mail, Email, To, Content
import asyncio

load_dotenv(override=True)

# Let's just check emails are working for you

def send_test_email():
    sg = sendgrid.SendGridAPIClient(api_key=os.environ.get('SENDGRID_API_KEY'))
    from_email = Email("harshbhama97@gmail.com")  # Change to your verified sender
    to_email = To("harshbhama96@gmail.com")  # Change to your recipient
    content = Content("text/plain", "This is an important test email")
    mail = Mail(from_email, to_email, "Test email", content).get()
    response = sg.client.mail.send.post(request_body=mail)
    print(response.status_code)

send_test_email()

instructions1 = "You are a sales agent working for ComplAI, \
a company that provides a SaaS tool for ensuring SOC2 compliance and preparing for audits, powered by AI. \
You write professional, serious cold emails."

instructions2 = "You are a humorous, engaging sales agent working for ComplAI, \
a company that provides a SaaS tool for ensuring SOC2 compliance and preparing for audits, powered by AI. \
You write witty, engaging cold emails that are likely to get a response."

instructions3 = "You are a busy sales agent working for ComplAI, \
a company that provides a SaaS tool for ensuring SOC2 compliance and preparing for audits, powered by AI. \
You write concise, to the point cold emails."

s1 = Agent(name="Professional Sales Agent", instructions=instructions1, model="gpt-4o-mini")
s2 = Agent(name="Humorous Sales Agent", instructions=instructions2, model="gpt-4o-mini")
s3 = Agent(name="Concise Sales Agent", instructions=instructions3, model="gpt-4o-mini")

message = """Write a cold email to the CTO of a mid stage startup, introducing ComplAI and our product. \
The email should be no longer than 150 words. The goal of the email is to get a reply and start a conversation. \
The email should be engaging and make the CTO want to reply."""

# async def run_parallel_sales_email_agents():
#   with trace("Parallel Sales Emails Self"):
#       results = await asyncio.gather(
#           Runner.run(s1, message),
#           Runner.run(s2, message),
#           Runner.run(s3, message),
#       )
#       outputs = [result.final_output for result in results]
#       for output in outputs:
#           print(output + "\n\n")
          
# asyncio.run(run_parallel_sales_email_agents())

@function_tool
def send_email(body: str):
    """ Send out an email with the given body to all sales prospects """
    sg = sendgrid.SendGridAPIClient(api_key=os.environ.get('SENDGRID_API_KEY'))
    from_email = Email("harshbhama97@gmail.com")  # Change to your verified sender
    to_email = To("harshbhama97@gmail.com")  # Change to your recipient
    content = Content("text/plain", body)
    mail = Mail(from_email, to_email, "Sales email", content).get()
    sg.client.mail.send.post(request_body=mail)
    return {"status": "success"}

# print(send_email)


description = "Write a cold sales email"

t1 = s1.as_tool(tool_name="s1", tool_description=description)
t2 = s2.as_tool(tool_name="s2", tool_description=description)
t3 = s3.as_tool(tool_name="s3", tool_description=description)


tools = [t1, t2, t3, send_email]


class NameCheckOutput(BaseModel):
    is_name_in_message: bool
    name: str

guardrail_agent = Agent( 
    name="Name check",
    instructions="Check if the user is including someone's personal name in what they want you to do.",
    output_type=NameCheckOutput,
    model="gpt-4o-mini"
)

@input_guardrail
async def guardrail_agent_name(ctx, agent, message):
    result = await Runner.run(guardrail_agent, message, context=ctx.context)
    is_name_in_message = result.final_output.is_name_in_message
    return GuardrailFunctionOutput(output_info={"found_name": result.final_output},tripwire_triggered=is_name_in_message)


async def run_sales_email_agent_with_tools():

  instructions = """
  You are a Sales Manager at ComplAI. Your goal is to find the single best cold sales email using the sales_agent tools.
  
  Follow these steps carefully:
  1. Generate Drafts: Use all three sales_agent tools to generate three different email drafts. Do not proceed until all three drafts are ready.
  
  2. Evaluate and Select: Review the drafts and choose the single best email using your judgment of which one is most effective.
  
  3. Use the send_email tool to send the best email (and only the best email) to the user.
  
  Crucial Rules:
  - You must use the sales agent tools to generate the drafts — do not write them yourself.
  - You must send ONE email using the send_email tool — never more than one.
  """

  sales_manger = Agent(name="Sales Manager", instructions=instructions, tools=tools, 
                       input_guardrails=[guardrail_agent_name],
                        model="gpt-4o-mini")

  message = "Send a cold sales email addressed to 'Dear CEO' from harsh"

  with trace("Sales Email Agent with Tools Self"):
      result = await Runner.run(sales_manger, message)
      print(result.final_output)

asyncio.run(run_sales_email_agent_with_tools())