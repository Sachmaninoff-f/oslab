from students.filesystem import get_filesystem_info
import json

result = get_filesystem_info()

print(json.dumps(result, indent=2, ensure_ascii=False))