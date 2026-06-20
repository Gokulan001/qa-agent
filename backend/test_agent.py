import json
import asyncio

from app.nodes.planner import test_planner_node
from app.nodes.executor import test_executor_node
from app.nodes.validator import execution_validator_node
from app.nodes.failure_analyzer import failure_analysis_node
from app.nodes.reporter import qa_report_generation_node
from app.nodes.human_review import human_review_node

from dotenv import load_dotenv
load_dotenv()


# inputs
#login
# 1. "user_instruction": "test login with invalid password"
# 2. "user_instruction": "test login with valid credentials"

# signup
# 1. "user_instruction": "signup with invalid data"
# 2. "user_instruction": "test signup with valid data"

# cart actions
# 1. "user_instruction": "test add item to cart"
# 2. "user_instruction": "test add shrimp cocktail item to cart"

# logout
# 1. "user_instruction": "test logout"

# category browse
# 1. "user_instruction": "test browse appetizers category"
# 2. "user_instruction": "test browse category"

# pdp view
# 1. "user_instruction": "test view Margherita Pizza item details"
# 2. "user_instruction": "test view item details"

# search
# 1. "user_instruction": "test search menu for pizza"
# 2. "user_instruction": "test search menu"

# quick add
# 1. "user_instruction": "test quick add item to cart"

# update quantity in checkout
# 1. "user_instruction": "test update Margherita Pizza quantity to 3 in cart"
# 2. "user_instruction": "test update cart quantity"

# remove item from cart
# 1. "user_instruction": "test remove item from cart"

# checkout 
# 1. "user_instruction": "test proceed to checkout"

# checkout address
# 1. "user_instruction": "test fill checkout with valid address"
# 2. "user_instruction": "test fill checkout with invalid address"

# select tip
# 1. "user_instruction": "test select tip"
# 2. "user_instruction": "test select 15 percent tip"

# place order
# 1. "user_instruction": "test place order"

# view order history
# 1. "user_instruction": "test view order history"

# view order detail
# 1. "user_instruction": "test view order details"

# reorder prev order
# 1. "user_instruction": "test reorder previous order"

# view profile
# 1. "user_instruction": "test view profile"

# update profile address
# 1. "user_instruction": "test update profile address with invalid data"
# 2. "user_instruction": "test update profile address with valid data"


# --------------------------------------------------------------------------------
# --------------------------------------------------------------------------------

# for node 1 testing
# test_planner_node({"user_instruction": "test remove Margherita Pizza from cart"})


# for node 2 testing
# planner_output = test_planner_node({
#     "user_instruction": "test update profile address with valid data"
# })

# print("\nPlanner Output Generated Successfully\n")

# executor_output = test_executor_node(planner_output)

# print("\nExecutor Output\n")


# for node 3 testing
# planner_output = test_planner_node({"user_instruction": "test browse burger category"})
# executor_output = test_executor_node(planner_output)
# validator_input_state = {**planner_output, **executor_output}
# validator_output = execution_validator_node(validator_input_state)
# print("\nValidator Output\n")
# print(json.dumps(validator_output["validation_result"].model_dump(mode="json"), indent=2))


# for node 4 testing
# planner_output = test_planner_node({"user_instruction": "test add item to cart"})
# executor_output = test_executor_node(planner_output)
# validator_input_state = {**planner_output, **executor_output}
# validator_output = execution_validator_node(validator_input_state)
# failure_analysis_input_state = {**validator_input_state, **validator_output}
# failure_analysis_output = failure_analysis_node(failure_analysis_input_state)


# for node 5 testing
# planner_output = test_planner_node({"user_instruction": "test browse burger category"})
# executor_output = test_executor_node(planner_output)
# validator_input_state = {**planner_output, **executor_output}
# validator_output = execution_validator_node(validator_input_state)
# failure_analysis_input_state = {**validator_input_state, **validator_output}
# failure_analysis_output = failure_analysis_node(failure_analysis_input_state)
# qa_report_generation_input_state = {**failure_analysis_input_state, **failure_analysis_output}
# qa_report_generation_output = qa_report_generation_node(qa_report_generation_input_state)

# for node 6 testing
# planner_output = test_planner_node({"user_instruction": "signup with invalid data"})
# executor_output = test_executor_node(planner_output)
# validator_input_state = {**planner_output, **executor_output}
# validator_output = execution_validator_node(validator_input_state)
# failure_analysis_input_state = {**validator_input_state, **validator_output}
# failure_analysis_output = failure_analysis_node(failure_analysis_input_state)
# qa_report_generation_input_state = {**failure_analysis_input_state, **failure_analysis_output}
# qa_report_generation_output = qa_report_generation_node(qa_report_generation_input_state)
# human_review_input_state = {**qa_report_generation_input_state, **qa_report_generation_output}
# human_review_output = human_review_node(human_review_input_state)


# planner_output = test_planner_node({"user_instruction": "test add shrimp cocktail item to cart"})
# executor_output = test_executor_node(planner_output)


# failing flow.
# test valid login and then add shrimp cocktail and update the quantity to 4 and place the order

from app.graph import qa_agent_graph

# result = qa_agent_graph.invoke({
#     "user_instruction": "test valid login and then add shrimp cocktail and update the quantity to 4 and place the order"
# })

result = asyncio.run(qa_agent_graph.ainvoke({"user_instruction": "test valid login and then add shrimp cocktail and update the quantity to 4 and place the order"}))


print("\n=== FINAL GRAPH RESULT ===\n")
print("Validation:", result["validation_result"].validation_status.value)
print("Passed:", result["validation_result"].passed_assertions)
print("Failed:", [f.assertion_id for f in result["validation_result"].failed_assertions])

if result.get("structured_qa_report"):
    print("\nQA Report:", result["structured_qa_report"].issue_summary)

if result.get("failure_analysis_report"):
    print("\nRoot Cause:", result["failure_analysis_report"].root_cause_summary)

