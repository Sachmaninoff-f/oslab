from students.memory import simulate_page_fault
import json
result = simulate_page_fault()
print(json.dumps(result, indent=2, ensure_ascii=False))