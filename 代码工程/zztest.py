from students.memory import list_top_processes
import json

result = list_top_processes(limit=5)

print(json.dumps(result, indent=2, ensure_ascii=False))
