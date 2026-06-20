from datetime import datetime
import json

from app.models.enums import ExecutionStatus
from app.models.schemas import QAAgentRuntimeState


def success_report_generation_node(state: QAAgentRuntimeState):
  validation_result = state["validation_result"]

  output = {
    "status": "SUCCESS",
    "validation_summary": validation_result.validation_summary
  }

  print("\nSuccess Report Generated\n")

  print(json.dumps(output, indent=2))

  return {
    "current_execution_status": ExecutionStatus.PASSED,
    "completed_at": datetime.now(),
    "updated_at": datetime.now(),
  }
