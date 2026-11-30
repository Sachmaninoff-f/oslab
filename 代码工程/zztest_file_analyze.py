from students.filesystem import analyze_file_distribution
import json

result = analyze_file_distribution()
print(json.dumps(result, indent=2, ensure_ascii=False))